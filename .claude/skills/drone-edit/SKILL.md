---
name: drone-edit
description: Turn raw drone footage into an agent-ready real-estate package - auto-graded clips (per-shot white balance, exposure, selective color, sky recovery), full-resolution listing stills, a short flythrough, and a vertical social cut. Use when Nolan points at a folder of raw drone clips for Drone Services WY, asks to edit/process/grade/color drone footage, pull listing photos/stills from video, or make a flythrough for a property. Supports D-Log M footage (--dlog) and Claude in-session vision analysis for pro color reads. Free, local, FFmpeg + OpenCV. No separate API key needed.
---

# Drone Footage -> Listing Package

Feed in raw drone clips plus optional instructions, get back a structured
deliverable. The engine is FFmpeg. Two analysis modes (OpenCV or Claude vision)
and optional D-Log M decode for flat-profile footage.

## What it produces

```
<output>/01-corrected-clips/   per-clip graded clips (with audio)
<output>/02-stills/            full-res listing photos (auto-picked + your timestamps)
<output>/03-flythrough/        flythrough_landscape.mp4 + flythrough_vertical.mp4 (9:16)
<output>/MANIFEST.txt          what got made + per-clip analysis mode + D-Log status
```

## Analysis modes (how the grade is measured)

### Mode A: Claude vision (recommended for D-Log M and when you want pro color reads)

Run in two steps -- extract frames first, then process:

**Step 1** -- for each clip, extract frames and read them:
```bash
python3 .claude/skills/drone-edit/scripts/extract_frames_for_analysis.py \
  "<clip.mp4>" \
  --out-dir /tmp/drone_frames/<stem>/ \
  --count 5 \
  [--dlog .claude/skills/drone-edit/luts/dlog-m-rec709.cube]
```
Then **Read each output JPEG** (they're small, 1280px wide). For D-Log M, pass
`--dlog` so Claude sees the decoded image, not the flat log version.

**Step 2** -- for each clip, write an analysis JSON to `/tmp/drone_analysis/<stem>.json`:
```json
{
  "ok": true,
  "wb": {
    "rr": 1.05,
    "gg": 1.00,
    "bb": 0.96
  },
  "gamma": 0.92,
  "sky": { "blown_frac": 0.25 },
  "notes": "Footage runs slightly warm with a subtle magenta cast; sky is partially blown in the upper 25%; exposure is 1/3 stop over."
}
```

WB gains: 1.0 = neutral; >1.0 = boost that channel. Range 0.82-1.20.
- Too warm/orange: rr < 1.0, bb > 1.0
- Too cool/blue: rr > 1.0, bb < 1.0

Gamma: <1.0 = brighten, >1.0 = darken. Range 0.75-1.35.
Sky blown_frac: estimated 0.0-1.0 fraction of upper frame that is blown.

**Step 3** -- run process.py pointing at the analysis directory:
```bash
python3 .claude/skills/drone-edit/scripts/process.py \
  --input "<folder>" \
  --output "<deliverable>" \
  --analysis-dir /tmp/drone_analysis/ \
  [--dlog] \
  [--preset rustic-natural]
```

If an analysis file is missing for a clip, it falls back to OpenCV automatically.

### Mode B: OpenCV (default, fully headless, no Claude vision)

```bash
python3 .claude/skills/drone-edit/scripts/process.py \
  --input "<folder>" \
  --output "<deliverable>" \
  [--dlog] \
  [--preset rustic-natural]
```

Good for standard (non-log) footage or when quota is a concern. The gray-world
algorithm handles white balance; a luma-gamma pass handles exposure. Not as
accurate as vision for aesthetic judgment, but fast and reliable.

Note: on D-Log M footage without `--dlog`, OpenCV analysis will be inaccurate
because the flat log curve makes everything look underexposed and low-contrast.
Always pair `--dlog` with D-Log M clips.

## D-Log M decode (--dlog)

Prepends DJI's official D-Log M -> Rec.709 LUT as the first step in the FFmpeg
chain, before any creative grade. The LUT must be placed at:

```
.claude/skills/drone-edit/luts/dlog-m-rec709.cube
```

Download from DJI's support page for the Mini 5 Pro (look for LUT downloads;
the zip contains multiple .cube files -- use the one labeled D-Log M to Rec.709).
See `luts/README.md`. Without the LUT file, `--dlog` warns and skips the decode.

Works with both analysis modes. Works on standard footage too -- just omit `--dlog`.

## Look presets (pick by subject type)

Pass `--preset <name>`:

