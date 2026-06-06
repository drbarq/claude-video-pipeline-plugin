---
name: episode-refine
description: >
  Second-pass editorial review of a rendered rough cut. The Python part transcribes
  rough-{variant}.mp4 and extracts the locked script's spoken text. The
  Claude session invoking this skill then READS the transcripts + script with
  editorial judgment and writes refinement.md — flagging segments to DROP,
  flubs/stutters/redundancies to TIGHTEN, ad-libs to CONSIDER, script content
  MISSING. Use this when the user says "refine E02", "review the rough cut",
  "second pass", "what should I cut", or any variation. FIFTH (optional) pipeline
  step — after episode-render, before re-rendering.
---

# Episode Refine — Read the Transcript, Be the Editor

This skill has **two parts**:

1. **Python prep** (`scripts/refine_episode.py`) — boring data-prep work:
   - Transcribes rough cut(s) with Deepgram (idempotent)
   - Extracts the locked script's spoken `>` blockquotes into `script-spoken.md`
   - Writes `review-instructions.md` — the prompt for the next step
2. **Claude review** — YOU, the calling session. Read the transcripts and script,
   produce `refinement.md` with editor's judgment.

Pattern-matching can find stutters and silences. Only reading finds things like
"the first 97 seconds is camera setup, not content" or "this re-explanation at
05:13 is redundant — already covered at 04:32." That's what makes this skill
work — Python preps, Claude judges.

## How to invoke

```bash
# 1. Run Python to prep the inputs
python .claude/skills/episode-refine/scripts/refine_episode.py --episode E03

# 2. Read these files (one per configured variant):
episodes/E03/transcripts/rough-review/rough-{variant}-transcript.txt
episodes/E03/transcripts/rough-review/script-spoken.md
episodes/E03/transcripts/rough-review/review-instructions.md   ← the spec

# 3. Write episodes/E03/transcripts/rough-review/refinement.md

# 4. Rename the rough cut(s) → refined (marks the refine pass complete):
mv episodes/E03/renders/rough-{variant}.mp4 episodes/E03/renders/refined-{variant}.mp4
# (do this for each variant; also rename rough-{variant}-audio.m4a sidecars if present)
```

When the user says "refine E03", do all four steps in sequence: run the
Python, read the outputs, write the report, **rename the videos**.

## Why the rename matters

`rough-*.mp4` and `refined-*.mp4` are the pipeline-stage signal. The
`regenerate_status.py` script reports an episode as `Refined: ✓` only if the
files are named `refined-*.mp4`. Skipping the rename leaves the episode
stuck at `Assembled` in STATUS.md even after refinement.md is written.

If a re-render is needed (because the refine pass surfaced findings that
require updated cuts), the new render lands as `rough-*.mp4` again — re-do
the rename after the next refine pass.

## Output spec (what `refinement.md` should look like)

Four optional sections per variant (one cut per episode by default — `variants:
["main"]` in `pipeline.config.json`). Only include sections you have findings for.

### 🗑️ DROP — segments that shouldn't be in the cut at all
- Camera/prompter setup talk, "let me try that again," dead air, mumbling
- Each finding: `range` + what the transcript shows + suggested `cuts.json` action

### ✂️ TIGHTEN — flubs, stutters, redundancies
- Restart sequences (multiple attempts at the same line — keep the last)
- Stutters ("is is", "of your of your")
- Hanging sentence fragments ("hey Claude go and" with mid-thought cut)
- Re-explanations the presenter says twice
- Table format: `at | duration | what | action`

### 🤔 CONSIDER — judgment calls
- Ad-libs that may or may not improve the script
- Content drift that's still on-topic (acceptable if it makes sense)
- Long takes that could be tightened
- Table: `at | what | recommendation (keep/trim/drop)`

### 📋 MISSING — script content not delivered
- Topics from the script that didn't get covered
- Words / concepts that are notably absent
- Format: which section, what's missing, why it matters

## Editorial principles

- **The presenter ad-libs by design.** Don't flag a paraphrase as a problem.
  Flag a *restart*, a *flub*, a *redundancy*, a *setup-not-content* segment.
- **Content overlapping between episodes is fine** if it lands in context. A
  concept covered deeper in a later episode can still earn its place in an
  earlier one as a supporting beat. Don't flag legitimate cross-episode
  reinforcement.
- **Drop > Tighten > Consider.** Large drops are the highest-value finding —
  surface them first, biggest ones at the top.
- **Reason in plain English.** Every finding gets a one-line note an editor
  would write, not a metric.
- **Use rough-cut timestamps**, not source-take timestamps. That's what the
  user watches when they read the report.

## Prerequisites

1. **Rough cut rendered** — `episodes/{episode}/renders/rough-{variant}.mp4` exists
2. **Deepgram API key** — in `.env` at project root
3. **ffmpeg available**

## What this skill does NOT do

- Auto-apply suggestions. The user reads the report, decides, edits `cuts.json`
  manually, re-renders.
- Pattern-matching for restarts/stutters/etc. — that's the wrong abstraction.
  The Python preps the data; Claude does the work.

## Referenced files

- `scripts/refine_episode.py` — the data-prep wrapper
