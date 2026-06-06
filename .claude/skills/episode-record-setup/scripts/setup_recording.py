#!/usr/bin/env python3
"""
setup-episode.py — Configure OBS recording paths for an episode.

Updates three places in one shot so every recording from this take onward lands
in the same per-episode folder with consistent filename prefixes:

    1. The OBS profile's main Recording Path        (composite output)
    2. The Source Record filter on the camera source (camera-isolated output)
    3. The Source Record filter on the screen-capture source (screen-isolated output)

Result — for episode E01, the folder fills up with matched triplets:

    2026-05-16-14-22-08-E01-composite.mkv
    2026-05-16-14-22-08-E01-camera.mkv
    2026-05-16-14-22-08-E01-screen.mkv

Usage:
    # OBS must be closed first. Then:
    python3 setup-episode.py E01
    python3 setup-episode.py E03
    python3 setup-episode.py E02 --dry-run     # show changes, don't write

Run from the project root or any directory — paths are absolute.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# ---- Configuration -----------------------------------------------------------
# Everything project-specific is read from pipeline.config.json at the project
# root. This skill is OBS-specific and only relevant if you film with OBS; a
# drop-in project that already has footage can skip it entirely (set
# session.json.recordings_dir directly, or use pipeline.config.json recordings).

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def load_config() -> dict:
    """Read pipeline.config.json from the project root. Returns {} if absent."""
    cfg_path = PROJECT_ROOT / "pipeline.config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {}


CONFIG = load_config()
OBS_CFG: dict = CONFIG.get("obs") or {}
RECORDINGS_CFG: dict = CONFIG.get("recordings") or {}

EPISODE_PATTERN = re.compile(CONFIG.get("episode_id_pattern") or r"^([A-Za-z0-9]+-)?E\d{2}$")

# Where recordings land. Per-episode subfolder appended. Prefer obs.base_dir,
# fall back to recordings.base_dir.
_base = OBS_CFG.get("base_dir") or RECORDINGS_CFG.get("base_dir")
RECORDINGS_BASE = Path(_base).expanduser() if _base else None

# OBS config locations (override in pipeline.config.json obs.scene_file / profile_ini).
SCENE_FILE = Path(OBS_CFG.get("scene_file")
                  or "~/Library/Application Support/obs-studio/basic/scenes/Untitled.json").expanduser()
PROFILE_INI = Path(OBS_CFG.get("profile_ini")
                   or "~/Library/Application Support/obs-studio/basic/profiles/Untitled/basic.ini").expanduser()

# Sources whose Source Record filters get repointed.
# Map: OBS source name -> filename suffix (e.g. "camera", "screen").
SOURCES_TO_UPDATE: dict = OBS_CFG.get("sources") or {}


# ---- Safety: bail if OBS is running ------------------------------------------

def check_obs_closed() -> None:
    """OBS overwrites these files on quit. Bail if it's running."""
    result = subprocess.run(
        ["pgrep", "-x", "OBS"],
        capture_output=True,
        text=True,
    )
    if result.stdout.strip():
        sys.exit(
            "OBS is currently running. Quit OBS fully, then re-run this script.\n"
            "(If OBS is open when we edit these files, OBS overwrites our changes "
            "next time it saves or quits.)"
        )


# ---- Backup before editing ---------------------------------------------------

def backup(path: Path) -> Path:
    """Copy a config file alongside itself with a timestamped .bak suffix."""
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup_path = path.with_suffix(path.suffix + f".pre-{ts}.bak")
    shutil.copy2(path, backup_path)
    return backup_path


# ---- Scene collection JSON: Source Record filter paths -----------------------

