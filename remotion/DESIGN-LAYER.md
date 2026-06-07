# The Design Layer

This document explains the **design layer** introduced into the Remotion package: what
it is, why it is structured the way it is, and how a theme reaches a component at render
time. It exists so the rationale travels with the code — if you change anything here,
read this first.

> **Status:** **WIRED IN.** The design layer now drives the real episode render path.
> `EpisodeOverlays` resolves a per-episode theme and wraps its output in `ThemeProvider`;
> the title / key-term / identity overlays render through the **kit** components (bold,
> portrait-authored), and `visualize_episode.py` passes `theme-{variant}.json` +
> resolution into `--props`. The two Remotion entries were unified into one
> (`src/index.ts` → `Root`), the `node:fs` bundle bug is fixed (see §4), and the legacy
> `TextureLayer` film aesthetic is now opt-in via the `texture` config flag. The legacy
> `src/theme.ts` still exists (springs/easings live there), but the 16 overlay components
> read colour/typography through `useTheme()`/`useFonts()`, not a static import. What
> remains (full legacy-component removal, a manifest router) is tracked in §5.

---

## 1. Two layers: process layer vs design layer

The package now contains two cooperating but independent layers.

### Process layer (pre-existing)
The data-driven episode pipeline. An episode's overlay *timing and content* is authored
by `episode-visualize` into `renders/{episode}/animations-{variant}.json`, which
`visualize_episode.py` inlines via Remotion `--props` into the `EpisodeOverlays`
composition. `EpisodeOverlays.tsx` walks that config and drives the 18 legacy components
in `src/components/`. This layer answers **"what happens, and when."**

Key files: `src/EpisodeOverlays.tsx`, `src/episode-config-schema.ts`,
`src/components/*`, `src/theme.ts` (legacy springs + the legacy engineer token set the
16 legacy components consume).

### Design layer (this PR)
A parallel, self-contained **look-and-feel** system. It answers **"what does it look
like"** — palette, typography, spatial tokens, contrast-safe text colors, fonts — and is
deliberately decoupled from timing. A `VideoTheme` is a flat bag of design tokens; a set
of generic, theme-aware components (the *kit*) render *any* theme legibly.

Key directories:

| Path | Role |
|------|------|
| `src/themes/types.ts` | `VideoTheme` interface — the **single compile-time source of truth**. |
| `src/themes/schema.ts` | `videoThemeSchema` (zod) — the **runtime/JSON validation contract**, a mirror of `types.ts` with compile-time drift guards. |
| `src/themes/registry.ts` | `themes` / `themeList` / `getTheme` / `DEFAULT_THEME_ID` — maps the 5 `ThemeId`s to presets. |
| `src/themes/context.tsx` | `ThemeProvider` + `useTheme()` + `useFonts()` — how components read the active theme. |
| `src/themes/contrast.ts` | WCAG contrast helpers (`onSurface`, `onBg`, `bestText`, `surfaceShadow`, …). |
| `src/themes/presets/*` | The 5 concrete themes (1 authored default + 4 remstyle-generated). |
| `src/kit/*` | Generic theme-aware components + the `KitPreview` proof composition. |
| `src/fonts.ts`, `src/motion.ts` | Shared infra: font loading (`themeFonts`/`FAMILY_MAP`) and spring/animation primitives the kit imports as `../fonts` / `../motion`. |

The two layers do not share code paths. The legacy components still import the legacy
`src/theme.ts`; the kit components only ever read theme through `useTheme()`/`useFonts()`.
This separation is what makes PR #1 non-breaking.

---

## 2. Root theme + per-episode `theme.json`

There are two tiers of theme selection.

### Root / preset themes (code)
Five named presets live under `src/themes/presets/` and are registered in
`src/themes/registry.ts` under the `ThemeId` union:

| `ThemeId` | Character | Notes |
|-----------|-----------|-------|
| `engineer` | Dark engineering-documentary (default) | **Hand-authored** (derived from legacy `theme.ts`), not remstyle-generated. Sole `Geist` consumer. `DEFAULT_THEME_ID`. |
| `industrial_developer` | Dark tech | remstyle-generated. |
| `apple_vercel` | Light minimalist / blue accent | remstyle-generated. **Light-theme legibility regression case.** |
| `blade_runner` | Cyberpunk neon (Orbitron / Fira Code) | remstyle-generated. Custom `neonGlow`; **dark-surface** regression case. |
| `notion_ish` | Editorial light / serif (Lora) | remstyle-generated. Exercises the optional `serif` + `subhead` paths. |

