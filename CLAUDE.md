# Project Notes — Video Pipeline

Session-level context for this video project. Pairs with `README.md` (overview), `PORTING.md`
(setup + config reference), and `HOW-IT-WORKS.md` (pipeline map). Read those first if you're new.

**Config is canonical.** Every project-specific setting — episode-ID scheme, output variants,
where footage lives, resolution, OBS — lives in **`pipeline.config.json`** at the root, and the
`episode-*` skills read it. To stand this up in a fresh project, run the **`pipeline-setup`** skill
("set up the video pipeline"). Don't hardcode project specifics into the skill scripts.

Fill in the project-specific blanks below (marked `<…>`) once, or let `pipeline-setup` handle it.

## Where things live

- `scripts/` — markdown scripts, one per episode, named `{episode}-{slug}.md` (e.g. `E04-five-minute-tour.md`)
- `episodes/{episode}/` — everything for a given episode: `session.json` (pointer to footage + section roster), `transcripts/`, `renders/`, `b-roll/`, `assets/`. Raw footage itself may live elsewhere per `session.json.recordings_dir`.
- `{variant}-episodes/` — final compressed delivery copies (folder name from `delivery_dir_template`).
- `assets/` (top-level) — shared filming assets only.
- `remotion/` — Remotion React/TSX source for optional overlay graphics.

Git-tracked. Media files are `.gitignore`'d; see `.gitignore`.

## Script writing rules

- **Spoken text → blockquotes (`>`).** Cues → code spans (`[CAMERA]`, `[SHOW: ...]`, `[B-ROLL: ...]`).
- **Cue markers must be strippable** — anything inside `>` blocks is what hits the teleprompter. Keep cues out of those lines.
- **Variants (optional).** Most projects ship one cut per episode (`variants: ["main"]`). If the project defines multiple variants, write the body to play for all of them and put variant-specific lines in clearly-labeled `[{VARIANT}-*]` takes (intro/outro/inserts). The chop step matches takes to the section roster in `session.json`.
- **Pacing target:** ~130 WPM effective. 4 min ≈ 520 words, 5 min ≈ 650, 6 min ≈ 780. Adjust per project.
- Each script can end with a **📋 Filming aid** section: pre-recording checklist + exact demo prompts in script order. Skip it for episodes with no on-camera typing.

## Voice

Direct, plain, slightly dry. No hype, no "let's dive in," no emoji in script bodies (status emoji
in README/STATUS tables are fine). When drafting or editing scripts, prefer the **`writing-style`**
and **`stop-slop`** skills — invoke them rather than freelancing.

## Episode workflow

1. Draft the script in `scripts/`, lock it (status shows in `STATUS.md`).
2. Get footage into place — either film it (OBS via `episode-record-setup`, if `obs.enabled`) or drop existing clips into the folder `session.json.recordings_dir` points at.
3. `episode-prompter-cues` *(optional, OBS filming)* → insert scene-switch directives into the script.
4. `episode-transcribe` → Deepgram into `episodes/{ep}/transcripts/`.
5. `episode-chop` → editorial cut list at `episodes/{ep}/transcripts/cuts.json`.
6. `episode-render` → `episodes/{ep}/renders/rough-{variant}.mp4`.
7. `episode-refine` → renames to `refined-{variant}.mp4` when approved.
8. *(optional)* `episode-visualize` → overlay graphics. `episode-compress` → HEVC delivery copy.

See `HOW-IT-WORKS.md` for the full map and `PORTING.md` for what each skill reads from the config.

## Skills

Pipeline skills (run inside this Claude Code session):
- `pipeline-setup` — onboard a new project: write `pipeline.config.json` + `.env`, scaffold first episode
- `episode-scaffold` — folder setup + `STATUS.md` regen
- `episode-record-setup` — point OBS at the episode's footage folder *(OBS-filmed projects only)*
- `episode-prompter-cues` — insert OBS scene-switch directives into the script *(OBS only)*
- `episode-transcribe` — Deepgram Nova-3 with keyterm prompting (keyterms file is configurable)
- `episode-chop` — pick keeper takes + in/out ranges + sub-cuts
- `episode-render` — FFmpeg cut + concat per variant
- `episode-refine` — second-pass editorial review against the script
- `episode-visualize` — Remotion overlay graphics composited onto the refined cut. **Always `--step preview` to iterate; `--step render` is the expensive last step.**
- `episode-compress` — HEVC delivery copy
- `episode-clean` — reclaim disk: delete regenerable intermediates (segments, rough cuts, overlay masters, staged assets), keep configs + transcripts + final. `--dry-run` to preview.

Drafting helpers: `writing-style`, `stop-slop`. Optional audio companion: `notebooklm`.

## What not to do

- Don't add planning/decision docs alongside scripts — README + this file + memory cover it.
- Don't hardcode project specifics (paths, variant names, episode-ID format) into skill scripts — put them in `pipeline.config.json`.
- Don't include real customer names, internal URLs, or live private data in any script body or screen-recording prop content. Use a fresh, clean account for on-screen footage.
- Don't refactor the folder structure without updating README + HOW-IT-WORKS in the same change.
