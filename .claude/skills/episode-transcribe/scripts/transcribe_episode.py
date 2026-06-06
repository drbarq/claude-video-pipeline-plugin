"""
Transcribe an episode's audio with Deepgram Nova-3.

Reads the API key from .env at project root (DEEPGRAM_API_KEY=...) or --key flag.
Reads keyterms from references/keyterms.md.
Picks the source audio from session.json's recordings_dir (audio.wav > audio.m4a > camera.mp4).
Writes JSON + readable txt + clips txt to transcripts/{episode}/.

Usage:
    python .claude/skills/episode-transcribe/scripts/transcribe_episode.py --episode E04
    python .claude/skills/episode-transcribe/scripts/transcribe_episode.py --episode E04 --source path/to/audio.wav
    python .claude/skills/episode-transcribe/scripts/transcribe_episode.py --episode E04 --key dg_xxx
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("Missing 'requests'. Install with:  pip install requests --break-system-packages", file=sys.stderr)
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parents[4]
SKILL_DIR = Path(__file__).resolve().parents[1]
KEYTERMS_FILE = SKILL_DIR / "references" / "keyterms.md"
DEEPGRAM_API_URL = "https://api.deepgram.com/v1/listen"

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
AUDIO_PRIORITY = ["audio.wav", "audio.m4a", "audio.mp3", "camera.mp4", "screen.mov"]


# ── Helpers ─────────────────────────────────────────────────────────────────

def load_dotenv(env_path: Path) -> dict:
    """Minimal .env parser — KEY=value lines, comments with #."""
    out = {}
    if not env_path.exists():
        return out
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def load_keyterms() -> list[str]:
    """Parse the KEYTERMS list from references/keyterms.md."""
    if not KEYTERMS_FILE.exists():
        return []
    text = KEYTERMS_FILE.read_text()
    # Find the python list block
    m = re.search(r"KEYTERMS\s*=\s*\[(.+?)\]", text, re.DOTALL)
    if not m:
        return []
    body = m.group(1)
    terms = []
    for line in body.splitlines():
        line = line.split("#", 1)[0].strip()  # strip comments
        line = line.rstrip(",").strip()
        if line.startswith('"') and line.endswith('"'):
            terms.append(line[1:-1])
        elif line.startswith("'") and line.endswith("'"):
            terms.append(line[1:-1])
    return terms


