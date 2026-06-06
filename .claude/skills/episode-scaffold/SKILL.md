---
name: episode-scaffold
description: >
  Scaffold the per-episode folder layout for the video series, or regenerate the
  top-level STATUS.md showing what's done per episode. Use this when the user says
  "scaffold E04", "set up the next episode", "create the folders for E05",
  "we're ready to film X", "regenerate status", or any variation of preparing an
  episode for filming or refreshing the status matrix. This is the FIRST step in
  the episode pipeline — everything downstream (transcribe, chop, assemble,
  assets, render) assumes the folders already exist.
---

# Episode Scaffold — Setup + Status

Two modes:

1. **Setup** — create `episodes/{episode}/` with `transcripts/`, `renders/`, `b-roll/`, `assets/` subfolders, and seed `episodes/{episode}/session.json` with the standard section roster.
2. **Status** — scan all episode folders and regenerate `STATUS.md` showing pipeline stage per episode.

## Episode ID convention

`E{nn}` — e.g. `E04` — with an optional series prefix (`101-E04`) for projects that use one. The exact accepted form comes from `episode_id_pattern` in `pipeline.config.json` (default accepts both `E04` and `{prefix}-E04`). The slug (`five-minute-tour`) is metadata, not part of the folder name. Script files are `scripts/{episode}-{slug}.md`. Episode data lives at `episodes/{episode}/` with `transcripts/`, `renders/`, `assets/`, `b-roll/` subfolders.

## Mode 1 — Scaffold a new episode

When the user says "scaffold E04" or similar:

1. **Run the scaffold script.** If a script file already exists at `scripts/{episode}-*.md`, slug and title are derived from it automatically:
   ```bash
   python .claude/skills/episode-scaffold/scripts/scaffold_episode.py --episode E04
   ```

   If no script exists yet (scaffolding ahead of script lock):
   ```bash
   python .claude/skills/episode-scaffold/scripts/scaffold_episode.py \
     --episode E05 \
     --slug "files-drag-drop" \
     --title "Files: drag, drop, what happens"
   ```

2. **What it creates:**
   ```
   episodes/{episode}/
   ├── session.json     # episode metadata + section roster + sources
   ├── transcripts/     # populated by episode-transcribe
   ├── renders/         # rough-*.mp4 → refined-*.mp4 (+ animations-*.json, segments/)
   ├── assets/          # per-episode props
   └── b-roll/          # per-episode AI-generated b-roll, screenshots
   ```

3. **Standard section roster** (in `session.json`) — built from the `variants` list in `pipeline.config.json`:
   - **Single variant (default, `variants: ["main"]`):** one universal `body` section.
   - **Multiple variants (optional):** a per-variant `intro-{variant}` and `outro-{variant}` (variant-locked) around a shared `body` (variant `"all"`, included in every cut).

   Edit `session.json` after scaffolding if the episode deviates (extra inserts, additional section types like `wcgw` or `try-now`, etc.).

4. **Confirm** by showing the created `session.json` and noting the next step:
   - If the project films with OBS (`obs.enabled` in config) and filming hasn't happened yet: "Run episode-record-setup to point OBS at the recordings folder. Then film. Then run episode-transcribe."
   - If filming is done, or the project is a drop-in with existing footage (no OBS): hand off to episode-transcribe.

## Mode 2 — Regenerate status

When the user says "regenerate status", "what's done", "show the matrix":

```bash
python .claude/skills/episode-scaffold/scripts/regenerate_status.py
```

Scans every script in `scripts/` and reports per-episode progress through the pipeline stages: script → recorded → transcribed → chopped → assembled → assets → rendered. Writes `STATUS.md` at the project root.

Run automatically at the end of `scaffold_episode.py`, but can be re-run any time after dropping new files into a per-episode folder.

## session.json schema

```json
{
  "episode": "E04",
  "series": "",
  "title": "The Five-Minute Tour",
  "slug": "five-minute-tour",
  "script_path": "scripts/E04-five-minute-tour.md",
  "filming_date": null,
  "duration_target_seconds": 270,
  "wpm_target": 130,
  "sections": [
    {"id": "body", "variant": "main", "type": "body"}
  ],
  "sources": {
    "camera": "camera.mp4",
    "audio":  "audio.wav",
    "screen": "screen.mov"
  },
  "recordings_dir": null,
  "take_pattern": "*-composite.mkv"
}
```

`variant` drives which sections get assembled into each final cut. With a single configured variant the roster is just the universal `body`. When multiple variants are configured (optional), each variant's cut uses sections where `variant` matches that variant or is `"all"` (the shared `body`).

`recordings_dir` is left `null` unless `recordings.base_dir` is set in `pipeline.config.json` (drop-in projects point this at their existing footage), in which case it's resolved for the episode so transcribe/chop find the takes without episode-record-setup. `take_pattern` comes from `recordings.take_pattern` in the config.

## Referenced files

- `scripts/scaffold_episode.py` — creates folders + session.json from script filename or flags
- `scripts/regenerate_status.py` — scans episodes, writes STATUS.md
- `templates/session-template.json` — the JSON skeleton
