"""
Turn an episode REFERENCE IMAGE into a starter theme.json.

A per-episode theme is DATA (JSON). This script does the *mechanical* half of
authoring a custom theme: it extracts a deterministic color palette from a
reference screenshot/frame via simple color quantization, slots those colors
into the VideoTheme palette shape, and emits a JSON file with PLACEHOLDER
typography / spatial tokens for Claude (or a human) to refine by taste.

It is deliberately a STUB:
  - Palette extraction is a simple, deterministic quantizer (most-common
    quantized colors, sorted by luminance) — NOT perceptual clustering. Good
    enough to seed bg/surface/fg/accent; a human/Claude refines from there.
  - Typography + spatial tokens are inferred placeholders. The script CANNOT see
    fonts or radii in a raster image, so it writes sensible defaults and a
    `_claude_instructions` block telling Claude exactly which tokens to fill.

Pillow (PIL) is OPTIONAL. If installed, real pixels are quantized. If absent,
the script still runs and writes a neutral placeholder palette plus a loud note
so the pipeline never hard-fails on a missing dep.

The output is ALWAYS run through validate_theme.py's contract afterwards:
    python .../validate_theme.py --file episodes/E04/renders/theme-main.json

Usage:
    python .claude/skills/episode-theme/scripts/generate_theme.py \
      --episode E04 --image episodes/E04/reference.png

    # explicit output path:
    python .claude/skills/episode-theme/scripts/generate_theme.py \
      --image ref.png --out /tmp/theme.json --name "E04 Custom"
"""

from collections import Counter
from pathlib import Path
import argparse
import json
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[4]  # project root


def load_config() -> dict:
    """Read pipeline.config.json from the project root. Returns {} if absent."""
    cfg_path = PROJECT_ROOT / "pipeline.config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _hex(rgb) -> str:
    r, g, b = rgb
    return f"#{r:02X}{g:02X}{b:02X}"


def _luminance(rgb) -> float:
    # Simple perceived luminance for ordering swatches dark->light.
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# Neutral, theme-valid fallback used when PIL is missing or the image is unreadable.
PLACEHOLDER_PALETTE = {
    "bg": "#0E1014",
    "surface": "#161A20",
    "border": "#22262C",
    "fg": "#F5F2EC",
    "fgMuted": "#9CA0A8",
    "accent": "#D4A24C",
}


