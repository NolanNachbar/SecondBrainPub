#!/usr/bin/env python3
"""Analyze one drone clip and emit grading parameters as JSON.

This is the "colorist's eye" of the skill. Instead of slapping one flat look on
every clip, we sample frames with OpenCV and measure what each clip actually
needs, then process.py turns those numbers into a per-clip FFmpeg chain:

  * white balance   - gray-world over near-neutral (low-saturation) pixels only,
                      so a sky-heavy or grass-heavy frame doesn't bias the fix.
  * exposure        - a gamma that nudges the clip's midtone luma toward target.
  * sky / highlights - how much of the top of the frame is blown, so we know
                      whether (and how hard) to pull the sky back in post.

Run with the skill venv python (has OpenCV). Prints a JSON object to stdout.
Designed to be called by process.py; degrades to neutral if OpenCV is missing.

Usage:
  analyze_clip.py VIDEO [--samples 12] [--target-luma 128]
"""
import argparse
import json
import sys

try:
    import cv2
    import numpy as np
except ImportError:
    # No OpenCV: emit a neutral analysis so process.py still runs (no auto fixes).
    print(json.dumps({"ok": False, "reason": "opencv-missing"}))
    sys.exit(0)


def sample_frames(path, n):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    frames = []
    if total <= 0:
        ok, f = cap.read()
        cap.release()
        return [f] if ok else []
    # evenly spaced, skipping the very first/last frame
    idxs = [int(total * (i + 0.5) / n) for i in range(n)]
    for idx in idxs:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, f = cap.read()
        if ok:
            # downscale for speed; all measurements are scale-robust
            if f.shape[1] > 960:
                f = cv2.resize(f, (960, int(960 * f.shape[0] / f.shape[1])))
            frames.append(f)
    cap.release()
    return frames


def white_balance_gains(frames, strength, clamp_lo, clamp_hi):
    """Gray-world, but only over near-neutral (low-saturation) pixels.

    Pure gray-world breaks on landscapes: a frame that's mostly blue sky or
    green grass gets "corrected" into a magenta cast. By averaging only the
    low-saturation pixels (concrete, roofs, roads, haze - things that should be
    neutral) we balance off what's actually meant to be gray.
    """
    sum_bgr = np.zeros(3, dtype=np.float64)
    count = 0
    for f in frames:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        # near-neutral and not crushed/blown: good white-reference candidates
        mask = (sat < 60) & (val > 40) & (val < 245)
        if mask.sum() < 200:
            mask = (val > 40) & (val < 245)  # fall back to all usable pixels
        sel = f[mask]
        if sel.size:
            sum_bgr += sel.reshape(-1, 3).sum(axis=0)
            count += sel.shape[0]
    if count == 0:
        return {"bb": 1.0, "gg": 1.0, "rr": 1.0}
    mean_b, mean_g, mean_r = sum_bgr / count
    gray = (mean_b + mean_g + mean_r) / 3.0
    if min(mean_b, mean_g, mean_r) < 1e-3:
        return {"bb": 1.0, "gg": 1.0, "rr": 1.0}

    def gain(channel_mean):
        g = gray / channel_mean
        g = 1.0 + (g - 1.0) * strength          # dial the correction down
        return float(min(clamp_hi, max(clamp_lo, g)))

    return {"bb": gain(mean_b), "gg": gain(mean_g), "rr": gain(mean_r)}


def exposure_gamma(frames, target, gamma_lo, gamma_hi):
    """Pick a gamma that maps the clip's median midtone luma toward target."""
    lumas = []
    for f in frames:
        gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        lumas.append(float(np.median(gray)))
    if not lumas:
        return 1.0
    med = float(np.median(lumas))
    med = min(254.0, max(1.0, med))
    t = min(254.0, max(1.0, float(target)))
    # solve (med/255)^(1/gamma) = t/255  ->  gamma = ln(med/255)/ln(t/255)
    import math
    a, b = math.log(med / 255.0), math.log(t / 255.0)
    if abs(b) < 1e-6:
        return 1.0
    gamma = a / b
    return float(min(gamma_hi, max(gamma_lo, gamma)))


def sky_stats(frames):
    """Fraction of the top of the frame that is blown / near-blown sky."""
    blown = []
    for f in frames:
        h = f.shape[0]
        top = f[: int(h * 0.4)]
        gray = cv2.cvtColor(top, cv2.COLOR_BGR2GRAY)
        blown.append(float((gray > 238).mean()))
    if not blown:
        return {"blown_frac": 0.0}
    return {"blown_frac": float(np.median(blown))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--target-luma", type=float, default=128.0)
    ap.add_argument("--wb-strength", type=float, default=0.7)
    ap.add_argument("--wb-clamp-lo", type=float, default=0.82)
    ap.add_argument("--wb-clamp-hi", type=float, default=1.20)
    ap.add_argument("--gamma-lo", type=float, default=0.75)
    ap.add_argument("--gamma-hi", type=float, default=1.35)
    args = ap.parse_args()

    frames = sample_frames(args.video, max(3, args.samples))
    if not frames:
        print(json.dumps({"ok": False, "reason": "no-frames"}))
        return

    out = {
        "ok": True,
        "wb": white_balance_gains(frames, args.wb_strength,
                                  args.wb_clamp_lo, args.wb_clamp_hi),
        "gamma": exposure_gamma(frames, args.target_luma,
                                args.gamma_lo, args.gamma_hi),
        "sky": sky_stats(frames),
    }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