def fmt_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(seconds)}s"
    m = int(seconds // 60)
    s = int(seconds % 60)
    if m < 60:
        return f"{m}m {s}s"
    h = int(m // 60)
    m = m % 60
    return f"{h}h {m}m"


def extract_audio(video_path: Path) -> Path:
    """Extract audio from video with ffmpeg stream-copy; fall back to AAC encode."""
    out_path = video_path.with_name(video_path.stem + "-audio.m4a")
    if out_path.exists():
        print(f"  ✓ audio already extracted: {out_path.name}")
        return out_path

    print(f"  → extracting audio from {video_path.name}")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
           "-vn", "-acodec", "copy", "-y", str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  ⚠  stream-copy failed, re-encoding to AAC")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
               "-vn", "-acodec", "aac", "-b:a", "192k", "-y", str(out_path)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  ✗ ffmpeg failed: {r.stderr[:500]}", file=sys.stderr)
            sys.exit(1)
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"  ✓ wrote {out_path.name} ({size_mb:.1f} MB)")
    return out_path


def load_session(episode: str) -> dict:
    """Load episodes/{ep}/session.json. Returns {} if missing."""
    sj = PROJECT_ROOT / "episodes" / episode / "session.json"
    if sj.exists():
        try:
            return json.loads(sj.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


def resolve_recordings_dir(episode: str, session: dict) -> Path:
    """Where the actual takes live. session.json's recordings_dir wins, else project default."""
    explicit = session.get("recordings_dir")
    if explicit:
        return Path(explicit)
    return PROJECT_ROOT / "episodes" / episode


def find_sources(episode: str, session: dict) -> list[Path]:
    """Return list of source files to transcribe.

    1. If session.take_pattern is set, glob that pattern in the recordings dir
       and return all matches (multi-take workflow — one transcript per take).
    2. Otherwise fall back to AUDIO_PRIORITY (single canonical source).
    """
    rec_dir = resolve_recordings_dir(episode, session)
    if not rec_dir.exists():
        print(f"  ✗ recordings dir does not exist: {rec_dir}", file=sys.stderr)
        print(f"     If you record on an external drive, set 'recordings_dir' in", file=sys.stderr)
        print(f"     episodes/{episode}/session.json to an absolute path.", file=sys.stderr)
        sys.exit(1)

    pattern = session.get("take_pattern")
    if pattern:
        takes = sorted(rec_dir.glob(pattern))
        if takes:
            return takes
        print(f"  ⚠  take_pattern '{pattern}' matched 0 files in {rec_dir}", file=sys.stderr)
        print(f"     Falling back to AUDIO_PRIORITY single-source resolution.", file=sys.stderr)

    for name in AUDIO_PRIORITY:
        candidate = rec_dir / name
        if candidate.exists():
            return [candidate]

    print(f"  ✗ no sources found in {rec_dir}", file=sys.stderr)
    print(f"     Looked for: take_pattern '{pattern}' or {', '.join(AUDIO_PRIORITY)}", file=sys.stderr)
    sys.exit(1)


# ── Deepgram call ───────────────────────────────────────────────────────────

def transcribe(audio_path: Path, api_key: str, keyterms: list[str]) -> dict:
    if not audio_path.exists():
        raise FileNotFoundError(audio_path)

    file_size = audio_path.stat().st_size
    file_size_mb = file_size / (1024 * 1024)

    params = {
        "model": "nova-3",
        "diarize": "false",       # single speaker — the presenter — no need for diarization
        "utterances": "true",
        "punctuate": "true",
        "smart_format": "true",
        "paragraphs": "true",
    }
    keyterm_qs = "&".join(f"keyterm={requests.utils.quote(k)}" for k in keyterms)
    url = f"{DEEPGRAM_API_URL}?{requests.compat.urlencode(params)}"
    if keyterm_qs:
        url += "&" + keyterm_qs

    ext = audio_path.suffix.lower()
    content_types = {
        ".m4a": "audio/m4a", ".mp4": "video/mp4", ".mp3": "audio/mpeg",
        ".wav": "audio/wav", ".mov": "video/quicktime", ".webm": "audio/webm",
    }
    content_type = content_types.get(ext, "audio/m4a")

    print(f"\n  ── Deepgram Nova-3 ──")
    print(f"  Source:    {audio_path.name} ({file_size_mb:.1f} MB)")
    print(f"  Content:   {content_type}")
    print(f"  Keyterms:  {len(keyterms)} loaded")
    print(f"  Uploading…")

    headers = {"Authorization": f"Token {api_key}", "Content-Type": content_type}
    start = time.time()
    with open(audio_path, "rb") as f:
        r = requests.post(url, headers=headers, data=f, timeout=600)
    elapsed = time.time() - start

    print(f"  HTTP:      {r.status_code} ({fmt_duration(elapsed)})")
    if r.status_code != 200:
        print(f"  ✗ Deepgram error: {r.text[:500]}", file=sys.stderr)
        sys.exit(1)

    data = r.json()
    meta = data.get("metadata", {})
    utts = data.get("results", {}).get("utterances", [])
    print(f"  Audio:     {fmt_ts(meta.get('duration', 0))}")
    print(f"  Utterances: {len(utts)}")
    return data


# ── Format outputs ──────────────────────────────────────────────────────────

def format_readable(data: dict) -> str:
    utts = data.get("results", {}).get("utterances", [])
    if not utts:
        ch = data.get("results", {}).get("channels", [])
        if ch:
            return ch[0].get("alternatives", [{}])[0].get("transcript", "")
        return "[no transcript]"
    lines = []
    for u in utts:
        text = u.get("transcript", "").strip()
        if not text:
            continue
        lines.append(f"[{fmt_ts(u['start'])}] {text}")
        lines.append("")
    return "\n".join(lines)


def format_clips(data: dict) -> str:
    utts = data.get("results", {}).get("utterances", [])
    if not utts:
        return "[no utterances]"
    lines = []
    for u in utts:
        text = u.get("transcript", "").strip()
        if not text:
            continue
        dur = int(u["end"] - u["start"])
        lines.append(f"[{fmt_ts(u['start'])} → {fmt_ts(u['end'])}] ({dur}s) {text}")
        lines.append("")
    return "\n".join(lines)


# ── Main ────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Transcribe an episode with Deepgram Nova-3")
    ap.add_argument("--episode", required=True, help="Episode ID, e.g. E04")
    ap.add_argument("--source", help="Explicit source path (defaults to recordings_dir from session.json, falling back to episodes/{ep}/)")
    ap.add_argument("--key", help="Deepgram API key (overrides .env)")
    args = ap.parse_args()

    # Resolve API key — flag > env var > .env file
    env = load_dotenv(PROJECT_ROOT / ".env")
    api_key = args.key or os.environ.get("DEEPGRAM_API_KEY") or env.get("DEEPGRAM_API_KEY")
    if not api_key or api_key in ("your_key_here", ""):
        print("✗ no Deepgram API key found.", file=sys.stderr)
        print("  Either:", file=sys.stderr)
        print("    1. Set in .env at project root:  DEEPGRAM_API_KEY=your_key", file=sys.stderr)
        print("    2. Pass --key on the command line", file=sys.stderr)
        print("    3. export DEEPGRAM_API_KEY=...", file=sys.stderr)
        return 1

    keyterms = load_keyterms()
    if not keyterms:
        print("⚠  no keyterms loaded from references/keyterms.md — transcript may have proper-noun drift")

    # Resolve sources — single file via --source, else session.json's take_pattern
    session = load_session(args.episode)
    if args.source:
        src = Path(args.source)
        if not src.is_absolute():
            src = PROJECT_ROOT / src
        if not src.exists():
            print(f"✗ source not found: {src}", file=sys.stderr)
            return 1
        sources = [src]
    else:
        sources = find_sources(args.episode, session)
        print(f"  → recordings dir: {resolve_recordings_dir(args.episode, session)}")
        print(f"  → found {len(sources)} source(s):")
        for s in sources:
            print(f"      {s.name}")

    out_dir = PROJECT_ROOT / "episodes" / args.episode / "transcripts"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_entries: list[dict] = []
    multi_take = len(sources) > 1

    for idx, source in enumerate(sources, start=1):
        if multi_take:
            print(f"\n══ Take {idx}/{len(sources)}: {source.name} ══")

        # If video, extract audio
        audio_path = source
        if source.suffix.lower() in VIDEO_EXTS:
            audio_path = extract_audio(source)

        # Decide output filenames
        if multi_take:
            # Per-take naming based on the source stem (e.g.
            # "2026-05-16-13-45-37-E01-composite-transcript.json")
            stem = source.stem
            json_path = out_dir / f"{stem}-transcript.json"
            txt_path = out_dir / f"{stem}-transcript.txt"
            clips_path = out_dir / f"{stem}-clips.txt"
        else:
            json_path = out_dir / f"{args.episode}-transcript.json"
            txt_path = out_dir / f"{args.episode}-transcript.txt"
            clips_path = out_dir / f"{args.episode}-clips.txt"

        # Idempotency: skip if all three outputs exist and are non-empty
        if all(p.exists() and p.stat().st_size > 0 for p in (json_path, txt_path, clips_path)):
            print(f"  ✓ transcripts already exist for {source.name} — skipping")
            try:
                existing = json.loads(json_path.read_text())
                duration = existing.get("metadata", {}).get("duration", 0)
                utts = existing.get("results", {}).get("utterances", [])
                first_utt = (utts[0].get("transcript", "").strip() if utts else "")[:80]
            except Exception:
                duration, utts, first_utt = 0, [], ""
            manifest_entries.append({
                "take": source.name,
                "duration_seconds": duration,
                "utterance_count": len(utts),
                "first_utterance": first_utt,
                "transcript_json": json_path.name,
                "skipped": True,
            })
            continue

        # Transcribe
        data = transcribe(audio_path, api_key, keyterms)

        # Write outputs
        json_path.write_text(json.dumps(data, indent=2))
        print(f"  ✓ {json_path.relative_to(PROJECT_ROOT)} ({json_path.stat().st_size / 1024:.1f} KB)")
        txt_path.write_text(format_readable(data))
        print(f"  ✓ {txt_path.relative_to(PROJECT_ROOT)} ({txt_path.stat().st_size / 1024:.1f} KB)")
        clips_path.write_text(format_clips(data))
        print(f"  ✓ {clips_path.relative_to(PROJECT_ROOT)} ({clips_path.stat().st_size / 1024:.1f} KB)")

        meta = data.get("metadata", {})
        utts = data.get("results", {}).get("utterances", [])
        first_utt = (utts[0].get("transcript", "").strip() if utts else "")[:80]
        manifest_entries.append({
            "take": source.name,
            "duration_seconds": meta.get("duration", 0),
            "utterance_count": len(utts),
            "first_utterance": first_utt,
            "transcript_json": json_path.name,
            "skipped": False,
        })

    # Write a manifest summarizing all takes — chop will use this to align keepers.
    if multi_take:
        manifest_path = out_dir / "manifest.md"
        lines = [
            f"# Transcript manifest — {args.episode}",
            "",
            f"Source dir: `{resolve_recordings_dir(args.episode, session)}`",
            f"Take pattern: `{session.get('take_pattern', '(default)')}`",
            f"Takes found: {len(sources)}",
            "",
            "| # | Take | Duration | Utts | First words |",
            "|---|------|----------|------|-------------|",
        ]
        for i, e in enumerate(manifest_entries, start=1):
            dur = fmt_duration(e["duration_seconds"]) if e["duration_seconds"] else "?"
            first = e.get("first_utterance", "") or "_(skipped — see existing transcript)_"
            lines.append(
                f"| {i} | `{e['take']}` | {dur} | {e['utterance_count']} | {first} |"
            )
        lines.append("")
        lines.append("**Next:** review `*-clips.txt` files, then run `episode-chop` to identify keeper takes and produce cut points.")
        manifest_path.write_text("\n".join(lines))
        print(f"\n  ✓ wrote manifest: {manifest_path.relative_to(PROJECT_ROOT)}")

    # Refresh status
    regen = PROJECT_ROOT / ".claude" / "skills" / "episode-scaffold" / "scripts" / "regenerate_status.py"
    if regen.exists():
        subprocess.run([sys.executable, str(regen)], cwd=PROJECT_ROOT, capture_output=True)

    print()
    print(f"Episode {args.episode} transcribed: {len(sources)} take(s).")
    if multi_take:
        print(f"  Next: open transcripts/{args.episode}/manifest.md to scan takes,")
        print(f"        then run episode-chop to identify keepers + cut points.")
    else:
        print(f"  Next: review transcripts/{args.episode}/{args.episode}-clips.txt, then run episode-chop.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
