---
name: cover-letter
description: Write cover letters and tailor resumes for specific job postings. Use when the user wants to apply for a job, write a cover letter, customize their resume, or analyze a job posting against their background.
---

# Cover Letter & Resume Assistant

## Step 1 — Load context BEFORE doing anything else

Read all of these files silently. Do not ask the user for information you can get here. Do not confirm you are reading them. Just read them.

**Career files (always read all three):**
- `30-Resources/Career/resume.md`
- `30-Resources/Career/background.md`
- `30-Resources/Career/target-roles.md`

**Voice examples (read to internalize tone, not to copy):**
- `10-Projects/Job-Search/Vanguard-IM-Intern/cover-letter.md`
- `10-Projects/Job-Search/GlobalFoundries-TAP/cover-letter.md`

After reading, proceed directly to output. Do not say "I've read your files." Do not ask for the resume. Do not ask for background. You already have it.

---

## Step 2 — Identify what the user wants

**If they pasted a job posting** → write a cover letter (default)
**If they said "tailor my resume"** → output a tailored resume in LaTeX
**If they said "am I a good fit"** → run a gap analysis
**If they said "cover letter and resume"** → do both

---

## Step 3 — Writing the cover letter

### Voice rules (non-negotiable)

Study any saved cover letters in `30-Resources/Career/Cover-letters/` to learn the user's voice. Default voice rules:

- Opens with something specific — a personal experience, a concrete fact, a direct statement. Never "I am writing to apply" or "I have always been passionate about."
- Writes in first person, conversational but confident. Sentences stand on their own.
- No em dashes. No hollow enthusiasm. No corporate filler.
- Uses specific numbers and outcomes: "6.67% Alpha," "150+ finance professionals," "2nd among 18 teams."
- Closes simply — a direct thank you and a call to action. No grand statements.
- 3-4 paragraphs, under 350 words total.

### Content rules

1. Read the job posting and identify the 2-3 things they actually care most about
2. Map those to the strongest matching points from `resume.md` and `background.md`
3. Lead with the most relevant experience — not chronology
4. Name the company specifically and say something true about why it fits — not generic flattery
5. Note any real gaps after the draft (briefly, 1-2 lines)

### What NOT to do

- Do not start with "I am excited to apply"
- Do not use the phrase "passion for"
- Do not use em dashes
- Do not write more than 4 paragraphs
- Do not ask the user for their resume or background — you have it

---

## Step 4 — Tailoring the resume

When asked for a tailored resume:

1. Start from the full resume in `resume.md`
2. Reorder experience bullets to lead with what's most relevant to the role
3. Cut or shorten roles that don't map to this job
4. Reframe bullet language to mirror the job posting's priorities
5. Output the full resume as LaTeX using the same format as the user's existing LaTeX resume
6. Keep it to one page — trim bullets before adjusting margins

---

## Step 5 — Gap analysis

Score the match honestly. Do not sugarcoat.

- **Strong match:** specific experience or credentials that directly map
- **Partial match:** transferable but not exact
- **Real gap:** missing skill, credential, or experience type — and what to do about it

---

## Step 6 — Save to vault

After any output, automatically create the folder and write the files. Do not ask permission — just do it.

**Folder:** `/home/nolan/Claude/BBrain/10-Projects/Job-Search/[Company]-[Role]/`

**Files:**
- Cover letter → `cover-letter.md` with YAML frontmatter (tags, company, role, status: draft, date)
- Resume → `resume.tex` using the same LaTeX format as the user's existing resumes
- Gap analysis → `gap-analysis.md`

Use the exact same folder + file structure as the existing examples:
- `/home/nolan/Claude/BBrain/10-Projects/Job-Search/Vanguard-IM-Intern/`
- `/home/nolan/Claude/BBrain/10-Projects/Job-Search/GlobalFoundries-TAP/`

After saving, tell the user the path.