- `real-estate` (default) - accurate, inviting, neutral
- `warm-traditional` - brick / Craftsman; warm, glowing wood and red tones
- `cool-modern` - white/gray contemporary; crisp, cool, architectural
- `rustic-natural` - ranch / log / land; earthy, muted, textured (use for ranch/land shoots)
- `luxury-twilight` - golden hour / dusk; rich, warm highlights + cool shadows
- `commercial-glass` - offices / mixed-use; neutral, controlled reflections
- `uw-stone` - University of Wyoming sandstone; warm-stone-forward, strong sky recovery

Presets are plain JSON in `presets/` -- tunable starting points, not laws.

## All flags

```
--preset <name>             look preset (default: real-estate)
--dlog                      D-Log M -> Rec.709 decode (requires the .cube LUT)
--analysis-dir PATH         use Claude vision analysis JSON instead of OpenCV
--no-auto                   skip OpenCV analysis (look layer only, no auto WB/exposure)
--timestamps "0:12,1:05"    pull stills at exact timecodes (plus auto picks)
--stills 12                 how many auto stills per clip (default 8)
--stabilize                 two-pass vidstab stabilization (slower; for shaky clips)
--sky-replace <style>       AI sky swap via SkyAR (needs DRONE_EDIT_SKYAR env var)
--upscale 2|3|4             Real-ESRGAN still upscaling (needs binary on PATH)
--no-vertical               skip 9:16 vertical cut
--no-flythrough             skip flythrough entirely
--no-stills                 skip stills
--no-corrected              skip writing graded clips (still used internally for flythrough)
--music <file>              audio bed for the flythrough (mp3/aac/wav). Loops if shorter than
                            video; fades in and out. Nolan sources the track.
--denoise                   gentle noise reduction (hqdn3d) before sharpening. Use for high-ISO
                            or low-light clips; skip for clean daylight footage (smears detail).
--reference-clip <clip>     lock WB and exposure to this clip's analysis; apply the same grade
                            to all clips. Use your best-lit shot for consistent cross-clip color.
                            Without this flag each clip is auto-corrected independently, which
                            can produce temperature/exposure drift between shots.
```

## One-time setup

Requires system FFmpeg (`sudo apt install ffmpeg`) and the skill venv:

```bash
bash .claude/skills/drone-edit/scripts/setup.sh
```

For D-Log M: separately download and place DJI's LUT (see luts/README.md).

## Photo editing (DNG + JPEG)

Separate script for stills from the same shoot. Applies the same preset look,
same D-Log M decode (--dlog), same vision analysis path.

Requires rawpy and Pillow -- installed by setup.sh.

```bash
python3 .claude/skills/drone-edit/scripts/process_photos.py \
  --input "<folder or single file>" \
  --output "<deliverable folder>" \
  --preset rustic-natural \
  [--dlog] \
  [--analysis-dir /tmp/drone_analysis/]
```

Output lands in `<deliverable>/02-stills/photos/` as graded JPEGs.

For the vision path on photos: run `extract_frames_for_analysis.py` with the
photo file as `video` (FFmpeg handles JPEG/DNG for frame extraction), then
write the analysis JSON and pass `--analysis-dir`.

DNG: decoded with rawpy's full raw pipeline using the camera's white balance
matrix, then preset-graded. JPEG: opens directly, same grade applied.

## Optional AI modules (off by default)

- `--sky-replace <style>` -- SkyAR sky replacement. Install via `scripts/setup_skyar.sh`.
- `--upscale 2|3|4` -- Real-ESRGAN stills. No-op unless `realesrgan-ncnn-vulkan` is on PATH.

## Tuning the look

Edit `presets/<name>.json`. Adjust `selectivecolor` (CMYK per color range),
`curves_all` (S-curve), `saturation`, `split_tone`, `sky_recovery` strength.
If a clip is too dark/cool/flat after the vision or OpenCV pass, check the
analysis JSON or per-clip readout in the run log and nudge from there.

**Vibrance:** add `"vibrance": 0.3` (range ~0.1–0.8) to a preset to target
muted/desaturated colors first instead of lifting all channels equally. Useful
if the flat `saturation` multiplier is producing neon foliage or sky. Test against
your reference clip before locking a value.

**Noise reduction:** `--denoise` applies `hqdn3d=4:3:6:4` before the sharpen
step. Not in any preset by default — enable per-run when footage is noisy.

## Run autonomously

Don't stop to confirm each clip. Natural stops: FFmpeg not installed, no video
files in the input folder, or `--dlog` with missing LUT (warns and continues
without decode). Report the MANIFEST and deliverable path when done.
