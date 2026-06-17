#!/usr/bin/env python3
"""process_photos.py -- Grade DNG and JPEG drone photos to match the video look.

Uses the same preset system as process.py. DNG files are decoded with rawpy
(full raw pipeline). JPEGs get a lighter pass (already camera-processed).
Optional D-Log M LUT applied to DNG output before the creative grade when
--dlog is passed.

Output:
  <output>/02-stills/photos/   graded JPEGs, one per input photo

Usage:
  process_photos.py --input <folder or file> --output <deliverable folder>
                    [--preset rustic-natural]
                    [--dlog] [--analysis-dir PATH] [--quality 90]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESET_DIR = HERE.parent / "presets"
PHOTO_EXTS = {".jpg", ".jpeg", ".dng", ".tiff", ".tif"}

try:
    import rawpy
    HAS_RAWPY = True
except ImportError:
    HAS_RAWPY = False

try:
    import numpy as np
    from PIL import Image, ImageEnhance
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def load_analysis(stem, analysis_dir):
    if not analysis_dir:
        return None
    p = Path(analysis_dir) / f"{stem}.json"
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text())
        if data.get("ok"):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return None


def decode_dng(path, use_camera_wb=True):
    """Decode DNG to 16-bit sRGB PIL Image via rawpy."""
    if not HAS_RAWPY:
        sys.exit(
            "rawpy is not installed. Run: bash .claude/skills/drone-edit/scripts/setup.sh")
    with rawpy.imread(str(path)) as raw:
        rgb16 = raw.postprocess(
            use_camera_wb=use_camera_wb,
            output_color=rawpy.ColorSpace.sRGB,
            output_bps=16,
            no_auto_bright=True,
            gamma=(2.222, 4.5),
        )
    img = Image.fromarray(rgb16, "RGB")
    # Convert 16-bit to 8-bit for processing (sufficient for output JPEG).
    img8 = img.point(lambda x: x >> 8).convert("RGB")
    return img8


def apply_lut3d_ffmpeg(src_path, dst_path, lut_path):
    """Apply a 3D LUT to a still image using FFmpeg (used for D-Log M decode)."""
    safe_lut = str(lut_path).replace("\\", "/").replace(":", "\\:")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src_path),
        "-vf", f"lut3d=file='{safe_lut}'",
        "-q:v", "1", str(dst_path),
    ], check=True, capture_output=True)


def apply_preset(img, preset, analysis):
    """Apply preset look to a PIL Image. Returns adjusted PIL Image."""
    if not HAS_PIL:
        sys.exit(
            "Pillow is not installed. Run: bash .claude/skills/drone-edit/scripts/setup.sh")
    arr = np.array(img, dtype=np.float32) / 255.0

    # White balance (per-channel gain from analysis).
    if analysis and analysis.get("ok"):
        wb = analysis.get("wb", {})
        arr[:, :, 0] = np.clip(arr[:, :, 0] * wb.get("rr", 1.0), 0, 1)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * wb.get("gg", 1.0), 0, 1)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * wb.get("bb", 1.0), 0, 1)

    # Exposure gamma (analysis-derived or preset target).
    gamma = 1.0
    if analysis and analysis.get("ok") and preset.get("exposure", {}).get("auto", True):
        gamma = float(analysis.get("gamma", 1.0))
    elif preset.get("exposure", {}):
        pass  # no per-image gamma without analysis; OpenCV path would measure it
    if abs(gamma - 1.0) > 0.01:
        arr = np.clip(np.power(np.clip(arr, 1e-6, 1), 1.0 / gamma), 0, 1)

    # Contrast via simple S-curve approximation (derived from preset curves_all).
    curves = preset.get("curves_all", "")
    if curves:
        points = []
        for pair in curves.split():
            x, y = pair.split("/")
            points.append((float(x), float(y)))
        if len(points) >= 2:
            xs = np.array([p[0] for p in points], dtype=np.float32)
            ys = np.array([p[1] for p in points], dtype=np.float32)
            flat = arr.reshape(-1)
            arr = np.interp(arr, xs, ys).reshape(arr.shape)

    # Saturation.
    sat = float(preset.get("saturation", 1.0))
    if abs(sat - 1.0) > 0.01:
        img_tmp = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
        img_tmp = ImageEnhance.Color(img_tmp).enhance(sat)
        arr = np.array(img_tmp, dtype=np.float32) / 255.0

    # Split-tone (colorbalance approximation: shift midtones).
    st = preset.get("split_tone") or {}
    if st:
        rh = float(st.get("rh", 0))
        if abs(rh) > 0.001:
            arr[:, :, 0] = np.clip(arr[:, :, 0] + rh * arr[:, :, 0], 0, 1)

    result = (np.clip(arr, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(result, "RGB")


def process_photo(src, dst, preset, analysis, dlog_lut=None):
    ext = src.suffix.lower()
    tmp_dir = None

    try:
        if ext == ".dng":
            img = decode_dng(src)
            if dlog_lut and Path(dlog_lut).exists():
                tmp_dir = tempfile.mkdtemp()
                tmp_in = os.path.join(tmp_dir, "pre_lut.jpg")
                tmp_out = os.path.join(tmp_dir, "post_lut.jpg")
                img.save(tmp_in, quality=97)
                apply_lut3d_ffmpeg(tmp_in, tmp_out, dlog_lut)
                img = Image.open(tmp_out).convert("RGB")
        else:
            img = Image.open(src).convert("RGB")
            if dlog_lut and Path(dlog_lut).exists():
                tmp_dir = tempfile.mkdtemp()
                tmp_out = os.path.join(tmp_dir, "post_lut.jpg")
                apply_lut3d_ffmpeg(src, tmp_out, dlog_lut)
                img = Image.open(tmp_out).convert("RGB")

        out_img = apply_preset(img, preset, analysis)
        out_img.save(str(dst), quality=95, subsampling=0)
    finally:
        if tmp_dir:
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)


def collect_photos(inp):
    p = Path(inp)
    if p.is_file():
        return [p]
    return sorted(f for f in p.iterdir() if f.suffix.lower() in PHOTO_EXTS)


def main():
    ap = argparse.ArgumentParser(description="Grade drone photos to match video look")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--preset", default="real-estate")
    ap.add_argument("--dlog", action="store_true",
                    help="apply D-Log M -> Rec.709 decode (requires luts/dlog-m-rec709.cube)")
    ap.add_argument("--analysis-dir", default="",
                    help="directory of Claude vision analysis JSON files (<stem>.json)")
    ap.add_argument("--quality", type=int, default=95,
                    help="output JPEG quality (default 95)")
    args = ap.parse_args()

    if not HAS_PIL:
        sys.exit("Pillow / numpy not installed. Run: bash .claude/skills/drone-edit/scripts/setup.sh")

    preset_path = PRESET_DIR / f"{args.preset}.json"
    if not preset_path.exists():
        sys.exit(f"Unknown preset '{args.preset}'.")
    preset = json.loads(preset_path.read_text())

    dlog_lut = None
    if args.dlog:
        candidate = HERE.parent / "luts" / "dlog-m-rec709.cube"
        if candidate.exists():
            dlog_lut = str(candidate)
        else:
            sys.stderr.write(
                f"[dlog] WARNING: LUT not found at {candidate}; skipping decode.\n")

    analysis_dir = args.analysis_dir or None
    photos = collect_photos(args.input)
    if not photos:
        sys.exit(f"No photo files found in {args.input}")

    out = Path(args.output) / "02-stills" / "photos"
    out.mkdir(parents=True, exist_ok=True)

    manifest = [
        "Drone photo grade",
        f"Source: {args.input}",
        f"Photos: {len(photos)}",
        f"Preset: {args.preset}",
        f"Analysis: {'vision' if analysis_dir else 'none (preset-only)'}",
        f"D-Log M decode: {'on' if dlog_lut else 'off'}",
        "",
    ]

    for photo in photos:
        stem = photo.stem
        dst = out / f"{stem}_graded.jpg"
        analysis = load_analysis(stem, analysis_dir)
        print(f"[grade] {photo.name}"
              + (" [vision analysis]" if analysis else ""))
        try:
            process_photo(photo, dst, preset, analysis, dlog_lut)
            manifest.append(f"graded: 02-stills/photos/{dst.name}")
        except Exception as e:
            sys.stderr.write(f"[grade] {photo.name} failed: {e}\n")
            manifest.append(f"FAILED: {photo.name}: {e}")

    manifest_path = Path(args.output) / "MANIFEST_photos.txt"
    manifest_path.write_text("\n".join(manifest) + "\n")
    print(f"\nDone -> {out}")
    print("\n".join(manifest))


if __name__ == "__main__":
    main()
