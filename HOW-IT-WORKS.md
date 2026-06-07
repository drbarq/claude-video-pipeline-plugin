# How This Pipeline Works

The map. Skim before you forget which command does what, or before deleting something you'll regret.

## The 30-second mental model

One markdown script → footage (filmed, or existing clips dropped in) → Deepgram transcripts → a cut
list (editorial decisions, made by Claude) → FFmpeg stitches a rough cut → a refine pass flags
problems → optional Remotion overlay graphics, styled by a swappable **theme** (the design layer —
see `remotion/DESIGN-LAYER.md`) → HEVC compress for delivery. `episode-clean` reclaims the disk after.

Each stage is its own **skill**. Skills live in `.claude/skills/<name>/` and are invoked by saying
the trigger phrase to Claude Code in this directory (the `SKILL.md` `description` field is what makes
them auto-fire).

Everything project-specific — episode-ID scheme, output variants, where footage lives, resolution,
OBS — is read from **`pipeline.config.json`** at the project root. See `PORTING.md` for the config
reference. Run the **`pipeline-setup`** skill to create it in a fresh project.

## Where things live

```
<project root>/                                  ← CWD for everything
├── pipeline.config.json                          ← the one project config every skill reads
├── scripts/                                       ← markdown scripts (input to filming + chop)
│   └── E0X-*.md                                  ← prompter-ready, with [CAMERA] / [SHOW: ...] cues
├── episodes/{episode}/                            ← everything per-episode lives here
│   ├── session.json                               ← pointer to footage + section roster
│   ├── transcripts/                               ← Deepgram outputs + cuts.json + cuts.md + review dirs
│   ├── renders/                                   ← rough → refined → with-overlays; animations-{v}.json + theme-{v}.json drive overlays
│   ├── assets/                                    ← per-episode props
│   └── b-roll/                                    ← per-episode b-roll
├── {variant}-episodes/                            ← delivery copies, HEVC compressed (name from config)
├── assets/                                        ← shared filming assets only
├── remotion/                                      ← React/TSX source for optional overlays
│   ├── src/                                       ← components + compositions
│   ├── specs/                                     ← per-episode animation specs
│   └── public/                                    ← static props used inside compositions
├── .claude/skills/                                ← the pipeline skills
├── STATUS.md                                      ← auto-generated checkbox grid, source of truth
├── README.md                                      ← overview
├── PORTING.md                                     ← drop-in guide + config reference
├── CLAUDE.md                                      ← session-level instructions (script rules, voice)
└── HOW-IT-WORKS.md                                ← this file
```

**session.json** is the linchpin. It's tiny — `{episode, recordings_dir, take_pattern, sections, …}`
— but it's how every downstream skill finds the raw footage. `recordings_dir` can point anywhere (an
external drive, a local folder); `episode-scaffold` fills it in from `recordings.base_dir` in the
config. If that path is unreachable, transcribe / chop / render break until it's back — no other
state changes.

## Script format (what the skills parse)

Scripts are plain markdown, but four conventions are load-bearing — `episode-scaffold`,
`episode-chop`, and `episode-prompter-cues` read them. `scripts/EXAMPLE.md` is a complete annotated
sample; `scripts/README.md` is the full spec. The essentials:

