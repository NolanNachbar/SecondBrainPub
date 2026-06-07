---
name: youtube
description: Fetch a YouTube video's transcript and save it to the vault as a structured note (summary on top, full transcript collapsed below). Use when the user pastes a YouTube URL, asks to transcribe a video, save a video transcript, or pull the useful info out of a video. Linux-native replacement for the Windows "YouTube Transcript Saver".
---

# YouTube Transcript -> Vault Note

Turn a YouTube URL into a note in `30-Resources/Videos/` with a faithful summary
up top and the full raw transcript collapsed below. The flow uses two fixed
commands so it runs end to end without permission prompts (they are allowlisted
in `.claude/settings.local.json`). Run it autonomously — do not stop to ask the
user to approve steps. The only natural stop is a video with no captions.

## Flow

1. **Fetch** (one fixed command, no shell redirect):

   ```bash
   python3 .claude/skills/youtube/scripts/fetch_transcript.py "<URL>"
   ```

   It writes `/tmp/yt_out.json`, `/tmp/yt_transcript.txt`, `/tmp/yt_meta.txt`
   and prints a one-line status. On failure it prints `ERROR: ...` and exits
   non-zero — relay that to the user (private/removed/age-restricted video, or
   no captions). If the status shows `transcript=NONE`, tell the user there are
   no captions and stop (or proceed metadata-only if they want).

2. **Read & summarize.** Read `/tmp/yt_meta.txt` first (small — has title,
   duration, and the description, which often contains chapter timestamps; use
   them to structure the summary). Then read `/tmp/yt_transcript.txt` — in
   strategic chunks for long videos, fully for short ones. Write a faithful
   summary: sections, key frameworks, concrete examples, and `[[wikilinks]]` to
   relevant vault notes/projects where it genuinely connects. Default depth is
   "summary + full transcript"; adjust if the user wants only a summary or
   deeper extraction (quotes, action items).

3. **Write the summary** to the fixed path `/tmp/yt_summary.md` (use the Write
   tool — this exact path is allowlisted). Just the summary body; the script
   adds frontmatter, title, and transcript.

4. **Build the note** (one fixed command):

   ```bash
   python3 .claude/skills/youtube/scripts/build_note.py --captured <YYYY-MM-DD> --tags "video, <topic>, <topic>"
   ```

   It reads the JSON + your summary, writes the note to `30-Resources/Videos/`,
   and prints the path. Pass today's date and 2-4 relevant tags.

5. **Link it into the vault (do not skip).** If the video clearly relates to a
   project in `10-Projects/`, make the connection durable so future questions
   surface it without anyone naming the file:
   - Add a `## Source Videos` (or `## References`) section to that project's MOC
     if one doesn't exist, and add a `[[wikilink]]` to the new note with a
     one-line hook. WikiLinks resolve by filename, so the path doesn't matter.
   - Add `project: "[[<Project> - MOC]]"` to the note's frontmatter (Edit the
     built note directly).
   - If it maps to no project, skip this — a Videos-folder note is enough.

6. **Report** the note path and a 2-3 line gist. Do not auto-commit unless asked.

## Notes

- Uses the self-contained `ytdlp` binary in this folder (gitignored). If YouTube
  changes break it, refresh: `curl -L -o .claude/skills/youtube/ytdlp https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux && chmod +x .claude/skills/youtube/ytdlp`
- `--lang <code>` on the fetch script picks caption language (default `en`).
- Auto-generated captions repeat rolling lines; the fetch script dedupes them.
- Keep the two commands exactly as written so they stay allowlisted. If you
  change the command shape, the prompts come back until the allowlist is updated.
