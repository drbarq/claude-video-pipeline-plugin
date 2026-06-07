---
name: episode-clean
description: >
  Reclaim disk from an episode by deleting regenerable intermediates — per-segment
  cuts, rough cuts, ProRes overlay masters, extracted audio, preview clips, staged
  assets, chop-review scratch — while keeping the source-of-truth (session.json,
  cuts.json, animations/theme JSON, Deepgram transcripts) and the final deliverable.
  Use this when the user says "clean up E01", "delete the intermediates", "reclaim
  disk", "remove the segments", "tidy the renders", or any variation. OPTIONAL
  housekeeping step — safe to run any time after a render; everything it removes
  rebuilds from the kept configs + raw footage.
---

# Episode Clean — Reclaim Regenerable Intermediates

The pipeline leaves intermediates at every stage. None survive-critical: they all
rebuild from `cuts.json` / `animations-{variant}.json` / `theme-{variant}.json` plus
the raw footage. This skill deletes them and reports the reclaimed space.

## What it keeps vs removes

**Keeps (authored or expensive — never deleted):**
- `session.json`, `cuts.json` / `cuts.md`, `animations-{variant}.json`, `theme-{variant}.json`
- `transcripts/{episode}-transcript.json` / `.txt` / `-clips.txt` (cost a Deepgram call)
- `renders/refined-{variant}.mp4` (the approved cut) and `renders/refined-{variant}-with-overlays.mp4` (final)
- `assets/{episode}/` (your media)

**Removes (regenerable):**
- `renders/segments/`, `rough-{variant}.mp4`, `*.concat-list.txt`
- `renders/overlay-master-{variant}.mov`, `refined-{variant}-extracted.m4a`
- `renders/preview-clips-{variant}/`, `renders/refined-{variant}-transcript*`
- `transcripts/chop-review/`
- `remotion/public/<files matching assets/{episode}/>` (staged copies that pollute the package dir)
- `{recordings_dir}/*-audio.m4a` (transcribe scratch on the footage drive)

`--deep` additionally removes `renders/refined-{variant}.mp4` (the pre-overlay cut),
leaving only the final + the configs needed to rebuild everything.

## How to invoke

```bash
# Always preview first — deletes nothing, prints what would go + reclaimed size
python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01 --dry-run

# Do it
python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01

# Strip to the bone (final + configs only)
python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01 --deep
```

When the user says "clean up E04", run `--dry-run` first, show the reclaimed total,
then run for real once they confirm.

## Notes

- Idempotent — safe to re-run; a tidy episode reports "nothing to clean."
- Reads `variants` and `recordings_dir` from `pipeline.config.json` / `session.json`,
  so it cleans every configured variant and the external footage scratch.
- It never touches raw footage, only the `*-audio.m4a` the transcribe step extracts.

## Referenced files

- `scripts/clean_episode.py` — the cleaner (supports `--dry-run`, `--deep`)
