---
name: episode-record-setup
description: >
  Configure OBS for recording a specific episode — points all recording paths
  (main composite + per-source isolated outputs) at the recordings folder for
  the episode, updates the OBS filename templates with the episode id, and
  writes recordings_dir + take_pattern into session.json so downstream skills
  find the takes. Use this when the user says "set up recording for E02", "prep
  OBS for E04", "we're ready to film X", "configure paths", or any variation.
  Only relevant for projects that film with OBS (obs.enabled in
  pipeline.config.json); a drop-in project with existing footage skips this. This
  is the PRE-SHOOT step in the pipeline — runs after episode-scaffold and before
  the actual recording session.
---

# Episode Record Setup — One Command Per Shoot

Only relevant for projects that film with OBS (`obs.enabled: true` in `pipeline.config.json`). A drop-in project with existing footage skips this skill — point `recordings.base_dir` at the footage instead and let episode-scaffold resolve `recordings_dir`.

In one shot:

1. Creates the episode's recordings folder if missing — `{obs.base_dir}/{episode}/` (from `pipeline.config.json`).
2. Updates the **main OBS recording path** + filename template (composite output).
3. Updates the **Source Record filter** on the configured camera source (camera-isolated output).
4. Updates the **Source Record filter** on the configured screen-capture source (screen-isolated).
5. Writes `recordings_dir` + `take_pattern` into `episodes/{episode}/session.json` so `episode-transcribe` and `episode-chop` find the takes automatically.

The OBS scene/profile files and the camera/screen source names all come from `obs.*` in `pipeline.config.json` (`scene_file`, `profile_ini`, `sources`).

Result: every take from that point forward drops a matched triplet into the same folder, named with the episode ID baked in:
```
2026-05-22-09-34-12-E02-composite.mkv
2026-05-22-09-34-12-E02-camera.mkv
2026-05-22-09-34-12-E02-screen.mkv
```

## Prerequisites

1. **OBS must be closed before running** — OBS overwrites its config files on
   quit. If OBS is open, the script bails with a clear "quit OBS first" message.
2. **The recordings folder's parent is reachable** (e.g. an external drive is mounted) at the path configured in `obs.base_dir`.
3. **`episodes/{episode}/session.json`** is optional — created with a minimal stub if missing.

## Usage

```bash
# Standard
python .claude/skills/episode-record-setup/scripts/setup_recording.py E02

# Dry run (show what would change, don't write)
python .claude/skills/episode-record-setup/scripts/setup_recording.py E02 --dry-run

# Skip backup files (default: backup is on)
python .claude/skills/episode-record-setup/scripts/setup_recording.py E02 --no-backup
```

## Safety features

- **Refuses to run if OBS is open** — would just get overwritten on quit.
- **`--dry-run`** previews changes before applying.
- **Timestamped backups** of the OBS scene file and profile ini written by default
  (`.pre-20260522-093412.bak`).
- **Validates episode id format** (against `episode_id_pattern`) so a typo (`E2x`) doesn't quietly point recordings at the wrong folder.

## After running

1. Open OBS.
2. Switch to the `Camera` scene.
3. Hit Record. Start reading the prompter (script already has scene directives from `episode-prompter-cues`).

## What this skill does NOT do

- Open OBS for you.
- Configure scenes or sources beyond the recording paths. The Camera/Screen scenes need to exist already (one-time setup).
- Touch the recording quality settings (resolution, bitrate, codec).

## Referenced files

- `scripts/setup_recording.py` — the script
