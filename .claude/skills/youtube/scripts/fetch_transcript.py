#!/usr/bin/env python3
"""Fetch a YouTube video's metadata + transcript using yt-dlp.

Linux-native replacement for the Windows "YouTube Transcript Saver".
Writes three files (stable paths, so the command needs no shell redirect and
stays easy to allowlist):
  /tmp/yt_out.json        full data (incl. transcript) - consumed by build_note.py
  /tmp/yt_transcript.txt  just the transcript (for reading/summarizing)
  /tmp/yt_meta.txt        title/channel/date/duration/url + description+chapters
                          (small - safe to Read without pulling the transcript)
Prints a one-line status to stdout. Exits non-zero with an error line on failure.

Usage: fetch_transcript.py <youtube-url-or-id> [--lang en]
"""
import json
import os
import re
import subprocess
import sys
import tempfile

OUT_JSON = "/tmp/yt_out.json"
OUT_TRANSCRIPT = "/tmp/yt_transcript.txt"
OUT_META = "/tmp/yt_meta.txt"

# Prefer the self-contained binary shipped next to this skill; fall back to PATH.
_LOCAL_YTDLP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ytdlp")
YT_DLP = _LOCAL_YTDLP if os.path.exists(_LOCAL_YTDLP) else "yt-dlp"


def run(cmd, timeout=180):
    if cmd and cmd[0] == "yt-dlp":
        cmd = [YT_DLP, *cmd[1:]]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        fail(f"yt-dlp timed out after {timeout}s")


def fail(msg):
    print(f"ERROR: {msg}")
    sys.exit(1)


def get_metadata(url):
    r = run(["yt-dlp", "-J", "--skip-download", "--no-warnings", url])
    if r.returncode != 0:
        fail(f"yt-dlp metadata fetch failed: {r.stderr.strip()[:500]}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        fail("could not parse yt-dlp metadata JSON")


def parse_vtt(path):
    """Strip WEBVTT headers, timestamps, cue tags; collapse duplicate lines."""
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    lines = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("WEBVTT") or line.startswith("Kind:") or line.startswith("Language:"):
            continue
        if "-->" in line:
            continue
        if re.fullmatch(r"\d+", line):
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if not line:
            continue
        if lines and lines[-1] == line:
            continue
        lines.append(line)
    out = []
    for line in lines:
        if out and (line in out[-1] or out[-1] in line):
            if len(line) > len(out[-1]):
                out[-1] = line
            continue
        out.append(line)
    return "\n".join(out)


def get_transcript(url, lang):
    with tempfile.TemporaryDirectory() as tmp:
        outtmpl = os.path.join(tmp, "sub")
        for auto_flag in (["--write-subs"], ["--write-auto-subs"]):
            run([
                "yt-dlp", "--skip-download", "--no-warnings",
                *auto_flag, "--sub-langs", f"{lang}.*,{lang}",
                "--sub-format", "vtt", "-o", outtmpl, url,
            ])
            vtts = sorted(f for f in os.listdir(tmp) if f.endswith(".vtt"))
            if vtts:
                return parse_vtt(os.path.join(tmp, vtts[0]))
    return ""


def main():
    if len(sys.argv) < 2:
        fail("usage: fetch_transcript.py <url> [--lang en]")
    url = sys.argv[1]
    lang = "en"
    if "--lang" in sys.argv:
        lang = sys.argv[sys.argv.index("--lang") + 1]

    meta = get_metadata(url)
    transcript = get_transcript(url, lang)

    dur = int(meta.get("duration") or 0)
    h, rem = divmod(dur, 3600)
    m, s = divmod(rem, 60)
    dur_str = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

    ud = meta.get("upload_date") or ""
    ud_fmt = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}" if len(ud) == 8 else ud

    data = {
        "title": meta.get("title", ""),
        "channel": meta.get("uploader") or meta.get("channel", ""),
        "upload_date": ud_fmt,
        "duration": dur_str,
        "url": meta.get("webpage_url", url),
        "video_id": meta.get("id", ""),
        "description": meta.get("description", ""),
        "transcript": transcript,
        "has_transcript": bool(transcript),
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f)
    with open(OUT_TRANSCRIPT, "w", encoding="utf-8") as f:
        f.write(transcript)
    with open(OUT_META, "w", encoding="utf-8") as f:
        f.write(f"title: {data['title']}\n")
        f.write(f"channel: {data['channel']}\n")
        f.write(f"upload_date: {data['upload_date']}\n")
        f.write(f"duration: {data['duration']}\n")
        f.write(f"url: {data['url']}\n")
        f.write(f"has_transcript: {data['has_transcript']}\n")
        f.write(f"transcript_chars: {len(transcript)}\n")
        f.write("\n--- description ---\n")
        f.write(data["description"])

    print(f"OK | {data['title']} | {data['channel']} | {dur_str} | "
          f"transcript={'yes' if transcript else 'NONE'} ({len(transcript)} chars)")
    print(f"files: {OUT_JSON}, {OUT_TRANSCRIPT}, {OUT_META}")


if __name__ == "__main__":
    main()
