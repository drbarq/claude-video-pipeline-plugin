"""
Compress a finished episode's refined-{variant}-with-overlays.mp4 → small HEVC
delivery file in the delivery dir (default {variant}-episodes/), labeled
{ep}-{slug}.mp4. Variants and the delivery dir come from pipeline.config.json.

Recipe: hardware decode (videotoolbox) + libx265 software encode CRF 22
+ tag:v hvc1 + audio copy. Rationale in ffmpeg-hwaccel-guide.md (project root).

Usage:
    python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10
    python .claude/skills/episode-compress/scripts/compress_episode.py --all
    python .claude/skills/episode-compress/scripts/compress_episode.py --episode E10 --variant all --crf 20
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import json

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
EPISODES_DIR = PROJECT_ROOT / "episodes"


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
EPISODE_ID_RE = re.compile(CONFIG.get("episode_id_pattern") or r"^([A-Za-z0-9]+-)?E\d{2}$")
DELIVERY_TEMPLATE: str = CONFIG.get("delivery_dir_template") or "{variant}-episodes"


@dataclass
class Job:
    episode: str
    variant: str
    source: Path
    dest: Path

    def label(self) -> str:
        return f"{self.episode} [{self.variant}]"


def fmt_size(n: int) -> str:
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}T"


def fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m}m{s:04.1f}s"


def slug_for(episode: str) -> str | None:
    """Return the slug for an episode's script.

    "" means the script is id-only (scripts/{episode}.md) — a valid case, delivery
    file is named {episode}.mp4. None means no script was found at all.
    """
    if (SCRIPTS_DIR / f"{episode}.md").exists():
        return ""
    prefix = f"{episode}-"
    for md in sorted(SCRIPTS_DIR.glob(f"{episode}-*.md")):
        if md.name.endswith(".bak"):
            continue
        if md.stem.startswith(prefix):
            return md.stem[len(prefix):]
    return None


def find_source(episode: str, variant: str) -> Path | None:
    """Prefer refined-{variant}-with-overlays.mp4, fall back to refined-{variant}.mp4."""
    rnd_dir = EPISODES_DIR / episode / "renders"
    for name in (
        f"refined-{variant}-with-overlays.mp4",
        f"refined-{variant}.mp4",
    ):
        p = rnd_dir / name
        if p.exists():
            return p
    return None


def discover_all(variants: list[str]) -> list[tuple[str, str, Path]]:
    """Return [(episode, variant, source_path), ...] for everything renderable."""
    out: list[tuple[str, str, Path]] = []
    if not EPISODES_DIR.exists():
        return out
    for ep_dir in sorted(EPISODES_DIR.iterdir()):
        if not ep_dir.is_dir() or not EPISODE_ID_RE.match(ep_dir.name):
            continue
        for v in variants:
            src = find_source(ep_dir.name, v)
            if src:
                out.append((ep_dir.name, v, src))
    return out


def build_jobs(
    episodes: list[str],
    variants: list[str],
    output_root: Path | None,
) -> list[Job]:
    jobs: list[Job] = []
    for ep in episodes:
        slug = slug_for(ep)
        if slug is None:
            print(f"!! {ep}: no script found in scripts/, skipping", file=sys.stderr)
            continue
        for v in variants:
            src = find_source(ep, v)
            if not src:
                print(f"!! {ep} [{v}]: no refined source in episodes/{ep}/renders/, skipping",
                      file=sys.stderr)
                continue
            out_dir = output_root or (PROJECT_ROOT / DELIVERY_TEMPLATE.format(variant=v))
            out_dir.mkdir(parents=True, exist_ok=True)
            # id-only episodes (empty slug) → {episode}.mp4, else {episode}-{slug}.mp4
            dest_name = f"{ep}-{slug}.mp4" if slug else f"{ep}.mp4"
            jobs.append(Job(
                episode=ep,
                variant=v,
                source=src,
                dest=out_dir / dest_name,
            ))
    return jobs


def run_one(
    job: Job,
    crf: int,
    preset: str,
    threads: int,
    use_hwaccel: bool,
) -> tuple[Job, int, int, float, int]:
    """Returns (job, before_bytes, after_bytes, elapsed_seconds, returncode)."""
    before = job.source.stat().st_size
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if use_hwaccel:
        cmd += ["-hwaccel", "videotoolbox"]
    cmd += [
        "-i", str(job.source),
        "-c:v", "libx265",
        "-crf", str(crf),
        "-preset", preset,
        "-threads", str(threads),
        "-tag:v", "hvc1",
        "-c:a", "copy",
        str(job.dest),
    ]
    t0 = time.time()
    rc = subprocess.call(cmd)
    elapsed = time.time() - t0
    after = job.dest.stat().st_size if job.dest.exists() else 0
    return job, before, after, elapsed, rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--episode", help="Episode id like 101-E10")
    g.add_argument("--all", action="store_true",
                   help="Compress every episode with a refined render")
    ap.add_argument("--variant", choices=(*VARIANTS, "all"),
                    default=VARIANTS[0])
    ap.add_argument("--crf", type=int, default=22,
                    help="libx265 CRF (lower = higher quality + bigger files). Default 22.")
    ap.add_argument("--preset", default="medium",
                    help="libx265 preset. Default medium.")
    ap.add_argument("--parallel", type=int, default=2,
                    help="Concurrent ffmpeg jobs. Default 2 (M4 Max sweet spot).")
    ap.add_argument("--threads", type=int, default=6,
                    help="ffmpeg -threads per job. Default 6.")
    ap.add_argument("--output-dir", type=Path,
                    help=f"Override output directory. Default: {DELIVERY_TEMPLATE} "
                         "at project root (per configured variant).")
    ap.add_argument("--no-hwaccel", action="store_true",
                    help="Skip -hwaccel videotoolbox (non-Mac, or debugging).")
    args = ap.parse_args()

    variants = list(VARIANTS) if args.variant == "all" else [args.variant]

    if args.all:
        episodes = sorted({ep for ep, _, _ in discover_all(variants)})
        if not episodes:
            print("No episodes found with a refined render.", file=sys.stderr)
            return 1
    else:
        episodes = [args.episode]

    jobs = build_jobs(episodes, variants, args.output_dir)
    if not jobs:
        print("Nothing to do.", file=sys.stderr)
        return 1

    print(f"Compressing {len(jobs)} file(s) — CRF {args.crf}, preset {args.preset}, "
          f"{args.parallel} parallel × {args.threads} threads each\n")

    total_before = 0
    total_after = 0
    t0 = time.time()

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        futures = {
            pool.submit(
                run_one, j, args.crf, args.preset, args.threads,
                not args.no_hwaccel,
            ): j for j in jobs
        }
        for fut in as_completed(futures):
            job, before, after, elapsed, rc = fut.result()
            if rc != 0:
                print(f"  FAIL: {job.label()}  (ffmpeg exit {rc})")
                continue
            pct = 100 * (1 - after / before) if before else 0
            total_before += before
            total_after += after
            print(f"  {job.label():<30}  {fmt_size(before)} -> {fmt_size(after)}  "
                  f"({pct:.0f}% smaller, {fmt_duration(elapsed)})")
            print(f"      -> {job.dest}")

    total_elapsed = time.time() - t0
    if total_before:
        pct = 100 * (1 - total_after / total_before)
        print(f"\nTotal: {fmt_size(total_before)} -> {fmt_size(total_after)}  "
              f"({pct:.0f}% smaller) in {fmt_duration(total_elapsed)}")
    print("Originals in episodes/{ep}/renders/ are untouched.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
