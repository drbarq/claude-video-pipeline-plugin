# Worked example — E05 "Snapshots"

A neutral, illustrative example of a full `animations-{variant}.json` config.
Read it before authoring a new episode's config — it shows the *structure* of a
good config and the reasoning behind each placement. Don't reinvent; copy the
patterns. (The episode topic here is invented for illustration; your episode
will differ.)

## The files a real episode has

| File | What it is |
|---|---|
| `scripts/E05-snapshots.md` | The locked script |
| `episodes/E05/renders/refined-{variant}-transcript-clips.txt` | Refined transcript with timestamps |
| `episodes/E05/renders/animations-{variant}.json` | The config |
| `episodes/E05/renders/refined-{variant}-with-overlays.mp4` | The final output |

Open all four in parallel when authoring a new episode.

## How the sections were chosen

E05 is "Snapshots" — the presenter teaches what a snapshot is (a saved
point-in-time copy), walks the save/restore flow, defines two key terms
(snapshot, restore), references a tiered concept from E03, demos the
"keep / replace / discard" prompt, and closes with a hub-and-spokes metaphor
showing what the snapshot ties together.

The config maps almost 1:1 to those beats:

```json
{
  "episode": "E05",
  "variant": "main",
  "duration_seconds": 249,
  "fps": 30,

  "title": {
    "start": 0.0, "duration": 14.0,
    "series": "THE SERIES", "episode": "E05", "title": "Snapshots"
  },

  "chapters": [
    { "start": 9.0,   "duration": 3.5, "label": "THE IDEA" },
    { "start": 56.0,  "duration": 3.5, "label": "THE SETUP" },
    { "start": 118.0, "duration": 3.5, "label": "THE WORKFLOW" },
    { "start": 176.0, "duration": 3.5, "label": "THE TRAP" },
    { "start": 224.0, "duration": 3.5, "label": "THE PICTURE" }
  ],

  "ladder": {
    "start": 21.0, "duration": 8.0,
    "caption": "E03 · THE LADDER",
    "rungs": [
      { "label": "Tier 1", "sub": "The default." },
      { "label": "Tier 2", "sub": "This episode.", "active": true },
      { "label": "Tier 3", "sub": "The advanced level." }
    ]
  },

  "key_terms": [
    { "start": 31.0, "duration": 4.5, "term": "snapshot",
      "definition": "A saved point-in-time copy you can restore later.",
      "anchor": "upper-left" },
    { "start": 44.0, "duration": 4.5, "term": "restore",
      "definition": "Rolling state back to a saved snapshot.",
      "anchor": "upper-left" }
  ],

  "schematic": {
    "start": 34.8, "duration": 8.7,
    "kind": "padlock", "eyebrow": "MENTAL MODEL"
  },

  "permission_dialog": { "start": 134.0, "duration": 5.0, "subject": "the project folder" },

  "prompt_underline": { "start": 111.0, "duration": 4.5, "x": 780, "y": 910, "width": 420 },

  "network_closure": { "start": 230.5, "duration": 11.5,
    "satellites": ["Files", "History", "Config"] }
}
```

The reasoning behind each:

- **`title`** → opener anchor (always present)
- **`ladder` at 21s** → script references the tiered concept from E03
- **`schematic` (padlock kind) at 34.8s** → the central "saved copy you can
  unlock and restore" mental model
- **`chapters`** → 5 structural beats from the script
- **`key_terms`** → "snapshot" (defined at 0:31) and "restore" (at 0:44)
- **`permission_dialog` at 134s** → an actual permission popup appears
  on-screen at that moment
- **`prompt_underline` at 111s** → a prompt is typed on-screen and the
  underline highlights it
- **`network_closure` at 230.5s** → the closer, tying the pieces together

## What was dropped

- The original brief called for a `<TriColumnGrade />` full-frame split at 3:10.
  **Dropped** because (a) it requires the source to fill the frame, conflicting
  with the PIP-only rule, and (b) the presenter wasn't full-frame at that
  timestamp in the refined cut.
- The original brief mentioned a third key term at 2:50. **Dropped** because the
  on-screen content at that moment doesn't support the chip (mostly black
  screen).
- Original brief had 5 chapter cards; we kept all 5 but at 3.5s holds instead of
  0.5s (the 0.5s version felt like a flash, not a beat).

## What we learned the hard way

1. **VP9 webm alpha is unreliable in Remotion 4.0.x.** Always use ProRes
   4444 .mov with `--codec=prores --pixel-format=yuva444p10le
   --prores-profile=4444`. See `feedback_overlay_alpha.md` in memory.

2. **`calculateMetadata`'s `defaultCodec` etc. don't reach the CLI in 4.0.x.**
   Keep explicit `--codec` flags in `visualize_episode.py`.

3. **Sample frames before locking timestamps.** Without it, chips land in
   voids. See `feedback_overlay_moment_picking.md`.

4. **Spring, not interpolate, for motion.** Spring with tuned configs
   (`snappy/crisp/heavy/subtle` in `theme.ts`). Everything here uses
   springs except opacity-only ramps. Linear motion was the #1 tell of
   tutorial-tier work.

5. **PIP-only.** No overlay covers the full frame. The original "sledgehammer"
   concept from the brief (Schematic, TriColumnGrade, PermissionDialog all
   full-frame) got replaced with PIP versions after the first review. The
   presenter stays visible across the entire episode.

6. **The ladder needed to actually be a ladder.** The original brief said
   "don't build a ladder, just a callback chip" — but the chip alone didn't
   carry the concept. Built the `PermissionLadder` component (3 rungs,
   depth-shaded, active rung glows). Lesson: sometimes the visual *must* match
   the concept, even when the brief says otherwise.

## On the original brief

The first version of this episode came from a long-form director's brief
describing the "engineer-documentary" register, the three "sledgehammers"
(Title Collision, Schematic, TriColumnGrade), texture layer, sound design
hooks, and an explicit kill order. The current implementation is a PIP-only
adaptation of that brief.

Future episodes don't need a brief that long — the register is now locked. A
subagent authoring a new episode just needs to read the script, sample the
transcript, and decide which sections fit.
