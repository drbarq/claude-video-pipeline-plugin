# Component catalogue — what's available and when to use it

Every component is implemented in `remotion/src/components/{Name}.tsx`.
The data-driven master `EpisodeOverlays` wires them up from the per-episode
config. You shouldn't need to touch the component source for normal episode
work — author the config, that's it.

## The locked register

Engineer-documentary, dark. Geist sans + JetBrains Mono. Warm amber accent
`#D4A24C`. Spring-driven motion (not easing-driven). Depth-shaded SVG with
gradient + offset duplicate. Drop shadows that cast onto video below. The
TextureLayer (vignette + grain + amber register strip) runs the full
duration of every episode automatically — you don't configure it directly.

**Anti-patterns:** linear easing, single-element opacity fades, uniform SVG
stroke width, flat fills, Math.random for particles, anything that covers
the full frame.

## Components

### `TitleCollision` → driven by `title` config

Upper-right title chip with per-character stagger entry and clip-path wipe.
Persists ~14s then fades. Used once per episode at the open.

### `ChapterCard` → driven by `chapters` config

Lower-left strip showing `CHAPTER / THE LABEL` with character stagger and
expanding accent rule. 3.5s holds. Used 3–5 times per episode to mark
structural beats.

### `KeyTermChip` → driven by `key_terms` config

Upper-right chip with typewriter character reveal of the term + definition
fade-in. Clip-path wipe entrance, drop shadow. Used 2–4 times per episode for
vocabulary moments.

### `PermissionLadder` → driven by `ladder` config

Lower-right 3-rung permission ladder with depth-shaded rails, numbered
badges, and active-rung glow via SVG `feGaussianBlur + feMerge`. Stagger
spring on each rung's entrance bottom-up, then the active rung lights up
with `interpolateColors` + scale bump. Used when the script references a
tiered / ladder concept.

### `Schematic` → driven by `schematic` config

Right-half PIP panel with depth-shaded padlock + key floating in with motion
blur trail. Faint amber grid background, SVG glow filter on the keyhole
pulse, `@remotion/noise`-driven idle micro-motion. Used once per episode at
the "mental model" beat. Currently only `kind: "padlock"`; add more variants
to `Schematic.tsx` for other metaphors.

### `PermissionDialogTakeover` → driven by `permission_dialog` config

Lower-right card mimicking a system permission dialog. Three rows
(`Always allow / Once / Deny`) with mono kbd shortcut chips, each row
entering with a staggered spring + clip-path wipe. Used when a real
permission popup appears in the screen recording.

### `PromptUnderline` → driven by `prompt_underline` config

Thin amber underline drawn at specific pixel coords. Strokes on over 300ms.
Used to highlight a prompt sentence on-screen during a demo.

### `NetworkClosure` → driven by `network_closure` config

Right-half PIP with a glowing center hub node, 3 satellite nodes
connected by lines, with amber particle dots animating along each line
outward and back. SVG radial gradient for the hub glow. Used at the
episode closer.

### `TextureLayer` → always present, auto-configured

Vignette (radial gradient corners), film grain (`feTurbulence` driven by
frame seed), and a 2px amber register strip at y=96% of frame that pulses
on chip-fire moments and dims during emphasis windows. Always rendered on
top. Not directly configurable in `animations.json` — its coordination
arrays are auto-derived.

## When a component doesn't exist for your episode's beat

Two options:

1. **Skip it.** Restraint is the register. If the episode doesn't have an
   obvious moment for a schematic, a network closer, etc., just omit it.
   The E05 worked example uses every section because its brief called for the
   full kit. Most episodes won't.

2. **Add a new variant.** If your episode needs a metaphor that doesn't
   exist yet — `schematic.kind = "file-tree"`, a new beat-specific
   component, etc. — edit the relevant component file and add it. Always
   update `episode-config-schema.ts` to expose the new option. Don't fork
   the component; extend it.

## Studio preview

For iterating on a component in isolation:

```bash
cd remotion
npx remotion studio
```

Studio loads `Root.tsx` and renders each composition with its `defaultProps`.
Useful for one-off experiments. For full-episode previews, render the
`EpisodeOverlays` composition with `--props=$(cat episodes/{ep}/renders/animations-{variant}.json | jq '{config: .}')`.
