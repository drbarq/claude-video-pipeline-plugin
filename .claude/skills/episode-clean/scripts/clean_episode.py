"""
Reclaim disk from an episode by deleting regenerable intermediates, keeping the
source-of-truth (configs + transcripts) and the final deliverable.

Every stage of the pipeline leaves intermediates behind (per-segment cuts, rough
cuts, ProRes overlay masters, extracted audio, preview clips, staged assets).
None of it is needed once the final render exists — it all rebuilds from
cuts.json / animations-*.json / theme-*.json + the raw footage.

Default keeps everything that is expensive or authored:
  - session.json, cuts.json/md, animations-{v}.json, theme-{v}.json   (authored)
  - transcripts/{ep}-transcript.json/.txt + clips                      (Deepgram $)
  - renders/refined-{v}.mp4                                            (approved cut)
  - renders/refined-{v}-with-overlays.mp4                              (final)
  - assets/{ep}/                                                       (your media)

Default removes (regenerable):
  - renders/segments/, rough-{v}.mp4, *.concat-list.txt
  - renders/overlay-master-{v}.mov, refined-{v}-extracted.m4a
  - renders/preview-clips-{v}/, renders/refined-{v}-transcript*
  - transcripts/chop-review/
  - remotion/public/<files matching assets/{ep}/>      (staged copies)
  - {recordings_dir}/*-audio.m4a                        (transcribe scratch)

--deep also removes renders/refined-{v}.mp4 (the pre-overlay cut), leaving only
the final + the configs needed to rebuild everything.

Usage:
    python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01 --dry-run
    python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01
    python .claude/skills/episode-clean/scripts/clean_episode.py --episode E01 --deep
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def load_config() -> dict:
    p = PROJECT_ROOT / "pipeline.config.json"
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


CONFIG = load_config()
VARIANTS: list[str] = CONFIG.get("variants") or ["main"]


def fmt_size(n: int) -> str:
    f = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if f < 1024 or unit == "GB":
            return f"{f:.1f} {unit}"
        f /= 1024
    return f"{f:.1f} GB"


def path_size(p: Path) -> int:
    if p.is_file() or p.is_symlink():
        try:
            return p.stat(follow_symlinks=False).st_size
        except OSError:
            return 0
    total = 0
    for child in p.rglob("*"):
        if child.is_file():
            try:
                total += child.stat(follow_symlinks=False).st_size
            except OSError:
                pass
    return total


def session(episode: str) -> dict:
    p = PROJECT_ROOT / "episodes" / episode / "session.json"
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def collect_targets(episode: str, deep: bool) -> list[Path]:
    """Build the list of regenerable paths to remove for this episode."""
    ep_root = PROJECT_ROOT / "episodes" / episode
    renders = ep_root / "renders"
    transcripts = ep_root / "transcripts"
    targets: list[Path] = []

    def add(p: Path) -> None:
        if p.exists() or p.is_symlink():
            targets.append(p)

    add(renders / "segments")
    add(transcripts / "chop-review")
    for v in VARIANTS:
        add(renders / f"rough-{v}.mp4")
        add(renders / f"overlay-master-{v}.mov")
        add(renders / f"refined-{v}-extracted.m4a")
        add(renders / f"preview-clips-{v}")
        # visualize's re-transcribe of the cut (regenerable, costs Deepgram on rebuild)
        for suffix in ("transcript.json", "transcript.txt", "transcript-clips.txt"):
            add(renders / f"refined-{v}-{suffix}")
        if deep:
            add(renders / f"refined-{v}.mp4")  # pre-overlay cut; final is *-with-overlays
    for f in renders.glob("*.concat-list.txt"):
        add(f)

    # Staged copies of this episode's assets in the Remotion package public dir.
    assets_dir = PROJECT_ROOT / "assets" / episode
    if assets_dir.is_dir():
        public = PROJECT_ROOT / "remotion" / "public"
        for a in assets_dir.iterdir():
            staged = public / a.name
            if staged.exists() or staged.is_symlink():
                targets.append(staged)

    # Transcribe scratch audio next to the raw footage (external drive).
    rec_dir = session(episode).get("recordings_dir")
    if rec_dir:
        rd = Path(rec_dir)
        if rd.is_dir():
            for m in rd.glob("*-audio.m4a"):
                targets.append(m)

    # De-dup while preserving order.
    seen, out = set(), []
    for t in targets:
        key = str(t)
        if key not in seen:
            seen.add(key)
            out.append(t)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Delete regenerable episode intermediates")
    ap.add_argument("--episode", required=True, help="Episode id, e.g. E01")
    ap.add_argument("--deep", action="store_true",
                    help="Also remove the pre-overlay refined-{v}.mp4 cut")
    ap.add_argument("--dry-run", action="store_true",
                    help="Show what would be removed; delete nothing")
    args = ap.parse_args()

    ep_root = PROJECT_ROOT / "episodes" / args.episode
    if not ep_root.exists():
        print(f"✗ no episode at {ep_root}", file=sys.stderr)
        return 1

    targets = collect_targets(args.episode, args.deep)
    if not targets:
        print(f"✓ {args.episode}: nothing to clean — already tidy.")
        return 0

    total = 0
    mode = "WOULD REMOVE" if args.dry_run else "removing"
    print(f"\n  {args.episode} cleanup{' (dry run)' if args.dry_run else ''}:\n")
    for t in targets:
        sz = path_size(t)
        total += sz
        kind = "dir " if t.is_dir() and not t.is_symlink() else "file"
        rel = t.relative_to(PROJECT_ROOT) if PROJECT_ROOT in t.parents else t
        print(f"    {mode:<11} [{kind}] {rel}  ({fmt_size(sz)})")
        if not args.dry_run:
            try:
                if t.is_dir() and not t.is_symlink():
                    shutil.rmtree(t)
                else:
                    t.unlink()
            except OSError as e:
                print(f"      ⚠  failed: {e}", file=sys.stderr)

    print()
    verb = "reclaimable" if args.dry_run else "reclaimed"
    print(f"  {verb}: {fmt_size(total)} across {len(targets)} item(s)")
    if args.dry_run:
        print(f"  run without --dry-run to delete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
