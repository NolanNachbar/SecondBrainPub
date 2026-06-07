# Second Brain — Vault Guide for Claude

Your second brain (Obsidian + Claude Code). This file is the source of truth for
how the vault is organized and how to work in it. Keep it accurate — if the
structure changes, update this file. (Run `/init-bootstrap` to rewrite this file
around your own workflow.)

## Start / End of Session

- **Start:** `git pull` to sync (if you put the vault in git).
- **End / after meaningful work:** `git add -A` → `git commit` → `git push`.
- Commit when agents modify files. Never leave large generated work uncommitted.

## Actual Folder Structure (PARA, hyphenated)

```
00-Inbox/        Temporary capture. Process to <20 items. Numbered files stay.
10-Projects/     Time-bound initiatives (each in its own subfolder)
  Example-Project/   (one subfolder per active project)
20-Areas/        Ongoing responsibilities (no end date)
30-Resources/    Reference material
  Career/   Thinkers/
40-Archive/      Completed / inactive (mirror the structure it came from)
50-Daily/        Daily notes — `YYYY-MM-DD.md`
```

## The Thinkers System (how "ask the thinkers" works)

`30-Resources/Thinkers/` holds mentor knowledge bases. The **`ask-thinker`**
skill channels them for advice (Hormozi / Naval / Rubin).

```
30-Resources/Thinkers/Alex-Hormozi/
  Alex-Hormozi-MOC.md     ← hub. ask-thinker reads this first.
  concepts/               ← distilled atomic notes (the layer ask-thinker reads)
  books/<Book>/           ← comprehensive per-chapter notes (searchable depth)
  _source/                ← raw PDFs + extracted .txt (GITIGNORED — local only)
```

**Two-layer design — keep it:** `concepts/` notes are short and high-signal so
`ask-thinker` stays sharp; `books/` notes are the exhaustive reference to drill
into. Don't let raw book text leak into the concepts layer.

### Adding a new book / source to a thinker

1. Put the PDF in that thinker's `_source/` (it's gitignored).
2. Extract: `pdftotext -layout "_source/<book>.pdf" "_source/<book>.txt"`
   - First verify it's real text, not a scan: `pdffonts "<book>.pdf"` (embedded
     fonts = good). If scanned, it needs OCR.
3. Write per-chapter notes into `books/<Book>/` + a `<Book>-MOC.md`.
4. Distill the reusable frameworks into `concepts/` notes and link them from the
   thinker's MOC. Dead `[[wikilinks]]` in the MOC are the to-do list.

### Auto-route business/life decisions to `ask-thinker`

When you ask a **decision or strategy question** — weighing options, "should I X
or Y", pricing, hiring, launch/positioning, a career or money or creative choice
— invoke the **`ask-thinker`** skill *before* answering, rather than answering
directly. This is the default for decisions, not just when a thinker is named.

Scope it to genuine decisions. Pure factual lookups get a direct answer — don't
run the panel for those. If it's borderline, answer directly and offer the
thinkers' take.

## Job Applications (auto-route to `cover-letter`)

When a job posting is pasted, or you're asked to write a cover letter, tailor or
customize the resume, or check fit for a role, invoke the **`cover-letter`**
skill instead of writing it freehand. It auto-loads the career files in
`30-Resources/Career/` and matches your voice, so routing through it beats an
ad-hoc draft every time.

## Pull in related vault content automatically

Before answering a substantive question about a project (roadmap, strategy, "how
do I", a decision), don't rely only on the project MOC. First search the project
folder **and** `30-Resources/` by keyword (grep/Glob) for related notes, then
weave in and cite what you find. Finding the relevant context is your job; never
make the user name the file. This applies to `ask-thinker` runs too: grep the
resource folders for the question's keywords and feed any hits to the thinkers
alongside the project state notes.

Scope it like the decision router: substantive project/decision questions get
the search; pure factual lookups don't need it.

## Working With Content

- `[[WikiLinks]]` resolve by **filename**, so subfolders are safe — link freely.
- Always `mv` (never `cp`) when reorganizing; update links after moves.
- Add YAML frontmatter (type, tags, status, dates) when organizing notes.
- Respect numbered core files (00–50 prefixes) — never move them.
- Prefer the built-in WebSearch / WebFetch for web content.

## Git Hygiene (already configured)

`.gitignore` excludes `node_modules/`, `**/_source/`, `*.pdf`, `.smart-env/`,
and `.obsidian/workspace.json`. Don't re-add those. Keep generated knowledge
(notes) in git; keep large source binaries (PDFs) out.

## Writing Style

Direct and confident. Let statements stand on their own — no clichéd lead-ins or
filler transitions. One idea per note. Link generously, tag consistently.
