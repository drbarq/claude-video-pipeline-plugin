"""
Render an episode from cuts.json — cut each keeper segment with FFmpeg,
concat per configured variant (see pipeline.config.json "variants").

Outputs (one rough-{variant}.mp4 per configured variant):
  episodes/{episode}/renders/rough-{variant}.mp4
  episodes/{episode}/renders/segments/*.mp4  (intermediate per-segment cuts, kept)

For a single-variant project (the default, variants: ["main"]) this is just
episodes/{episode}/renders/rough-main.mp4.

Usage:
    python .claude/skills/episode-render/scripts/render_episode.py --episode E01
    python .claude/skills/episode-render/scripts/render_episode.py --episode E01 --variant main
    python .claude/skills/episode-render/scripts/render_episode.py --episode E01 --scale 1080p
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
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
RENDER_CFG: dict = CONFIG.get("render") or {}


# ── Helpers ───────────────────────────────────────────────────────────────────

def fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m}m {s:.1f}s"


def variant_of(section_id: str | None) -> str | None:
    """Infer which variant a section_id belongs to, against the configured variants.

    A section_id whose hyphen/underscore tokens contain a configured variant name is
    variant-locked to that variant (e.g. with variants ["alpha","beta"]:
    'intro-alpha' → 'alpha', 'outro-beta' → 'beta'). A section_id with no
    variant token (e.g. 'body') is universal and returns None — it is
    included in every variant's render. Projects with a single variant never lock
    sections, so everything is universal and lands in the one output.
    """
    if not section_id:
        return None
    tokens = section_id.lower().replace("_", "-").split("-")
    for v in VARIANTS:
        if v.lower() in tokens:
            return v
    return None


def check_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        print("✗ ffmpeg not found on PATH. Install with: brew install ffmpeg", file=sys.stderr)
        sys.exit(1)


def run_ffmpeg(cmd: list[str], label: str) -> None:
    """Run ffmpeg, surface errors clearly."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"\n✗ ffmpeg failed during {label}:", file=sys.stderr)
        print(f"  Command: {' '.join(cmd)}", file=sys.stderr)
        # Last few lines of stderr usually have the real error
        tail = "\n".join(result.stderr.splitlines()[-12:])
        print(f"  Stderr (tail):\n{tail}", file=sys.stderr)
        sys.exit(1)


# ── Cutting and concat ───────────────────────────────────────────────────────

def build_vfilter(scale: str | None) -> list[str]:
    """Build the -vf chain from pipeline.config.json render.{resolution,crop}.

    When `render.crop` is set (e.g. "center"), the source is cropped to the
    config resolution's aspect ratio (centered) and scaled to that resolution —
    this is how a 16:9 source becomes a 9:16 vertical cut without letterboxing,
    assuming the subject is framed center. `--scale 1080p/720p` becomes a preview
    downscale: N is the SHORT side, the config aspect is preserved (so portrait
    1080x1920 → 720x1280 at `--scale 720p`).

    With no `render.crop`, behaviour is the legacy downscale: `--scale 1080p` →
    `scale=-2:1080`, preserving the native source aspect.
    """
    res = RENDER_CFG.get("resolution") or {}
    w, h = res.get("width"), res.get("height")
    crop_mode = RENDER_CFG.get("crop")

    if crop_mode == "center" and w and h:
        ow, oh = int(w), int(h)
        if scale in ("1080p", "720p"):
            short = int(scale[:-1])
            if w <= h:                       # portrait → short side is width
                ow, oh = short, round(short * h / w)
            else:                            # landscape → short side is height
                oh, ow = short, round(short * w / h)
            ow -= ow % 2
            oh -= oh % 2
        # Centered crop to the w:h aspect, then scale to the target dims.
        crop = f"crop='min(iw,ih*{w}/{h})':'min(ih,iw*{h}/{w})'"
        return [crop, f"scale={ow}:{oh}", "setsar=1"]
    elif crop_mode and crop_mode != "center":
        raise ValueError(f"unsupported render.crop {crop_mode!r} (only 'center' is implemented)")

    # Legacy: optional preview downscale, native aspect preserved.
    if scale == "1080p":
        return ["scale=-2:1080"]
    if scale == "720p":
        return ["scale=-2:720"]
    return []


