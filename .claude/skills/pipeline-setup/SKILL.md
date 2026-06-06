---
name: pipeline-setup
description: >
  Onboard a fresh project onto the Claude Video Pipeline — interview the user, then write
  pipeline.config.json + .env and scaffold the first episode. Use this when the user says
  "set up the video pipeline", "onboard this project", "initialize the pipeline", "configure
  the pipeline", "I dropped this into a new project", "use Claude as my video editor here", or
  any variation of getting a new/empty project ready to run the episode-* skills. This is the
  ZEROTH step — it produces the central config every other skill reads. Run it once per project.
---

# Pipeline Setup — Onboarding

This skill turns an empty (or freshly-copied) project into a working video pipeline by
producing **`pipeline.config.json`** at the project root. Every `episode-*` skill reads that
file, so this is the first thing to run when the pipeline lands in a new project.

## When it's already done

First check: if `pipeline.config.json` already exists, **do not clobber it.** Read it, summarize
the current settings, and ask whether the user wants to change anything. Only re-run the init
script with `--force` if they confirm.

## The interview

Ask the user these questions (use the AskUserQuestion tool; batch related ones). Keep it short —
every answer has a sane default, so offer the default and move on.

1. **Project name** — e.g. "My TikTok Series". (Used in STATUS.md heading.)
2. **Episode ID scheme** — how episodes are named. Default `E01`, `E02`, … Offer alternatives:
   `S1-E01` (season prefix), `101-E01` (series+episode), or a custom regex. The answer becomes
   `episode_id_pattern` (an anchored regex).
3. **One cut per episode, or multiple variants?** — Default **one** (`variants: ["main"]`). Pick
   multiple only for A/B hook tests or genuinely different audience cuts (each variant produces
   its own `rough-{variant}.mp4` → `refined-{variant}.mp4` → delivery copy). If multiple, get the
   variant names (e.g. `internal external`, or `hookA hookB`).
4. **Where does the footage live?** — Two cases:
   - **Already have video files** (the common drop-in case): the folder holding each episode's
     clips. Use `{episode}` as a placeholder, e.g. `/Volumes/Footage/{episode}` or
     `episodes/{episode}/footage`. This becomes `recordings.base_dir`; scaffold writes it into
     each episode's `session.json` so transcribe/chop find the clips with no OBS step.
   - **Filming with OBS** — set `--obs` and provide the OBS source names. Most drop-in projects
     skip this.
5. **Take filename pattern** — glob matching the clip files in that folder. Default
   `*-composite.mkv`. If the user has, say, `.mp4` exports, use `*.mp4`.
6. **Aspect ratio / resolution** — Default `1920x1080` (landscape). Offer `1080x1920` (vertical /
   TikTok-Reels) and `1080x1080` (square). Becomes `render.resolution`.
7. **Brand / vocabulary keyterms** *(optional)* — names, products, jargon Deepgram should spell
   correctly. If given, write them into
   `.claude/skills/episode-transcribe/references/keyterms.md`, replacing the placeholder example
   entries that ship in that file.

## Writing the config

Call the init script with the collected answers:

```bash
python .claude/skills/pipeline-setup/scripts/init_pipeline.py \
  --project-name "<name>" \
  --variants <v1> [v2 …] \
  --episode-pattern '<regex>' \
  --recordings-base '<path with {episode}>' \
  --take-pattern '<glob>' \
  --width <W> --height <H>
```

For an OBS-filmed project add `--obs` and one `--obs-source 'OBS Source Name=suffix'` per isolated
record (e.g. `--obs-source 'Main Camera=camera' --obs-source 'Screen Capture=screen'`).

The script also creates `.env` from `.env.example` (for `DEEPGRAM_API_KEY`) and ensures
`scripts/`, `episodes/`, `assets/` exist. It refuses to overwrite an existing config unless you
pass `--force`.

You may instead write `pipeline.config.json` directly with the Write tool if the user's needs
don't fit the flags — the schema is documented in `PORTING.md`. The init script is just the
convenient path.

## After writing

1. Remind the user to put their `DEEPGRAM_API_KEY` in `.env` (needed for transcribe). They can
   paste `! echo "DEEPGRAM_API_KEY=..." >> .env` or edit the file.
2. Offer to scaffold the first episode (`episode-scaffold`), which reads the new config and writes
   `episodes/{ep}/session.json` (including `recordings_dir` resolved from `recordings.base_dir`).
3. Tell them the edit-path next steps: drop the footage where `recordings_dir` points, then
   **transcribe → chop → render** (the `episode-*` skills). See `PORTING.md` and `HOW-IT-WORKS.md`.

## Resetting / changing later

To change a single setting after onboarding, edit `pipeline.config.json` directly — it's plain
JSON and every skill re-reads it on each run. Re-run this skill only for a full reconfigure.
