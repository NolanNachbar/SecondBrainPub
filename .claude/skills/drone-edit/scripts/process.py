#!/usr/bin/env python3
"""drone-edit: raw drone footage -> agent-ready real-estate package.

Takes a folder (or single file) of raw drone clips and produces a structured
deliverable: per-clip auto-graded clips, full-res listing stills (auto-picked +
your timestamps), a short flythrough, and a vertical social cut.

The grade is a two-part "colorist" pipeline:
  1. analyze_clip.py measures each clip (white balance, exposure, blown sky)
     with OpenCV - so a dark clip and a bright clip don't get the same numbers.
  2. process.py turns those measurements + a look preset into a per-clip FFmpeg
     chain: auto white balance, auto exposure, S-curve, selective color (tame
     greens, pull sky), sky recovery, split-tone, sharpen.

Free, local, FFmpeg + OpenCV only. No API keys. Optional AI modules (sky
replacement via SkyAR, still upscaling via Real-ESRGAN) run only if installed.

Output layout:
  <output>/01-corrected-clips/
  <output>/02-stills/
  <output>/03-flythrough/flythrough_landscape.mp4
  <output>/03-flythrough/flythrough_vertical.mp4
  <output>/MANIFEST.txt
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRESET_DIR = HERE.parent / "presets"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".mts", ".m2ts"}
# selectivecolor only accepts these range names
SC_RANGES = {"reds", "yellows", "greens", "cyans", "blues",
             "magentas", "whites", "neutrals", "blacks"}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def parse_timestamp(s):
    """'0:12', '1:05.5', '83' -> seconds (float)."""
    s = s.strip()
    if not s:
        return None
    parts = s.split(":")
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        return None
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def ffprobe_meta(path):
    out = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json", str(path),
    ]).stdout
    data = json.loads(out)
    st = (data.get("streams") or [{}])[0]
    num, _, den = (st.get("r_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1)
    return {
        "width": int(st.get("width", 0)),
        "height": int(st.get("height", 0)),
        "fps": fps or 30.0,
        "duration": float(data.get("format", {}).get("duration", 0.0)),
    }


def load_vision_analysis(clip, analysis_dir):
    """Load per-clip analysis JSON written by Claude vision (in-session path)."""
    stem = Path(clip).stem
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


def analyze_clip(clip, preset, do_auto, analysis_dir=None):
    """Return grading analysis: vision JSON if available, else OpenCV, else neutral."""
    neutral = {"ok": False, "wb": {"rr": 1.0, "gg": 1.0, "bb": 1.0},
               "gamma": 1.0, "sky": {"blown_frac": 0.0}}

    # Vision path: pre-written JSON from in-session Claude analysis.
    if analysis_dir:
        result = load_vision_analysis(clip, analysis_dir)
        if result:
            return result
        sys.stderr.write(
            f"[analyze] no vision analysis found for {Path(clip).name}; "
            "falling back to OpenCV\n")

    if not do_auto:
        return neutral
    exp = preset.get("exposure", {})
    wb = preset.get("white_balance", {})
    cmd = [sys.executable, str(HERE / "analyze_clip.py"), str(clip),
           "--target-luma", str(exp.get("target_luma", 128)),
           "--gamma-lo", str(exp.get("gamma_lo", 0.75)),
           "--gamma-hi", str(exp.get("gamma_hi", 1.35)),
           "--wb-strength", str(wb.get("strength", 0.7)),
           "--wb-clamp-lo", str(wb.get("clamp_lo", 0.82)),
           "--wb-clamp-hi", str(wb.get("clamp_hi", 1.20))]
    try:
        out = run(cmd).stdout
        data = json.loads(out)
        if data.get("ok"):
            return data
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        pass
    return neutral


def _merge_selectivecolor(sc, white_darken):
    """Build the selectivecolor filter string, folding sky white-darken in."""
    ranges = {k: v for k, v in sc.items()
              if k in SC_RANGES and isinstance(v, str)}
    if white_darken:
        cur = ranges.get("whites", "0 0 0 0").split()
        cur = [float(x) for x in cur] + [0.0, 0.0, 0.0, 0.0]
        cur = cur[:4]
        cur[3] = min(1.0, cur[3] + float(white_darken))
        ranges["whites"] = " ".join(f"{x:g}" for x in cur)
    if not ranges:
        return None
    parts = [f"{k}='{v}'" for k, v in ranges.items()]
    return "selectivecolor=" + ":".join(parts)


def build_grade_vf(preset, analysis, transforms_file=None, dlog_lut=None, denoise=False):
    """Build the per-clip -vf color-grade chain from preset + analysis."""
    chain = []

    # 0. D-Log M -> Rec.709 decode (must be first, before any creative grade).
    if dlog_lut and Path(dlog_lut).exists():
        safe = str(dlog_lut).replace("\\", "/").replace(":", "\\:")
        chain.append(f"lut3d=file='{safe}'")

    if transforms_file:
        chain.append(f"vidstabtransform=input={transforms_file}:smoothing=30:zoom=1")

    # 1. white balance (auto, measured per clip)
    if preset.get("white_balance", {}).get("auto", True) and analysis.get("ok"):
        wb = analysis["wb"]
        chain.append(
            f"colorchannelmixer=rr={wb['rr']:g}:gg={wb['gg']:g}:bb={wb['bb']:g}")

    # 2. exposure (auto gamma) + look brightness/contrast/saturation
    gamma = analysis.get("gamma", 1.0) if \
        preset.get("exposure", {}).get("auto", True) else 1.0
    sat = preset.get("saturation", 1.0)
    contrast = preset.get("contrast", 1.0)
    brightness = preset.get("brightness", 0.0)
    eq_bits = []
    if abs(contrast - 1.0) > 1e-3:
        eq_bits.append(f"contrast={contrast:g}")
    if abs(brightness) > 1e-3:
        eq_bits.append(f"brightness={brightness:g}")
    if abs(gamma - 1.0) > 1e-3:
        eq_bits.append(f"gamma={gamma:g}")
    if abs(sat - 1.0) > 1e-3:
        eq_bits.append(f"saturation={sat:g}")
    if eq_bits:
        chain.append("eq=" + ":".join(eq_bits))

    # 3. optional baked LUT (e.g. log -> Rec709 or a signature look)
    lut = preset.get("lut") or ""
    if lut and Path(lut).exists():
        chain.append(f"lut3d=file='{lut}'")

    # decide sky recovery: on when preset enables it and (auto-off OR sky is blown)
    sky = preset.get("sky_recovery") or {}
    blown = analysis.get("sky", {}).get("blown_frac", 0.0)
    do_sky = bool(sky) and (
        not sky.get("auto", True) or blown >= sky.get("blown_threshold", 0.05))

    # 5. curves: S-curve on all channels, + blue roll-off to pull the sky
    curves_parts = []
    if preset.get("curves_all"):
        curves_parts.append(f"all='{preset['curves_all']}'")
    if do_sky and sky.get("blue_curve"):
        curves_parts.append(f"b='{sky['blue_curve']}'")
    if curves_parts:
        chain.append("curves=" + ":".join(curves_parts))

    # 6. selective colour (tame greens, deepen sky; + white-darken when recovering)
    sc = _merge_selectivecolor(
        preset.get("selectivecolor", {}),
        sky.get("white_darken", 0.0) if do_sky else 0.0)
    if sc:
        chain.append(sc)

    # 7. split-tone (cool shadows / warm highlights, look-dependent)
    st = preset.get("split_tone")
    if st:
        bits = [f"{k}={v:g}" for k, v in st.items()
                if k in ("rs", "gs", "bs", "rm", "gm", "bm", "rh", "gh", "bh")]
        if bits:
            chain.append("colorbalance=" + ":".join(bits))

    # 8. noise reduction (before sharpen so edges survive the denoise pass)
    if denoise:
        chain.append("hqdn3d=4:3:6:4")

    # 9. sharpen
    if preset.get("unsharp"):
        chain.append(f"unsharp={preset['unsharp']}")

    # 10. vibrance (selective saturation; targets muted/low-sat colors first,
    #     protects already-rich channels from clipping into neon). 0 = off.
    vibrance = preset.get("vibrance") or 0
    if abs(vibrance) > 0.001:
        chain.append(f"vibrance=intensity={vibrance:g}")

    # 11. overall warmth (applied last so it tints the finished look, like a
    #     color-temperature knob). Lower Kelvin = warmer. Off when 0.
    ct = preset.get("color_temperature") or 0
    if ct:
        chain.append(f"colortemperature=temperature={ct}")

    return ",".join(chain) if chain else "null"


def grade_clip(src, dst, preset, analysis, stabilize, dlog_lut=None, denoise=False):
    transforms = None
    tmp = None
    if stabilize:
        tmp = tempfile.mkdtemp()
        transforms = os.path.join(tmp, "t.trf")
        run(["ffmpeg", "-y", "-i", str(src), "-vf",
             f"vidstabdetect=result={transforms}", "-f", "null", "-"])
    vf = build_grade_vf(preset, analysis, transforms, dlog_lut, denoise)
    run(["ffmpeg", "-y", "-i", str(src), "-vf", vf,
         "-c:v", "libx264", "-preset", "slow", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", str(dst)])
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)


def auto_timestamps(clip, count):
    """Best sharp/well-exposed moments via OpenCV; fallback to evenly spaced."""
    try:
        out = run([sys.executable, str(HERE / "pick_frames.py"),
                   str(clip), "--count", str(count)]).stdout
        ts = json.loads(out)
        if ts:
            return ts
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        pass
    meta = ffprobe_meta(clip)
    dur = meta["duration"] or 0
    if dur <= 0 or count <= 0:
        return []
    span = max(0.0, dur - 2.0)
    return [round(1.0 + span * (i + 0.5) / count, 2) for i in range(count)]


def extract_still(clip, ts, dst, quality):
    run(["ffmpeg", "-y", "-ss", f"{ts}", "-i", str(clip),
         "-frames:v", "1", "-q:v", str(quality), str(dst)])


def make_segment(clip, start, length, dst, width=1920, height=1080):
    """Trim a normalized segment (no audio) for the flythrough at source resolution."""
    vf = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
          f"crop={width}:{height},fps=30,setsar=1")
    run(["ffmpeg", "-y", "-ss", f"{start}", "-i", str(clip), "-t", f"{length}",
         "-vf", vf, "-an", "-c:v", "libx264", "-preset", "slow",
         "-crf", "18", str(dst)])


def best_clip_moment(clip, seg_len, dur):
    """Find the sharpest/best-exposed window start via pick_frames; fallback to 10%."""
    try:
        out = run([sys.executable, str(HERE / "pick_frames.py"),
                   str(clip), "--count", "1", "--sample-fps", "1",
                   "--min-gap", "0"]).stdout
        ts_list = json.loads(out)
        if ts_list:
            center = float(ts_list[0])
            return max(0.0, min(center - seg_len / 2.0, max(0.0, dur - seg_len)))
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        pass
    return min(max(0.0, dur * 0.1), max(0.0, dur - seg_len))


def make_flythrough(graded, out_landscape, preset, width=1920, height=1080):
    fly = preset.get("flythrough", {})
    target = float(fly.get("target_seconds", 45))
    lo = float(fly.get("min_segment", 3))
    hi = float(fly.get("max_segment", 8))
    if not graded:
        return False
    seg_len = max(lo, min(hi, target / len(graded)))
    tmp = tempfile.mkdtemp()
    try:
        segs = []
        for i, clip in enumerate(graded):
            dur = ffprobe_meta(clip)["duration"]
            start = best_clip_moment(clip, seg_len, dur)
            length = min(seg_len, max(1.0, dur - start)) if dur > 1.0 else dur
            seg = os.path.join(tmp, f"seg{i:03d}.mp4")
            make_segment(clip, start, length, seg, width, height)
            segs.append(seg)
        listfile = os.path.join(tmp, "list.txt")
        Path(listfile).write_text("".join(f"file '{s}'\n" for s in segs))
        joined = os.path.join(tmp, "joined.mp4")
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
             "-c", "copy", joined])
        dur = ffprobe_meta(joined)["duration"]
        vf = f"fade=t=in:st=0:d=0.6,fade=t=out:st={max(0,dur-0.6):.2f}:d=0.6"
        run(["ffmpeg", "-y", "-i", joined, "-vf", vf, "-c:v", "libx264",
             "-preset", "slow", "-crf", "18",
             "-movflags", "+faststart", str(out_landscape)])
        return True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def add_music_bed(video_path, music_path, out_path):
    """Lay a music file under a silent video. Loops if shorter; fades in/out."""
    dur = ffprobe_meta(video_path)["duration"]
    if dur <= 0:
        return
    fade = min(2.0, dur * 0.1)
    run([
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(music_path),
        "-filter_complex",
        (f"[1:a]aloop=loop=-1:size=2000000000,"
         f"atrim=0:{dur:.3f},"
         f"afade=t=in:d={fade:.2f},"
         f"afade=t=out:st={max(0.0, dur - fade):.2f}:d={fade:.2f}[aud]"),
        "-map", "0:v",
        "-map", "[aud]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_path),
    ])


def make_vertical(landscape, out_vertical):
    # y=(ih-1920)/3 biases the crop upward vs. center, keeping the subject
    # at lower-center of the 9:16 frame rather than dead-center (where sky
    # would fill the top half). Copies audio from landscape if present.
    vf = ("scale=1080:1920:force_original_aspect_ratio=increase,"
          "crop=1080:1920:(iw-1080)/2:(ih-1920)/3,setsar=1")
    run(["ffmpeg", "-y", "-i", str(landscape),
         "-map", "0:v", "-map", "0:a?",
         "-vf", vf,
         "-c:v", "libx264", "-preset", "slow", "-crf", "18",
         "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart",
         str(out_vertical)])


def maybe_sky_replace(clip, out, style):
    """Optional AI sky replacement via SkyAR. Install
    with scripts/setup_skyar.sh and set DRONE_EDIT_SKYAR to the repo path.
    """
    root = os.environ.get("DRONE_EDIT_SKYAR")
    if not root or not Path(root).exists():
        return None
    try:
        out2 = run([sys.executable, str(HERE / "sky_replace.py"),
                    "--skyar", root, "--input", str(clip),
                    "--output", str(out), "--style", style]).stdout
        return str(out) if Path(out).exists() else None
    except subprocess.CalledProcessError as e:
        sys.stderr.write(f"[sky-replace] failed: {e.stderr[-400:]}\n")
        return None


def maybe_upscale_stills(stills_dir, scale):
    """Optional Real-ESRGAN still upscaling. No-op if the binary isn't on PATH."""
    binary = shutil.which("realesrgan-ncnn-vulkan")
    if not binary:
        sys.stderr.write("[upscale] realesrgan-ncnn-vulkan not found; skipping\n")
        return 0
    done = 0
    for img in sorted(Path(stills_dir).glob("*.jpg")):
        dst = img.with_name(img.stem + f"_x{scale}.png")
        try:
            run([binary, "-i", str(img), "-o", str(dst), "-s", str(scale)])
            done += 1
        except subprocess.CalledProcessError:
            pass
    return done