Presets use `satisfies VideoTheme` (importing the type from `../types`) so the compiler
catches drift, while keeping `elevation: "…" as const` so `satisfies` narrows correctly.
The remstyle-generated files keep their `Do not edit; auto-generated` header; only the
trailing per-file `export type VideoTheme = typeof …` alias was stripped (the canonical
type lives once in `types.ts`).

### Per-episode theme (data — JSON)
An episode does **not** edit code to pick a look. A theme is **data**, authored as JSON in
`episodes/{episode}/renders/theme-{variant}.json`, in one of two shapes:

```jsonc
// Mode A — reference a preset by id:
{ "themeId": "blade_runner" }

// Mode B — inline a full, custom VideoTheme:
{ "theme": { "version": 1, "themeName": "…", "palette": {…}, "typography": {…}, "spatial": {…} } }
```

The typed `VideoTheme` (`types.ts`) is the **compile-time contract**; `videoThemeSchema`
(`schema.ts`) is the **runtime contract** that validates inline JSON at the `--props`
boundary — because a TypeScript interface validates nothing at runtime. The two are kept
in lockstep by the bidirectional `z.infer <-> VideoTheme` drift guards at the bottom of
`schema.ts`. `types.ts` is the source of truth; if they ever disagree, fix the schema to
match the type.

The `episode-theme` skill (`.claude/skills/episode-theme/`) authors and validates this
JSON: `scripts/validate_theme.py` shells `npx tsx` to run `videoThemeSchema.parse()`
against the file, exiting non-zero with the zod error on failure. This is what the `tsx`
devDependency is for. `templates/theme.example.json` is the `engineer` preset serialized
in the `{ "theme": {…} }` shape, as a starting point for a custom theme.

---

## 3. Input-prop injection (how a theme reaches a component)

Theme reaches components **only** at render, via Remotion input props — never through a
static theme import in a component. The full chain:

```
theme-{variant}.json  (data)
        │
        ▼  visualize/render shells:  --props "$(cat …/theme-main.json)"
Remotion merges --props JSON into the composition's defaultProps
        │
        ▼  schema={ z.object({ themeId: themeIdEnum.optional(),
        │                      theme:   videoThemeSchema.optional() }) }
videoThemeSchema VALIDATES the inline theme at the --props boundary
        │
        ▼  inside KitPreview:
const resolved = props.theme               // (1) inline JSON wins
  ? (props.theme as VideoTheme)
  : getTheme(props.themeId ?? DEFAULT…)    // (2) preset id, else (3) engineer
        │
        ▼
<ThemeProvider theme={resolved}>           // context.tsx
        │
        ▼
useTheme() / useFonts()                     // every kit component reads here
```

**Resolution precedence** (single source of truth, lives in `KitPreview`):

1. `props.theme` — an inline custom `VideoTheme` (the per-episode `theme.json` data path),
   validated by `videoThemeSchema` at the boundary.
2. `props.themeId` — a preset lookup via `getTheme`.
3. `DEFAULT_THEME_ID` (`engineer`) — the fallback. A `{}` or partial props object
   degrades to the default; it never crashes.

This is intentionally the **repo-idiomatic per-composition `schema` + `defaultProps`**
pattern that `EpisodeOverlays` already uses — *not* a Root-level `getInputProps()`. A
Root-level call would force one theme across every composition and bypass per-composition
Studio editing/validation. With the per-composition schema, `--props` is type-checked,
Studio-editable, and uses exactly the mechanism `visualize_episode.py` already drives
`EpisodeOverlays` with.

`ThemeProvider` (`context.tsx`) memoizes `{ theme, fonts: themeFonts(theme) }`.
`useTheme()`/`useFonts()` fall back to the `engineer` default when there is no provider —
this is intentional so a stray component never renders unstyled.

---

## 4. Kit vs legacy

The kit is a **new, generic** component set. It does not replace the legacy components in
PR #1; it lives next to them.

