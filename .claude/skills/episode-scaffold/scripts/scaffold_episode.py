"""
Scaffold per-episode folders for the video series.

If a script already exists at scripts/{episode}-*.md, slug and title are derived
from it automatically. Otherwise pass --slug and --title.

Usage:
    # Script already exists (most common after locking E04):
    python .claude/skills/episode-scaffold/scripts/scaffold_episode.py --episode E04

    # No script yet — prep ahead of writing:
    python .claude/skills/episode-scaffold/scripts/scaffold_episode.py \
      --episode E05 --slug "files-drag-drop" --title "Files: drag, drop, what happens"

    # Overwrite existing session.json:
    python .claude/skills/episode-scaffold/scripts/scaffold_episode.py --episode E04 --force
"""

from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[4]  # project root
SKILL_DIR = Path(__file__).resolve().parents[1]      # .../episode-scaffold
TEMPLATE = SKILL_DIR / "templates" / "session-template.json"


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

# Per-episode subfolders under episodes/{ep}/
PER_EPISODE_SUBDIRS = ["transcripts", "renders", "b-roll", "assets"]

# Episode ID validation. Default accepts a bare "E01" or an optional
# series-prefixed form like "S1-E01"; override via pipeline.config.json
# "episode_id_pattern".
EPISODE_RE = re.compile(CONFIG.get("episode_id_pattern") or r"^([A-Za-z0-9]+-)?E\d{2}$")


def derive_series(episode: str) -> str:
    """Best-effort series prefix: the part before '-E' if present, else ''."""
    m = re.match(r"^(.*)-E\d{2}$", episode)
    return m.group(1) if m else ""


def build_sections(variants: list[str]) -> list[dict]:
    """Build session.json's section list from the configured variants.

    Single variant → one universal body section. Multiple variants → a per-variant
    intro + outro (variant-locked) around a shared universal body. 'body' has no
    variant token, so episode-render treats it as universal and includes it in
    every variant's cut.
    """
    if len(variants) <= 1:
        return [{"id": "body", "variant": variants[0] if variants else "main", "type": "body"}]
    sections: list[dict] = [{"id": f"intro-{v}", "variant": v, "type": "intro"} for v in variants]
    sections.append({"id": "body", "variant": "all", "type": "body"})
    sections += [{"id": f"outro-{v}", "variant": v, "type": "outro"} for v in variants]
    return sections


def find_script(episode: str) -> Path | None:
    """Find the script for an episode.

    Two naming styles are supported:
      - id + slug:   scripts/{episode}-{slug}.md   (e.g. E04-five-minute-tour.md)
      - id only:     scripts/{episode}.md          (e.g. 2026-06-06-learn-ai.md)
    Exact `{episode}.md` wins so a self-describing id doesn't accidentally match a
    longer sibling's `{episode}-*.md`.
    """
    sdir = PROJECT_ROOT / "scripts"
    exact = sdir / f"{episode}.md"
    if exact.exists():
        return exact
    matches = sorted(p for p in sdir.glob(f"{episode}-*.md") if not p.name.endswith(".bak"))
    return matches[0] if matches else None


def derive_slug(script_path: Path, episode: str) -> str:
    """Slug = the part of the filename after `{episode}-`, or "" when the id is the
    whole filename (scripts/{episode}.md). Empty slug is fine — downstream skills
    fall back to the id for naming."""
    stem = script_path.stem
    if stem == episode:
        return ""
    prefix = f"{episode}-"
    if stem.startswith(prefix):
        return stem[len(prefix):]
    return stem


def derive_title(script_path: Path) -> str:
    """First H1 in the script, stripped of any 'Episode N: ' prefix if present."""
    for line in script_path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
            # "Episode 1: The Three Tabs" -> "The Three Tabs"
            if ":" in title:
                title = title.split(":", 1)[1].strip()
            return title
    return script_path.stem