def collect_inputs(inp):
    p = Path(inp)
    if p.is_file():
        return [p]
    return sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTS)


def main():
    ap = argparse.ArgumentParser(description="Raw drone footage -> listing package")
    ap.add_argument("--input", required=True, help="folder of raw clips or one file")
    ap.add_argument("--output", required=True, help="deliverable folder to create")
    ap.add_argument("--preset", default="real-estate",
                    help="look preset name in presets/ (real-estate, warm-traditional, "
                         "cool-modern, rustic-natural, luxury-twilight, "
                         "commercial-glass, uw-stone)")
    ap.add_argument("--no-auto", action="store_true",
                    help="skip OpenCV auto white-balance/exposure (use look layer only)")
    ap.add_argument("--dlog", action="store_true",
                    help="decode D-Log M -> Rec.709 before grading "
                         "(requires luts/dlog-m-rec709.cube)")
    ap.add_argument("--analysis-dir", default="",
                    help="directory of per-clip Claude vision analysis JSON files "
                         "(<stem>.json). Uses these instead of OpenCV when present.")
    ap.add_argument("--stills", type=int, default=None, help="auto stills per clip")
    ap.add_argument("--timestamps", default="", help="extra stills, e.g. '0:12,1:05'")
    ap.add_argument("--stabilize", action="store_true")
    ap.add_argument("--sky-replace", default="", metavar="STYLE",
                    help="AI sky replacement via SkyAR (needs DRONE_EDIT_SKYAR). "
                         "Style = a SkyAR sky image name, e.g. 'cloudy', 'sunset'.")
    ap.add_argument("--upscale", type=int, default=0, choices=[0, 2, 3, 4],
                    help="upscale stills with Real-ESRGAN (needs the binary on PATH)")
    ap.add_argument("--no-stills", action="store_true")
    ap.add_argument("--no-flythrough", action="store_true")
    ap.add_argument("--no-vertical", action="store_true")
    ap.add_argument("--no-corrected", action="store_true",
                    help="skip writing graded clips to the deliverable (still used internally)")
    ap.add_argument("--music", default="",
                    help="audio file to mix under the flythrough (mp3/aac/wav). "
                         "Loops if shorter than video; fades in and out.")
    ap.add_argument("--denoise", action="store_true",
                    help="apply gentle noise reduction (hqdn3d 4:3:6:4) before sharpening. "
                         "Recommended for high-ISO or low-light clips; skip for clean daylight.")
    ap.add_argument("--reference-clip", default="",
                    help="lock WB and exposure to this one clip's analysis, then apply the "
                         "same grade to all clips. Use your best-lit shot. Ensures cross-clip "
                         "consistency (instead of per-clip auto-correction).")
    args = ap.parse_args()

    preset_path = PRESET_DIR / f"{args.preset}.json"
    if not preset_path.exists():
        sys.exit(f"Unknown preset '{args.preset}'. Available: " +
                 ", ".join(sorted(p.stem for p in PRESET_DIR.glob("*.json"))))
    preset = json.loads(preset_path.read_text())
    do_auto = not args.no_auto

    # D-Log M LUT resolution.
    dlog_lut = None
    if args.dlog:
        candidate = HERE.parent / "luts" / "dlog-m-rec709.cube"
        if candidate.exists():
            dlog_lut = str(candidate)
        else:
            sys.stderr.write(
                f"[dlog] WARNING: LUT not found at {candidate}\n"
                "  Download DJI's official D-Log M -> Rec.709 .cube and place it there.\n"
                "  See luts/README.md. Running without D-Log decode.\n")

    analysis_dir = args.analysis_dir or None
    n_stills = args.stills if args.stills is not None else \
        int(preset.get("stills", {}).get("default_count", 8))
    quality = int(preset.get("stills", {}).get("jpeg_quality", 2))
    user_ts = [t for t in (parse_timestamp(x) for x in args.timestamps.split(","))
               if t is not None]

    clips = collect_inputs(args.input)
    if not clips:
        sys.exit(f"No video files found in {args.input}")

    out = Path(args.output)
    dir_clips = out / "01-corrected-clips"
    dir_stills = out / "02-stills"
    dir_fly = out / "03-flythrough"
    for d in (dir_clips, dir_stills, dir_fly):
        d.mkdir(parents=True, exist_ok=True)

    # Reference-clip mode: analyze one clip, lock its WB/gamma for all clips.
    reference_analysis = None
    if args.reference_clip:
        ref = Path(args.reference_clip)
        if not ref.exists():
            sys.stderr.write(f"[reference] WARNING: clip not found: {ref}; using per-clip mode\n")
        else:
            print(f"[reference] analyzing {ref.name} (WB+exposure locked for all clips)")
            reference_analysis = analyze_clip(ref, preset, do_auto, analysis_dir)
            if reference_analysis.get("ok"):
                wb = reference_analysis["wb"]
                print(f"  wb rr={wb['rr']:.2f} gg={wb['gg']:.2f} bb={wb['bb']:.2f}"
                      f"  gamma={reference_analysis['gamma']:.2f}")
            else:
                sys.stderr.write("[reference] analysis failed; falling back to per-clip mode\n")
                reference_analysis = None

    analysis_mode = ("vision" if analysis_dir else "opencv" if do_auto else "off")
    if reference_analysis:
        analysis_mode += " (reference-locked)"
    manifest = ["Drone listing package", f"Source: {args.input}",
                f"Clips: {len(clips)}", f"Preset: {args.preset}",
                f"Analysis: {analysis_mode}",
                f"D-Log M decode: {'on (' + dlog_lut + ')' if dlog_lut else 'off'}",
                ""]
    graded_paths = []
    work = tempfile.mkdtemp()
    try:
        for clip in clips:
            stem = clip.stem
            print(f"[analyze] {clip.name}")
            analysis = reference_analysis if reference_analysis else \
                analyze_clip(clip, preset, do_auto, analysis_dir)
            if analysis.get("ok"):
                wb = analysis["wb"]
                print(f"  wb rr={wb['rr']:.2f} gg={wb['gg']:.2f} bb={wb['bb']:.2f}"
                      f"  gamma={analysis['gamma']:.2f}"
                      f"  sky_blown={analysis['sky']['blown_frac']:.3f}")
            print(f"[grade] {clip.name}")
            graded = (dir_clips if not args.no_corrected else Path(work)) / f"{stem}.mp4"
            grade_clip(clip, graded, preset, analysis, args.stabilize, dlog_lut, args.denoise)

            # optional AI sky replacement on top of the graded clip
            if args.sky_replace:
                replaced = Path(work) / f"{stem}_sky.mp4"
                res = maybe_sky_replace(graded, replaced, args.sky_replace)
                if res:
                    shutil.copyfile(res, graded)
                    manifest.append(f"sky-replaced: {stem} ({args.sky_replace})")
                else:
                    manifest.append(f"sky-replace SKIPPED (SkyAR not set up): {stem}")

            graded_paths.append(graded)
            if not args.no_corrected:
                manifest.append(f"corrected: 01-corrected-clips/{stem}.mp4")

            if not args.no_stills:
                ts = list(user_ts) + auto_timestamps(graded, n_stills)
                ts = sorted(set(round(t, 1) for t in ts))
                for j, t in enumerate(ts):
                    name = f"{stem}_still_{j+1:02d}_{t:g}s.jpg"
                    extract_still(graded, t, dir_stills / name, quality)
                manifest.append(f"stills ({len(ts)}): from {stem}")

        if args.upscale:
            print(f"[upscale] stills x{args.upscale}")
            n = maybe_upscale_stills(dir_stills, args.upscale)
            manifest.append(f"upscaled stills: {n} (x{args.upscale})" if n
                            else "upscale SKIPPED (Real-ESRGAN not installed)")

        if not args.no_flythrough:
            src_meta = ffprobe_meta(graded_paths[0])
            fly_w = src_meta["width"] or 1920
            fly_h = src_meta["height"] or 1080
            print(f"[flythrough] building landscape ({fly_w}x{fly_h})")
            land = dir_fly / "flythrough_landscape.mp4"
            if make_flythrough(graded_paths, land, preset, fly_w, fly_h):
                if args.music:
                    print("[flythrough] mixing music bed")
                    tmp_mixed = Path(work) / "flythrough_mixed.mp4"
                    add_music_bed(land, args.music, tmp_mixed)
                    shutil.move(str(tmp_mixed), str(land))
                    manifest.append(f"music: {Path(args.music).name}")
                manifest.append("flythrough: 03-flythrough/flythrough_landscape.mp4")
                if not args.no_vertical:
                    print("[flythrough] building vertical")
                    vert = dir_fly / "flythrough_vertical.mp4"
                    make_vertical(land, vert)
                    manifest.append("vertical: 03-flythrough/flythrough_vertical.mp4")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    (out / "MANIFEST.txt").write_text("\n".join(manifest) + "\n")
    print(f"\nDone -> {out}")
    print("\n".join(manifest))


if __name__ == "__main__":
    main()
