"""
Prep rough-cut review inputs for the calling Claude session.

This script is intentionally dumb. It does the boring data-prep work:
  - Transcribes each rough-{variant}.mp4 with Deepgram (idempotent).
  - Extracts spoken text from the locked script (`>` blockquotes per section).
  - Writes everything to episodes/{episode}/transcripts/rough-review/.

The ACTUAL refinement analysis is done by the calling Claude session — see
SKILL.md for instructions. Pattern-matching can't spot the things an editor
notices (camera-setup mumbling, redundant re-explanations, awkward delivery).
Reading can.

Usage:
    python .claude/skills/episode-refine/scripts/refine_episode.py --episode E03
"""

from __future__ import annotations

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
    print("Missing 'requests'. pip install requests --break-system-packages", file=sys.stderr)
    sys.exit(1)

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
_keyterms_rel = (CONFIG.get("transcribe") or {}).get("keyterms_file") \
    or ".claude/skills/episode-transcribe/references/keyterms.md"
KEYTERMS_FILE = PROJECT_ROOT / _keyterms_rel
DEEPGRAM_API_URL = "https://api.deepgram.com/v1/listen"


def fmt_ts(seconds: float) -> str:
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:05.2f}"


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
        if (line.startswith('"') and line.endswith('"')) or (line.startswith("'") and line.endswith("'")):
            terms.append(line[1:-1])
    return terms


def extract_audio(video_path: Path) -> Path:
    out = video_path.with_name(video_path.stem + "-audio.m4a")
    if out.exists():
        return out
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-i", str(video_path), "-vn", "-acodec", "copy", "-y", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
               "-i", str(video_path), "-vn", "-acodec", "aac", "-b:a", "192k",
               "-y", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"✗ ffmpeg failed: {r.stderr[:500]}", file=sys.stderr)
            sys.exit(1)
    return out


def deepgram_transcribe(audio_path: Path, api_key: str, keyterms: list[str]) -> dict:
    params = {
        "model": "nova-3",
        "diarize": "false",
        "utterances": "true",
        "punctuate": "true",
        "smart_format": "true",
    }
    keyterm_qs = "&".join(f"keyterm={requests.utils.quote(k)}" for k in keyterms)
    url = f"{DEEPGRAM_API_URL}?{requests.compat.urlencode(params)}"
    if keyterm_qs:
        url += "&" + keyterm_qs
    headers = {"Authorization": f"Token {api_key}", "Content-Type": "audio/m4a"}
    with open(audio_path, "rb") as f:
        r = requests.post(url, headers=headers, data=f, timeout=600)
    if r.status_code != 200:
        print(f"✗ Deepgram error {r.status_code}: {r.text[:300]}", file=sys.stderr)
        sys.exit(1)
    return r.json()


def transcribe_rough(rough_path: Path, out_dir: Path, variant: str,
                     api_key: str, keyterms: list[str]) -> dict:
    """Idempotent: skip if transcript already exists. Return loaded JSON."""
    json_path = out_dir / f"rough-{variant}-transcript.json"
    txt_path = out_dir / f"rough-{variant}-transcript.txt"
    if json_path.exists() and json_path.stat().st_size > 0:
        print(f"  ✓ {json_path.name} exists — reusing")
        data = json.loads(json_path.read_text())
    else:
        print(f"  → transcribing {rough_path.name}")
        audio = extract_audio(rough_path)
        t0 = time.time()
        data = deepgram_transcribe(audio, api_key, keyterms)
        print(f"  ✓ Deepgram {time.time() - t0:.1f}s")
        json_path.write_text(json.dumps(data, indent=2))

    # Write timestamp-tagged txt for easy human / Claude reading
    utts = data.get("results", {}).get("utterances", [])
    lines = [
        f"[{fmt_ts(float(u['start']))} → {fmt_ts(float(u['end']))}]  {u['transcript'].strip()}"
        for u in utts if u.get("transcript", "").strip()
    ]
    txt_path.write_text("\n\n".join(lines) + "\n")
    return data


def extract_script_spoken(episode: str, out_dir: Path) -> Path | None:
    """Extract `>` blockquote text per section from scripts/{ep}-*.md."""
    matches = [p for p in (PROJECT_ROOT / "scripts").glob(f"{episode}-*.md")
               if not p.name.endswith(".bak")]
    if not matches:
        return None
    script_path = matches[0]
    text = script_path.read_text()

    section_re = re.compile(r"^###\s+🎬\s+(.*)$", re.MULTILINE)
    headers = list(section_re.finditer(text))

    out_lines: list[str] = []
    out_lines.append(f"# Script spoken text — {episode}")
    out_lines.append("")
    out_lines.append(f"Source: `{script_path.relative_to(PROJECT_ROOT)}`")
    out_lines.append("")
    out_lines.append("Extracted `>` blockquote content per section. Use as the editorial reference when reviewing the rough cut.")
    out_lines.append("")

    for i, m in enumerate(headers):
        title = m.group(1).strip()
        if "📋" in title or "recording notes" in title.lower() or "filming aid" in title.lower():
            continue
        body_start = m.end()
        body_end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[body_start:body_end]

        spoken_lines: list[str] = []
        for line in body.splitlines():
            stripped = line.lstrip()
            if stripped.startswith(">"):
                spoken_lines.append(stripped.lstrip(">").strip())

        out_lines.append(f"## {title}")
        out_lines.append("")
        if spoken_lines:
            for sl in spoken_lines:
                if sl:
                    out_lines.append(f"> {sl}")
            out_lines.append("")
        else:
            out_lines.append("_(no spoken text — likely a section composed of cue markers only)_")
            out_lines.append("")

    out_path = out_dir / "script-spoken.md"
    out_path.write_text("\n".join(out_lines))
    return out_path


