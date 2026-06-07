"""
Add Remotion overlays to a refined episode video.

Steps:
  1. transcribe — Deepgram on refined-{variant}.mp4 → episodes/{ep}/renders/refined-*-transcript.*
  2. preview    — Render each animation as a short standalone mp4 over its source
                  segment so the author can review each one fast (~30s per clip)
                  instead of waiting for the full master (~10min). Outputs to
                  episodes/{ep}/renders/preview-clips-{variant}/.
  3. render     — npx remotion render EpisodeOverlays (config from animations-{variant}.json)
  4. composite  — ffmpeg overlay master.mov onto refined-{variant}.mp4

Recommended iteration flow:
    transcribe → author animations.json → preview → (edit + re-preview as needed)
                                                  → render → composite

Usage:
    python visualize_episode.py --episode E05 --variant main --step transcribe
    python visualize_episode.py --episode E05 --variant main --step preview
    python visualize_episode.py --episode E05 --variant main --step render
    python visualize_episode.py --episode E05 --variant main --step composite
    python visualize_episode.py --episode E05 --variant main --step all
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("Missing 'requests'. Install:  pip install requests --break-system-packages", file=sys.stderr)
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
REMOTION_DIR = PROJECT_ROOT / "remotion"
TRANSCRIBE_SKILL = PROJECT_ROOT / ".claude" / "skills" / "episode-transcribe"
KEYTERMS_FILE = TRANSCRIBE_SKILL / "references" / "keyterms.md"
DEEPGRAM_API_URL = "https://api.deepgram.com/v1/listen"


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


# ── Helpers ─────────────────────────────────────────────────────────────────

def load_dotenv(env_path: Path) -> dict:
    out = {}
    if not env_path.exists():
        return out
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def load_keyterms() -> list[str]:
    if not KEYTERMS_FILE.exists():
        return []
    text = KEYTERMS_FILE.read_text()
    m = re.search(r"KEYTERMS\s*=\s*\[(.+?)\]", text, re.DOTALL)
    if not m:
        return []
    terms = []
    for line in m.group(1).splitlines():
        line = line.split("#", 1)[0].strip().rstrip(",").strip()
        if (line.startswith('"') and line.endswith('"')) or (
            line.startswith("'") and line.endswith("'")
        ):
            terms.append(line[1:-1])
    return terms


def fmt_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def refined_path(episode: str, variant: str) -> Path:
    return PROJECT_ROOT / "episodes" / episode / "renders" / f"refined-{variant}.mp4"


def renders_dir(episode: str) -> Path:
    d = PROJECT_ROOT / "episodes" / episode / "renders"
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_resolution() -> dict:
    """Remotion canvas resolution from pipeline.config.json render.resolution.
    Defaults to portrait 1080x1920 if unset. Always returns {width, height} ints."""
    res = (CONFIG.get("render") or {}).get("resolution") or {}
    try:
        w = int(res.get("width", 1080))
        h = int(res.get("height", 1920))
    except (TypeError, ValueError):
        w, h = 1080, 1920
    return {"width": w, "height": h}


def load_theme_props(episode: str, variant: str) -> dict:
    """Load episodes/{ep}/renders/theme-{variant}.json if present and merge its
    theme key through to Remotion props. The file is either {"themeId": "..."} or
    {"theme": {...}}; pass whichever key exists as-is. Absent → {} (engineer default)."""
    p = renders_dir(episode) / f"theme-{variant}.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
    out = {}
    if isinstance(data, dict):
        if "theme" in data:
            out["theme"] = data["theme"]
        if "themeId" in data:
            out["themeId"] = data["themeId"]
    return out


def transcript_paths(episode: str, variant: str) -> dict:
    d = renders_dir(episode)
    return {
        "json": d / f"refined-{variant}-transcript.json",
        "txt": d / f"refined-{variant}-transcript.txt",
        "clips": d / f"refined-{variant}-transcript-clips.txt",
        "audio": d / f"refined-{variant}-extracted.m4a",
    }


def animations_path(episode: str, variant: str) -> Path:
    return renders_dir(episode) / f"animations-{variant}.json"


def overlay_master_path(episode: str, variant: str) -> Path:
    return renders_dir(episode) / f"overlay-master-{variant}.mov"


def final_output_path(episode: str, variant: str) -> Path:
    return renders_dir(episode) / f"refined-{variant}-with-overlays.mp4"


def preview_dir(episode: str, variant: str) -> Path:
    d = renders_dir(episode) / f"preview-clips-{variant}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def hardlink_source(src: Path, dest: Path) -> None:
    """Replace dest with a hardlink to src. Required because Remotion's
    public/ folder doesn't follow symlinks during bundling."""
    if dest.exists() or dest.is_symlink():
        dest.unlink()
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dest)
    except OSError:
        # Cross-device link not permitted — fall back to copy
        shutil.copy2(src, dest)