def quantize_palette(image_path: Path) -> dict:
    """Deterministic palette from a reference image via simple quantization.

    Strategy (placeholder, not perceptual):
      1. downscale, snap each channel to a coarse grid (quantize),
      2. count quantized colors,
      3. order distinct colors by luminance,
      4. pick darkest -> bg, next -> surface, a mid -> border/fgMuted,
         lightest -> fg, and the most-saturated frequent color -> accent.

    Returns a 6-key palette. Falls back to PLACEHOLDER_PALETTE on any failure.
    """
    try:
        from PIL import Image  # optional dependency
    except ImportError:
        print(
            "  ! Pillow (PIL) not installed — writing PLACEHOLDER palette.\n"
            "    Install with `pip install Pillow` for real palette extraction,\n"
            "    or have Claude fill the palette from the reference image directly.",
            file=sys.stderr,
        )
        return dict(PLACEHOLDER_PALETTE)

    try:
        img = Image.open(image_path).convert("RGB")
    except Exception as e:  # noqa: BLE001 - any read error -> safe fallback
        print(f"  ! could not read image ({e}) — writing PLACEHOLDER palette.",
              file=sys.stderr)
        return dict(PLACEHOLDER_PALETTE)

    img.thumbnail((128, 128))
    step = 32  # coarse 8-level-per-channel grid -> deterministic buckets

    def snap(v: int) -> int:
        return min(255, (v // step) * step + step // 2)

    counts: Counter = Counter()
    for r, g, b in img.getdata():
        counts[(snap(r), snap(g), snap(b))] += 1

    if not counts:
        return dict(PLACEHOLDER_PALETTE)

    distinct = [c for c, _ in counts.most_common()]
    by_lum = sorted(distinct, key=_luminance)

    darkest = by_lum[0]
    lightest = by_lum[-1]
    mid = by_lum[len(by_lum) // 2]
    surface = by_lum[1] if len(by_lum) > 1 else darkest
    fg_muted = by_lum[max(0, len(by_lum) - 2)] if len(by_lum) > 2 else lightest

    # accent = most saturated among the frequent colors (max-min channel spread)
    def saturation(c):
        return max(c) - min(c)

    accent = max(distinct[: min(8, len(distinct))], key=saturation)

    return {
        "bg": _hex(darkest),
        "surface": _hex(surface),
        "border": _hex(mid),
        "fg": _hex(lightest),
        "fgMuted": _hex(fg_muted),
        "accent": _hex(accent),
    }


def build_theme(palette: dict, name: str) -> dict:
    """Assemble a full VideoTheme with inferred-placeholder typography/spatial.

    The palette is data-derived; everything else is a sensible default the
    `_claude_instructions` block asks Claude to refine. The shape matches
    remotion/src/themes/types.ts so validate_theme.py passes once the
    `_claude_instructions` key is stripped (it is non-schema metadata).
    """
    return {
        "theme": {
            "version": 1,
            "themeName": name,
            "palette": palette,
            "typography": {
                "sans": "Inter",      # PLACEHOLDER — Claude infers from the look
                "mono": "JetBrains Mono",
                "scale": {
                    "hero": 64,
                    "headline": 32,
                    "subhead": 24,
                    "body": 20,
                    "code": 18,
                },
            },
            "spatial": {
                "radius": 8,          # PLACEHOLDER — soft=16-24, sharp/tech=0-8
                "borderWidth": 1,
                "padding": 16,
                "elevation": "flat",  # PLACEHOLDER — "shadow" for soft/light looks
            },
        },
        "_claude_instructions": (
            "STARTER theme generated from a reference image. The PALETTE is "
            "machine-extracted (deterministic quantization) — sanity-check it "
            "against the reference and fix any swatch that reads wrong "
            "(bg/surface darkest, fg lightest, accent the dominant brand color). "
            "Then INFER the tokens the image cannot literally yield: pick "
            "typography.sans/mono (and optional serif) from "
            "remotion/src/fonts.ts (Geist, Inter, JetBrains Mono, Fira Code, "
            "Lora, Orbitron) to match the vibe; set spatial.radius (sharp tech "
            "~0-8, soft/consumer ~16-24), spatial.elevation ('shadow' for "
            "light/soft, 'flat' for hard-edged), and an optional spatial.neonGlow "
            "box-shadow for neon looks. Set a descriptive themeName. REMOVE this "
            "_claude_instructions key, then run validate_theme.py to confirm the "
            "VideoTheme contract passes before rendering."
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Generate a starter theme.json from a reference image"
    )
    ap.add_argument("--image", required=True, help="Path to the reference image")
    ap.add_argument("--episode", help='Episode ID, e.g. "E04" (sets default --out)')
    ap.add_argument("--variant", default="main", help="Variant (default: main)")
    ap.add_argument("--out", help="Explicit output path (overrides --episode)")
    ap.add_argument("--name", help="themeName (default derived from --episode)")
    args = ap.parse_args()

    load_config()  # established pattern; reserved for per-project overrides

    image_path = (Path(args.image) if Path(args.image).is_absolute()
                  else (PROJECT_ROOT / args.image)).resolve()
    if not image_path.exists():
        print(f"  ✗ reference image not found: {image_path}", file=sys.stderr)
        return 1

    if args.out:
        out_path = (Path(args.out) if Path(args.out).is_absolute()
                    else (PROJECT_ROOT / args.out)).resolve()
    elif args.episode:
        out_path = (PROJECT_ROOT / "episodes" / args.episode / "renders"
                    / f"theme-{args.variant}.json").resolve()
    else:
        print("  ✗ pass --out or --episode", file=sys.stderr)
        return 1

    name = args.name or (
        f"{args.episode} Custom" if args.episode else "Custom Theme"
    )

    print(f"  Reference image: {image_path}")
    palette = quantize_palette(image_path)
    theme = build_theme(palette, name)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(theme, indent=2) + "\n")

    print(f"  ✓ wrote starter theme: {out_path}")
    print("    palette: " + ", ".join(f"{k}={v}" for k, v in palette.items()))
    print(
        "  Next: have Claude fill typography/spatial per _claude_instructions, "
        "remove that key, then run validate_theme.py."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