| | Legacy | Kit |
|-|--------|-----|
| Location | `src/components/` | `src/kit/` |
| Theme source | legacy `src/theme.ts` (static import) | `useTheme()` / `useFonts()` only |
| Driven by | `EpisodeOverlays` + `animations-*.json` | `KitPreview` (sequences components directly) |
| Count | 18 components | 6 kit components + `KitPreview` (proof) + `Backdrop` (preview-only) + `preview-data.ts` |

**Name collisions are resolved by directory, not rename.** Both trees contain a
`KeyTermChip.tsx` and a `TitleCard.tsx`. The legacy `KeyTermChip` (typewriter +
`calcKeyTermChipMetadata`, registered as composition id `KeyTermChip`) and the kit's
simpler `KeyTermChip` (`{term, definition}`) coexist because they sit in different
folders. The rule: any **Studio composition id** for a kit component MUST be prefixed
`Kit-` or nested under the `kit-themes` Folder — never a bare `KeyTermChip`.

### The proof composition (the render-path proof)
`src/kit/KitPreview.tsx` is a single parameterized composition, registered in its own
**separate entry** — `src/kit-index.ts` (`registerRoot(KitRoot)`) → `src/kit/KitRoot.tsx`:

- **Surface 1 — `KitPreview`**: one `<Composition id="KitPreview">` with the theme schema
  and `defaultProps={{ themeId: 'engineer' }}`. Its body resolves the theme (precedence
  above), wraps in `ThemeProvider`, and runs a `<Sequence>`-staged montage of the kit
  (TitleCard → MediaFrame → KeyTermChip → TextOverlay → LowerThird + StepBadge),
  540 frames @ 30 fps. This is the composition a future episode/test renders with
  `--props '{"themeId":"blade_runner"}'` or inline `'{"theme":{…}}'`, proving the JSON-
  theme-via-input-props contract end to end.
- **Surface 2 — `<Folder name="kit-themes">`**: the same component mapped over `themeList`
  into `Kit-engineer`, `Kit-industrial-developer`, `Kit-apple-vercel`, `Kit-blade-runner`,
  `Kit-notion-ish`, so all five themes are scrubbable side-by-side in Studio.

Both surfaces are **portrait 1080×1920** — which is now also the pipeline default
(`pipeline.config.json` ships `1080×1920` + `crop:"center"`). The render canvas resolution
flows in per-render via `props.resolution` (from `render.resolution`), so the kit and the
episode overlays share one aspect. Landscape is still possible (set the config back and the
crop-to-aspect render handles it), but the kit is authored portrait-first.

> **The `node:fs` bundle bug — and the real fix (resolved).** Historically `src/Root.tsx`
> imported `node:fs` / `node:path` at module top level (`loadResolution()` read
> `pipeline.config.json`). A `node:` import cannot resolve in Remotion's browser bundle, so
> `npx remotion compositions src/index.ts` failed with `UnhandledSchemeError`. The kit
> briefly lived in its own entry (`src/kit-index.ts` → `KitRoot.tsx`) to sidestep it.
>
> **The fix is NOT what was originally planned.** Moving `loadResolution()` *into*
> `calculateMetadata` does **not** help: in Remotion 4.0.290 `calculateMetadata` runs in
> the **browser bundle** (headless Chromium via `window.remotion_calculateComposition`),
> not in Node — verified against `node_modules/remotion/dist/cjs/Composition.d.ts`. A
> static `node:fs` import breaks webpack *parsing* regardless of where it's called. The
> actual fix: **delete the `node:` imports entirely** and pass resolution in via `--props`
> (the same mechanism `EpisodeOverlays` already uses for its config). `calculateMetadata`
> *can* return `width`/`height` (`CalcMetadataReturnType` allows them), so each composition
> reads `props.resolution` with a literal portrait fallback. With no `node:` import, the
> two entries were unified — `KitPreview` + the `kit-themes` Folder now live in `Root`, and
> `src/kit-index.ts` / `KitRoot.tsx` were deleted. `remotion.config.ts` still has **no
> webpack override**.

---

## 5. What's done, and what still remains

**Done (the wiring):**

- **`node:fs` bundle bug fixed + entries unified.** `node:` imports removed from
  `Root.tsx`; resolution flows via `--props` and each composition's `calculateMetadata`.
  `KitPreview` + the `kit-themes` Folder folded into `Root`; `src/kit-index.ts` and
  `KitRoot.tsx` deleted. `npx remotion compositions src/index.ts` bundles with no override.
