# scripts/

Your episode scripts go here, one markdown file per episode, named `{episode}-{slug}.md`
(e.g. `E01-getting-started.md`, or `S1-E01-getting-started.md` if your `episode_id_pattern`
uses a prefix). This folder ships empty on purpose — it's a template. Fill it with your own
scripts.

`EXAMPLE.md` in this folder is a complete annotated sample showing the exact format the pipeline
skills parse. It is **not** a real episode (its name has no episode id, so it's ignored by
`STATUS.md`); copy it to a real `{episode}-{slug}.md` and edit.

## The format the skills parse

The scripts are plain markdown, but four conventions are load-bearing — the `episode-chop`,
`episode-prompter-cues`, and `episode-scaffold` skills read them:

| Element | Convention | Who reads it |
|---|---|---|
| **Episode title** | First `# ` H1. If it contains a colon, the part after the colon is the title (`# Episode 1: Getting Started` → "Getting Started"). | `episode-scaffold` |
| **Sections** | `### 🎬 Section Name` (the clapperboard emoji is required). | `episode-chop`, `episode-prompter-cues` |
| **Spoken text** | Lines starting with `>` (blockquotes). This is the ONLY text that reaches the teleprompter and the only text `chop` aligns transcripts against. | `episode-chop` |
| **Cue markers** | Code spans: `[CAMERA]`, `[SHOW: ...]`, `[B-ROLL: ...]`. Keep them OUT of `>` lines — anything in a blockquote is spoken aloud. | `episode-prompter-cues` (counts `[CAMERA]` vs `[SHOW:]` to infer Camera vs Screen scene) |
| **Filming aid** | A section whose title contains `📋`, "Filming aid", or "recording notes" is SKIPPED by chop — use it for setup checklists and demo prompts. | skipped by `episode-chop` |

Rules of thumb:
- **Spoken text → blockquotes. Cues → code spans.** Never mix them on one line.
- Section names like `cold open`, `intro`, `outro` are inferred as Camera scenes; `body`, `setup`,
  `segment` as Screen scenes (used only when a section has no explicit cues).
- Variants are optional. Most projects ship one cut; if you configure multiple `variants`, put
  variant-specific lines in clearly-named sections (e.g. `### 🎬 Intro (variant-a)`).
- Pacing: ~130 WPM effective. 4 min ≈ 520 words, 5 min ≈ 650, 6 min ≈ 780.
