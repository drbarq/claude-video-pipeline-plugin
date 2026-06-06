"""
Validate an episode's theme JSON against the typed VideoTheme contract.

A per-episode theme is DATA (JSON). The compile-time TypeScript interface
validates nothing at the --props boundary, so this script shells `npx tsx` to run
videoThemeSchema.parse() (remotion/src/themes/schema.ts) on the JSON and exits
non-zero with the zod error on failure.

Accepts two shapes:
  - preset reference:  { "themeId": "blade_runner" }   (must be one of the 5 ids)
  - inline theme:      { "theme": { ...VideoTheme... } } (validated by the schema)

Usage:
    # Validate episodes/{episode}/renders/theme-{variant}.json:
    python .claude/skills/episode-theme/scripts/validate_theme.py --episode E04
    python .claude/skills/episode-theme/scripts/validate_theme.py --episode E04 --variant main

    # Validate an explicit file (e.g. a template):
    python .claude/skills/episode-theme/scripts/validate_theme.py \
      --file .claude/skills/episode-theme/templates/theme.example.json
"""

from pathlib import Path
import argparse
import json
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[4]  # project root
REMOTION_DIR = PROJECT_ROOT / "remotion"
SCHEMA_IMPORT = "./src/themes/schema"  # relative to REMOTION_DIR


def load_config() -> dict:
    """Read pipeline.config.json from the project root. Returns {} if absent."""
    cfg_path = PROJECT_ROOT / "pipeline.config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def resolve_theme_path(args) -> Path:
    """Resolve the theme JSON path from --file or --episode/--variant."""
    if args.file:
        return (Path(args.file) if Path(args.file).is_absolute()
                else (PROJECT_ROOT / args.file)).resolve()
    if not args.episode:
        raise SystemExit("  ✗ pass --file or --episode")
    return (PROJECT_ROOT / "episodes" / args.episode / "renders"
            / f"theme-{args.variant}.json").resolve()


VALID_IDS = {
    "engineer",
    "industrial_developer",
    "apple_vercel",
    "blade_runner",
    "notion_ish",
}


def validate_with_tsx(theme_obj: dict) -> int:
    """Shell `npx tsx` to run videoThemeSchema.parse() on the inline theme.

    The validator TS reads the theme JSON from stdin so no temp file is needed;
    idempotent. Exits non-zero printing the zod error on failure.
    """
    validator_ts = (
        f"import {{ videoThemeSchema }} from '{SCHEMA_IMPORT}';\n"
        "let raw = '';\n"
        "process.stdin.on('data', (c) => (raw += c));\n"
        "process.stdin.on('end', () => {\n"
        "  try {\n"
        "    const data = JSON.parse(raw);\n"
        "    videoThemeSchema.parse(data);\n"
        "    console.log('  \\u2713 theme is valid');\n"
        "    process.exit(0);\n"
        "  } catch (e) {\n"
        "    console.error('  \\u2717 theme validation failed:');\n"
        "    console.error(e instanceof Error ? e.message : String(e));\n"
        "    process.exit(1);\n"
        "  }\n"
        "});\n"
    )
    proc = subprocess.run(
        ["npx", "tsx", "--eval", validator_ts],
        cwd=str(REMOTION_DIR),
        input=json.dumps(theme_obj),
        capture_output=True,
        text=True,
    )
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return proc.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate an episode theme JSON")
    ap.add_argument("--episode", help='Episode ID, e.g. "E04"')
    ap.add_argument("--variant", default="main", help="Variant (default: main)")
    ap.add_argument("--file", help="Explicit theme JSON path (overrides --episode)")
    args = ap.parse_args()

    load_config()  # established pattern; reserved for future per-project overrides

    theme_path = resolve_theme_path(args)
    if not theme_path.exists():
        print(f"  ✗ theme file not found: {theme_path}", file=sys.stderr)
        return 1

    print(f"  Theme file: {theme_path}")
    try:
        payload = json.loads(theme_path.read_text())
    except json.JSONDecodeError as e:
        print(f"  ✗ not valid JSON: {e}", file=sys.stderr)
        return 1

    # Preset-reference shape: { "themeId": "<one of 5>" }
    if "themeId" in payload and "theme" not in payload:
        tid = payload["themeId"]
        if tid in VALID_IDS:
            print(f"  ✓ themeId {tid!r} is a known preset")
            return 0
        print(
            f"  ✗ unknown themeId {tid!r}. Must be one of: "
            f"{', '.join(sorted(VALID_IDS))}",
            file=sys.stderr,
        )
        return 1

    # Inline-theme shape: { "theme": {...} } or a bare VideoTheme object.
    theme_obj = payload.get("theme", payload)
    print("  Validating inline theme against videoThemeSchema (npx tsx)...")
    return validate_with_tsx(theme_obj)


if __name__ == "__main__":
    sys.exit(main())