def _probe_duration(p: Path) -> float | None:
    """Return media duration in seconds via ffprobe, or None on failure."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(p)],
            capture_output=True, text=True,
        )
        if r.returncode == 0 and r.stdout.strip():
            return float(r.stdout.strip())
    except Exception:
        pass
    return None


def _stage_asset_files(episode: str, config: dict, public_dir: Path) -> None:
    """Copy any image/video assets referenced by config sections from
    assets/{episode}/ into Remotion's public/ folder so staticFile() resolves.
    For floating_video entries, also auto-fill source_duration_seconds via
    ffprobe so the hold-then-play-then-hold pacing knows when to switch."""
    refs = []
    fi = config.get("floating_image")
    if fi and fi.get("src"):
        refs.append(fi["src"])
    for fi in config.get("floating_images", []) or []:
        if fi.get("src"):
            refs.append(fi["src"])

    video_entries = []
    fv = config.get("floating_video")
    if fv and fv.get("src"):
        refs.append(fv["src"])
        video_entries.append(fv)
    for fv in config.get("floating_videos", []) or []:
        if fv.get("src"):
            refs.append(fv["src"])
            video_entries.append(fv)

    for rel in refs:
        src = PROJECT_ROOT / "assets" / episode / rel
        if not src.exists():
            print(f"  ⚠ floating asset not found: {src}", file=sys.stderr)
            continue
        hardlink_source(src, public_dir / rel)

    for entry in video_entries:
        if entry.get("source_duration_seconds"):
            continue
        src = PROJECT_ROOT / "assets" / episode / entry["src"]
        if not src.exists():
            continue
        dur = _probe_duration(src)
        if dur:
            entry["source_duration_seconds"] = round(dur, 3)


# ── Step: transcribe ──────────────────────────────────────────────────────────

def extract_audio(video_path: Path, out_path: Path) -> Path:
    if out_path.exists() and out_path.stat().st_size > 0:
        print(f"  ✓ audio already extracted: {out_path.name}")
        return out_path
    print(f"  → extracting audio from {video_path.name}")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
           "-vn", "-acodec", "copy", "-y", str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
               "-vn", "-acodec", "aac", "-b:a", "192k", "-y", str(out_path)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  ✗ ffmpeg: {r.stderr[:300]}", file=sys.stderr)
            sys.exit(1)
    print(f"  ✓ wrote {out_path.name}")
    return out_path


def deepgram_transcribe(audio_path: Path, api_key: str, keyterms: list[str]) -> dict:
    params = {
        "model": "nova-3",
        "diarize": "false",
        "utterances": "true",
        "punctuate": "true",
        "smart_format": "true",
        "paragraphs": "true",
    }
    keyterm_qs = "&".join(f"keyterm={requests.utils.quote(k)}" for k in keyterms)
    url = f"{DEEPGRAM_API_URL}?{requests.compat.urlencode(params)}"
    if keyterm_qs:
        url += "&" + keyterm_qs
    headers = {"Authorization": f"Token {api_key}", "Content-Type": "audio/m4a"}
    print(f"  → Deepgram Nova-3 ({audio_path.stat().st_size / 1024 / 1024:.1f} MB)")
    start = time.time()
    with open(audio_path, "rb") as f:
        r = requests.post(url, headers=headers, data=f, timeout=600)
    print(f"  HTTP {r.status_code} ({time.time() - start:.1f}s)")
    if r.status_code != 200:
        print(f"  ✗ Deepgram: {r.text[:400]}", file=sys.stderr)
        sys.exit(1)
    return r.json()


def write_transcript_outputs(data: dict, paths: dict) -> None:
    paths["json"].write_text(json.dumps(data, indent=2))
    utts = data.get("results", {}).get("utterances", [])
    txt_lines, clip_lines = [], []
    for u in utts:
        t = u.get("transcript", "").strip()
        if not t:
            continue
        txt_lines.append(f"[{fmt_ts(u['start'])}] {t}")
        txt_lines.append("")
        dur = int(u["end"] - u["start"])
        clip_lines.append(f"[{fmt_ts(u['start'])} → {fmt_ts(u['end'])}] ({dur}s) {t}")
        clip_lines.append("")
    paths["txt"].write_text("\n".join(txt_lines))
    paths["clips"].write_text("\n".join(clip_lines))
    for k in ("json", "txt", "clips"):
        print(f"  ✓ {paths[k].relative_to(PROJECT_ROOT)}")


def step_transcribe(episode: str, variant: str) -> int:
    src = refined_path(episode, variant)
    if not src.exists():
        print(f"✗ refined video not found: {src}", file=sys.stderr)
        return 1
    env = load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.environ.get("DEEPGRAM_API_KEY") or env.get("DEEPGRAM_API_KEY")
    if not api_key:
        print("✗ no DEEPGRAM_API_KEY in env or .env", file=sys.stderr)
        return 1
    paths = transcript_paths(episode, variant)
    audio = extract_audio(src, paths["audio"])
    if all(paths[k].exists() and paths[k].stat().st_size > 0 for k in ("json", "txt", "clips")):
        print(f"  ✓ transcript already exists — skipping Deepgram call")
    else:
        data = deepgram_transcribe(audio, api_key, load_keyterms())
        write_transcript_outputs(data, paths)
    print()
    print(f"Transcribe done for {episode} ({variant}).")
    a_path = animations_path(episode, variant)
    if a_path.exists():
        print(f"  ✓ {a_path.relative_to(PROJECT_ROOT)} exists — ready for --step render")
    else:
        print(f"  → Next: author {a_path.relative_to(PROJECT_ROOT)} (see")
        print(f"    .claude/skills/episode-visualize/references/subagent-recipe.md)")
        print(f"    then run --step render.")
    return 0


# ── Step: render ──────────────────────────────────────────────────────────────

def step_render(episode: str, variant: str) -> int:
    a_path = animations_path(episode, variant)
    if not a_path.exists():
        print(f"✗ animations config not found: {a_path}", file=sys.stderr)
        print(f"   Author it first — see the subagent recipe in references/.", file=sys.stderr)
        return 1
    try:
        config = json.loads(a_path.read_text())
    except json.JSONDecodeError as e:
        print(f"✗ animations.json is not valid JSON: {e}", file=sys.stderr)
        return 1

    # Hardlink the source mp4 into public/ so OffthreadVideo can find it
    src = refined_path(episode, variant)
    if not src.exists():
        print(f"✗ refined source not found: {src}", file=sys.stderr)
        return 1
    public_dir = REMOTION_DIR / "public"
    public_dir.mkdir(parents=True, exist_ok=True)
    # Components read the staged source by the variant-agnostic name "source.mp4".
    hardlink_source(src, public_dir / "source.mp4")

    # Hardlink any episode assets referenced by floating_image into public/
    _stage_asset_files(episode, config, public_dir)

    out_path = overlay_master_path(episode, variant)
    props_json = json.dumps({
        "config": config,
        "resolution": render_resolution(),
        **load_theme_props(episode, variant),
    })
    cmd = [
        "npx", "remotion", "render",
        "EpisodeOverlays",
        str(out_path),
        "--codec", "prores",
        "--pixel-format", "yuva444p10le",
        "--prores-profile", "4444",
        "--concurrency", "4",
        "--timeout", "60000",
        "--props", props_json,
        "--overwrite",
    ]
    print(f"  → render EpisodeOverlays ({config.get('duration_seconds', '?')}s, {config.get('fps', 30)}fps)")
    r = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ✗ Remotion render failed:", file=sys.stderr)
        print(r.stderr[-2000:], file=sys.stderr)
        return 1
    size_gb = out_path.stat().st_size / 1024 / 1024 / 1024
    print(f"  ✓ {out_path.relative_to(PROJECT_ROOT)} ({size_gb:.1f} GB)")
    return 0


# ── Step: preview (per-animation short clips) ───────────────────────────────

def _build_section_configs(config: dict) -> list[dict]:
    """For each animation section, build a minimal episode config that contains
    just that one section. Each minimal config renders as its own short clip
    in a ~5-15s window so the author can review one animation at a time."""
    out: list[dict] = []
    fps = int(config.get("fps", 30))
    base = {
        "episode": config.get("episode", "preview"),
        "variant": config.get("variant", DEFAULT_VARIANT),
        "fps": fps,
    }

    if config.get("title"):
        t = dict(config["title"])
        dur = float(t.get("duration", 14))
        out.append({
            "name": "01-title",
            "source_start": float(t.get("start", 0)),
            "config": {**base, "duration_seconds": dur, "title": {**t, "start": 0}},
        })

    for i, ch in enumerate(config.get("chapters") or []):
        c = dict(ch)
        dur = float(c.get("duration", 3.5))
        out.append({
            "name": f"02-chapter-{i+1:02d}-{c.get('label', 'chapter').lower().replace(' ', '-')}",
            "source_start": float(c.get("start", 0)),
            "config": {
                **base,
                "duration_seconds": dur + 1.5,  # add tail so exit anim is visible
                "chapters": [{**c, "start": 0}],
            },
        })

    if config.get("ladder"):
        l = dict(config["ladder"])
        dur = float(l.get("duration", 8))
        out.append({
            "name": "03-ladder",
            "source_start": float(l.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "ladder": {**l, "start": 0}},
        })

    if config.get("schematic"):
        s = dict(config["schematic"])
        dur = float(s.get("duration", 8.7))
        out.append({
            "name": "04-schematic",
            "source_start": float(s.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "schematic": {**s, "start": 0}},
        })

    for i, kt in enumerate(config.get("key_terms") or []):
        k = dict(kt)
        dur = float(k.get("duration", 4.5))
        out.append({
            "name": f"05-keyterm-{i+1:02d}-{k.get('term', 'term').replace(' ', '-')}",
            "source_start": float(k.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "key_terms": [{**k, "start": 0}]},
        })

    if config.get("prompt_underline"):
        p = dict(config["prompt_underline"])
        dur = float(p.get("duration", 4.5))
        out.append({
            "name": "06-prompt-underline",
            "source_start": float(p.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "prompt_underline": {**p, "start": 0}},
        })

    if config.get("permission_dialog"):
        d = dict(config["permission_dialog"])
        dur = float(d.get("duration", 5))
        out.append({
            "name": "07-permission-dialog",
            "source_start": float(d.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "permission_dialog": {**d, "start": 0}},
        })

    if config.get("network_closure"):
        n = dict(config["network_closure"])
        dur = float(n.get("duration", 11.5))
        out.append({
            "name": "08-network-closure",
            "source_start": float(n.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "network_closure": {**n, "start": 0}},
        })

    if config.get("floating_image"):
        f = dict(config["floating_image"])
        dur = float(f.get("duration", 10))
        out.append({
            "name": "09-floating-image",
            "source_start": float(f.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "floating_image": {**f, "start": 0}},
        })

    for idx, fi in enumerate(config.get("floating_images") or []):
        f = dict(fi)
        dur = float(f.get("duration", 10))
        rel_slug = Path(f.get("src", f"img-{idx}")).stem.replace(" ", "-").lower()
        out.append({
            "name": f"10-floating-image-{idx + 1:02d}-{rel_slug}",
            "source_start": float(f.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "floating_images": [{**f, "start": 0}]},
        })

    if config.get("floating_video"):
        f = dict(config["floating_video"])
        dur = float(f.get("duration", 3))
        rel_slug = Path(f.get("src", "video")).stem.replace(" ", "-").lower()
        out.append({
            "name": f"11-floating-video-{rel_slug}",
            "source_start": float(f.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "floating_video": {**f, "start": 0}},
        })

    for idx, fv in enumerate(config.get("floating_videos") or []):
        f = dict(fv)
        dur = float(f.get("duration", 3))
        rel_slug = Path(f.get("src", f"video-{idx}")).stem.replace(" ", "-").lower()
        out.append({
            "name": f"12-floating-video-{idx + 1:02d}-{rel_slug}",
            "source_start": float(f.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "floating_videos": [{**f, "start": 0}]},
        })

    if config.get("name_card"):
        n = dict(config["name_card"])
        dur = float(n.get("duration", 10))
        out.append({
            "name": "13-name-card",
            "source_start": float(n.get("start", 0)),
            "config": {**base, "duration_seconds": dur + 1, "name_card": {**n, "start": 0}},
        })

    return out


def _render_overlay_segment(section_config: dict, out_path: Path,
                            extra_props: dict | None = None) -> bool:
    """Render a short EpisodeOverlays clip with this single-section config as a
    transparent ProRes 4444 mov. Returns True on success. extra_props carries the
    resolution + theme props through to match the full-render prop contract."""
    props_json = json.dumps({"config": section_config, **(extra_props or {})})
    cmd = [
        "npx", "remotion", "render",
        "EpisodeOverlays",
        str(out_path),
        "--codec", "prores",
        "--pixel-format", "yuva444p10le",
        "--prores-profile", "4444",
        "--concurrency", "4",
        "--timeout", "60000",
        "--props", props_json,
        "--overwrite",
    ]
    r = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:], file=sys.stderr)
        return False
    return True


def _composite_segment(src: Path, src_start: float, duration: float,
                       overlay: Path, out: Path) -> bool:
    """Extract a segment of the source mp4 and overlay the rendered animation
    on top, producing a short reviewable preview."""
    # Get source dimensions for scaling
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height",
         "-of", "csv=p=0:s=x", str(src)],
        capture_output=True, text=True,
    )
    w_h = probe.stdout.strip().split("x")
    sw, sh = int(w_h[0]), int(w_h[1])

    # Preview clips are throwaway — recomputed every iteration. Use Apple Silicon
    # Media Engine for both decode (-hwaccel videotoolbox) and encode
    # (hevc_videotoolbox). The overlay filter stays on CPU because the alpha
    # ProRes can't currently feed `overlay_videotoolbox` reliably across builds.
    # On Apple Silicon's unified memory the CPU↔Media-Engine handoff is free.
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning",
        "-hwaccel", "videotoolbox",
        "-ss", str(src_start), "-i", str(src),
        "-i", str(overlay),
        "-filter_complex",
        # Scale the overlay master (rendered at the Remotion canvas resolution =
        # render.resolution, e.g. portrait 1080x1920) to the SOURCE's actual
        # dimensions, then overlay. Works for portrait and landscape sources alike.
        f"[1:v]scale={sw}:{sh}[ov];[0:v][ov]overlay",
        "-t", str(duration),
        "-c:v", "hevc_videotoolbox", "-b:v", "12M", "-tag:v", "hvc1",
        "-c:a", "aac", "-b:a", "128k",
        "-y", str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:], file=sys.stderr)
        return False
    return True


def step_preview(episode: str, variant: str) -> int:
    a_path = animations_path(episode, variant)
    if not a_path.exists():
        print(f"✗ animations config not found: {a_path}", file=sys.stderr)
        return 1
    config = json.loads(a_path.read_text())

    # Hardlink source so OffthreadVideo (if any) can find it
    src = refined_path(episode, variant)
    if not src.exists():
        print(f"✗ refined source not found: {src}", file=sys.stderr)
        return 1
    public_dir = REMOTION_DIR / "public"
    public_dir.mkdir(parents=True, exist_ok=True)
    hardlink_source(src, public_dir / "source.mp4")

    _stage_asset_files(episode, config, public_dir)

    sections = _build_section_configs(config)
    if not sections:
        print(f"✗ animations.json has no sections — nothing to preview", file=sys.stderr)
        return 1

    out_dir = preview_dir(episode, variant)
    print(f"  → rendering {len(sections)} preview clip(s) to {out_dir.relative_to(PROJECT_ROOT)}")

    extra_props = {"resolution": render_resolution(), **load_theme_props(episode, variant)}

    for i, sec in enumerate(sections):
        clip_overlay = out_dir / f"{sec['name']}-overlay.mov"
        clip_final = out_dir / f"{sec['name']}.mp4"
        duration = float(sec["config"]["duration_seconds"])
        print(f"  [{i+1}/{len(sections)}] {sec['name']} — {duration:.1f}s starting at source {sec['source_start']:.1f}s")
        ok = _render_overlay_segment(sec["config"], clip_overlay, extra_props)
        if not ok:
            print(f"    ✗ overlay render failed", file=sys.stderr)
            return 1
        ok = _composite_segment(src, sec["source_start"], duration, clip_overlay, clip_final)
        if not ok:
            print(f"    ✗ composite failed", file=sys.stderr)
            return 1
        # Delete the (potentially huge) intermediate alpha mov
        try:
            clip_overlay.unlink()
        except OSError:
            pass
        size_mb = clip_final.stat().st_size / 1024 / 1024
        print(f"    ✓ {clip_final.name} ({size_mb:.1f} MB)")

    print()
    print(f"Preview clips for {episode} ({variant}) ready at:")
    print(f"  {out_dir}")
    print(f"  Review each clip. Edit animations-{variant}.json and re-run preview")
    print(f"  to iterate, or proceed to --step render once they all land.")
    return 0


# ── Step: composite ───────────────────────────────────────────────────────────

def step_composite(episode: str, variant: str) -> int:
    src = refined_path(episode, variant)
    overlay = overlay_master_path(episode, variant)
    if not src.exists() or not overlay.exists():
        print(f"✗ need both {src.name} and {overlay.name}", file=sys.stderr)
        return 1
    out = final_output_path(episode, variant)

    # Get source dimensions for scaling
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height",
         "-of", "csv=p=0:s=x", str(src)],
        capture_output=True, text=True,
    )
    w_h = probe.stdout.strip().split("x")
    sw, sh = int(w_h[0]), int(w_h[1])
    print(f"  source: {sw}x{sh}  overlay scaled to source dimensions")

    # Final deliverable: hardware encode via hevc_videotoolbox at 20 Mbps to
    # roughly match the source's rough-cut bitrate. libx264 -crf 18 -preset
    # medium would give marginally better quality-per-bit but burns ~900% CPU
    # for 5–10 minutes on 4K source. Hardware HEVC at this bitrate is
    # perceptually equivalent for educational content and ~5x faster.
    # `-tag:v hvc1` ensures QuickTime / Safari / iOS playback.
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning",
        "-hwaccel", "videotoolbox",
        "-i", str(src),
        "-i", str(overlay),
        "-filter_complex",
        # Scale the overlay master (rendered at the Remotion canvas resolution =
        # render.resolution) to the SOURCE's actual dimensions, then overlay.
        # Works for portrait (1080x1920) and landscape sources alike.
        f"[1:v]scale={sw}:{sh}[ov];[0:v][ov]overlay",
        "-c:v", "hevc_videotoolbox", "-b:v", "20M", "-tag:v", "hvc1",
        "-c:a", "copy",
        "-y", str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ✗ ffmpeg failed:", file=sys.stderr)
        print(r.stderr[-2000:], file=sys.stderr)
        return 1
    size_mb = out.stat().st_size / 1024 / 1024
    print(f"  ✓ {out.relative_to(PROJECT_ROOT)} ({size_mb:.1f} MB)")
    # Delete the intermediate ProRes master to free disk (each is ~40-60GB).
    try:
        overlay.unlink()
        print(f"  ✓ cleaned up intermediate {overlay.name}")
    except OSError:
        pass
    print()
    print(f"Composite done: {out}")
    return 0


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Add Remotion overlays to a refined episode video")
    ap.add_argument("--episode", required=True, help="e.g. E05")
    ap.add_argument("--variant", default=DEFAULT_VARIANT, choices=VARIANTS,
                    help=f"Which variant to overlay. Configured: {VARIANTS}")
    ap.add_argument(
        "--step",
        default="all",
        choices=["transcribe", "preview", "render", "composite", "all"],
    )
    args = ap.parse_args()

    if args.step == "preview":
        return step_preview(args.episode, args.variant)
    if args.step in ("transcribe", "all"):
        rc = step_transcribe(args.episode, args.variant)
        if rc != 0:
            return rc
    if args.step in ("render", "all"):
        rc = step_render(args.episode, args.variant)
        if rc != 0:
            return rc
    if args.step in ("composite", "all"):
        rc = step_composite(args.episode, args.variant)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
