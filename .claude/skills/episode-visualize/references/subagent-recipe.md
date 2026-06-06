# Subagent recipe — building one episode's overlay config

You are a subagent. Your job is to author
`episodes/{episode}/renders/animations-{variant}.json` for one assigned episode, then
run the visualize pipeline to render and composite. **You are NOT building
new Remotion components.** If the existing components can't carry a beat,
omit that beat from the config — restraint is the register.

When in doubt about a decision, read `references/example-e05.md` and look at
how the E05 worked example handled it. It's the gold-standard reference for
what a good config looks like.

## Inputs you have

- `scripts/{episode}-*.md` — the locked script
- `episodes/{episode}/renders/refined-{variant}-transcript-clips.txt` — refined
  transcript with timestamps on the FINAL timeline (post-refine cuts)
- `episodes/{episode}/renders/refined-{variant}.mp4` — the actual video
- `references/schema.md` — config schema
- `references/components.md` — what's available
- `references/example-e05.md` — the gold-standard worked example

## Workflow

### 1. Read the script and the transcript

The script tells you the *intent* — what the presenter wanted to teach. The
transcript tells you the *actual* — what they actually said and at what
timestamps on the final cut. Trust the transcript for timing; trust the script
for what matters.

Map the script's structural beats to transcript timestamps. Identify:
- Opening / `INTRO` (always sec 0–~10)
- Major scene transitions (camera → screen, screen → camera)
- Vocabulary words the presenter defines on-camera (candidates for `key_terms`)
- Mental-model moments (candidates for `schematic`)
- Cross-references to other episodes' concepts (e.g. a tiered/ladder concept)
- The closer / outro

### 2. Sample frames at every candidate timestamp

**Non-optional.** Before you lock any timestamp in the config, run:

```bash
ffmpeg -ss <TIMESTAMP> -i episodes/{episode}/renders/refined-{variant}.mp4 \
       -frames:v 1 -update 1 -y /tmp/sample-<TIMESTAMP>s.png
```

Then `Read` the PNG. Confirm:
- The on-screen content supports the chip (e.g. for a key term, the thing it
  names should be visible or about to be visible on screen)
- The chip's anchor corner doesn't conflict with where the presenter's PIP is
  at that moment (the PIP is usually top-right during screen scenes — anchor
  chips upper-left or lower-right when they're there)

If the source frame doesn't support the chip, **pick a different timestamp
or drop the chip entirely**. Floating-in-a-void chips are the #1 thing the
presenter hates. The memory file `feedback_overlay_moment_picking.md` exists
because this lesson was paid for.

### 3. Draft the config

Start from the structural skeleton — title + chapters. Then layer accents
(key_terms, ladder, schematic, etc.) only where the script and the visible
frames justify them.

**Guidelines:**
- **Always**: a `title` section. Episode anchor.
- **Almost always**: 3–5 `chapters` for structural beats.
- **Often**: 2–3 `key_terms` for load-bearing vocabulary.
- **Sometimes** (depends on episode): `ladder`, `schematic`, `permission_dialog`,
  `prompt_underline`, `network_closure`.
- **Never more than ~12 overlays total** across the whole episode. Restraint.

Get `duration_seconds` from `ffprobe -v error -show_entries format=duration
-of csv=p=0 episodes/{episode}/renders/refined-{variant}.mp4`.

### 4. Preview each animation (fast iteration)

Before committing to a full master render, use the preview step. It renders
each animation as a standalone short clip in ~30 seconds — much faster than
the full 10-minute master.

```bash
python .claude/skills/episode-visualize/scripts/visualize_episode.py \
  --episode {episode} --variant {variant} --step preview
```

Output lands at `episodes/{episode}/renders/preview-clips-{variant}/`. One mp4 per
animation: `01-title.mp4`, `02-chapter-01-{label}.mp4`, etc.

`Read` each clip's first frame and a mid-frame to verify. If any chip is
mistimed, mis-anchored, or doesn't land — edit `animations.json` and re-run
preview. The fix loop is now seconds per attempt, not minutes.

### 5. Full render once previews land

When every preview clip looks right:

```bash
python .claude/skills/episode-visualize/scripts/visualize_episode.py \
  --episode {episode} --variant {variant} --step render

python .claude/skills/episode-visualize/scripts/visualize_episode.py \
  --episode {episode} --variant {variant} --step composite
```

Then sample frames at each overlay landing in the final composite and apply
the critical-QA lens (see [[feedback-critical-frame-qa]]): does the visual
*land*, not just "is it there." Verify each chip hits where you expected, the
source is visible underneath, no PIP collisions, no clipping.

### 5. Report back

When done, report:
- Path to the final composite (`episodes/{episode}/renders/refined-{variant}-with-overlays.mp4`)
- Number of overlays placed (one-line breakdown by section)
- Any timestamps you couldn't find a clean fit for and dropped
- Anything you noticed that the existing components couldn't carry (so
  components can be extended later)

## Things that are NOT your job

- Building new Remotion components
- Modifying the schema
- Rewriting the script or the transcript
- Re-running episode-refine or any earlier pipeline step
- Authoring configs for variants you weren't assigned (only do the variant
  you were given unless explicitly told to do others)

## Hot tips

1. **The transcript is the source of truth for timing.** Don't trust the
   script's word counts or the brief's seconds estimates. Sample the actual
   transcript clip file and use those start/end times.

2. **Don't over-place key_terms.** Two or three per episode is plenty.
   Three is the upper bound, not a target.

3. **For the title chip, the title is the episode title.** Get it from the
   script's H1 / front-matter or from `STATUS.md`. Match capitalization.

4. **The presenter stays visible.** Never use a section that would obscure
   their face. All current components are PIP-safe, but if you have a
   `prompt_underline` placement that lands over their face, move it. **For
   `key_terms` specifically: default `anchor` to `upper-left`.** The webcam PIP
   sits in upper-right during all screen scenes; chips anchored upper-right
   will cover their face.

5. **If something doesn't render right, check the timing first.** A chip
   that appears at the wrong moment usually has a `start` that's 1–3s off
   from where it should land. Sample frames at start-1, start, start+1 to
   see what's actually on screen.

6. **Cache awareness.** Re-running `--step transcribe` is idempotent. Re-
   running `--step render` will re-render the master overlay (slow, ~5–10
   min). Re-running `--step composite` is fast (~30s). Iterate by editing
   the config and re-running render + composite.

## Example: how E05 came together

See `references/example-e05.md` for the full play-by-play — the brief, the
timestamps that were picked, the moments that were dropped, the mistakes that
were made and corrected.