def cut_segment(
    source: Path,
    in_time: float,
    out_time: float,
    out_file: Path,
    preset: str,
    crf: int,
    scale: str | None,
    codec: str = "hevc_videotoolbox",
    video_bitrate: str | None = None,
) -> None:
    """Cut [in_time, out_time] from source to out_file with FFmpeg re-encode.

    Re-encoding (vs. stream-copy) is slower but reliable: arbitrary in/out times
    don't need keyframe alignment, and downstream concat doesn't see broken GOPs.

    Default codec is `hevc_videotoolbox` — Apple Silicon Media Engine hardware
    encoder. Pass codec='libx264' to fall back to software encoding (slower, but
    accepts -preset/-crf the way the old pipeline did).

    Hardware decode (`-hwaccel videotoolbox`) is always on — even for the
    libx264 fallback path it offloads the H.264/HEVC decode of the source MKV
    to the Media Engine, which is a free win on Apple Silicon.

    Audio is re-encoded to a consistent AAC config so concat-copy works, but NO
    loudness normalization is applied here — per-segment loudnorm produces
    audible level drift at concat seams because single-pass loudnorm adapts to
    each short window independently. Normalization happens once over the full
    output in concat_segments().
    """
    vfilter = build_vfilter(scale)

    # Seek AFTER -i for frame-accurate cut + CFR-clean segment timing.
    # Fast-seek (-ss before -i) lands on the nearest keyframe and inherits the
    # source's VFR-ish boundary timing, which causes PTS drift at concat seams.
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats",
        "-hwaccel", "videotoolbox",
        "-i", str(source),
        "-ss", f"{in_time:.3f}",
        "-to", f"{out_time:.3f}",
    ]
    if vfilter:
        cmd += ["-vf", ",".join(vfilter)]

    if codec == "hevc_videotoolbox":
        # Bitrate-targeted; HEVC VideoToolbox doesn't honor -crf or -preset.
        # Defaults sized for intermediate (not final) quality at each resolution.
        bitrate = video_bitrate or {
            "1080p": "18M",
            "720p": "8M",
        }.get(scale or "", "40M")
        cmd += [
            "-c:v", "hevc_videotoolbox",
            "-b:v", bitrate,
            "-tag:v", "hvc1",          # required for QuickTime/Safari HEVC playback
            "-pix_fmt", "nv12",        # Media Engine's native 8-bit format
        ]
    elif codec == "libx264":
        cmd += [
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-pix_fmt", "yuv420p",     # broad-compat playback
        ]
    else:
        raise ValueError(f"unknown codec {codec!r} (expected hevc_videotoolbox or libx264)")

    cmd += [
        "-r", "24000/1001",            # force exact 23.976 fps (project source rate)
        "-fps_mode", "cfr",            # constant frame rate → clean concat boundaries
        "-video_track_timescale", "24000",
        "-c:a", "aac", "-b:a", "192k",
        "-ar", "48000",                # consistent across segments for clean concat
        "-ac", "2",
        "-movflags", "+faststart",
        "-y", str(out_file),
    ]
    run_ffmpeg(cmd, f"cutting {source.name}")


def concat_segments(segments: list[Path], out_file: Path, normalize_audio: bool) -> None:
    """Concat already-cut MP4 segments. Video is stream-copied; audio is
    optionally re-encoded with a single loudnorm pass over the full concat.

    Normalizing once on the joined output (rather than per-segment) means
    short and long segments end up at the same target loudness instead of
    drifting independently — fixes the audible level-jumps at section seams.
    """
    list_path = out_file.with_suffix(".concat-list.txt")
    list_path.write_text("\n".join(f"file '{s.resolve()}'" for s in segments) + "\n")
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats",
        "-f", "concat", "-safe", "0",
        "-i", str(list_path),
        "-c:v", "copy",
    ]
    if normalize_audio:
        # Single-pass loudnorm on the FULL concatenated audio. -16 LUFS
        # spoken-word target, -1.5 dBTP ceiling, 11 LU loudness range.
        cmd += [
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        ]
    else:
        cmd += ["-c:a", "copy"]
    cmd += ["-movflags", "+faststart", "-y", str(out_file)]
    try:
        run_ffmpeg(cmd, "concat")
    finally:
        list_path.unlink(missing_ok=True)


# ── Render one variant ───────────────────────────────────────────────────────

