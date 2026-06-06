---
name: episode-render
description: >
  Render an episode from its cut list — cut each keeper segment out of the
  source clips and concatenate them into per-variant output files. Produces
  episodes/{episode}/renders/rough-{variant}.mp4 (defaults to rough-main.mp4).
  Use this when the user says "render E01", "stitch the cut", "build the rough
  cut", "let's see the video", or any variation. This is the FOURTH step in the
  episode pipeline — comes after episode-chop (which produced the cut list).
---

# Episode Render — Stitch the Cut

Reads `episodes/{episode}/transcripts/cuts.json`, cuts each keeper segment with FFmpeg,
and concatenates the segments per variant.

The pipeline defaults to a single variant (`variants: ["main"]` in
`pipeline.config.json`), so a normal episode renders one `rough-main.mp4`.
Multiple variants are an optional feature — set additional entries in
`variants` to produce per-audience outputs.

## Output

```
episodes/{episode}/renders/
├── rough-main.mp4      # the single default variant
└── segments/           # individual cut segments (kept for debugging/manual re-stitch)
    ├── 00-body.mp4
    ├── 01-...mp4
    └── ...
```

The "rough" prefix means this is a first-pass cut. No transitions, no lower
thirds, no music — just keepers stitched in script order. Later steps
(`episode-visualize`, post-edit) add the polish.

## Variant filtering

Each keeper has a `section_id` like `body`, `intro`, `outro`. For single-variant
projects every keeper goes into the one `rough-main.mp4`.

If the project defines multiple variants, a `section_id` may carry a
`-{variant}` suffix to scope it:

- Sections ending in `-{variant}` → only in that variant's output.
- All others (e.g., `body`, `intro`, `outro`) → in every output.

If a single take is shared across variants (the typical "one outro filmed for
every audience" case), it appears once in each output.

## Usage

```bash
# Standard — render the configured variant(s)
python .claude/skills/episode-render/scripts/render_episode.py --episode E01

# Only one variant
python .claude/skills/episode-render/scripts/render_episode.py --episode E01 --variant main

# Faster preview at 1080p (re-encode scales down)
python .claude/skills/episode-render/scripts/render_episode.py --episode E01 --scale 1080p

# Use a different encoder preset (slower = smaller files)
python .claude/skills/episode-render/scripts/render_episode.py --episode E01 --preset slow
```

Defaults: native source resolution (4K@23.98), x264 `fast` preset, CRF 20,
AAC 192 kbps. Total render time for a ~5 min episode at 4K: roughly 2–5 minutes
on Apple Silicon, faster on dedicated GPUs.

## Prerequisites

1. **`episodes/{episode}/transcripts/cuts.json` exists** (from `episode-chop`).
2. **`ffmpeg` available on PATH** (`brew install ffmpeg` if missing).
3. Each keeper's `source` path resolves — these are absolute paths to clips on
   whatever drive holds the recordings.

## What this skill does NOT do

- Re-cut. If `cuts.json` is wrong, re-run `episode-chop` (or edit `cuts.md`
  and regenerate `cuts.json`).
- Add transitions, lower thirds, intro music. That's post-edit work.
- Upload anywhere. Just writes files locally.

## Hand-off

After rendering, print:
- Total output durations per variant
- Output file paths
- Quick QA suggestion: "Spot-check the cuts at section boundaries — that's
  where re-encode artifacts or wrong in/out times would show up."

Then re-run `regenerate_status.py` so `STATUS.md` reflects the new state.

## Referenced files

- `scripts/render_episode.py` — the script