- **`episode-visualize` migrated onto the design layer.** `visualize_episode.py` reads
  `episodes/{ep}/renders/theme-{variant}.json` (`{themeId}` or `{theme}`) and inlines it,
  plus `render.resolution`, into the `EpisodeOverlays` `--props`. `EpisodeOverlays`
  resolves the theme (KitPreview's precedence) and wraps its output in `ThemeProvider`.
- **Overlays render through the kit.** `EpisodeOverlays` now renders the **kit** `LowerThird`
  (title + identity) and kit `KeyTermChip` instead of the small legacy chips. The remaining
  legacy components (ladder, schematic, etc.) read theme via `useTheme()`/`useFonts()`.
- **Vertical is the default.** `pipeline.config.json` ships `1080×1920` + `crop:"center"`;
  `render_episode.py` crops-to-aspect and `visualize_episode.py` scales the overlay master
  to the source's real dimensions (no more hardcoded 1920×1080).
- **`TextureLayer` is opt-in.** The engineer film aesthetic (vignette + grain + accent
  register strip) is gated behind `config.texture` (default `false`).

**Still remaining (not blocking):**

- **Remove / relocate the legacy tree.** The legacy components and `src/theme.ts` still
  exist (springs/easings + the components not yet replaced by kit equivalents). Fold or
  delete them once the kit covers every role.
- **Unify the duplicated token sets.** The 4 remstyle themes live in **two** places:
  `src/themes/presets/*` (renderer) and `designs/*/theme.ts` (asset-prompt generator) —
  currently *copies* (a drift trap). Pick one canonical source. (`engineer` exists only as
  a preset, so `npm run prompts -- engineer` is unavailable; the generator only knows the
  4 themes under `designs/`.)
- **Manifest router (optional).** The lab's `OverlayManager` / manifest-driven router /
  `Timeline` are not here — `EpisodeOverlays` walks the config directly. Bring them over
  only if an episode needs routing beyond the current config schema.

> **Shipped in PR #1 and working** (corrected): `scripts/gen-asset-prompts.ts` + the
> `designs/` preset catalog + `src/specs/E0X-manifest.json`. `npm run prompts --
> <industrial_developer|apple_vercel|blade_runner|notion_ish>` emits theme-colored asset
> prompts today. The `episode-theme` skill (`generate_theme.py` + `validate_theme.py`) is
> scaffolded but not yet wired into `episode-visualize` (PR #2).

---

## Invariants to preserve (do not regress)

These were proven in the remstyle lab and are easy to silently break:

- **WCAG luminance blue coefficient is `0.0722`** (not `0.4722`). `contrast.ts` line 25
  uses `0.2126 / 0.7152 / 0.0722`. `contrast.test.ts` locks `contrastRatio(black, white)
  ≈ 21` as the regression guard.
- **`@remotion/google-fonts` module names are PascalCase** via the `"./*"` export:
  `Inter`, `JetBrainsMono`, `FiraCode`, `Lora`, `Orbitron`, `Geist`. `loadFont(...)`
  returns `{ fontFamily }`. An **unmapped** font label must log loudly (`console.error`),
  never silently fall back. `fonts.test.ts` guards this.
- **Remotion `<Folder name>` and `<Composition id>` accept only `a-z A-Z 0-9` and `-`** —
  no underscores, spaces, or dots. `ThemeId`s use underscores, so they are slugged for
  ids: `id.replace(/_/g, '-')`.
- **Components read theme via `useTheme()`/`useFonts()` only** — never a static theme
  import. Never hardcode `palette.bg` as on-surface text (that only works for dark-bg /
  light-surface). Use `onSurface()` / `onBg()` / `bestText()` so light **and** dark themes
  stay legible.
- **Remotion stays pinned at `4.0.290`** (the lab was `4.0.380`). The code is
  version-agnostic; match the pipeline's installed version, do not bump it.
- **`types.ts` is the single source of truth** for the theme shape. `schema.ts` mirrors
  it with compile-time drift guards; presets `satisfies VideoTheme`. If the two diverge,
  fix the schema to match the type.
