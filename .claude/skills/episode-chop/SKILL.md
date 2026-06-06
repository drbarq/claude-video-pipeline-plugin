---
name: episode-chop
description: >
  Identify the keeper take per script section and the keeper time-range within
  each take for an episode. Two parts: Python preps per-take transcripts +
  script section list. Claude (the calling session) reads them and writes
  cuts.json + cuts.md with editorial judgment — which take wins, where each
  keeper starts/ends (skipping flubs and restarts), which silences to skip
  via sub-cuts. Use this when the user says "chop E04", "find the keepers",
  "build the cut list", or any variation. THIRD step in the pipeline — comes
  after episode-transcribe and before episode-render.
---

# Episode Chop — Read the Takes, Be the Editor

This skill has **two parts** — same pattern as `episode-refine`:

1. **Python prep** (`scripts/chop_episode.py`) — gathers data:
   - Loads all per-take transcripts (from `episode-transcribe`)
   - Loads the script's spoken text per section
   - Loads session.json's section list and recording paths
   - Writes everything readable into `episodes/{episode}/transcripts/chop-review/`

2. **Claude judgment** — YOU, the calling session. Read the prepped inputs and
   write `cuts.json` + `cuts.md` with editorial decisions.

## Why this isn't pure Python anymore

The old chop used pattern-matching:
- Jaccard + subset overlap on first-utterance content words for cross-take dedup
- Repeated-opening tuples in the **first 5 utterances** of each take for within-take flubs
- Gap analysis for silence sub-cuts

It missed real flubs in practice — full "say it twice" restart sequences
mid-take (e.g. the intro at 0:00 vs 0:19, a key line at 1:11 vs 1:18, an insert
at 4:36 vs 4:55). The "first 5 utterances" window is the load-bearing arbitrary
constant, and it's wrong when the restart lands at utterance 14.

**The right tool for "did the speaker restart here?" is reading, not regex.**
Claude reads each take, sees the patterns, decides.

## How to invoke

```bash
# 1. Python preps the inputs
python .claude/skills/episode-chop/scripts/chop_episode.py --episode E04

# 2. Read these files:
episodes/E04/transcripts/chop-review/takes-summary.md
episodes/E04/transcripts/chop-review/take-NN-*.txt   (one per take)
episodes/E04/transcripts/chop-review/script-sections.md
episodes/E04/transcripts/chop-review/chop-instructions.md   ← the spec

# 3. Write:
episodes/E04/transcripts/cuts.json
episodes/E04/transcripts/cuts.md
```

When the user says "chop E04", do all three steps in sequence: run Python,
read inputs, write outputs.

## What Claude needs to decide (read `chop-instructions.md` for the full spec)

1. **Which take covers which script section.** Re-shoots happen on flubs —
   last take per section wins. The section roster comes from `session.json`
   (built from the configured `variants` in `pipeline.config.json`).
   Single-variant projects — the default — usually just have a `body` section
   (plus maybe `intro`/`outro`). If a project defines multiple variants, a
   section may be variant-scoped (its own take), and a take can be shared
   across variants if only one was filmed.

2. **Keeper time-range within each take.** Watch for:
   - **Restart sequences** at the start: "Okay." → "Welcome back." → false start → keeper at 10s
   - **Mid-take restarts**: the speaker says the opening line, doesn't like it, says it again 5–10 seconds later
   - **Pre-take setup**: camera/prompter adjustments, "let me try that scene"
   - **The keeper is usually the LAST clean run-through of the section's content**

3. **Sub-cuts within a keeper.** Long mid-take silences (>3s gap between
   utterances) usually mean the speaker pausing to think — drop them via
   sub-cuts, keep ~0.5s pad on each side. If the speaker says "actually I won't
   wanna do that" or "let me jump ahead" mid-take, drop the failed thought AND
   the recovery.

## Output schema (used by episode-render)

`cuts.json` shape — must match this so render works:

```json
{
  "episode": "E04",
  "keepers": [
    {
      "section_id": "body",
      "section_label": "body (main)",
      "source": "/absolute/path/to/take.mkv",
      "source_name": "filename.mkv",
      "in_time_seconds": 0.0,
      "out_time_seconds": 64.0,
      "duration_seconds": 64.0,
      "playable_duration_seconds": 60.0,
      "sub_cuts": [
        {"in_time_seconds": 0.0, "out_time_seconds": 60.0, "duration_seconds": 60.0}
      ],
      "notes": ["dropped first attempt at 0:00; keeper starts at 10s"]
    }
  ],
  "dropped_takes": ["filename1.mkv"]
}
```

`cuts.md` is the human-readable counterpart for the user to review.

## Editorial principles

- **Last take wins on the cross-take axis.** If two takes cover the same
  section, use the LAST one.
- **Last attempt wins on the within-take axis.** If the speaker restarts
  mid-take, use the LATER attempt.
- **Drop pre-take setup.** Camera adjustments and "let me get ready" talk
  is not content.
- **Don't try to keep everything.** Re-takes exist because the earlier
  version wasn't good enough.
- **`notes` field is for editorial decisions.** Plain English, one line.
  "dropped first attempt — restarted at 19s" beats "Jaccard 0.42 vs 0.78."

## Prerequisites

1. **Per-take transcripts exist** — `episodes/{episode}/transcripts/{take-stem}-transcript.json`
   for each take. Run `episode-transcribe` first.
2. **session.json** has `sections`, `recordings_dir`, and `take_pattern`.

## Referenced files

- `scripts/chop_episode.py` — the data-prep wrapper
