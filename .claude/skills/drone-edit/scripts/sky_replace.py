#!/usr/bin/env python3
"""Optional AI sky replacement by wrapping a local SkyAR install.

EXPERIMENTAL. SkyAR (https://github.com/jiupinjia/SkyAR) is a separate, heavy
PyTorch project. Install it with scripts/setup_skyar.sh and point
DRONE_EDIT_SKYAR at the cloned repo.

This wrapper generates a SkyAR run config for one input video, runs SkyAR's
skymagic.py, then copies the resulting video to --output. SkyAR's output naming
varies by version, so we grab the newest video it wrote under its output dir.

Usage:
  sky_replace.py --skyar <repo> --input clip.mp4 --output out.mp4 --style cloudy
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv"}


def newest_video(root, since):
    best, best_t = None, since
    for p in Path(root).rglob("*"):
        if p.suffix.lower() in VIDEO_EXTS and p.stat().st_mtime >= best_t:
            best, best_t = p, p.stat().st_mtime
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skyar", required=True, help="path to the SkyAR repo")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--style", default="cloudy",
                    help="skybox image name in SkyAR/skybox (e.g. cloudy, sunny, sunset)")
    args = ap.parse_args()

    repo = Path(args.skyar)
    skymagic = repo / "skymagic.py"
    if not skymagic.exists():
        sys.exit(f"SkyAR not found at {repo} (no skymagic.py). Run setup_skyar.sh.")

    # resolve the skybox image (accept name with or without extension)
    skybox_dir = repo / "skybox"
    style = args.style
    if not (skybox_dir / style).exists():
        cand = list(skybox_dir.glob(style + ".*")) if skybox_dir.exists() else []
        if cand:
            style = cand[0].name
        else:
            avail = ", ".join(p.name for p in skybox_dir.glob("*")) \
                if skybox_dir.exists() else "(none)"
            sys.exit(f"skybox '{args.style}' not in {skybox_dir}. Available: {avail}")

    out_dir = repo / "_drone_edit_out"
    out_dir.mkdir(exist_ok=True)
    config = {
        "net_G": "coord_resnet50",
        "ckptdir": "./checkpoints_G_coord_resnet50",
        "input_mode": "video",
        "datadir": str(Path(args.input).resolve()),
        "skybox": style,
        "in_size_w": 384, "in_size_h": 384,
        "out_size_w": 845, "out_size_h": 480,
        "skybox_center_crop": 0.5,
        "auto_light_matching": False,
        "relighting_factor": 0.8,
        "recoloring_factor": 0.5,
        "halo_effect": True,
        "output_dir": str(out_dir),
        "save_jpgs": False,
    }
    cfg_path = repo / "_drone_edit_config.json"
    cfg_path.write_text(json.dumps(config, indent=2))

    started = time.time() - 1
    # SkyAR reads paths relative to its own dir, so run from the repo root.
    subprocess.run([sys.executable, "skymagic.py", "--path", str(cfg_path)],
                   cwd=str(repo), check=True)

    produced = newest_video(out_dir, started)
    if not produced:
        sys.exit("SkyAR produced no video (check its output and the checkpoint).")
    shutil.copyfile(produced, args.output)
    print(args.output)


if __name__ == "__main__":
    main()
