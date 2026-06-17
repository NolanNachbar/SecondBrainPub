#!/usr/bin/env python3
"""Pick the best still moments from a video for real-estate listing photos.

Scores sampled frames by sharpness (Laplacian variance, kills motion blur) and
exposure (penalizes too-dark / blown-out frames), then returns the top N
timestamps spaced apart so you don't get five near-identical shots.

Run with the skill's venv python (has OpenCV). Prints a JSON list of timestamps
in seconds to stdout. Designed to be called by process.py.

Usage:
  pick_frames.py VIDEO --count 8 [--sample-fps 2] [--min-gap 1.5]
"""
import argparse
import json
import sys

try:
    import cv2
    import numpy as np
except ImportError:
    sys.stderr.write("OpenCV not installed; run setup.sh\n")
    sys.exit(3)


def score_frame(gray, bgr):
    # Sharpness: variance of Laplacian. Higher = crisper.
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    # Exposure: mean luma, penalize far from a bright-but-not-blown target.
    mean = gray.mean()
    # Real-estate photos read best slightly bright (~135/255). Penalize clipping.
    blown = (gray > 250).mean()      # fraction of near-white pixels
    crushed = (gray < 5).mean()      # fraction of near-black pixels
    exposure_pen = abs(mean - 135) / 135.0 + 2.0 * blown + 1.5 * crushed
    return sharp * (1.0 / (1.0 + exposure_pen))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--sample-fps", type=float, default=2.0,
                    help="frames analyzed per second of video")
    ap.add_argument("--min-gap", type=float, default=1.5,
                    help="minimum seconds between chosen stills")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.stderr.write(f"cannot open {args.video}\n")
        sys.exit(2)

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if total <= 0:
        sys.stderr.write("no frames\n")
        sys.exit(2)

    step = max(1, int(round(fps / max(0.1, args.sample_fps))))
    scored = []  # (score, timestamp_seconds)
    idx = 0
    while idx < total:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            break
        # downscale for speed; scoring is scale-robust enough
        small = cv2.resize(frame, (640, 360)) if frame.shape[1] > 640 else frame
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        scored.append((score_frame(gray, small), idx / fps))
        idx += step
    cap.release()

    if not scored:
        print("[]")
        return

    # Greedy: take highest score, then skip anything within min-gap, repeat.
    scored.sort(key=lambda x: x[0], reverse=True)
    chosen = []
    for _, ts in scored:
        if all(abs(ts - c) >= args.min_gap for c in chosen):
            chosen.append(round(ts, 2))
        if len(chosen) >= args.count:
            break
    chosen.sort()
    print(json.dumps(chosen))


if __name__ == "__main__":
    main()
