# Visual System

**Status:** The overlay design system. Implementations should treat this as source of truth.
Real per-episode animation choices are made post-refine via `episode-visualize`, which writes
`episodes/{episode}/renders/animations-{variant}.json`. This doc defines the shared visual language
those configs draw on.

---

## 0. Design north star

**Engineer's diagram for structure. Whiteboard sketch for concept. Both as restrained overlays on top of the presenter — never replacing them.**

Two registers, one voice. The voice is dry, direct, slightly editorial. The visual treatment must match — restraint over decoration, precision over softness. Motion graphics earn their place by carrying load-bearing moments. They never decorate ordinary lines.

**Two non-negotiables:**

1. **The presenter stays on screen.** Overlays are PIP, anchored to a corner or edge. Default size ≤ 40% of frame. No full-frame cutaways unless the script explicitly calls for one (title card opener, held quote).
2. **Restraint by default.** If a moment is debatable, it doesn't get an overlay. The cost of a missed animation is zero. The cost of a chatty animation is viewer fatigue.

---

## 1. The two registers

Different jobs, same series.

| Register | Job | Used for |
|---|---|---|
| **Engineer** | Carry *structural* moments. Things with precision: lists, counts, terms, named ranks. | NumberedCallout, KeyTermChip, PromptHighlight, PermissionLadder, EpisodeTitle, WarningStop |
| **Whiteboard** | Carry *conceptual* moments. Things that need to be drawn, not listed: relationships, flows, before/after, "imagine this." | WhiteboardSketch, WhiteboardArrow, WhiteboardConnect |

The pairing is editorial. A "three things to watch for" beat is engineer (numbered, structural). A "this concept is like that other thing" beat is whiteboard (relational, drawn). The proposer (Claude in `episode-visualize`) picks per moment.

---

## 2. Typography

| Role | Font | Weight | Where |
|---|---|---|---|
| Primary sans | **Geist** | 400 / 500 / 600 | Engineer register: titles, callouts, body |
| Monospace | **JetBrains Mono** | 400 / 500 | KeyTermChip term, PromptHighlight payload, code references |
| Whiteboard hand | **Caveat** (Google Fonts) | 500 / 700 | All whiteboard-register text — labels, annotations, sketched words |
| Elevated serif | **New York** (system) | 500 | Held-quote treatment only |

**Size scale**

| Token | Size | Use |
|---|---|---|
| `hero` | 64px | Held quotes, title card large line |
| `display` | 48px | Episode title secondary line |
| `headline` | 32px | NumberedCallout headlines |
| `body` | 20px | Card body, KeyTermChip definition |
| `caption` | 16px | Lower-thirds, EpisodeRef chips |
| `mono` | 18px | All mono usage |

---

## 3. Color

| Token | Hex | Use |
|---|---|---|
| `bg` | `#0E1014` | Engineer-register background, opener title card |
| `surface` | `#161A20` | Engineer cards / chips |
| `border` | `#22262C` | Hairlines, separators |
| `fg` | `#F5F2EC` | Engineer primary text (warm off-white) |
| `fg-muted` | `#9CA0A8` | Secondary text |
| `fg-dim` | `#5B5F66` | Tertiary, inactive |
| `accent` | `#D4A24C` | Engineer emphasis: active rung, KeyTermChip border, NumberedCallout badge |
| `warn` | `#C75450` | WarningStop, the safety register |
| `paper` | `#F4EFE3` | Whiteboard background (warm cream, not white) |
| `ink` | `#2B2925` | Whiteboard primary stroke (warm near-black) |
| `ink-muted` | `#7A736A` | Whiteboard secondary stroke |
| `marker-amber` | `#C8881F` | Whiteboard emphasis marker (slightly deeper than `accent` to read on `paper`) |

**Note:** the two registers share *conceptual* accent (warm amber) but use different actual values because contrast requirements differ on dark vs cream backgrounds.

---

## 4. Motion register

**Engineer register: opacity fades. No springs. No bounce.**

| Token | Duration | Easing | Use |
|---|---|---|---|
| `quick` | 200ms | `cubic-out` | Cursor pulse, in-place state changes |
| `standard` | 400ms | `cubic-out` / `cubic-in` | Most reveals and exits |
| `hero` | 600ms | `cubic-out` | Title card, NumberedCallout headline |
| `hold-min` | 1200ms | — | Minimum hold before next beat |

Single exception: `<KineticEmphasis />` may scale punch words briefly (1.00 → 1.08 → 1.00, 300ms) over an opacity fade.

**Whiteboard register: stroke-on-draw, ink-bleeds, no springs.**

| Token | Duration | Easing | Use |
|---|---|---|---|
| `draw-short` | 400ms | `cubic-in-out` | Short stroke draw (underline, single arrow) |
| `draw-long` | 1200ms | `cubic-in-out` | Full sketch draw (a small diagram) |
| `ink-settle` | 300ms | `cubic-out` | Final opacity bump after stroke completes, simulates ink darkening |

