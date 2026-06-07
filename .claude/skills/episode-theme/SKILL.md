---
name: episode-theme
description: >
  Pick or author the visual DESIGN THEME for an episode's overlays (engineer,
  industrial_developer, apple_vercel, blade_runner, notion_ish) or hand-author a
  custom theme JSON. Use when the user says "set the theme for E04", "use the
  blade runner look", "make a custom theme", "change the episode design", "what
  themes are available". Runs AFTER episode-visualize authors overlay timing and
  BEFORE episode-render; the chosen theme reaches the renderer via Remotion input
  props validated against the typed VideoTheme contract.
---

# Episode Theme — Pick or Author the Design System

## 1. Purpose

A per-episode theme is **DATA (JSON)**, not a code edit. The typed `VideoTheme`
(the zod `videoThemeSchema` in `remotion/src/themes/schema.ts`, mirroring
`remotion/src/themes/types.ts` — the single source of truth) is the **validation
contract**. The theme reaches the render through Remotion input props:

```
--props '{"theme": <theme.json>}'  ->  videoThemeSchema validates at the boundary
                                    ->  ThemeProvider  ->  useTheme()/useFonts()
```

No component ever statically imports a theme; the theme is injected at render
time. Switching looks is a JSON change, never a source change.

> **Scope (PR #1):** this skill ships the theme picker, the JSON validation
> contract, and the `KitPreview` proof composition. Wiring the theme JSON into
> the actual `EpisodeOverlays` / `visualize_episode.py` render path is **PR #2**.

## 2. Available presets

| id (data)              | look                                   | fonts                  |
| ---------------------- | -------------------------------------- | ---------------------- |
| `engineer` (default)   | dark engineer-documentary              | Geist / JetBrains Mono |
| `industrial_developer` | dark tech, tan canvas, utility orange  | Inter / JetBrains Mono |
| `apple_vercel`         | light minimalist, Vercel blue          | Inter / JetBrains Mono |
| `blade_runner`         | cyberpunk neon (magenta/cyan, glow)    | Orbitron / Fira Code   |
| `notion_ish`           | editorial light, serif headlines       | Lora / Inter / Fira Code |

Ids use **underscores** in data (`notion_ish`) but **slug to dashes** for
Remotion composition ids (`Kit-notion-ish`). Folder/Composition ids accept only
`[A-Za-z0-9-]`.

## 3. Mode A — pick a PRESET

Write a one-line preset reference into the episode's render config:

```json
{ "themeId": "blade_runner" }
```

Save it at `episodes/{episode}/renders/theme-{variant}.json` (e.g.
`episodes/E04/renders/theme-main.json`).

## 4. Mode B — author a CUSTOM theme

1. Copy `templates/theme.example.json` (the engineer preset serialized in the
   inline `{ "theme": {...} }` shape).
2. Edit `palette` (6 hex colors), `typography` (font labels + size scale), and
   `spatial` (radius/borderWidth/padding/elevation, optional `neonGlow`).
3. Save it as `episodes/{episode}/renders/theme-{variant}.json`.
4. Hand it to Claude for a taste pass (contrast, hierarchy, font pairing).

**Font labels must be already-loaded families** in `remotion/src/fonts.ts`:
`Geist`, `Inter`, `JetBrains Mono`, `Fira Code`, `Lora`, `Orbitron`. An unmapped
label logs a loud `console.error` and falls back — add new families to
`fonts.ts` first.

## 4b. Mode C — derive a theme from a REFERENCE IMAGE

Give the generator an episode reference frame/screenshot; it extracts a
deterministic color palette via simple quantization and writes a starter
`theme.json` with placeholder typography/spatial tokens plus a
`_claude_instructions` block:

```bash
python .claude/skills/episode-theme/scripts/generate_theme.py \
  --episode E04 --image episodes/E04/reference.png
```

The script does only the mechanical half (palette from pixels). It then hands
off to **Claude** to fill the tokens an image can't literally yield — fonts,
radius, elevation, optional `neonGlow`, a real `themeName` — per the embedded
`_claude_instructions`. Remove that key and run the validator (§5) before render.

> Pillow (PIL) is optional: if absent, the script writes a neutral placeholder
> palette and a loud note instead of failing, so Claude can fill the palette
> from the reference image directly.

## 5. Validate (must pass before render)

```bash
python .claude/skills/episode-theme/scripts/validate_theme.py --episode E04
# or validate a specific file:
python .claude/skills/episode-theme/scripts/validate_theme.py --file path/to/theme.json
```

It shells `npx tsx` to run `videoThemeSchema.parse()` against the JSON and exits
non-zero with the zod error on failure. Both the preset shape
(`{ "themeId": ... }`) and the inline shape (`{ "theme": {...} }`) are accepted.

## 6. Preview

```bash
# Studio: open KitPreview (parameterized) or the kit-themes/Kit-{slug} contact sheet
npx remotion studio

# Render a theme check end-to-end via input props:
npx remotion render KitPreview out/theme-check.mov \
  --props "$(cat episodes/E04/renders/theme-main.json)"
```

`KitPreview` is the parameterized proof composition: it resolves the theme from
props (inline `theme` > `themeId` preset > engineer default) and sequences the
whole kit (TitleCard, MediaFrame, KeyTermChip, TextOverlay, LowerThird,
StepBadge) so you can confirm legibility under the chosen look.

## 7. Hand-off

PR #2 wires this theme JSON into the `EpisodeOverlays` / visualize render path.
In PR #1 the theme is validated here and previewed via `KitPreview` only.

## Referenced files

- `scripts/generate_theme.py` — turns a reference image into a starter
  `theme.json`: deterministic palette via simple quantization (Pillow optional)
  plus placeholder typography/spatial tokens and a `_claude_instructions` block
  for Claude to refine.
- `scripts/validate_theme.py` — resolves the theme JSON, shells `npx tsx` to run
  `videoThemeSchema.parse()`, exits non-zero with the zod error on failure.
- `templates/theme.example.json` — the engineer preset in the inline
  `{ "theme": {...} }` shape an episode author edits.
