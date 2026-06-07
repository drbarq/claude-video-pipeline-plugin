"""
Prep chop-review inputs for the calling Claude session.

This script is intentionally dumb. It does the boring data-prep work:
  - Loads all per-take transcripts (from episode-transcribe)
  - Loads the locked script's sections + spoken text
  - Loads session.json (recording paths, take pattern, section list)
  - Writes everything readable into episodes/{episode}/transcripts/chop-review/

The ACTUAL chop decisions — which take covers which section, where each
keeper starts/ends, which sub-cuts to skip silence — are made by the calling
Claude session reading these inputs. See SKILL.md for the editorial spec.

Pattern-matching can find "first 4 content words match" or "gap > 3s." Only
reading finds "the presenter restarted at utterance 14 because of a flubbed
opening twice" or "this segment is camera setup, not content."

Usage:
    python .claude/skills/episode-chop/scripts/chop_episode.py --episode E03
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]


def fmt_ts(seconds: float) -> str:
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:05.2f}"


def fmt_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{int(seconds)}s"
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m}m {s}s"


def load_session(episode: str) -> dict:
    p = PROJECT_ROOT / "episodes" / episode / "session.json"
    return json.loads(p.read_text()) if p.exists() else {}


def discover_takes(episode: str, session: dict) -> list[Path]:
    """Find all take video files. Same logic as transcribe + chop expect."""
    recordings_dir = session.get("recordings_dir")
    if recordings_dir:
        rec_dir = Path(recordings_dir)
    else:
        rec_dir = PROJECT_ROOT / "episodes" / episode
    if not rec_dir.exists():
        sys.exit(f"✗ recordings dir does not exist: {rec_dir}")
    pattern = session.get("take_pattern", "*-composite.mkv")
    takes = sorted(rec_dir.glob(pattern))
    if not takes:
        sys.exit(f"✗ no takes matching '{pattern}' in {rec_dir}")
    return takes


def load_transcript(episode: str, take_path: Path) -> dict | None:
    """Load the JSON transcript for a take. Returns None if missing.

    Per-take transcripts are named `{take-stem}-transcript.json` (multi-take).
    A single-take episode is written by episode-transcribe under the friendlier
    `{episode}-transcript.json` name instead, so fall back to that when the
    per-take file is absent — otherwise one-clip episodes never chop.
    """
    tdir = PROJECT_ROOT / "episodes" / episode / "transcripts"
    candidates = [
        tdir / f"{take_path.stem}-transcript.json",
        tdir / f"{episode}-transcript.json",
    ]
    for tp in candidates:
        if tp.exists():
            try:
                return json.loads(tp.read_text())
            except json.JSONDecodeError:
                return None
    return None


def extract_script_spoken(episode: str) -> tuple[Path | None, list[dict]]:
    """Parse the script and return (path, sections-with-spoken-text)."""
    sdir = PROJECT_ROOT / "scripts"
    exact = sdir / f"{episode}.md"          # id-only naming: scripts/{episode}.md
    if exact.exists():
        script_path = exact
    else:
        matches = [p for p in sdir.glob(f"{episode}-*.md")
                   if not p.name.endswith(".bak")]
        if not matches:
            return None, []
        script_path = matches[0]
    text = script_path.read_text()

    section_re = re.compile(r"^###\s+🎬\s+(.*)$", re.MULTILINE)
    headers = list(section_re.finditer(text))

    sections: list[dict] = []
    for i, m in enumerate(headers):
        title = m.group(1).strip()
        if "📋" in title or "recording notes" in title.lower() or "filming aid" in title.lower():
            continue
        body_start = m.end()
        body_end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[body_start:body_end]
        spoken = []
        for line in body.splitlines():
            stripped = line.lstrip()
            if stripped.startswith(">"):
                spoken.append(stripped.lstrip(">").strip())
        sections.append({
            "title": title,
            "spoken_text": " ".join(s for s in spoken if s).strip(),
        })
    return script_path, sections


# ── Output writers ────────────────────────────────────────────────────────────

def write_takes_summary(out_dir: Path, episode: str, takes: list[Path],
                       transcripts: dict[str, dict]) -> Path:
    """One-line per take: filename, duration, utterance count, first words."""
    lines = [
        f"# Takes summary — {episode}",
        "",
        f"{len(takes)} take(s) loaded. Each take is one continuous recording from OBS.",
        "Recording discipline: when the presenter flubs, they stop, switch scenes if needed, and start again.",
        "**Last take per section wins** is the cross-take rule, but inside one take the presenter may have restarted multiple times.",
        "",
        "| # | Take file | Duration | Utts | First words |",
        "|---|---|---|---|---|",
    ]
    for i, t in enumerate(takes, start=1):
        data = transcripts.get(t.name)
        if data:
            meta = data.get("metadata", {})
            utts = data.get("results", {}).get("utterances", [])
            dur = meta.get("duration", 0)
            first = (utts[0].get("transcript", "").strip() if utts else "")[:100]
            lines.append(f"| {i} | `{t.name}` | {fmt_duration(dur)} | {len(utts)} | {first} |")
        else:
            lines.append(f"| {i} | `{t.name}` | _no transcript_ | _ | _ |")
    out_path = out_dir / "takes-summary.md"
    out_path.write_text("\n".join(lines) + "\n")
    return out_path


def write_take_transcripts(out_dir: Path, takes: list[Path],
                           transcripts: dict[str, dict]) -> list[Path]:
    """Write a timestamp-tagged plaintext transcript per take."""
    out_paths: list[Path] = []
    for i, t in enumerate(takes, start=1):
        data = transcripts.get(t.name)
        if not data:
            continue
        utts = data.get("results", {}).get("utterances", [])
        lines = [
            f"# Take {i} — {t.name}",
            "",
            f"Duration: {fmt_duration(data.get('metadata', {}).get('duration', 0))}",
            f"Utterances: {len(utts)}",
            "",
            "─────────────────────────────────────────────────────",
            "",
        ]
        for u in utts:
            text = u.get("transcript", "").strip()
            if not text:
                continue
            lines.append(f"[{fmt_ts(float(u['start']))} → {fmt_ts(float(u['end']))}]  {text}")
            lines.append("")
        out_path = out_dir / f"take-{i:02d}-{t.stem}.txt"
        out_path.write_text("\n".join(lines))
        out_paths.append(out_path)
    return out_paths


def write_script_sections(out_dir: Path, episode: str,
                          script_path: Path | None,
                          sections_from_script: list[dict],
                          session_sections: list[dict]) -> Path:
    """Combine session.json's section list (variant + type metadata) with the
    script's spoken text per section."""
    lines = [
        f"# Script sections — {episode}",
        "",
    ]
    if script_path:
        lines.append(f"Source script: `{script_path.relative_to(PROJECT_ROOT)}`")
        lines.append("")
    lines.append("## Section list (from session.json) — output ORDER for cuts.json")
    lines.append("")
    lines.append("| order | id | type | variant |")
    lines.append("|---|---|---|---|")
    for i, s in enumerate(session_sections, start=1):
        lines.append(f"| {i} | `{s.get('id')}` | {s.get('type', '')} | {s.get('variant', '')} |")
    lines.append("")
    lines.append("## Spoken text per section (from the locked script)")
    lines.append("")
    if not sections_from_script:
        lines.append("_(no script found — make best-effort decisions based on take content only)_")
    else:
        for sec in sections_from_script:
            lines.append(f"### {sec['title']}")
            lines.append("")
            if sec["spoken_text"]:
                lines.append(f"> {sec['spoken_text']}")
            else:
                lines.append("_(no spoken text — section is cue markers only)_")
            lines.append("")
    out_path = out_dir / "script-sections.md"
    out_path.write_text("\n".join(lines))
    return out_path


