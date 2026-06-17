#!/usr/bin/env python3
"""Extract key frames from a drone clip for in-session Claude vision analysis.

Outputs JPEG frames at a resolution suitable for visual color assessment.
Optional --dlog applies a D-Log M -> Rec.709 LUT to the frames so Claude sees
footage that looks like the final graded result, not the flat log original.

Usage:
  extract_frames_for_analysis.py VIDEO --out-dir DIR [--count 5] [--dlog LUT]

Output files: <out-dir>/<stem>_frame_001.jpg, _frame_002.jpg, ...
Prints the list of output paths as JSON to stdout.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def ffprobe_duration(path):
    out = run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json", str(path),
    ]).stdout
    data = json.loads(out)
    return float(data.get("format", {}).get("duration", 0) or 0)


def extract_frames(video, out_dir, count, dlog_lut=None):
    dur = ffprobe_duration(video)
    if dur <= 0:
        return []

    stem = Path(video).stem
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = []
    # Spread frames across the middle 80% of the clip to skip fade-in/out.
    for i in range(count):
        t = dur * (0.1 + 0.8 * (i + 0.5) / count)
        dst = out_dir / f"{stem}_frame_{i+1:03d}.jpg"

        vf_parts = ["scale=1280:-2"]
        if dlog_lut and Path(dlog_lut).exists():
            # Escape colons in the path for FFmpeg filter syntax.
            safe_path = str(dlog_lut).replace("\\", "/").replace(":", "\\:")
            vf_parts.insert(0, f"lut3d=file='{safe_path}'")

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{t:.3f}",
            "-i", str(video),
            "-frames:v", "1",
            "-vf", ",".join(vf_parts),
            "-q:v", "3",
            str(dst),
        ]
        try:
            run(cmd)
            if dst.exists():
                paths.append(str(dst))
        except subprocess.CalledProcessError as e:
            sys.stderr.write(f"[extract] frame {i+1} failed: {e.stderr[-200:]}\n")

    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--dlog", default="",
                    help="Path to D-Log M -> Rec.709 .cube LUT (optional)")
    args = ap.parse_args()

    lut = args.dlog if args.dlog and Path(args.dlog).exists() else None
    if args.dlog and not lut:
        sys.stderr.write(f"[extract] LUT not found at {args.dlog}; skipping decode\n")

    paths = extract_frames(args.video, args.out_dir, args.count, lut)
    print(json.dumps(paths))


if __name__ == "__main__":
    main()
