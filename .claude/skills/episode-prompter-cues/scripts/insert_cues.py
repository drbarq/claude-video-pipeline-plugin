"""
Insert STOP/SWITCH/START scene directives into an episode script.

Parses the script's `### 🎬 ...` section headers, infers Camera vs Screen per
section by counting [CAMERA] / [SHOW: ...] cues (falling back to section-name
heuristics), and inserts directive blocks at scene transitions plus NEW TAKE
markers between paired variant takes.

Idempotent — refuses to re-insert if `## 🎬 ...` directives already exist
(use --force to wipe + regenerate, with a .pre-directives.bak backup).

Usage:
    python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02
    python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02 --dry-run
    python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02 --force
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]

SECTION_HEADER_RE = re.compile(r"^###\s+🎬\s+(.*)$", re.MULTILINE)
PAIRED_TAKE_RE = re.compile(r"^\*\*TAKE\s+(\d+[AB])\s*[—-]")
DIRECTIVE_DETECT_RE = re.compile(r"^##\s+🎬\s+(START|STOP|NEW TAKE)", re.MULTILINE)

# Sections excluded from directive insertion (these come after the recording is done).
SKIP_SECTIONS = {"recording notes", "filming aid", "📋"}

# Name-based scene fallback (used when a section has no [CAMERA]/[SHOW] cues).
CAMERA_NAME_TOKENS = (
    "cold open", "intro", "outro", "wcgw", "what could go wrong",
    "insert", "try on your own",
)
SCREEN_NAME_TOKENS = (
    "body", "setup", "artifact", "audit", "after", "segment", "try right now",
)


# ── Data types ────────────────────────────────────────────────────────────────

@dataclass
class Section:
    title: str
    start_line: int          # line index of `### 🎬 ...`
    end_line: int            # last line of the section (exclusive)
    body: str                # text between the header and the next section
    scene: str = ""          # "Camera" / "Screen" / "skip"
    paired_take_lines: list[int] = field(default_factory=list)


# ── Helpers ──────────────────────────────────────────────────────────────────

def find_script(episode: str) -> Path:
    """Resolve scripts/{episode}-*.md."""
    scripts_dir = PROJECT_ROOT / "scripts"
    matches = list(scripts_dir.glob(f"{episode}-*.md"))
    if not matches:
        sys.exit(f"✗ no script found matching scripts/{episode}-*.md")
    if len(matches) > 1:
        sys.exit(f"✗ multiple scripts match {episode}: {[m.name for m in matches]}")
    return matches[0]


def parse_sections(lines: list[str]) -> list[Section]:
    """Walk the file, return ordered list of Section objects from `### 🎬 ...` headers."""
    headers: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        m = SECTION_HEADER_RE.match(line)
        if m:
            headers.append((i, m.group(1).strip()))

    sections: list[Section] = []
    for idx, (line_i, title) in enumerate(headers):
        end = headers[idx + 1][0] if idx + 1 < len(headers) else len(lines)
        body = "\n".join(lines[line_i:end])
        sec = Section(title=title, start_line=line_i, end_line=end, body=body)

        # Detect paired-take headings inside this section
        for j in range(line_i, end):
            if PAIRED_TAKE_RE.match(lines[j]):
                sec.paired_take_lines.append(j)
        sections.append(sec)
    return sections


def infer_scene(section: Section) -> str:
    """Decide Camera or Screen for a section."""
    title_lower = section.title.lower()
    if any(tok in title_lower for tok in SKIP_SECTIONS):
        return "skip"

    # Cue-count signal (primary)
    cam = len(re.findall(r"\[CAMERA\b", section.body))
    show = len(re.findall(r"\[SHOW:", section.body))
    if cam or show:
        return "Screen" if show > cam else "Camera"

    # Name fallback (secondary)
    for tok in CAMERA_NAME_TOKENS:
        if tok in title_lower:
            return "Camera"
    for tok in SCREEN_NAME_TOKENS:
        if tok in title_lower:
            return "Screen"
    return "Camera"  # safe default


# ── Directive block templates ─────────────────────────────────────────────────

def block_start(scene: str, label: str) -> str:
    return (
        "---\n"
        "\n"
        f"## 🎬 START · SCENE: {scene}\n"
        "\n"
        f"**Begin recording. {scene} scene full-frame. {label} first.**\n"
        "\n"
        "---\n"
        "\n"
    )


def block_switch(scene: str, note: str = "") -> str:
    extra = f"\n**{note}**\n" if note else "\n"
    return (
        "---\n"
        "\n"
        "## 🎬 STOP · SWITCH · START\n"
        "\n"
        f"**New scene: {scene}.** Stop recording. Switch to {scene} scene. Start new take."
        f"{extra}"
        "\n"
        "---\n"
        "\n"
    )


def block_new_take(scene: str, note: str = "") -> str:
    return (
        "---\n"
        "\n"
        f"## 🎬 NEW TAKE — stay on {scene}\n"
        "\n"
        f"**Stop. Reset. {note} Still on {scene} scene.**\n"
        "\n"
        "---\n"
        "\n"
    )


def block_done(episode: str) -> str:
    return (
        "---\n"
        "\n"
        f"## 🎬 STOP · ✅ {episode} COMPLETE\n"
        "\n"
        f"**Stop recording. Episode {episode.split('-')[-1]} done. Confirm all clips landed in the recordings folder before closing OBS.**\n"
        "\n"
        "---\n"
        "\n"
    )


# ── Insertion plan ────────────────────────────────────────────────────────────

@dataclass
class Edit:
    """An insertion at `at_line` (insert before this line)."""
    at_line: int
    text: str
    kind: str
    description: str


def plan_inserts(sections: list[Section], episode: str, lines: list[str]) -> list[Edit]:
    """Compute the list of edits to apply. Returns Edits in reverse line order."""
    edits: list[Edit] = []
    prev_scene: str | None = None
    first_section = True

    for sec in sections:
        if sec.scene == "skip":
            continue

        scene = sec.scene
        section_label = sec.title.split("—")[0].strip()

        if first_section:
            edits.append(Edit(
                at_line=sec.start_line,
                text=block_start(scene, section_label),
                kind="start",
                description=f"START · {scene} (before '{sec.title}')",
            ))
            first_section = False
        elif scene != prev_scene:
            note = ""
            if "insert" in sec.title.lower():
                note = "Optional variant-specific insert — include only on the matching variant's cut."
            elif "audit" in sec.title.lower():
                note = "Verify-your-setup beat — needs the new chat showing on screen."
            elif "body" in sec.title.lower() or "setup" in sec.title.lower():
                note = "Multi-segment Screen-scene take. Presenter in PiP top-right."
            edits.append(Edit(
                at_line=sec.start_line,
                text=block_switch(scene, note),
                kind="switch",
                description=f"STOP · SWITCH → {scene} (before '{sec.title}')",
            ))
        else:
            # Same scene, new section — new clip but no scene change.
            edits.append(Edit(
                at_line=sec.start_line,
                text=block_new_take(scene, f"{section_label} next."),
                kind="new_take_section",
                description=f"NEW TAKE — stay on {scene} (before '{sec.title}')",
            ))

        # NEW TAKE between paired variant takes inside the section.
        for i, tk_line in enumerate(sec.paired_take_lines):
            if i == 0:
                continue  # the first paired take is opened by the section header itself
            # Read the take label off the line
            label_match = re.match(r"^\*\*TAKE\s+\d+[AB]\s*[—-]\s*([^*\[\(]+)", lines[tk_line])
            take_label = label_match.group(1).strip() if label_match else "next take"
            edits.append(Edit(
                at_line=tk_line,
                text=block_new_take(scene, f"{take_label} now."),
                kind="new_take",
                description=f"NEW TAKE — stay on {scene} (before '{lines[tk_line].strip()}')",
            ))

        prev_scene = scene

    # End-of-episode marker: insert before the first 📋 section header (Recording notes / Filming aid).
    # If none, append at end of file.
    end_insert_at: int | None = None
    for sec in sections:
        if sec.scene == "skip":
            end_insert_at = sec.start_line
            break
    if end_insert_at is None:
        end_insert_at = len(lines)
    edits.append(Edit(
        at_line=end_insert_at,
        text=block_done(episode),
        kind="done",
        description=f"STOP · COMPLETE (before line {end_insert_at})",
    ))

    # Apply in reverse line order so earlier insertions don't invalidate later indices.
    edits.sort(key=lambda e: e.at_line, reverse=True)
    return edits


def apply_inserts(lines: list[str], edits: list[Edit]) -> list[str]:
    out = lines[:]
    for ed in edits:
        block_lines = ed.text.splitlines(keepends=True)
        if not block_lines or not block_lines[-1].endswith("\n"):
            block_lines = ed.text.splitlines(keepends=False)
            block_lines = [bl + "\n" for bl in block_lines]
        out[ed.at_line:ed.at_line] = block_lines
    return out


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Insert OBS scene directives into an episode script")
    ap.add_argument("--episode", required=True, help="Episode ID, e.g. E02 or E04")
    ap.add_argument("--dry-run", action="store_true", help="Print what would change, don't write.")
    ap.add_argument("--force", action="store_true",
                    help="Strip existing directives and regenerate (creates .pre-directives.bak)")
    args = ap.parse_args()

    script_path = find_script(args.episode)
    text = script_path.read_text()
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"

    # Detect existing directives
    if DIRECTIVE_DETECT_RE.search(text):
        if not args.force:
            print(f"✗ {script_path.name} already has directives. Use --force to regenerate.")
            return 1
        # Strip them: drop any block of:  ---\n\n## 🎬 ...\n\n** ... **\n\n---\n
        backup = script_path.with_suffix(script_path.suffix + ".pre-directives.bak")
        backup.write_text(text)
        print(f"  📦 backup: {backup.name}")
        # Wholesale regex strip is brittle; do a line-walk.
        cleaned: list[str] = []
        i = 0
        while i < len(lines):
            # Look ahead for a directive block opening: a line `---\n` followed by `\n` then `## 🎬 `
            if (lines[i].rstrip() == "---"
                and i + 2 < len(lines)
                and lines[i + 1].strip() == ""
                and lines[i + 2].startswith("## 🎬 ")):
                # Skip until the closing `---\n`
                i += 3
                while i < len(lines) and lines[i].rstrip() != "---":
                    i += 1
                i += 1  # skip the closing ---
                # Also skip a single blank line following
                if i < len(lines) and lines[i].strip() == "":
                    i += 1
                continue
            cleaned.append(lines[i])
            i += 1
        lines = cleaned
        text = "".join(lines)

    sections = parse_sections(lines)
    for sec in sections:
        sec.scene = infer_scene(sec)

    plan = plan_inserts(sections, args.episode, lines)

    print(f"\nScript: {script_path.relative_to(PROJECT_ROOT)}")
    print(f"Sections detected: {len(sections)}")
    for sec in sections:
        marker = "▶" if sec.scene != "skip" else "↷"
        print(f"  {marker} {sec.title}  →  {sec.scene}")
        if sec.paired_take_lines:
            print(f"      (paired takes at lines: {sec.paired_take_lines})")

    print(f"\nDirective inserts ({len(plan)}):")
    # Print in forward order for readability
    for ed in sorted(plan, key=lambda e: e.at_line):
        print(f"  line {ed.at_line:>4}: [{ed.kind}] {ed.description}")

    if args.dry_run:
        print("\n(Dry run — no changes written.)")
        return 0

    # Write a backup if we haven't already (i.e., not --force path)
    backup = script_path.with_suffix(script_path.suffix + ".pre-directives.bak")
    if not backup.exists():
        backup.write_text(text)
        print(f"\n📦 backup: {backup.name}")

    new_lines = apply_inserts(lines, plan)
    script_path.write_text("".join(new_lines))
    print(f"\n✓ wrote {len(plan)} directives to {script_path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