- **Title** — the first `# ` H1; text after a colon wins (`# Episode 1: Getting Started` → "Getting Started").
- **Sections** — `### 🎬 Section Name` (the 🎬 is required; that's how sections are detected).
- **Spoken text** — lines starting with `>`. This is the ONLY text that reaches the teleprompter and
  the only text `chop` aligns the transcript against. Keep cues out of these lines.
- **Cue markers** — code spans `[CAMERA]`, `[SHOW: ...]`, `[B-ROLL: ...]`. `episode-prompter-cues`
  counts `[CAMERA]` vs `[SHOW:]` to infer whether a section is a Camera or Screen scene.
- **Filming aid** — a section whose title contains `📋` / "Filming aid" / "recording notes" is
  skipped by `chop`; use it for setup checklists and demo prompts.

Get this format wrong and `chop` can't map transcript to script. When in doubt, diff your script
against `scripts/EXAMPLE.md`.

## The pipeline, step by step

Each row: trigger phrase → which skill fires → what it reads → what it writes.

| # | Say to Claude | Skill | Reads | Writes |
|---|---|---|---|---|
| — | "Set up the video pipeline" | `pipeline-setup` | your answers | `pipeline.config.json`, `.env`, first scaffold |
| 0 | "Scaffold E0X" / "regenerate status" | `episode-scaffold` | `pipeline.config.json`, `scripts/{ep}-*.md` | `episodes/{ep}/session.json`, sibling dirs, refreshed `STATUS.md` |
| 1 | "Set up recording for E0X" *(OBS only)* | `episode-record-setup` | `obs.*` config, episode id | OBS config files, `session.json` (recordings_dir + take_pattern) |
| 2 | "Add prompter cues to E0X" *(OBS only)* | `episode-prompter-cues` | the script's section headers + `[CAMERA]` / `[SHOW: ...]` cues | inserts STOP/SWITCH/START directive blocks; backs up original as `.pre-directives.bak` |
| — | *(get footage into the recordings folder — film it, or drop existing clips)* | — | — | take files matching `take_pattern` |
| 3 | "Transcribe E0X" | `episode-transcribe` | every take for the episode | per-take Deepgram JSON + utterance txt in `transcripts/` |
| 4 | "Chop E0X" | `episode-chop` | per-take transcripts + script's blockquoted spoken text + section roster | `transcripts/cuts.json` (machine) + `cuts.md` (human review) |
| 5 | "Render E0X" | `episode-render` | `cuts.json` + the takes + `variants` | `renders/rough-{variant}.mp4` (via `segments/` intermediates) |
| 6 | "Refine E0X" | `episode-refine` | rough cuts + the locked script | re-transcribes, writes `refinement.md` (DROP / TIGHTEN / CONSIDER / MISSING). When happy, renames `rough-*` → `refined-*`. |
| 7a | "Set the theme for E0X" *(optional)* | `episode-theme` | a preset id or a hand-authored `VideoTheme` | `renders/theme-{variant}.json` (`{themeId}` or inline `{theme}`) — the look the overlays render in |
| 7b | "Visualize E0X" *(optional)* | `episode-visualize` | refined cut + script + `animations-{variant}.json` + `theme-{variant}.json` | overlay master + `refined-{variant}-with-overlays.mp4`, styled by the theme. **Use `--step preview` first.** |
| 8 | "Compress E0X" *(optional)* | `episode-compress` | `refined-{variant}-with-overlays.mp4` + `delivery_dir_template` | `{variant}-episodes/{ep}-{slug}.mp4` (HEVC, ~80% smaller) |
| 9 | "Clean up E0X" *(optional)* | `episode-clean` | the episode's render tree | deletes regenerable intermediates (segments, rough cuts, overlay masters, staged assets); keeps configs + transcripts + final. `--dry-run` to preview. |

Steps 0–6 are the standard pipeline. 7–8 are polish, 9 is housekeeping. Overlays are styled by the
**design layer** (themes + a generic component kit) — `remotion/DESIGN-LAYER.md` is the architecture
doc. README has the same walkthrough as a quick table; `PORTING.md` lists exactly what each skill
reads from the config.

### Drop-in (no OBS) path

If you already have footage and don't film with OBS, skip steps 1–2 entirely: set
`recordings.base_dir` in the config, scaffold (which writes `recordings_dir` into `session.json`),
drop your clips into that folder, and go straight to transcribe → chop → render.

### Cache-busting drill

Skills cache aggressively. Re-running won't re-pick up edits unless intermediates are nuked. Say:

```
Re-render E0X from scratch — wipe segments and rough files first
Re-chop E0X and re-render — the skills updated since last time
```

Don't ask it to back up old files; just have it overwrite. (And copy, never symlink, when moving
intermediates around.)

### Preview-before-master (overlays only)

Cardinal rule for step 7: **always `--step preview` first**. A preview clip ≈ 30 seconds. A master
≈ 10 minutes plus a large temp file. The skill knows this, but if you say "master render E0X"
without previewing, it'll do exactly what you asked and waste the time.

## How the skills get discovered

Each skill's `SKILL.md` has a `description:` frontmatter field listing trigger phrases ("chop E04",
"find the keepers", etc.). Claude Code scans those at session start and offers them via the Skill
tool — that's why natural-language commands work without remembering exact skill names. If a phrase
isn't firing the right skill, edit the `SKILL.md` description and start a new session.

## Live status

Don't trust your memory of where episodes stand. `STATUS.md` is generated from the actual filesystem
— what files exist, what's been produced. Refresh it by saying "regenerate status".

## Known gaps

Not built yet, but bounded and high-leverage:

- **Multi-source recording coordinator** — start camera + audio + screen + prompter scroll with one
  command and write `session.json` with synced timecodes. Currently OBS roll is a manual hotkey.
- **Transcript ↔ script alignment layer** — turn `[SHOW: ...]` cue markers into overlay cut
  timecodes by aligning spoken audio back to the script. Today the visualize config is authored by
  hand from the refined transcript.

Both are engineering, not research.
