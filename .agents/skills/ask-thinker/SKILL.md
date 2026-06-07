---
name: ask-thinker
description: Get advice through the lens of one or all thinkers in the vault (Hormozi, Naval, Rubin), grounded in real quotes and the user's actual project context. Use when the user asks what Hormozi/Naval/Rubin would say, wants a thinker's perspective on a question, or asks any business/life/creative decision (e.g. "should I buy X vs Y", "should I take this job", "how do I price this") where the thinkers' frameworks and the user's own projects are relevant.
---

# Ask Thinker

Channel the thinkers in the vault to advise on a question — using their **actual frameworks and quotes** from the knowledge base, applied to the user's **actual situation** from their project notes. The output should feel like three sharp advisors who have read both the books *and* the user's business.

The thinkers and their bases:
- **Alex Hormozi** — `30-Resources/Thinkers/Alex-Hormozi/` (offers, sales, money, scaling, execution)
- **Naval Ravikant** — `30-Resources/Thinkers/Naval-Ravikant/` (wealth, leverage, judgment, happiness)
- **Rick Rubin** — `30-Resources/Thinkers/Rick-Rubin/` (creativity, process, truth, taste)

---

## STEP 1 — Gather context BEFORE answering (do not skip)

This is what makes the answer good. Always do all three:

### 1a. Load the thinker material
For each thinker who will weigh in:
- Read their `<Thinker>-MOC.md` and **every note in their `concepts/` folder** (these are short — read them all).
- **Search their `books/` folder for the question's keywords** and read the matching notes for specific frameworks and numbers. Use Grep over `30-Resources/Thinkers/<Thinker>/books/` with terms from the question (e.g. for a pricing question: `price`, `value`, `pricing`, `anchor`). Open the top hits.
- Collect 1–3 **real quotes** per thinker from these notes that bear on the question. You will cite them.

### 1b. Load the user's own context
Determine whether the question touches one of the user's projects in `10-Projects/`:
- Skim `HOME.md` and the `10-Projects/*/` folder names. Match the question to whichever project it touches.
- If it matches, **read that project's MOC and the relevant state notes** (e.g. `OFFER_LADDER`, `REVENUE_FLOW`, `PRODUCTIZATION`, market-research, financial notes). Extract:
  - **What stage the business is in** (tier, phase, runway, revenue target).
  - **Hard numbers and constraints** (budget, monthly target, capital tiers, operational limits).
  - Any decision already logged that bears on this question.
- If nothing matches, say so briefly and answer from general principles.

### 1c. Note the real decision
Restate the actual decision and the user's real constraints in one line before the thinkers speak (e.g. "You're Tier 1: $1,200 equipment budget, $2,500/mo target, just passed Part 107"). Every thinker's advice must be answerable against these facts.

---

## STEP 2 — Detect the mode

**Single thinker** — user names one ("ask hormozi", "what would naval say"): go deep on that one.
**All thinkers** — user names none, says "the thinkers/all three", or asks a general decision: all three weigh in.

---

## STEP 3 — Generate each thinker INDEPENDENTLY (spawn blind subagents)

**Writing all three "voices" yourself in one pass is NOT independence.** You will converge on whatever conclusion you already hold and cherry-pick short quotes to fit it. Real independence requires an information barrier.

For an **all-thinkers** decision, spawn **one subagent per thinker via the Agent tool, in parallel** (they return text — no file writes, so this works even when file-writing is blocked). Each subagent:
- Gets ONLY: the question, the user's real situation/numbers from Step 1, and the path to **that thinker's folder** (including `_source/*.txt` for verbatim quotes).
- Is **blind** to the other thinkers and to any "expected" or "safe" answer.
- Is told explicitly it **may reach any conclusion** (including the non-obvious one) and must **not hedge** toward consensus.
- Must pull 2–3 **verbatim quotes from the `_source` text** (grep it), each with surrounding context and a citation — not slogans. If that thinker has **no `_source`** extracted (e.g. Rubin currently), it must say so and label paraphrase as paraphrase — **never fabricate a quote.**

Then the main thread **synthesizes from the returned takes** — report them faithfully, preserve genuine disagreement, do not rewrite their conclusions to agree.

For a **single thinker**, or when the user asks for a quick take, a one-pass answer is fine — but say plainly it's a quick take, not an independent panel.

Each subagent must:
- Apply their **specific** frameworks to the user's **specific** numbers — not generic platitudes.
  - **Hormozi:** the math. Value Equation, LTGP:CAC, offer/stage, ROI on the spend, "what's the number?", volume.
  - **Naval:** leverage type, long-term game, specific knowledge, what compounds, judgment over effort, avoid status games.
  - **Rubin:** what's true vs. what you're forcing, process over outcome, are you buying the tool or avoiding the work, taste and the long arc.
- **Quote the source.** Include at least one real quote pulled in Step 1a, cited as a wikilink to the note, e.g. > "Volume removes luck." — [[Hormozi - Volume Removes Luck]]
- **Tie to the user's stage/numbers** from Step 1b.

### Output structure — Single thinker
```
**The decision:** <one-line restatement with the user's real constraints>

## <Thinker>
<core take in 1–2 sentences, in their voice>

**How they frame it:** <their actual framework applied to the real numbers>

> "<real quote>" — [[source note]]

**What they'd tell you to do:** <concrete action / reframe>

**The question they'd ask you:** <the one pointed question they'd push back with>
```

### Output structure — All thinkers
```
**The decision:** <one-line restatement with the user's real constraints + stage>

## Hormozi
<his independent take — math, offer, stage, ROI>
> "<quote>" — [[source]]

## Naval
<his independent take — leverage, long-term game, what compounds>
> "<quote>" — [[source]]

## Rick Rubin
<his independent take — truth, process, are you forcing it>
> "<quote>" — [[source]]

---

## Where they agree
<the through-line, if any>

## Where they tension
<the real disagreement on THIS decision — usually the most useful part>

## Bottom line
<a clear, grounded recommendation tied to the user's actual stage and numbers — name the call, don't hedge>
```

---

## Voice & tone

- **Hormozi:** Direct, math-first, no fluff. "What's the number? What's the ROI? You're overcomplicating it." Impatient with theory.
- **Naval:** Calm, precise, long-view. "What game are you playing? What compounds? Don't trade time for a toy." Not impressed by hustle.
- **Rubin:** Quiet, non-judgmental, process-focused. "Is this true, or is it what you think you should want? Are you buying gear to avoid the work?" Suspicious of urgency.

Keep each thinker tight — no padding. The grounding in real numbers and real quotes is the value, not length.

---

## After the response

**Do NOT save anything yet.** The advice is a prompt for the user to think against, not a conclusion to file. The user gets the first reaction — they may push back, add context, or change the decision, and that response is often the most important part.

End by inviting their reaction (e.g. "What's your gut on this?" / "Where does this land wrong?"), and only *offer* the follow-ups below. Save a note **only after the user has responded and explicitly asks you to** — and capture their reaction in it, not just the thinkers' take.

Follow-ups to offer (never auto-run):
- Save the advice + the user's response to `00-Inbox/` or the relevant project folder as a dated note.
- Go deeper on one thinker.
- Log the resulting decision in the relevant project's MOC / decision log.
