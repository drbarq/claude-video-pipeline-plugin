"""
Scaffold a starter episodes/{episode}/renders/animations-{variant}.json from the
refined transcript. Fills in title + duration; leaves all other sections
empty for a subagent / Claude to author.

Usage:
    python scaffold_animations.py --episode E04 --variant main
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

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
VARIANTS: list[str] = CONFIG.get("variants") or ["main"]
DEFAULT_VARIANT: str = VARIANTS[0]
PROJECT_NAME: str = CONFIG.get("project_name") or "The Series"


def refined_path(episode: str, variant: str) -> Path:
    return PROJECT_ROOT / "episodes" / episode / "renders" / f"refined-{variant}.mp4"


def script_path(episode: str) -> Path | None:
    sdir = PROJECT_ROOT / "scripts"
    exact = sdir / f"{episode}.md"          # id-only naming: scripts/{episode}.md
    if exact.exists():
        return exact
    scripts = sorted(p for p in sdir.glob(f"{episode}-*.md") if not p.name.endswith(".bak"))
    return scripts[0] if scripts else None


def animations_path(episode: str, variant: str) -> Path:
    return PROJECT_ROOT / "episodes" / episode / "renders" / f"animations-{variant}.json"


def get_duration(video: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            str(video),
        ],
        capture_output=True, text=True,
    )
    return float(r.stdout.strip())


def extract_title(script: Path) -> str:
    """Pull the episode title from the script's H1 (e.g. `# Episode 5: The Title`)."""
    if not script:
        return "Episode"
    for line in script.read_text().splitlines():
        line = line.strip()
        if line.startswith("# "):
            # Try to grab everything after "Episode N:"
            m = re.search(r"Episode\s+\d+\s*[:\-—]\s*(.+)$", line, re.IGNORECASE)
            if m:
                return m.group(1).strip()
            # Fallback: text after "#"
            return line.lstrip("#").strip()
    return "Episode"


def derive_series_and_episode(episode_id: str) -> tuple[str, str]:
    """Derive a title-card (series label, episode number) from the episode id.

    The series label comes from pipeline.config.json project_name (uppercased);
    if the id carries a prefix before `-E` it's appended (e.g. project "Demo" +
    id "S1-E04" → "DEMO · S1"). The episode number is the `E\\d+` token, else the
    whole id."""
    series = PROJECT_NAME.upper()
    m = re.match(r"^(.*)-(E\d+)$", episode_id)
    if m:
        prefix, ep_num = m.group(1), m.group(2)
        if prefix:
            series = f"{series} · {prefix.upper()}"
        return (series, ep_num)
    en = re.search(r"E\d+", episode_id)
    return (series, en.group(0) if en else episode_id)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--variant", default=DEFAULT_VARIANT, choices=VARIANTS)
    ap.add_argument("--force", action="store_true", help="overwrite if exists")
    args = ap.parse_args()

    out = animations_path(args.episode, args.variant)
    if out.exists() and not args.force:
        print(f"✗ {out.relative_to(PROJECT_ROOT)} already exists. Pass --force to overwrite.", file=sys.stderr)
        return 1

    src = refined_path(args.episode, args.variant)
    if not src.exists():
        print(f"✗ refined source not found: {src}", file=sys.stderr)
        return 1

    duration = get_duration(src)
    series, ep_num = derive_series_and_episode(args.episode)
    title = extract_title(script_path(args.episode))

    config = {
        "episode": args.episode,
        "variant": args.variant,
        "duration_seconds": round(duration, 2),
        "fps": 30,
        "title": {
            "start": 0.0,
            "duration": 14.0,
            "series": series,
            "episode": ep_num,
            "title": title,
        },
        "_TODO": (
            "Fill in chapters, key_terms, and any of: ladder, schematic, "
            "permission_dialog, prompt_underline, network_closure. "
            "See references/subagent-recipe.md."
        ),
    }

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(config, indent=2) + "\n")
    print(f"✓ scaffolded {out.relative_to(PROJECT_ROOT)}")
    print(f"  duration: {duration:.1f}s")
    print(f"  title: {series} · {ep_num} / {title}")
    print(f"  next: author the remaining sections per references/subagent-recipe.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