def main() -> int:
    ap = argparse.ArgumentParser(description="Scaffold per-episode folders for the video series")
    ap.add_argument("--episode", required=True, help='Episode ID, e.g. "E04"')
    ap.add_argument("--slug", help="Slug for the episode (auto-derived from script filename if present)")
    ap.add_argument("--title", help="Episode title (auto-derived from script H1 if present)")
    ap.add_argument("--duration", type=int, default=270, help="Target duration in seconds (default 270 = 4.5min)")
    ap.add_argument("--force", action="store_true", help="Overwrite session.json if it exists")
    args = ap.parse_args()

    episode = args.episode
    if not EPISODE_RE.match(episode):
        print(f"  ✗ episode ID {episode!r} does not match configured "
              f"episode_id_pattern {EPISODE_RE.pattern!r}", file=sys.stderr)
        return 1
    series = derive_series(episode)

    # Resolve slug + title. With an "id only" script (scripts/{episode}.md) or no
    # script yet, slug is empty and the id itself identifies the episode.
    script_path = find_script(episode)
    slug = args.slug if args.slug is not None else (derive_slug(script_path, episode) if script_path else "")
    title = args.title or (derive_title(script_path) if script_path else None)
    if not title:
        # Fall back to a readable title: the slug, else the id minus a leading date.
        base = slug or re.sub(r"^\d{4}-\d{2}-\d{2}-", "", episode)
        title = base.replace("-", " ").title() if base else episode

    print(f"  Episode: {episode}")
    print(f"  Series:  {series}")
    print(f"  Title:   {title}")
    print(f"  Slug:    {slug}")
    if script_path:
        print(f"  Script:  {script_path.relative_to(PROJECT_ROOT)}")
    else:
        print(f"  Script:  (not found yet — episode is being prepped ahead of script)")
    print()

    # Create episodes/{ep}/ and its per-episode subfolders
    ep_root = PROJECT_ROOT / "episodes" / episode
    ep_root.mkdir(parents=True, exist_ok=True)
    for d in PER_EPISODE_SUBDIRS:
        (ep_root / d).mkdir(parents=True, exist_ok=True)
    print(f"  ✓ created episodes/{episode}/ with {', '.join(PER_EPISODE_SUBDIRS)}")

    # Write session.json
    session_path = ep_root / "session.json"
    if session_path.exists() and not args.force:
        print(f"  ⚠  {session_path.relative_to(PROJECT_ROOT)} exists — pass --force to overwrite")
    else:
        if not TEMPLATE.exists():
            print(f"  ✗ template not found: {TEMPLATE}", file=sys.stderr)
            return 1
        body = TEMPLATE.read_text()
        body = body.replace("{EPISODE}", episode)
        body = body.replace("{SERIES}", series)
        body = body.replace("{TITLE}", title)
        body = body.replace("{SLUG}", slug)
        body = body.replace("{SCRIPT_PATH}", str(script_path.relative_to(PROJECT_ROOT)) if script_path else "")
        # Validate it's still parseable JSON, then update duration + sections
        data = json.loads(body)
        data["duration_target_seconds"] = args.duration
        data["sections"] = build_sections(VARIANTS)
        rec_cfg = CONFIG.get("recordings") or {}
        if rec_cfg.get("take_pattern"):
            data["take_pattern"] = rec_cfg["take_pattern"]
        # If a recordings base dir is configured (no-OBS drop-in projects point this
        # at their existing footage), resolve it for this episode so transcribe/chop
        # find the takes without needing episode-record-setup.
        base = rec_cfg.get("base_dir")
        if base:
            data["recordings_dir"] = base.replace("{episode}", episode)
        session_path.write_text(json.dumps(data, indent=2) + "\n")
        print(f"  ✓ wrote {session_path.relative_to(PROJECT_ROOT)}")

    # Regenerate STATUS.md
    regen = SKILL_DIR / "scripts" / "regenerate_status.py"
    if regen.exists():
        print(f"\n  → refreshing STATUS.md")
        result = subprocess.run(
            [sys.executable, str(regen)], cwd=PROJECT_ROOT, capture_output=True, text=True
        )
        for line in result.stdout.splitlines():
            print(f"    {line}")
        if result.returncode != 0:
            print(f"  ⚠  regenerate_status.py exited {result.returncode}")
            print(result.stderr)

    print()
    print(f"Episode {episode} scaffold complete.")
    print()
    print("Next steps:")
    if not script_path:
        print(f"  1. Write the script at scripts/{episode}-{slug}.md")
        print(f"  2. Run episode-record-setup to point OBS at the per-episode recordings folder")
    else:
        print(f"  1. Film the episode (per README 'Filming pattern')")
        print(f"  2. Drop OBS takes into the recordings folder as `*-composite.mkv` (see session.json's recordings_dir)")
    print(f"  3. Run episode-transcribe to produce timestamped transcripts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
