---
name: episode-visualize
description: >
  Add Remotion-rendered overlay graphics to a refined episode video. Engineer-
  documentary register, all overlays float as PIP (the presenter stays visible
  across the whole episode). Driven by a per-episode animations-{variant}.json
  config that Claude authors based on the script + refined transcript. Three
  pipeline steps: re-transcribe → render master overlay → ffmpeg composite. Use
  this when the user says "visualize this episode", "add overlays to E04", "build
  E03 graphics", or any variation. SIXTH (optional) pipeline step — after
  episode-refine, produces refined-{variant}-with-overlays.mp4.
---

# Episode Visualize — data-driven Remotion overlays

Adds animated overlays on top of a refined episode cut. The visual register
is engineer-documentary: dark surfaces, Geist + JetBrains Mono, amber accent,
spring-driven motion, depth-shaded SVG, never covers the whole frame.

**The locked reference is `E05`** (see `references/example-e05.md`). It's the
gold-standard implementation of every component. When in doubt, read its config
+ rendered output before authoring a new one.

## The data model

Everything for one episode lives in **one file**:

```
episodes/{episode}/renders/animations-{variant}.json
```

That file is the only artifact a subagent authors per episode. Every overlay
in the episode — title, chapter cards, key terms, schematic, permission
ladder, dialog mimic, network closer, etc. — is one section in that JSON.
Schema is at `remotion/src/episode-config-schema.ts`.

See **`references/schema.md`** for the annotated config reference, and
**`references/components.md`** for the full component catalogue (what each
one is, what props it takes, when to reach for it).

## The cardinal rule

**Iterate via `--step preview`. Never run `--step render` until every preview
lands.** A master render takes ~10 minutes and produces a 40-60GB intermediate
file. A preview clip renders in ~30 seconds. If you find yourself running
master more than once per episode without shipping in between, you're doing
it wrong. Edit config → preview → eyeball → iterate → only then master.

This is the single most-violated rule across this skill's history. Don't
default to master "to verify" a small change.

## Four steps (preview-first iteration flow)

```bash
# 1. Transcribe the refined cut (idempotent — cached on second call)
python visualize_episode.py --episode E04 --variant main --step transcribe

#    [pause for the human-in-the-loop]
#    Author episodes/E04/renders/animations-main.json
#    See references/subagent-recipe.md for the per-episode workflow.

# 2. Preview — render each animation as a short standalone clip (~30s per clip
#    vs ~10min for the full master). Review each clip, edit the config, repeat.
python visualize_episode.py --episode E04 --variant main --step preview
#    Output: episodes/E04/renders/preview-clips-main/01-title.mp4,
#            02-chapter-01-the-model.mp4, 03-keyterm-01-domain-expertise.mp4, etc.

# 3. Once every preview lands, render the full master overlay (.mov with alpha)
python visualize_episode.py --episode E04 --variant main --step render

# 4. ffmpeg-overlay master onto the refined source for the final deliverable
python visualize_episode.py --episode E04 --variant main --step composite

# Or do everything back-to-back if you already trust the config
python visualize_episode.py --episode E04 --variant main --step all
```

`--variant` defaults to the first configured variant in `pipeline.config.json`
(`main` unless you've configured others).

Final output: `episodes/{episode}/renders/refined-{variant}-with-overlays.mp4`

**Why preview-first matters.** A 4-minute episode rendered at ProRes 4444
yuva444p10le is ~7,500–11,000 frames and takes 7–15 minutes. Iterating on one
chip placement by running the full master each time is brutal. Preview clips
let you eyeball each animation in ~30 seconds, fix the config, re-preview just
that one. Only run the master once everything's approved.

## What an episode actually needs

Every episode gets the **title chip + texture layer** for free. From there,
the author picks the sections that fit what's happening in the script:

| Section | Fires when | Visual |
|---|---|---|
| `chapters` | Structural beats — `INTRO → SETUP → BODY → TRAP → CLOSER` | Lower-third chip, 3.5s, animated entry |
| `key_terms` | A vocabulary word the presenter defines on-camera | Upper-right chip with typewriter reveal |
| `ladder` | Episode references a tiered/ladder concept (rung 1/2/3) | Lower-right 3-rung diagram |
| `schematic` | A "mental model" beat (lock+key, file tree, etc.) | Right-half side panel with depth-shaded SVG |
| `permission_dialog` | A real permission popup appears on-screen | Lower-right mimic card |
| `prompt_underline` | A specific prompt sentence is on-screen | Amber underline at coords |
| `network_closure` | The closer beat — connecting things together | Right-half hub-and-spokes with particles |

Omit any section that doesn't fit the episode. Less is more; restraint is the
register. **The single biggest mistake is putting too many chips on screen.**

## The editorial loop

Same shape as `episode-chop` and `episode-refine`:

1. **Step 1 (script-level read).** Subagent reads the locked script in
   `scripts/{episode}-*.md` and the refined transcript clips in
   `episodes/{episode}/renders/refined-{variant}-transcript-clips.txt`. Builds a
   mental model of what the episode is actually doing — the structural
   beats, the vocabulary words the presenter defines, the screen moments.
2. **Step 2 (frame-sampling).** Before locking ANY timestamp, sample the
   actual frame from `refined-{variant}.mp4` at that timestamp (via ffmpeg
   `-ss N -frames:v 1`). Confirm the on-screen content supports the chip.
   This step is non-optional — without it you'll land overlays in voids.
3. **Step 3 (config authoring).** Write `animations-{variant}.json`. Start
   from the structural skeleton (title, chapters), then add accents.
4. **Step 4 (render + composite).** Run the script.
5. **Step 5 (eyeball it).** Sample a frame at each landing, check the
   composite looks right.

## Prerequisites

1. `episodes/{episode}/renders/refined-{variant}.mp4` exists (from `episode-refine`).
2. Deepgram API key in `.env` at project root.
3. Remotion installed under `remotion/` (`npm install` already done).
4. `ffmpeg` on PATH.

## Hand-off

After composite step, show:
- Output path + size
- Number of overlays in the config (`jq '. | [(.chapters // []) + (.key_terms // []) + ([.title] | map(select(. != null))) + ([.ladder] | map(select(. != null))) + ([.schematic] | map(select(. != null))) + ([.permission_dialog] | map(select(. != null))) + ([.prompt_underline] | map(select(. != null))) + ([.network_closure] | map(select(. != null))) | flatten | length' animations-*.json`)
- Next: review the output and iterate on the config if needed.

## References

- `references/schema.md` — annotated JSON config reference
- `references/components.md` — every component, props, register, when to use
- `references/subagent-recipe.md` — step-by-step recipe for authoring one episode's config
- `references/example-e05.md` — worked example config (read this first)
- `scripts/visualize_episode.py` — the orchestrator
- `scripts/scaffold_animations.py` — bootstraps a starter animations.json
