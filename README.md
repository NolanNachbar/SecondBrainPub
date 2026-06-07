# Second Brain — Starter

A personal knowledge system: [Obsidian](https://obsidian.md) for notes +
[Claude Code](https://claude.com/claude-code) as an AI assistant that reads your
vault and acts on it. Built on [claudesidian](https://github.com/heyitsnoah/claudesidian).

This is a clean template — no personal content. Make it yours.

## Quick start

1. **Get the tools:** install [Obsidian](https://obsidian.md) and
   [Claude Code](https://claude.com/claude-code) (`npm i -g @anthropic-ai/claude-code`).
2. **Open the vault:** in Obsidian, "Open folder as vault" → pick this folder.
3. **Open in Claude Code:** `cd` into this folder and run `claude`.
4. **Personalize:** run `/init-bootstrap` to rewrite `CLAUDE.md` around your own
   workflow, then fill in `30-Resources/Career/` with your resume and background.
5. **Optional:** `npm install` (only needed for the Gemini-vision MCP server).

## How it's organized (PARA)

| Folder | Purpose |
|---|---|
| `00-Inbox/` | Capture everything here first, sort later |
| `10-Projects/` | Active, time-bound work (one subfolder each) |
| `20-Areas/` | Ongoing responsibilities (health, finances, career) |
| `30-Resources/` | Reference material by topic |
| `40-Archive/` | Completed or inactive |
| `50-Daily/` | Daily notes (`YYYY-MM-DD.md`) |

`CLAUDE.md` is the rulebook Claude reads every session. `HOME.md` is your
dashboard. Each project gets a `<Name> - MOC.md` hub note Claude reads first.

## Skills (slash commands in Claude Code)

Type `/` in Claude Code to see them all. The ones you'll actually use:

| Command | What it does |
|---|---|
| `/daily-review` | End-of-day reflection, capture progress, plan tomorrow |
| `/weekly-synthesis` | Review the week, surface patterns, plan next |
| `/inbox-processor` | Sort and file everything in `00-Inbox/` |
| `/thinking-partner` | Work through a problem by questioning, not solutioning |
| `/research-assistant` | Search the vault and synthesize what you know |
| `/cover-letter` | Write cover letters / tailor your resume to a posting |
| `/ask-thinker hormozi` | Advice through Hormozi, Naval, or Rubin's lens |
| `/ask-thinkers` | All three weigh in, plus where they agree and clash |
| `/youtube <url>` | Pull a video transcript into a structured note |
| `/add-frontmatter` | Add/fix YAML metadata on notes |

You can also just talk: "what do I have on X?", "update my project with this",
"draft a cover letter for [posting]". Claude reads the vault and figures it out.

## The Thinkers system

`30-Resources/Thinkers/` holds mentor knowledge bases (Hormozi, Naval, Rubin)
distilled from their books. `/ask-thinker` channels them for real advice grounded
in their actual frameworks plus your project context. Two layers per thinker:
short `concepts/` notes (what the skill reads) and deep `books/` notes (the
reference). Add your own thinkers by dropping a PDF in `_source/` and following
the recipe in `CLAUDE.md`.

## Smart Connections (optional, Obsidian)

Semantic "related notes" and chat across your vault, running locally via
[Ollama](https://ollama.com). Start `ollama serve` before opening Obsidian. Pull
`nomic-embed-text` (embeddings) and `llama3.2` (chat). Skip this and everything
else still works.

## Daily rhythm

- **Capture** anything into `00-Inbox/` as it happens, don't organize in the moment.
- **End of day:** `/daily-review`.
- **End of week:** `/weekly-synthesis`.
- **Backup:** this isn't a git repo yet — run `git init` if you want version
  history, or just sync the folder with your usual backup.

## Notes on this template

- Your friend's personal notes are not here. Projects, daily notes, and career
  files are placeholders.
- `node_modules/`, embeddings, and source PDFs are excluded; regenerate as needed.
- The two-layer Thinkers content is included so `/ask-thinker` works out of the box.
