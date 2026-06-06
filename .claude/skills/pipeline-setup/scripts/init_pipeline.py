#!/usr/bin/env python3
"""
init_pipeline.py — Write pipeline.config.json (+ ensure .env) for a fresh project.

This is the deterministic half of the `pipeline-setup` onboarding skill. The
calling Claude session interviews the user (see SKILL.md), then invokes this with
the collected answers. Running it again with --force overwrites the config.

Usage:
    python .claude/skills/pipeline-setup/scripts/init_pipeline.py \
        --project-name "My TikTok Series" \
        --variants main \
        --episode-pattern '^E\\d{2}$' \
        --recordings-base "/Volumes/Footage/{episode}" \
        --width 1080 --height 1920

    # Multi-variant (e.g. A/B hook tests or two audiences):
    python .claude/skills/pipeline-setup/scripts/init_pipeline.py \
        --project-name "Two-Audience Series" --variants internal external

    # Enable the OBS recording-setup skill:
    python .claude/skills/pipeline-setup/scripts/init_pipeline.py \
        --project-name "Studio Show" --variants main \
        --obs --obs-source "Main Camera=camera" --obs-source "Screen Capture=screen"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
CONFIG_PATH = PROJECT_ROOT / "pipeline.config.json"
ENV_PATH = PROJECT_ROOT / ".env"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"
PER_PROJECT_DIRS = ["scripts", "episodes", "assets"]


def build_config(args: argparse.Namespace) -> dict:
    obs_sources: dict[str, str] = {}
    for pair in args.obs_source or []:
        if "=" not in pair:
            sys.exit(f"--obs-source must be 'OBS Source Name=suffix' (got {pair!r})")
        name, suffix = pair.split("=", 1)
        obs_sources[name.strip()] = suffix.strip()

    cfg = {
        "project_name": args.project_name,
        "episode_id_pattern": args.episode_pattern,
        "variants": args.variants,
        "recordings": {
            "base_dir": args.recordings_base,
            "take_pattern": args.take_pattern,
        },
        "render": {
            "fps": args.fps,
            "default_codec": args.codec,
            "resolution": {"width": args.width, "height": args.height},
        },
        "transcribe": {
            "keyterms_file": ".claude/skills/episode-transcribe/references/keyterms.md",
        },
        "delivery_dir_template": args.delivery_template,
        "obs": {
            "enabled": bool(args.obs),
            "base_dir": args.obs_base or args.recordings_base,
            "scene_file": args.obs_scene,
            "profile_ini": args.obs_profile,
            "sources": obs_sources,
        },
    }
    return cfg


def main() -> int:
    ap = argparse.ArgumentParser(description="Initialize pipeline.config.json for a project.")
    ap.add_argument("--project-name", required=True)
    ap.add_argument("--variants", nargs="+", default=["main"],
                    help="One or more variant names. Default a single 'main'. "
                         "Use >1 only for A/B tests or multi-audience cuts.")
    ap.add_argument("--episode-pattern", default=r"^([A-Za-z0-9]+-)?E\d{2}$",
                    help="Regex an episode id must match (anchored). Default accepts "
                         "'E01' or 'S1-E01' or '101-E01'.")
    ap.add_argument("--recordings-base", default=None,
                    help="Folder holding each episode's footage. Use {episode} as a "
                         "placeholder, e.g. '/Volumes/Footage/{episode}'. Leave unset "
                         "to point session.json.recordings_dir manually per episode.")
    ap.add_argument("--take-pattern", default="*-composite.mkv",
                    help="Glob matching the take files inside an episode's footage folder.")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", default="24000/1001")
    ap.add_argument("--codec", default="hevc_videotoolbox")
    ap.add_argument("--delivery-template", default="{variant}-episodes")
    # OBS (optional)
    ap.add_argument("--obs", action="store_true", help="Enable the OBS record-setup skill.")
    ap.add_argument("--obs-base", default=None, help="OBS recording base dir (defaults to --recordings-base).")
    ap.add_argument("--obs-source", action="append",
                    help="Repeatable 'OBS Source Name=suffix' for per-source records.")
    ap.add_argument("--obs-scene",
                    default="~/Library/Application Support/obs-studio/basic/scenes/Untitled.json")
    ap.add_argument("--obs-profile",
                    default="~/Library/Application Support/obs-studio/basic/profiles/Untitled/basic.ini")
    ap.add_argument("--force", action="store_true", help="Overwrite an existing pipeline.config.json.")
    args = ap.parse_args()

    # Validate the episode pattern compiles.
    try:
        re.compile(args.episode_pattern)
    except re.error as e:
        sys.exit(f"✗ --episode-pattern is not a valid regex: {e}")

    if CONFIG_PATH.exists() and not args.force:
        sys.exit(f"✗ {CONFIG_PATH.name} already exists. Pass --force to overwrite.")

    cfg = build_config(args)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n")
    print(f"  ✓ wrote {CONFIG_PATH.relative_to(PROJECT_ROOT)}")

    # Ensure the per-project skeleton dirs exist.
    for d in PER_PROJECT_DIRS:
        (PROJECT_ROOT / d).mkdir(parents=True, exist_ok=True)
    print(f"  ✓ ensured dirs: {', '.join(PER_PROJECT_DIRS)}")

    # Ensure .env exists (copy the example) so episode-transcribe has a place for the key.
    if not ENV_PATH.exists():
        if ENV_EXAMPLE.exists():
            ENV_PATH.write_text(ENV_EXAMPLE.read_text())
            print(f"  ✓ created .env from .env.example — add your DEEPGRAM_API_KEY")
        else:
            ENV_PATH.write_text("DEEPGRAM_API_KEY=your_key_here\n")
            print(f"  ✓ created .env — add your DEEPGRAM_API_KEY")
    else:
        print(f"  • .env already exists — left untouched")

    print()
    print(f"Pipeline initialized for {args.project_name!r}.")
    print(f"  Variants: {args.variants}")
    print(f"  Episode id pattern: {args.episode_pattern}")
    print(f"  Resolution: {args.width}x{args.height}")
    print()
    print("Next:")
    print("  1. Add DEEPGRAM_API_KEY to .env (https://console.deepgram.com)")
    print("  2. Scaffold your first episode (e.g. 'Scaffold E01')")
    print("  3. Drop the footage where session.json.recordings_dir points, then")
    print("     transcribe → chop → render.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
