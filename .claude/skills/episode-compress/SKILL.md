---
name: episode-compress
description: >
  Shrink a finished episode's refined-{variant}-with-overlays.mp4 down to a
  delivery-friendly HEVC file (~80-90% smaller, perceptually transparent for
  talking-head + screen-share content) and drop it in the delivery folder
  ({variant}-episodes/, from delivery_dir_template in pipeline.config.json)
  labeled {episode}-{slug}.mp4. Uses hardware decode + libx265 software encode
  at CRF 22 — the hybrid pattern from ffmpeg-hwaccel-guide.md (project root).
  Use this when the user says "compress E10", "shrink the episode", "make a
  delivery copy", "pack up the renders", or any variation. OPTIONAL final step
  in the pipeline — runs after episode-visualize (or after episode-render if no
  overlays).
---

# Episode Compress — Pack the Final for Delivery

The renders in `episodes/{episode}/renders/refined-{variant}-with-overlays.mp4` come out
of the visualize step at wildly inconsistent bitrates (some at 9 Mbps H.264,
some at 20 Mbps HEVC). For sharing/uploading they're way larger than they need
to be — talking-head + screen-share content compresses to ~1-2 Mbps at CRF 22
without visible loss.

This skill produces a delivery copy at consistent quality, labeled with the
episode slug for easy identification outside the project.

## Output

The delivery folder name comes from `delivery_dir_template` in
`pipeline.config.json` (default `{variant}-episodes`):

```
main-episodes/                           (project root)
├── E01-intro.mp4                        ← {episode}-{slug}.mp4
├── E02-overview.mp4
└── ...
```

With multiple configured variants, each gets its own folder (e.g.
`main-episodes/`, `alt-episodes/`).

Typical sizes: a 5-min 4K episode shrinks from ~300-800 MB to ~50-130 MB.
A 10-min episode: ~1.3 GB → ~100 MB.

## Why this recipe

From `ffmpeg-hwaccel-guide.md` (project root):

- **`-hwaccel videotoolbox`** — decode runs on the M-series Media Engine, free
  speedup with no quality cost.
- **`-c:v libx265 -crf 22 -preset medium`** — software encode for "anything
  that ships." VideoToolbox HEVC needs 1.5-2× the bitrate to match libx265
  perceptually, which defeats the file-size goal.
- **`-tag:v hvc1`** — required for QuickTime / Safari / Photos playback.
  Without it the file won't play in Apple-ecosystem players.
- **`-c:a copy`** — source AAC at 192 kbps is already fine, no reason to
  re-encode and burn CPU.
- **`--parallel 2`** with **`-threads 6`** each — saturates 12 P-cores on M4 Max
  without thrashing. Each ffmpeg also gets one of the 2 hardware decoders.

CRF 22 vs 24: at CRF 22 the avg QP lands around 27, files are ~50% bigger than
CRF 24 but pick up noticeably more detail in screen recordings (small text
stays crisp). Tunable via `--crf`.

## Usage

```bash
# Single episode, default variant → {variant}-episodes/{ep}-{slug}.mp4
python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10

# All configured variants → one {variant}-episodes/ folder each
python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10 --variant all

# Batch all episodes that have a refined-{variant}-with-overlays.mp4
python .claude/skills/episode-compress/scripts/compress_episode.py --all

# Tighter quality (smaller files), or looser (better quality)
python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10 --crf 24
python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10 --crf 20

# Custom output dir
python .claude/skills/episode-compress/scripts/compress_episode.py --all --output-dir /Volumes/Drop/delivery
```

Defaults: `--variant` = the first configured variant, `--crf 22`,
`--preset medium`, `--parallel 2`, output to `{variant}-episodes/`.

## Prerequisites

1. `episodes/{episode}/renders/refined-{variant}-with-overlays.mp4` exists (output of
   `episode-visualize`). If only `refined-{variant}.mp4` exists, that works
   too — script falls back to it.
2. A script file at `scripts/{episode}-{slug}.md` so the slug can be derived
   for the output filename.
3. `ffmpeg` 6+ on PATH with `libx265` and `videotoolbox` enabled. Check with
   `ffmpeg -hwaccels | grep videotoolbox` and `ffmpeg -encoders | grep libx265`.
4. Apple Silicon. The hwaccel decode path is mac-specific. On Intel/non-Mac
   the script will still work but won't benefit (and you should drop the
   `-hwaccel videotoolbox` flag — see script's `--no-hwaccel`).

## What this skill does NOT do

- Re-render. It only re-encodes existing finished outputs. If you want to
  change cuts, animations, or overlays, that's `episode-render` /
  `episode-visualize`.
- Replace the renders/ source files. Output is always a new file in the
  delivery folder; originals stay put.
- Upload anywhere.

## Hand-off

After running, print:
- Per-episode before/after size + percent reduction
- Total batch reduction
- Output paths
- Reminder: "Originals in `episodes/{episode}/renders/` are untouched."

## Referenced files

- `scripts/compress_episode.py` — the script
- `../../../ffmpeg-hwaccel-guide.md` (project root) — encoder rationale
