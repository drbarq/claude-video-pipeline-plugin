"""
Regenerate STATUS.md by scanning the episode folders and reporting where
each episode is in the pipeline.

Pipeline stages tracked, in order:
  1. Script        — scripts/{ep}-*.md exists
  2. Scaffolded    — episodes/{ep}/session.json exists
  3. Recorded      — session.json's recordings_dir has *-composite.mkv files
  4. Transcribed   — episodes/{ep}/transcripts/*-transcript.json exists
  5. Chopped       — episodes/{ep}/transcripts/cuts.json exists
  6. Assembled     — episodes/{ep}/renders/rough-*.mp4 exists
  7. Refined       — episodes/{ep}/renders/refined-*.mp4 exists (renamed from rough-* after refine pass)

Usage:
    python .claude/skills/episode-scaffold/scripts/regenerate_status.py
"""

from pathlib import Path
import json
import re
import sys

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
PROJECT_NAME: str = CONFIG.get("project_name") or "Video Pipeline"
EPISODE_ID_RE = re.compile(CONFIG.get("episode_id_pattern") or r"^([A-Za-z0-9]+-)?E\d{2}$")
TAKE_PATTERN: str = (CONFIG.get("recordings") or {}).get("take_pattern") or "*-composite.mkv"


def fmt_size(n: int) -> str:
    if n > 1_000_000_000:
        return f"{n/1e9:.1f}G"
    if n > 1_000_000:
        return f"{n/1e6:.1f}M"
    if n > 1_000:
        return f"{n/1e3:.1f}K"
    return f"{n}B"


def folder_has_any(p: Path, patterns: list[str]) -> bool:
    if not p.exists():
        return False
    for pat in patterns:
        if any(p.glob(pat)):
            return True
    return False


def slug_for(episode: str) -> str:
    """Derive a slug: prefer the script filename, then session.json, then ''."""
    scripts_dir = PROJECT_ROOT / "scripts"
    prefix = f"{episode}-"
    if scripts_dir.exists():
        for f in sorted(scripts_dir.glob(f"{episode}-*.md")):
            if not f.name.endswith(".bak") and f.stem.startswith(prefix):
                return f.stem[len(prefix):]
    session_path = PROJECT_ROOT / "episodes" / episode / "session.json"
    if session_path.exists():
        try:
            return json.loads(session_path.read_text()).get("slug") or ""
        except (json.JSONDecodeError, OSError):
            pass
    return ""


def display_title(episode: str, slug: str) -> str:
    """Best display title for the STATUS table: session.json title, else the slug,
    else the id with a leading date stripped."""
    session_path = PROJECT_ROOT / "episodes" / episode / "session.json"
    if session_path.exists():
        try:
            t = json.loads(session_path.read_text()).get("title")
            if t:
                return t
        except (json.JSONDecodeError, OSError):
            pass
    base = slug or re.sub(r"^\d{4}-\d{2}-\d{2}-", "", episode)
    return base.replace("-", " ").title() if base else episode


def list_episodes() -> list[tuple[str, str]]:
    """Return (episode_id, slug) for every scaffolded episode.

    The source of truth is the episodes/ folder (created by episode-scaffold) so
    that drop-in projects with footage but no markdown script still appear. Falls
    back to scanning scripts/ for episodes that have a script but no folder yet.
    """
    ids: set[str] = set()
    episodes_dir = PROJECT_ROOT / "episodes"
    if episodes_dir.exists():
        for d in episodes_dir.iterdir():
            if d.is_dir() and EPISODE_ID_RE.match(d.name):
                ids.add(d.name)
    scripts_dir = PROJECT_ROOT / "scripts"
    if scripts_dir.exists():
        for f in sorted(scripts_dir.glob("*.md")):
            if f.name.endswith(".bak"):
                continue
            # Episode id = the part of the stem before the slug. Try progressively
            # longer prefixes until one matches the configured id pattern.
            parts = f.stem.split("-")
            for i in range(len(parts), 0, -1):
                cand = "-".join(parts[:i])
                if EPISODE_ID_RE.match(cand):
                    ids.add(cand)
                    break
    return [(ep, slug_for(ep)) for ep in sorted(ids)]


def has_recordings(ep_root: Path) -> bool:
    """Recordings live on an external drive per session.json's recordings_dir."""
    session_path = ep_root / "session.json"
    if not session_path.exists():
        return False
    try:
        data = json.loads(session_path.read_text())
    except json.JSONDecodeError:
        return False
    recordings_dir = data.get("recordings_dir")
    if not recordings_dir:
        return False
    take_pattern = data.get("take_pattern") or TAKE_PATTERN
    return folder_has_any(Path(recordings_dir), [take_pattern])


def episode_status(episode: str) -> dict[str, bool]:
    ep_root = PROJECT_ROOT / "episodes" / episode
    txn = ep_root / "transcripts"
    rnd = ep_root / "renders"

    return {
        "Script":      bool(list((PROJECT_ROOT / "scripts").glob(f"{episode}-*.md"))),
        "Scaffolded":  (ep_root / "session.json").exists(),
        "Recorded":    has_recordings(ep_root),
        "Transcribed": folder_has_any(txn, ["*-transcript.json"]),
        "Chopped":     (txn / "cuts.json").exists(),
        "Assembled":   folder_has_any(rnd, ["rough-*.mp4", "refined-*.mp4"]),
        "Refined":     folder_has_any(rnd, ["refined-*.mp4"]),
    }


STAGES = ["Script", "Scaffolded", "Recorded", "Transcribed", "Chopped", "Assembled", "Refined"]


def main() -> int:
    episodes = list_episodes()
    if not episodes:
        print("  (no episodes scaffolded and no scripts found — nothing to status)", file=sys.stderr)
        return 0

    lines = [
        f"# {PROJECT_NAME} — Pipeline Status",
        "",
        "Auto-generated. Run `python .claude/skills/episode-scaffold/scripts/regenerate_status.py` to refresh.",
        "",
        "| Episode | Title | " + " | ".join(STAGES) + " |",
        "|" + "---|" * (len(STAGES) + 2),
    ]

    for ep, slug in episodes:
        title = display_title(ep, slug)
        status = episode_status(ep)
        cells = ["✓" if status[s] else "—" for s in STAGES]
        lines.append(f"| `{ep}` | {title} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "Legend: ✓ = present, — = missing",
        "",
        "Stage definitions:",
        "1. **Script** — `scripts/{ep}-*.md` exists",
        "2. **Scaffolded** — `episodes/{ep}/session.json` exists (run episode-scaffold)",
        "3. **Recorded** — `*-composite.mkv` files in `session.json`'s `recordings_dir`",
        "4. **Transcribed** — Deepgram JSON in `episodes/{ep}/transcripts/` (run episode-transcribe)",
        "5. **Chopped** — `episodes/{ep}/transcripts/cuts.json` (run episode-chop)",
        "6. **Assembled** — `episodes/{ep}/renders/rough-*.mp4` (run episode-render)",
        "7. **Refined** — `episodes/{ep}/renders/refined-*.mp4` (run episode-refine; renames rough → refined on completion)",
    ]

    out = PROJECT_ROOT / "STATUS.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"  ✓ wrote STATUS.md ({len(episodes)} episodes scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