def render_variant(
    episode: str,
    cuts: dict,
    variant: str,
    out_dir: Path,
    segments_dir: Path,
    preset: str,
    crf: int,
    scale: str | None,
    normalize_audio: bool,
    codec: str = "hevc_videotoolbox",
    video_bitrate: str | None = None,
) -> Path | None:
    """Cut + concat segments for a single audience variant. Returns output path."""
    print(f"\n══ Rendering {variant} variant ══")

    selected: list[dict] = []
    for k in cuts.get("keepers", []):
        v = variant_of(k.get("section_id"))
        if v == variant or v is None:
            if k.get("source") is None:
                print(f"  ⚠  section {k.get('section_id')} has no source (not filmed) — skipping")
                continue
            selected.append(k)

    if not selected:
        print(f"  ✗ no segments to render for {variant}")
        return None

    # Cut each selected segment (or sub-cut) into its own MP4 file.
    seg_paths: list[Path] = []
    total_dur = 0.0
    for i, k in enumerate(selected):
        sid = k.get("section_id") or f"segment-{i+1}"
        # If the keeper has sub_cuts (silence-trimmed pieces), render each one
        # as its own file. Otherwise fall back to the single in/out range.
        sub_cuts = k.get("sub_cuts") or [{
            "in_time_seconds": float(k["in_time_seconds"]),
            "out_time_seconds": float(k["out_time_seconds"]),
        }]

        for j, sc in enumerate(sub_cuts):
            sc_in = float(sc["in_time_seconds"])
            sc_out = float(sc["out_time_seconds"])
            sc_dur = sc_out - sc_in
            if sc_dur <= 0.05:
                continue

            suffix = f"-p{j}" if len(sub_cuts) > 1 else ""
            seg_path = segments_dir / f"{i:02d}-{variant}-{sid}{suffix}.mp4"
            if seg_path.exists():
                print(f"  ✓ segment exists: {seg_path.name}  (delete to re-cut)")
            else:
                t0 = time.time()
                cut_segment(
                    Path(k["source"]),
                    sc_in, sc_out,
                    seg_path,
                    preset=preset, crf=crf, scale=scale,
                    codec=codec, video_bitrate=video_bitrate,
                )
                elapsed = time.time() - t0
                print(f"  ✓ cut {sid}{suffix}  ({fmt_duration(sc_dur)}, took {elapsed:.1f}s)")
            seg_paths.append(seg_path)
            total_dur += sc_dur

    out_path = out_dir / f"rough-{variant}.mp4"
    t0 = time.time()
    concat_segments(seg_paths, out_path, normalize_audio=normalize_audio)
    elapsed = time.time() - t0
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"\n  ✓ concat → {out_path.name}  ({fmt_duration(total_dur)}, {size_mb:.1f} MB, took {elapsed:.1f}s)")
    return out_path


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Render an episode from its cut list")
    ap.add_argument("--episode", required=True, help="Episode ID, e.g. E01")
    ap.add_argument("--variant", choices=[*VARIANTS, "all"], default="all",
                    help=f"Which variant(s) to render. Configured variants: {VARIANTS}. "
                         "Default 'all' renders every configured variant.")
    ap.add_argument("--codec", choices=["hevc_videotoolbox", "libx264"],
                    default=(RENDER_CFG.get("default_codec") or "hevc_videotoolbox"),
                    help="Video codec for per-segment cuts. Default comes from "
                         "pipeline.config.json render.default_codec (falls back to "
                         "hevc_videotoolbox — Apple Silicon hardware encode). On non-Mac "
                         "(e.g. a Linux cloud box) set default_codec to 'libx264', which "
                         "is the portable software path.")
    ap.add_argument("--video-bitrate", default=None,
                    help="Override video bitrate for hevc_videotoolbox (e.g. '20M'). "
                         "Default: 40M native / 18M 1080p / 8M 720p. Ignored for libx264.")
    ap.add_argument("--preset", default="fast",
                    help="libx264 preset (only used when --codec libx264): "
                         "ultrafast/superfast/veryfast/faster/fast/medium/slow (default: fast)")
    ap.add_argument("--crf", type=int, default=20,
                    help="libx264 CRF (only used when --codec libx264): "
                         "lower = higher quality, larger file (default 20)")
    ap.add_argument("--scale", choices=["1080p", "720p"], default=None,
                    help="Downscale the output for faster rendering / preview (default: native)")
    ap.add_argument("--no-normalize", action="store_true",
                    help="Skip audio loudness normalization (default: on, EBU R128 -16 LUFS)")
    args = ap.parse_args()

    check_ffmpeg()

    cuts_path = PROJECT_ROOT / "episodes" / args.episode / "transcripts" / "cuts.json"
    if not cuts_path.exists():
        print(f"✗ no cuts.json — run episode-chop first.\n  Expected: {cuts_path}", file=sys.stderr)
        return 1
    cuts = json.loads(cuts_path.read_text())

    out_dir = PROJECT_ROOT / "episodes" / args.episode / "renders"
    segments_dir = out_dir / "segments"
    segments_dir.mkdir(parents=True, exist_ok=True)

    variants = list(VARIANTS) if args.variant == "all" else [args.variant]
    outputs: list[Path] = []
    for v in variants:
        out_path = render_variant(
            args.episode, cuts, v,
            out_dir=out_dir,
            segments_dir=segments_dir,
            preset=args.preset,
            crf=args.crf,
            scale=args.scale,
            normalize_audio=not args.no_normalize,
            codec=args.codec,
            video_bitrate=args.video_bitrate,
        )
        if out_path:
            outputs.append(out_path)

    # Refresh status if regen script exists
    regen = PROJECT_ROOT / ".claude" / "skills" / "episode-scaffold" / "scripts" / "regenerate_status.py"
    if regen.exists():
        subprocess.run([sys.executable, str(regen)], cwd=PROJECT_ROOT, capture_output=True)

    print()
    print(f"Rendered {args.episode}:")
    for o in outputs:
        print(f"  • {o.relative_to(PROJECT_ROOT)}")
    if outputs:
        print()
        print("QA suggestion: spot-check the cuts at section boundaries — that's")
        print("where re-encode artifacts or wrong in/out times would show up.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