def update_scene_collection(
    episode_id: str,
    target_dir: Path,
    dry_run: bool = False,
) -> list[str]:
    """Update Source Record filter paths + filenames in the scene JSON."""
    if not SCENE_FILE.exists():
        sys.exit(f"Scene file not found: {SCENE_FILE}")

    with SCENE_FILE.open("r") as f:
        data = json.load(f)

    changes: list[str] = []
    for source in data.get("sources", []):
        name = source.get("name")
        suffix = SOURCES_TO_UPDATE.get(name)
        if not suffix:
            continue

        for filt in source.get("filters", []) or []:
            if filt.get("id") != "source_record_filter":
                continue
            settings = filt.setdefault("settings", {})
            old_path = settings.get("path", "")
            old_name = settings.get("filename_formatting", "")
            new_path = str(target_dir)
            new_name = f"%CCYY-%MM-%DD-%hh-%mm-%ss-{episode_id}-{suffix}"

            changes.append(
                f"  [{name}] Source Record:\n"
                f"    path:     {old_path!r}\n"
                f"           → {new_path!r}\n"
                f"    filename: {old_name!r}\n"
                f"           → {new_name!r}"
            )

            if not dry_run:
                settings["path"] = new_path
                settings["filename_formatting"] = new_name
                # Make sure the filter is enabled — the camera source's filter may start disabled.
                filt["enabled"] = True

    expected = len(SOURCES_TO_UPDATE)
    found = sum(
        1
        for source in data.get("sources", [])
        if source.get("name") in SOURCES_TO_UPDATE
        and any(
            f.get("id") == "source_record_filter"
            for f in (source.get("filters") or [])
        )
    )
    if found < expected:
        print(
            f"⚠️  Found {found}/{expected} expected Source Record filters. "
            f"Missing: { {n for n in SOURCES_TO_UPDATE} - set(...)} -- check "
            f"that '{list(SOURCES_TO_UPDATE)}' all have a Source Record filter."
        )

    if not dry_run:
        with SCENE_FILE.open("w") as f:
            json.dump(data, f, indent=4)

    return changes


# ---- Profile basic.ini: main Recording Path + filename formatting ------------

def update_profile(
    episode_id: str,
    target_dir: Path,
    dry_run: bool = False,
) -> list[str]:
    """Update Recording Path + filename formatting in the OBS profile.

    basic.ini is INI-ish but with quirks; line-edit is safer than configparser.
    """
    if not PROFILE_INI.exists():
        sys.exit(f"Profile not found: {PROFILE_INI}")

    target_path = str(target_dir)
    composite_fname = f"%CCYY-%MM-%DD-%hh-%mm-%ss-{episode_id}-composite"

    lines = PROFILE_INI.read_text().splitlines(keepends=True)
    section: str | None = None
    new_lines: list[str] = []
    changes: list[str] = []

    for raw in lines:
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
            new_lines.append(raw)
            continue

        # Composite filename pattern lives in [Output].
        if section == "Output" and stripped.startswith("FilenameFormatting="):
            old = stripped.split("=", 1)[1]
            changes.append(
                f"  [Output] FilenameFormatting:\n"
                f"    {old!r}\n  → {composite_fname!r}"
            )
            new_lines.append(f"FilenameFormatting={composite_fname}\n")
            continue

        # Advanced output mode recording path.
        if section == "AdvOut" and stripped.startswith("RecFilePath="):
            old = stripped.split("=", 1)[1]
            changes.append(
                f"  [AdvOut] RecFilePath:\n    {old!r}\n  → {target_path!r}"
            )
            new_lines.append(f"RecFilePath={target_path}\n")
            continue

        # Simple output mode recording path (kept in sync in case mode is switched).
        if section == "SimpleOutput" and stripped.startswith("FilePath="):
            old = stripped.split("=", 1)[1]
            changes.append(
                f"  [SimpleOutput] FilePath:\n    {old!r}\n  → {target_path!r}"
            )
            new_lines.append(f"FilePath={target_path}\n")
            continue

        new_lines.append(raw)

    if not dry_run:
        PROFILE_INI.write_text("".join(new_lines))

    return changes


# ---- Session.json: tell transcribe + chop where takes live -------------------

