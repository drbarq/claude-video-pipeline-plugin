# `animations-{variant}.json` — schema reference

This is the per-episode config file. One per `{episode, variant}` pair. The
canonical Zod definition is at `remotion/src/episode-config-schema.ts` — if
this doc and the Zod disagree, **the Zod wins**.

Every section below is **optional**. Omit anything that doesn't fit the
episode; the renderer just skips it.

## Top-level

```json
{
  "episode": "E05",          // matches the folder name
  "variant": "main",         // first configured variant (pipeline.config.json)
  "duration_seconds": 249,   // total length of refined-{variant}.mp4
  "fps": 30,                 // composition fps; always 30 unless you have a reason

  "title":             { ... },           // optional
  "chapters":          [ ... ],           // optional
  "ladder":            { ... },           // optional
  "key_terms":         [ ... ],           // optional
  "schematic":         { ... },           // optional
  "permission_dialog": { ... },           // optional
  "prompt_underline":  { ... },           // optional
  "network_closure":   { ... },           // optional

  "sledgehammer_windows": [ ... ],        // optional (auto-derived if omitted)
  "chip_fire_seconds":    [ ... ]         // optional (auto-derived if omitted)
}
```

`duration_seconds` is the only top-level field that has to exactly match the
refined source. Get it from `ffprobe -i refined-{variant}.mp4` or the duration
shown in `refined-{variant}-transcript.json` metadata.

## `title` — Title chip

Upper-right corner chip with episode title. Persists ~14s, then fades. Has
per-character stagger entry, RGB glow trail, clip-path wipe.

```json
"title": {
  "start": 0.0,           // when chip enters
  "duration": 14.0,       // how long it persists before fading
  "series": "THE SERIES", // small eyebrow text (your series name)
  "episode": "E05",       // e.g. "E04"
  "title": "Snapshots"    // the title itself (will be UPPERCASE'd in output)
}
```

**When to use:** every episode. This is the anchor.

## `chapters` — Lower-third chapter cards

Lower-left strip with `CHAPTER / THE IDEA` framing, animated entry. One per
structural beat. A full episode might use 5 (`THE IDEA / THE SETUP / THE WORKFLOW
/ THE TRAP / THE PICTURE`); others might want 3–4. Keep them few and
load-bearing.

```json
"chapters": [
  { "start": 9.0,   "duration": 3.5, "label": "THE IDEA" },
  { "start": 56.0,  "duration": 3.5, "label": "THE SETUP" }
]
```

**Conventions:** label is uppercase, max 14 chars, no punctuation, named for
the *beat* not the *content*. Hold 3.5s.

## `ladder` — Permission ladder diagram

Lower-right 3-rung diagram with numbered badges, one rung active in amber.
Fires when the script references a tiered / ladder concept (a progression the
episode walks one level of).

```json
"ladder": {
  "start": 21.0,
  "duration": 8.0,
  "caption": "E03 · THE LADDER",
  "rungs": [
    { "label": "Tier 1", "sub": "The default." },
    { "label": "Tier 2", "sub": "This episode.", "active": true },
    { "label": "Tier 3", "sub": "The advanced level." }
  ]
}
```

Rungs are bottom-up: index 0 is the bottom rung. Set `active: true` on the
one being named in the script at that moment.

## `key_terms` — Vocabulary chips

Upper-right chip with mono term + body definition. Each one fires when the
presenter defines a load-bearing word on-camera. Typewriter character reveal
with caret, clip-path wipe, drop shadow.

```json
"key_terms": [
  {
    "start": 31.0,
    "duration": 4.5,
    "term": "snapshot",
    "definition": "A saved point-in-time copy you can restore later.",
    "anchor": "upper-left"
  }
]
```

**Conventions:** term is lowercase, mono font. Definition is one sentence,
max ~80 chars (keep it short). Anchor is almost always `upper-left` (the
presenter's PIP sits in the upper-right during screen scenes; anchoring chips
upper-right will cover their face). Generally 2–4 terms per episode max.

## `schematic` — Mental-model side panel

Right-half PIP panel with depth-shaded SVG diagram. Fires once per episode
at the moment the presenter is teaching the central mental model.

```json
"schematic": {
  "start": 34.8,
  "duration": 8.7,
  "kind": "padlock",            // "padlock" only for now
  "eyebrow": "MENTAL MODEL"
}
```

**Available `kind` values:**
- `padlock` — key / lock / access metaphors

If your episode needs a different metaphor (file tree, server rack, etc.),
either omit `schematic` for now or add a new variant to
`remotion/src/components/Schematic.tsx`.

## `permission_dialog` — System-dialog mimic

Lower-right card with three permission options (`Always allow / Once / Deny`)
and kbd shortcut chips. Fires when a real permission popup appears in the
screen recording.

```json
"permission_dialog": {
  "start": 134.0,
  "duration": 5.0,
  "subject": "Google Drive"
}
```

The `subject` fills in `"Claude wants to access {subject}"` in the card.

## `prompt_underline` — Screen-rec annotation

Amber underline drawn at specific pixel coords. Used to highlight a prompt
sentence visible in the screen recording.

```json
"prompt_underline": {
  "start": 111.0,
  "duration": 4.5,
  "x": 780,
  "y": 910,
  "width": 420
}
```

**Coords are on the 1920x1080 design canvas.** The compositor scales them
up 2x if the source is 4K. To find good coords:
1. `ffmpeg -ss <t> -i refined-{variant}.mp4 -frames:v 1 sample.png`
2. Open the PNG, mouse-hover the prompt text to find pixel coords
3. Divide by 2 if source is 3840x2160 (which it usually is)

## `network_closure` — Hub-and-spokes closer

Right-half PIP with Claude as a glowing center node and 3 satellites with
animated particle flow. Fires during the episode closer beat.

```json
"network_closure": {
  "start": 230.5,
  "duration": 11.5,
  "satellites": ["Calendar", "Drive", "Inbox"]
}
```

Pick satellite labels that match the things actually connected during the
episode. (The center node renders a fixed "Claude" hub label — see
`remotion/src/components/NetworkClosure.tsx` if you need to change it.)

## `sledgehammer_windows` and `chip_fire_seconds`

Coordinate with the always-on TextureLayer (vignette + grain + amber register
strip). If omitted, both arrays are auto-derived from your other sections:

- **`sledgehammer_windows`** — windows where the register strip is dimmed.
  Auto-derived from `title.start`, `schematic`, and `permission_dialog`.
- **`chip_fire_seconds`** — moments where the strip pulses briefly.
  Auto-derived from `title.start`, `ladder.start`, and each `key_term.start`.

Only specify these manually if you want different behavior than the
auto-derivation.