The whiteboard register **does not bounce, wiggle, or hand-jitter**. Strokes draw at a steady rate. The hand-drawn feel comes from the stroke shape (slight imprecision baked into the path), not from animation jitter. This is deliberate — jittery hand-drawn is consumer-explainer voice.

---

## 5. Overlay placement and aspect

All overlays default to PIP. They occupy ≤ 40% of the 16:9 frame and are anchored to one of four corners or to lower-third.

| Component | Default anchor | 9:16 fallback |
|---|---|---|
| `EpisodeTitle` | Full-frame (open only, ~2.5s) → fades; lower-third version persists ~3s into the presenter's intro | Full-frame, then top-third |
| `KeyTermChip` | Upper-right | Top-center |
| `NumberedCallout` | Lower-right (or upper-right if cursor area busy) | Bottom-third |
| `PromptHighlight` | Anchored to its on-screen prompt position | Same |
| `WhiteboardSketch` | Right half of frame (the presenter stays left) | Bottom-half |
| `HeldQuote` | Full-frame (one per episode max) | Full-frame |
| `WarningStop` | Center, briefly | Center |

Components are aspect-aware via an `orientation` prop. Build 16:9 first; cropping to 9:16 should not require re-layout.

---

## 6. Locked components (v2)

Build order — leftmost first; each inherits defaults from earlier ones.

| # | Component | Register | Purpose |
|---|---|---|---|
| 1 | `theme.ts` | both | Tokens (color, type, motion) — single source of truth |
| 2 | `<EpisodeTitle />` | engineer | Opener: `<series> · E0X` / `<title>`. Plays ~2.5s full-frame, then lower-third for 3s. |
| 3 | `<KeyTermChip />` | engineer | "Buzzwords to remember." Term in mono + one-line definition. Upper-right, 3–4s hold. Fires when the presenter says the term. |
| 4 | `<NumberedCallout />` | engineer | "One / Two / Three" lists. Badge + headline + progress dots. |
| 5 | `<PromptHighlight />` | engineer | Highlights the actual prompt text in a screen-rec moment. |
| 6 | `<WhiteboardSketch />` | whiteboard | Parametric sketch container. Accepts a sketch spec (lines, labels, arrows) and animates stroke-by-stroke. |
| 7 | `<WhiteboardArrow />` | whiteboard | Single relational arrow with optional label. |
| 8 | `<PermissionLadder />` | engineer | Episode centerpiece. Schematic rails, three rungs, active rung in `accent`. |
| 9 | `<HeldQuote />` | engineer | One per episode max. Full-frame serif treatment. |

Everything else (`<CursorPulse />`, `<EpisodeRef />`, `<WarningStop />`, `<HomeworkChecklist />`) gets built episode-by-episode as needs surface from real recordings.

---

## 7. KeyTermChip — the "buzzwords" component

The single most-used overlay in the series. One spec:

```
┌─────────────────────────────┐
│  term                       │  ← term, JetBrains Mono 18px, accent-bordered
│  a one-line definition of   │  ← one-line definition, Geist body 16px
│  the term goes here.        │     fg-muted color, max 2 lines
└─────────────────────────────┘
```

- Anchored upper-right, 32px margin from edges.
- 8px corner radius, surface background, 1px accent border on left edge only.
- Entry: 400ms opacity fade + 8px slide-down. Hold ~3.5s. Exit: 400ms fade.
- Definitions are written *terse*. Two lines max. If it needs three, it's a `<HeldQuote />` instead.
- The proposer picks 3–5 terms per episode. Not more.

Per episode, the proposer picks the candidate terms from the script's load-bearing vocabulary.

---

## 8. Rendering for overlay compositing

All overlay components must render with **transparent background**. Configuration:

- Remotion `pixelFormat: 'yuva444p10le'` for ProRes 4444 with alpha, OR
- `pixelFormat: 'yuva420p'` for WebM/VP9 with alpha (smaller files, fine for ffmpeg overlay)

Compositing onto refined mp4 uses ffmpeg `overlay` filter with `enable` expression scoped to the timestamp range. `episode-visualize` handles this; component authors only need to ensure `<Composition>` background is `null`/transparent.

---

## 9. Notes

- The real per-episode animation list is authored post-refine by `episode-visualize` and lives in `episodes/{episode}/renders/animations-{variant}.json` — not in this doc.
- The hand-drawn arrow / whiteboard register is intentionally constrained: no jitter, no wiggle, draws at a steady rate.

---

## 10. Open questions (resolve as they surface)

- Whiteboard at small PIP size — does it read, or does the stroke detail get lost? **Resolve:** ship the first whiteboard overlay, decide from there.
- Whether `KeyTermChip` should have a "this term was defined in an earlier episode" reference variant. **Defer until needed.**
- Sound design on overlay entries — currently no audio cue. **Don't add until a real episode demands it.**