def update_session_json(
    episode_id: str,
    target_dir: Path,
    take_pattern: str,
    dry_run: bool = False,
) -> list[str]:
    """Write recordings_dir + take_pattern into episodes/{ep}/session.json so
    downstream skills (transcribe, chop, render) find the takes automatically.

    Creates the file with a minimal stub if it doesn't exist (e.g. user hasn't
    run episode-scaffold yet).
    """
    session_path = PROJECT_ROOT / "episodes" / episode_id / "session.json"
    session_path.parent.mkdir(parents=True, exist_ok=True)
    changes: list[str] = []

    if session_path.exists():
        try:
            data = json.loads(session_path.read_text())
        except json.JSONDecodeError:
            data = {}
    else:
        data = {"episode": episode_id}

    old_rec = data.get("recordings_dir")
    old_pat = data.get("take_pattern")
    new_rec = str(target_dir)

    if old_rec != new_rec:
        changes.append(f"  recordings_dir:\n    {old_rec!r}\n  → {new_rec!r}")
    if old_pat != take_pattern:
        changes.append(f"  take_pattern:\n    {old_pat!r}\n  → {take_pattern!r}")

    if not dry_run and changes:
        data["recordings_dir"] = new_rec
        data["take_pattern"] = take_pattern
        session_path.parent.mkdir(parents=True, exist_ok=True)
        session_path.write_text(json.dumps(data, indent=2))

    return changes


# ---- Main --------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Set OBS recording paths for one episode."
    )
    parser.add_argument(
        "episode",
        help="Episode id, e.g. E01 or E03.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would change, don't write.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip the timestamped .bak files (default: backups on).",
    )
    args = parser.parse_args()

    episode_id = args.episode
    if not EPISODE_PATTERN.match(episode_id):
        sys.exit(
            f"Bad episode id: {episode_id!r}. "
            f"Does not match configured episode_id_pattern {EPISODE_PATTERN.pattern!r}."
        )

    if RECORDINGS_BASE is None:
        sys.exit(
            "No recording base dir configured. Set obs.base_dir (or recordings.base_dir) "
            "in pipeline.config.json before running episode-record-setup.\n"
            "If this project already has footage and doesn't use OBS, skip this skill — "
            "point session.json.recordings_dir at your footage folder instead."
        )

    if not RECORDINGS_BASE.parent.exists():
        sys.exit(
            f"Recording drive not found at {RECORDINGS_BASE.parent}. Is it mounted?"
        )

    if not SOURCES_TO_UPDATE:
        print(
            "⚠️  No obs.sources configured in pipeline.config.json — only the main "
            "OBS recording path will be set, not per-source (camera/screen) records.",
            file=sys.stderr,
        )

    target_dir = RECORDINGS_BASE / episode_id

    if not args.dry_run:
        check_obs_closed()
        target_dir.mkdir(parents=True, exist_ok=True)
        if not args.no_backup:
            scene_bak = backup(SCENE_FILE)
            ini_bak = backup(PROFILE_INI)
            print(f"📦 Backups:\n   {scene_bak}\n   {ini_bak}")

    scene_changes = update_scene_collection(episode_id, target_dir, dry_run=args.dry_run)
    profile_changes = update_profile(episode_id, target_dir, dry_run=args.dry_run)
    session_changes = update_session_json(
        episode_id, target_dir,
        take_pattern=RECORDINGS_CFG.get("take_pattern") or "*-composite.mkv",
        dry_run=args.dry_run,
    )

    print()
    print(f"{'DRY RUN — ' if args.dry_run else ''}Updates for {episode_id}:")
    print()
    print("Scene collection (Source Record filters):")
    for change in scene_changes:
        print(change)
    print()
    print("Profile (basic.ini):")
    for change in profile_changes:
        print(change)
    print()
    print("Session metadata (session.json):")
    if session_changes:
        for change in session_changes:
            print(change)
    else:
        print("  (no changes — already pointing at the right path)")

    if args.dry_run:
        print("\n(Dry run — no files written.)")
        return 0

    print()
    print(f"✅ OBS configured for {episode_id}")
    print(f"   Folder:   {target_dir}")
    print(f"   Filenames will be:")
    print(f"     …-{episode_id}-composite.mkv  (main OBS recording)")
    print(f"     …-{episode_id}-camera.mkv     (Source Record on the camera source)")
    print(f"     …-{episode_id}-screen.mkv     (Source Record on the screen-capture source)")
    print()
    print("Open OBS — recordings will land in the right place.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
