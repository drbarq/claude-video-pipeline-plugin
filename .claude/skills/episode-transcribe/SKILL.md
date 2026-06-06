---
name: episode-transcribe
description: >
  Transcribe an episode's audio with Deepgram Nova-3 — word-level timestamps,
  utterance segmentation, and keyterm prompting tuned to the project's
  vocabulary. Handles multi-take recordings (multiple *-composite.mkv files per
  episode) reading from any directory via session.json's recordings_dir field.
  Outputs go to episodes/{episode}/transcripts/. Use this when the user says
  "transcribe E04", "run deepgram", "get the transcript", "we have the
  recording", or any variation of converting a recording into timestamped text.
  This is the SECOND step in the episode pipeline — after episode-scaffold + the
  actual filming, before episode-chop.
---

# Episode Transcribe — Deepgram Nova-3, Multi-Take Aware

Takes audio from a recorded episode and produces per-take transcript artifacts.

## What it outputs

For each `*-composite.mkv` take found in the recordings directory:

```
episodes/{episode}/transcripts/
├── {take-stem}-transcript.json    # raw Deepgram response, word-level
├── {take-stem}-transcript.txt     # readable utterance-by-utterance
├── {take-stem}-clips.txt          # utterance start→end timestamps
├── …                              # (×3 per take)
└── manifest.md                    # summary table: take | duration | utts | first words
```

The **`manifest.md`** is the at-a-glance file — open it first to map clips to
script sections by reading the first-words column.

## How it finds recordings

Reads `episodes/{episode}/session.json` for two fields:

- **`recordings_dir`** — absolute path to where the takes actually live
  (the recordings folder, configured via `pipeline.config.json`
  `recordings.base_dir`). If set, that path is used. If `null` or missing,
  falls back to the project-relative `episodes/{episode}/`.
- **`take_pattern`** — glob to match take files (default `*-composite.mkv`).
  All matching files are transcribed in sorted (chronological by timestamp)
  order.

Both fields are populated by `episode-record-setup` when configuring OBS for a
new episode. If you're transcribing recordings from elsewhere, you can edit
`session.json` manually.

**Fallback (single canonical source):** if `take_pattern` matches nothing, the
script falls back to looking for `audio.wav`, `audio.m4a`, `audio.mp3`,
`camera.mp4`, or `screen.mov` in the recordings dir — first one found wins.
This matches the original single-source workflow.

## Idempotency

Already-transcribed takes are skipped on re-run (detected by presence of all
three output files). Audio extraction (.m4a from .mkv via ffmpeg stream-copy)
is also cached — second run on the same take is near-instant.

## Prerequisites

1. **Episode scaffold complete** — `episodes/{episode}/session.json` exists
   (from `episode-scaffold`).
2. **Recordings reachable** — wherever `recordings_dir` points, the drive is
   mounted and at least one file matches `take_pattern`.
3. **Deepgram API key** — read from `.env` at project root
   (`DEEPGRAM_API_KEY=...`), env var, or `--key` flag.
4. **ffmpeg available** — `brew install ffmpeg` if missing.

## Usage

```bash
# Standard — multi-take from session.json
python .claude/skills/episode-transcribe/scripts/transcribe_episode.py --episode E04

# Explicit single source (overrides session.json)
python .claude/skills/episode-transcribe/scripts/transcribe_episode.py \
  --episode E04 \
  --source /path/to/specific-clip.mkv

# Pass key explicitly
python .claude/skills/episode-transcribe/scripts/transcribe_episode.py \
  --episode E04 \
  --key dg_xxx
```

## Keyterms

Deepgram keyterm prompting biases the transcript toward the project's proper
nouns (brand names, product names, jargon, people) so they spell correctly.
Keyterms are configurable via `pipeline.config.json` (`transcribe.keyterms_file`)
and live in the `references/keyterms.md` file. Update that file when an episode
introduces new proper nouns.

## Hand-off

After transcription, show:
- Recordings directory used
- Take count
- Manifest preview (or path to manifest.md)
- Next step: "Run `episode-chop --episode {episode}` to identify keeper takes
  and produce cut points."

Then re-run `regenerate_status.py` so STATUS.md reflects the new state.

## Referenced files

- `scripts/transcribe_episode.py` — the script
- `references/keyterms.md` — vocabulary, with rationale