def write_chop_instructions(out_dir: Path, episode: str,
                            takes: list[Path]) -> Path:
    """Tell the calling Claude session exactly what to produce."""
    lines = [
        f"# Chop instructions — {episode}",
        "",
        "You (Claude) are chopping the rough takes into a keeper cut list.",
        "",
        "## Inputs",
        "",
        "Read these files in this directory:",
        "- **`takes-summary.md`** — overview of all takes with duration + first words",
        "- **`take-NN-*.txt`** — full timestamped transcript per take",
        "- **`script-sections.md`** — locked script's spoken text per section + ordered section list",
        "",
        "## Your job",
        "",
        "Decide three things:",
        "",
        "### 1. Which take covers which script section",
        "",
        "The presenter shoots one take per section block following the prompter directives.",
        "Sometimes a section is re-shot — multiple takes will have similar opening words. **Use the LAST take that covers a given section.**",
        "",
        "Use the section ids listed in `script-sections.md` (from session.json) as your output roster. For a single-variant project that's usually just `body` (plus any extra sections the script defines).",
        "",
        "If the project has multiple variants, per-variant intros/outros and variant-specific inserts are usually filmed as separate takes — match each take to the matching `intro-{variant}` / `outro-{variant}` id. If a paired per-variant section exists in the roster but only one take was filmed, use that take for every variant's copy of it.",
        "",
        "### 2. The keeper time-range within each take",
        "",
        "The presenter sometimes restarts mid-take — says the opening line, doesn't like it, restarts cleanly. **You'll see this in the transcript as repeated opening phrases.** Examples to watch for:",
        '- Same first sentence at utterance 1 and utterance 5 → drop utterances 1-4',
        "- The presenter saying \"let me try that again\" or just stopping and restarting",
        "- Multiple short utterances at the start before a long clean delivery",
        "- A camera/prompter setup segment before the actual delivery starts",
        "",
        "Set `in_time_seconds` to the start of the keeper attempt. Set `out_time_seconds` to the end of the take.",
        "",
        "### 3. Sub-cuts within a keeper (to skip mid-take silences)",
        "",
        "Look for gaps > 3 seconds between utterances inside the keeper range. Those are usually the presenter thinking or moving. Skip them via `sub_cuts` — keep ~0.5s pad on each side of the gap.",
        "",
        "If you see the presenter say something like \"Actually I won't wanna do that\" or \"let me jump ahead\" mid-take, that's a mid-take recovery and the sub-cut should drop both the failed thought AND the recovery statement.",
        "",
        "## Output format",
        "",
        "Write two files:",
        "",
        "### `episodes/{episode}/transcripts/cuts.json`",
        "",
        "Schema (used by episode-render):",
        "```json",
        "{",
        '  "episode": "EPISODE_ID",',
        '  "keepers": [',
        "    {",
        '      "section_id": "body",',
        '      "section_label": "body (body)",',
        '      "source": "/absolute/path/to/take.mkv",',
        '      "source_name": "filename.mkv",',
        '      "in_time_seconds": 0.0,',
        '      "out_time_seconds": 64.0,',
        '      "duration_seconds": 64.0,',
        '      "playable_duration_seconds": 60.0,',
        '      "sub_cuts": [',
        '        {"in_time_seconds": 0.0, "out_time_seconds": 30.0, "duration_seconds": 30.0},',
        '        {"in_time_seconds": 35.0, "out_time_seconds": 64.0, "duration_seconds": 29.0}',
        "      ],",
        '      "notes": ["one-line plain-English explanation of any non-obvious decisions"]',
        "    }",
        "  ],",
        '  "dropped_takes": ["filename1.mkv", "filename2.mkv"]',
        "}",
        "```",
        "",
        "- `source` is the **absolute path** to the take file (the recordings folder per session.json) — use the full path from the takes-summary.",
        "- `sub_cuts` is REQUIRED even if there's just one (then it spans the whole keeper).",
        "- `playable_duration_seconds` is the sum of sub_cut durations (= total minus skipped silences).",
        "- `notes` is for editorial decisions: \"dropped first intro attempt — presenter restarted at 0:19\".",
        "",
        "### `episodes/{episode}/transcripts/cuts.md`",
        "",
        "Human-readable cut list. For each keeper:",
        "- Section name + variant",
        "- Source filename",
        "- In/out timestamps",
        "- Any sub-cuts inside",
        "- Your editorial notes",
        "",
        "Plus a \"Dropped takes\" section listing any takes you didn't use, with one-line reasons.",
        "",
        "## Be opinionated",
        "",
        "If you see a setup segment, a flub, a restart, or a redundant re-explanation — drop it. Don't try to keep everything. The presenter re-takes when they flub; the late material is always the keeper. The whole point of running you instead of regex is that you can SEE these patterns from reading the transcripts.",
    ]
    out_path = out_dir / "chop-instructions.md"
    out_path.write_text("\n".join(lines))
    return out_path


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Prep inputs for chopping an episode.")
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()

    session = load_session(args.episode)
    takes = discover_takes(args.episode, session)

    # Load all per-take transcripts (from episode-transcribe).
    transcripts: dict[str, dict] = {}
    missing: list[str] = []
    for t in takes:
        data = load_transcript(args.episode, t)
        if data is None:
            missing.append(t.name)
        else:
            transcripts[t.name] = data

    if missing:
        print(f"⚠  no transcripts for {len(missing)} take(s):", file=sys.stderr)
        for m in missing:
            print(f"    {m}", file=sys.stderr)
        print(f"   Run episode-transcribe --episode {args.episode} first.", file=sys.stderr)
        return 1

    script_path, sections_from_script = extract_script_spoken(args.episode)
    session_sections = session.get("sections", [])

    out_dir = PROJECT_ROOT / "episodes" / args.episode / "transcripts" / "chop-review"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_path = write_takes_summary(out_dir, args.episode, takes, transcripts)
    transcript_paths = write_take_transcripts(out_dir, takes, transcripts)
    script_path_out = write_script_sections(
        out_dir, args.episode, script_path, sections_from_script, session_sections
    )
    instr_path = write_chop_instructions(out_dir, args.episode, takes)

    print(f"\n  → loaded {len(takes)} take(s)")
    print(f"  ✓ {summary_path.relative_to(PROJECT_ROOT)}")
    for p in transcript_paths:
        print(f"  ✓ {p.relative_to(PROJECT_ROOT)}")
    print(f"  ✓ {script_path_out.relative_to(PROJECT_ROOT)}")
    print(f"  ✓ {instr_path.relative_to(PROJECT_ROOT)}")
    print()
    print("═════════════════════════════════════════════════════════════")
    print(f"  Inputs prepped at episodes/{args.episode}/transcripts/chop-review/")
    print(f"  Next: read those files (Claude!) and write cuts.json + cuts.md.")
    print(f"  See chop-instructions.md for the editorial spec.")
    print("═════════════════════════════════════════════════════════════")
    return 0


if __name__ == "__main__":
    sys.exit(main())
