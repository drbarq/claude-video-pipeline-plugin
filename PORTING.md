# Dropping this pipeline into another project

This repo is a **drop-in video-editing pipeline**: a set of Claude Code skills that take you
from raw footage to a delivered cut, plus one config file that points them at *your* project.
"Use Claude as the video editor" — you place the video files, tell it where they are, and run
the stages.

Everything project-specific lives in **`pipeline.config.json`** at the project root. Nothing in
the skill scripts is hardcoded to any particular series, drive, or audience anymore — they all
read that file. To stand the pipeline up somewhere new you copy the folder, run one onboarding
skill, and drop in your footage.

## The two ways to use it

1. **As a project template** — copy this folder, rename it, run `pipeline-setup`. (Recommended.)
2. **As a Claude Code plugin** — there's a thin `.claude-plugin/plugin.json` so the skill set
   can be published/installed via a marketplace. The skills then live under the plugin and you
   still add a `pipeline.config.json` to each project you use them in. The portable unit either
   way is *skills + a per-project config*.

## Quick start (drop-in)

```bash
cp -R Claude-Video-Pipeline my-new-project && cd my-new-project
```

Then, in Claude Code, just say:

> Set up the video pipeline

That fires the **`pipeline-setup`** skill, which interviews you and writes `pipeline.config.json`
+ `.env`. Or do it by hand:

```bash
cp .env.example .env          # add DEEPGRAM_API_KEY
python .claude/skills/pipeline-setup/scripts/init_pipeline.py \
  --project-name "My Series" --variants main \
  --episode-pattern '^E\d{2}$' \
  --recordings-base 'episodes/{episode}/footage' --take-pattern '*.mp4' \
  --width 1080 --height 1920          # vertical; use 1920 1080 for landscape
cd remotion && npm install && cd ..   # only needed for the optional overlay step
```

## The litmus test: footage in, cut out, config-only

The whole point is that a new project with **existing footage and no OBS** can go all the way to
a rendered cut by editing only `pipeline.config.json`:

1. Set `recordings.base_dir` (e.g. `episodes/{episode}/footage`) and `recordings.take_pattern`
   (e.g. `*.mp4`) in the config.
2. `Scaffold E01` → creates `episodes/E01/` and a `session.json` whose `recordings_dir` is
   resolved from your config.
3. Drop your clips into that folder.
4. `Transcribe E01` → `Chop E01` → `Render E01`. Out comes `episodes/E01/renders/rough-main.mp4`.

No Python editing, no OBS. The filming-side skills (`episode-record-setup`, `episode-prompter-cues`)
are only for when you *are* recording with OBS — skip them otherwise.

## `pipeline.config.json` reference

```jsonc
{
  // Shown in STATUS.md heading. Cosmetic.
  "project_name": "My Video Series",

  // Anchored regex an episode id must match. Default accepts "E01", "S1-E01", "101-E01".
  // Use whatever scheme you like, e.g. "^clip-\\d{3}$".
  "episode_id_pattern": "^([A-Za-z0-9]+-)?E\\d{2}$",

  // One output cut per name. Default is a single "main" → one rough-main.mp4 / refined-main.mp4.
  // Use >1 ONLY for A/B hook tests or genuinely different audience cuts. Each variant gets its
  // own render + delivery copy. A section whose id contains a variant name (e.g. "intro-internal")
  // is locked to that variant; sections with no variant token (e.g. "body") go into every cut.
  "variants": ["main"],

  "recordings": {
    // Folder holding each episode's clips. {episode} is substituted per episode and written into
    // session.json.recordings_dir at scaffold time. null = set recordings_dir manually per episode.
    "base_dir": null,
    // Glob matching the clip files inside that folder.
    "take_pattern": "*-composite.mkv"
  },

  "render": {
    "fps": "24000/1001",                 // 23.976; matches the project source rate
    "default_codec": "hevc_videotoolbox",// Apple Silicon HW encoder; "libx264" for software
    "resolution": { "width": 1920, "height": 1080 }  // overlay compositions use this
  },

  "transcribe": {
    // Deepgram keyterm list — brand names / jargon to spell correctly. Edit the file's contents.
    "keyterms_file": ".claude/skills/episode-transcribe/references/keyterms.md"
  },

  // Where compressed delivery copies land. {variant} is substituted.
  "delivery_dir_template": "{variant}-episodes",

  // OBS recording-setup skill. Leave enabled:false / sources:{} for drop-in projects.
  "obs": {
    "enabled": false,
    "base_dir": null,                    // OBS recording root (defaults to recordings.base_dir)
    "scene_file":  "~/Library/Application Support/obs-studio/basic/scenes/Untitled.json",
    "profile_ini": "~/Library/Application Support/obs-studio/basic/profiles/Untitled/basic.ini",
    "sources": {                         // OBS source name -> filename suffix, per isolated record
      // "Main Camera": "camera",
      // "Screen Capture": "screen"
    }
  }
}
```

`pipeline.config.example.json` is a filled-in multi-field example (external drive + OBS sources).

## What each skill reads from the config

| Skill | Uses |
|---|---|
| `pipeline-setup` | writes the whole file |
| `episode-scaffold` | `episode_id_pattern`, `variants` (builds `session.json` sections), `recordings.*` |
| `episode-record-setup` | `obs.*`, `episode_id_pattern`, `recordings.take_pattern` *(OBS only)* |
| `episode-transcribe` / `episode-chop` | `session.json.recordings_dir` + `take_pattern` (set from config) |
| `episode-render` | `variants` (which cuts + their `rough-{variant}.mp4` names) |
| `episode-refine` | `variants`, `transcribe.keyterms_file` |
| `episode-visualize` | `variants` (default), `render.resolution` (via `remotion/src/Root.tsx`) |
| `episode-compress` | `variants`, `delivery_dir_template`, `episode_id_pattern` |

## Still needs per-project work (not auto-handled)

- **Overlay component layout.** Switching `render.resolution` to a new aspect ratio (e.g.
  `1080x1920` vertical) re-sizes the Remotion compositions, but the individual overlay components
  in `remotion/src/components/` have anchor positions tuned for 16:9. Re-check them if you use the
  optional `episode-visualize` step in a different aspect ratio. The overlay step is optional; the
  core transcribe→chop→render→compress path is aspect-ratio agnostic.
- **Verify overlay rendering after `npm install`.** `remotion/src/Root.tsx` reads
  `render.resolution` via `node:fs` at module load (guarded, falls back to 1920x1080). This works
  for CLI renders; if `remotion studio` or a render ever errors at composition registration,
  remove the `loadResolution()` fs read and hardcode `WIDTH`/`HEIGHT` for your project instead —
  it only affects the optional overlay step.
- **Keyterms.** The keyterms file ships as a placeholder template — replace the example entries with
  your project's own brand names, product names, jargon, and people so Deepgram spells them correctly.
- **`CLAUDE.md` / `README.md`.** These ship as generic templates. Fill in the project-specific blanks
  (project name, episode-ID scheme, any conventions) — or let `pipeline-setup` do it. The script-writing
  conventions in `CLAUDE.md` (blockquoted spoken text, cue markers in code spans, ~130 WPM) are sensible
  defaults you can keep or adjust.

## Known gaps (carried over)

- **Multi-source recording coordinator** — one command to roll camera+audio+screen+prompter and
  write `session.json`. Not built; OBS roll is still a manual hotkey.
- **Transcript ↔ script alignment** — auto-converting `[SHOW: …]` cue markers into overlay
  timecodes. Today the `episode-visualize` config is authored by hand from the refined transcript.
