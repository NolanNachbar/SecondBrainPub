#!/usr/bin/env python3
"""Assemble the vault note from fetched data + a summary written by the agent.

Reads /tmp/yt_out.json (from fetch_transcript.py) and a summary markdown file,
then writes the note to 30-Resources/Videos/ with frontmatter, the summary, and
the full transcript inside a collapsible <details> block. Prints the note path.

Usage: build_note.py [--summary /tmp/yt_summary.md] [--json /tmp/yt_out.json]
                     [--captured YYYY-MM-DD] [--tags "a, b, c"]
"""
import json
import os
import re
import sys

# scripts -> youtube -> skills -> .claude -> vault root
VAULT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
OUT_DIR = os.path.join(VAULT, "30-Resources", "Videos")


def arg(flag, default):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def clean_filename(title, channel):
    base = f"{title} ({channel})" if channel else title
    base = re.sub(r'[\\/:*?"<>|]', "", base).strip()
    return (base or "video")[:180] + ".md"


def main():
    summary_path = arg("--summary", "/tmp/yt_summary.md")
    json_path = arg("--json", "/tmp/yt_out.json")
    captured = arg("--captured", "")
    tags = arg("--tags", "video")

    with open(json_path, encoding="utf-8") as f:
        d = json.load(f)
    with open(summary_path, encoding="utf-8") as f:
        summary = f.read().strip()

    title = d.get("title", "Untitled")
    tag_list = "[" + ", ".join(t.strip() for t in tags.split(",")) + "]"
    cap_line = f"captured: {captured}\n" if captured else ""
    transcript = d.get("transcript", "") or "(no transcript available)"

    note = (
        "---\n"
        "type: video-note\n"
        "source: youtube\n"
        f'title: "{title.replace(chr(34), chr(39))}"\n'
        f'channel: "{d.get("channel", "")}"\n'
        f"url: {d.get('url', '')}\n"
        f"published: {d.get('upload_date', '')}\n"
        f"duration: {d.get('duration', '')}\n"
        f"{cap_line}"
        f"tags: {tag_list}\n"
        "status: reference\n"
        "---\n\n"
        f"# {title}\n\n"
        f"{summary}\n\n"
        "## Full Transcript\n\n"
        "<details>\n"
        f"<summary>Click to expand the full transcript ({len(transcript):,} chars)</summary>\n\n"
        f"{transcript}\n\n"
        "</details>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, clean_filename(title, d.get("channel", "")))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(note)
    print(out_path)


if __name__ == "__main__":
    main()