def write_review_instructions(episode: str, out_dir: Path,
                               transcripts: dict[str, Path],
                               script_path: Path | None) -> Path:
    """A short prompt for the calling Claude session — what to look for, how to format."""
    lines = [
        f"# Review instructions — {episode}",
        "",
        "You (Claude) are reviewing the rendered rough cut for this episode. Read the inputs below, then produce `refinement.md` in this directory with editorial judgment.",
        "",
        "## Inputs to read",
        "",
    ]
    for v, p in transcripts.items():
        lines.append(f"- **`{p.name}`** — Deepgram transcript of `episodes/{episode}/renders/rough-{v}.mp4`")
    if script_path:
        lines.append(f"- **`{script_path.name}`** — locked script's spoken text, per section")
    lines.append("")
    lines.append("## What to look for")
    lines.append("")
    lines.append("Four categories. Be opinionated. Use rough-cut timestamps for every finding.")
    lines.append("")
    lines.append("### 🗑️ DROP — whole segments that aren't content")
    lines.append("- Pre-take / post-take setup or housekeeping (camera adjustments, prompter setup, \"let me try that again\", talking to himself)")
    lines.append("- Long stretches of silence with sporadic mumbling")
    lines.append("- Anything that's not the presenter delivering script content")
    lines.append("- **Format:** range + what you saw in the transcript + suggested `cuts.json` action")
    lines.append("")
    lines.append("### ✂️ TIGHTEN — flubs, stutters, redundancies")
    lines.append("- Restart sequences (multiple attempts at the same line — keep the last)")
    lines.append("- Word stutters (\"is is\", \"of your of your\", \"you you\")")
    lines.append("- Hanging sentence fragments (\"hey Claude go and\" with mid-thought cut)")
    lines.append("- Re-explanations the presenter repeats unnecessarily (already covered the same point 30s earlier)")
    lines.append("- **Format:** table — at | duration | what | action")
    lines.append("")
    lines.append("### 🤔 CONSIDER — judgment calls, the presenter decides")
    lines.append("- Ad-libs that may or may not improve the script")
    lines.append("- Content drift — the presenter goes deeper than the script, may be on-topic, may overlap another episode")
    lines.append("- Long takes that could be tightened without losing content")
    lines.append("- **Format:** at | what | recommendation (keep / trim / drop)")
    lines.append("")
    lines.append("### 📋 MISSING — script content not in the rough cut")
    lines.append("- Topics from the script that didn't get delivered")
    lines.append("- Words/concepts that are notably absent")
    lines.append("- **Format:** which script section, what's missing, why it matters")
    lines.append("")
    lines.append("## Output format")
    lines.append("")
    lines.append("Write `episodes/{episode}/transcripts/rough-review/refinement.md` with the four sections above (only include a section if you have findings for it). If the project has more than one variant, repeat the four-section structure per variant.")
    lines.append("")
    lines.append("Keep it punchy. Every finding gets a one-line plain-English reason. No \"detected via algorithm X.\" An editor's note.")
    lines.append("")
    lines.append("If the presenter says a particular ad-lib makes sense (e.g., a specific ad-lib), leave it alone on re-runs — file under CONSIDER if at all.")
    out_path = out_dir / "review-instructions.md"
    out_path.write_text("\n".join(lines))
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Prep rough-cut review inputs for editorial review.")
    ap.add_argument("--episode", required=True)
    ap.add_argument("--variant", choices=[*VARIANTS, "all"], default="all")
    ap.add_argument("--key", help="Deepgram API key (overrides .env)")
    args = ap.parse_args()

    env = load_dotenv(PROJECT_ROOT / ".env")
    api_key = args.key or os.environ.get("DEEPGRAM_API_KEY") or env.get("DEEPGRAM_API_KEY")
    if not api_key or api_key == "your_key_here":
        print("✗ no Deepgram API key. Set DEEPGRAM_API_KEY in .env or pass --key.", file=sys.stderr)
        return 1
    keyterms = load_keyterms()

    out_dir = PROJECT_ROOT / "episodes" / args.episode / "transcripts" / "rough-review"
    out_dir.mkdir(parents=True, exist_ok=True)

    variants = list(VARIANTS) if args.variant == "all" else [args.variant]
    transcripts: dict[str, Path] = {}
    for v in variants:
        rough = PROJECT_ROOT / "episodes" / args.episode / "renders" / f"rough-{v}.mp4"
        if not rough.exists():
            print(f"  ⚠  {rough.relative_to(PROJECT_ROOT)} missing — run episode-render first")
            continue
        print(f"\n══ {v} ══")
        transcribe_rough(rough, out_dir, v, api_key, keyterms)
        transcripts[v] = out_dir / f"rough-{v}-transcript.txt"

    if not transcripts:
        print("✗ nothing transcribed — exiting")
        return 1

    print("\n══ extracting script ══")
    script_spoken = extract_script_spoken(args.episode, out_dir)
    if script_spoken:
        print(f"  ✓ {script_spoken.relative_to(PROJECT_ROOT)}")
    else:
        print(f"  ⚠  no script found at scripts/{args.episode}-*.md")

    instr = write_review_instructions(args.episode, out_dir, transcripts, script_spoken)
    print(f"  ✓ {instr.relative_to(PROJECT_ROOT)}")

    print()
    print(f"═════════════════════════════════════════════════════════════")
    print(f"  Inputs prepped at episodes/{args.episode}/transcripts/rough-review/")
    print(f"  Next: read those files (Claude!) and write refinement.md.")
    print(f"  See review-instructions.md for the editorial spec.")
    print(f"═════════════════════════════════════════════════════════════")
    return 0


if __name__ == "__main__":
    sys.exit(main())
