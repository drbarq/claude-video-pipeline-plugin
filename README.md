# Claude Video Pipeline

Use Claude as your video editor. A script-to-delivery pipeline of Claude Code skills — scaffold,
transcribe, chop, render, refine, visualize, compress — driven by **one project config file**.
Drop it into a project, point it at your footage, and run the stages by talking to Claude.

- **New here / setting up a project?** → **[`PORTING.md`](./PORTING.md)** (drop-in guide + full config reference)
- **What does each stage do?** → **[`HOW-IT-WORKS.md`](./HOW-IT-WORKS.md)** (pipeline map)
- **Script conventions + voice** → **[`CLAUDE.md`](./CLAUDE.md)** (session context)
- **Where every episode stands** → `STATUS.md` (auto-generated; say "regenerate status")

## Quick start

```bash
cp -R Claude-Video-Pipeline my-project && cd my-project
git init
```

Then in Claude Code, say **"set up the video pipeline"** — the `pipeline-setup` skill interviews
you and writes `pipeline.config.json` + `.env`. (Manual setup is in `PORTING.md`.) For the optional
overlay step, `cd remotion && npm install`.

## The 30-second model

One markdown script → footage (filmed, or existing clips you drop in) → Deepgram transcripts → a
cut list (editorial decisions Claude makes) → FFmpeg stitches a rough cut → a refine pass flags
problems → optional Remotion overlay graphics → HEVC compress for delivery.

Each stage is a **skill** in `.claude/skills/`, invoked by saying its trigger phrase to Claude Code
in this directory (e.g. "transcribe E04", "chop E04", "render E04").

## Folder structure

```
my-project/
├── pipeline.config.json    — the one project config every skill reads (PORTING.md explains it)
├── README.md               — this file
├── PORTING.md              — drop-in guide + config reference
├── HOW-IT-WORKS.md         — pipeline map: what each skill does, where files flow
├── CLAUDE.md               — session context (script rules, voice, workflow)
├── STATUS.md               — auto-generated pipeline-stage matrix per episode
├── scripts/                — markdown scripts, prompter-ready ({episode}-{slug}.md)
├── episodes/{episode}/      — per-episode pipeline data
│   ├── session.json        — pointer to footage + section roster
│   ├── transcripts/        — Deepgram outputs + cuts.json + cuts.md
│   ├── renders/            — rough → refined → with-overlays + animations + segments
│   ├── assets/             — per-episode props
│   └── b-roll/             — per-episode b-roll
├── {variant}-episodes/      — compressed delivery copies (name from delivery_dir_template)
├── remotion/               — Remotion source for optional overlay graphics
└── .claude/skills/          — the pipeline skills
```

`session.json` is the linchpin: it tells every downstream skill where the takes live
(`recordings_dir`) and how they're named (`take_pattern`). Set `recordings.base_dir` in the config
and `episode-scaffold` fills `recordings_dir` in for you.

**The content folders ship empty on purpose** — this is a template. `scripts/`, `episodes/`,
`assets/`, and `remotion/specs|public/` each contain a short `README.md` explaining what goes there
(and so the structure survives `git clone`). You fill them with *your* episodes. Start with
[`scripts/README.md`](./scripts/README.md) + [`scripts/EXAMPLE.md`](./scripts/EXAMPLE.md) — the
annotated sample showing the exact script format the skills parse.

## Workflow (per episode)

| Say to Claude | Skill | Produces |
|---|---|---|
| "Scaffold E0X" | `episode-scaffold` | `episodes/E0X/` + `session.json`, refreshed `STATUS.md` |
| "Set up recording for E0X" *(OBS only)* | `episode-record-setup` | OBS paths + `recordings_dir` |
| "Add prompter cues to E0X" *(OBS only)* | `episode-prompter-cues` | scene-switch directives in the script |
| "Transcribe E0X" | `episode-transcribe` | timestamped Deepgram transcripts |
| "Chop E0X" | `episode-chop` | `cuts.json` + `cuts.md` (review this) |
| "Render E0X" | `episode-render` | `renders/rough-{variant}.mp4` |
| "Refine E0X" | `episode-refine` | `refinement.md`; renames rough → `refined-{variant}.mp4` |
| "Visualize E0X" *(optional)* | `episode-visualize` | `refined-{variant}-with-overlays.mp4` |
| "Compress E0X" *(optional)* | `episode-compress` | delivery copy in `{variant}-episodes/` |

Steps through refine are the standard pipeline; visualize + compress are polish. For overlays,
**always `--step preview` first** — a preview clip is ~30s, a master render is ~10 min.

## Your first episode, step by step

Each line below is one message you paste to Claude Code in this directory. Wait for each to finish
before sending the next. This is the **edit path** (you already have footage); the OBS filming
steps are noted as optional.

1. **Write the script.** Copy `scripts/EXAMPLE.md` to `scripts/E01-<slug>.md` and rewrite it in
   your voice, keeping the format (`### 🎬` sections, `>` spoken lines, `[CAMERA]`/`[SHOW:]` cues).
   See [`scripts/README.md`](./scripts/README.md).

2. **Scaffold the episode:**
   ```
   Scaffold E01
   ```
   Creates `episodes/E01/` and `session.json`. If you set `recordings.base_dir` in
   `pipeline.config.json`, `recordings_dir` is filled in automatically.

3. **Get the footage in place.** Drop your clips into the folder `session.json`'s `recordings_dir`
   points at, named to match `take_pattern` (default `*-composite.mkv`; set it to `*.mp4` etc. in
   the config if your exports differ). *(Filming with OBS instead? Say "set up recording for E01"
   first, then film.)*

4. **Transcribe:**
   ```
   Transcribe E01
   ```
   Runs Deepgram on every take → timestamped transcripts in `episodes/E01/transcripts/`.

5. **Chop** — Claude reads the transcripts + script and writes the cut list:
   ```
   Chop E01
   ```
   Review `episodes/E01/transcripts/cuts.md` before rendering — that's where you'd catch a bad
   editorial call.

6. **Render the rough cut:**
   ```
   Render E01
   ```
   Produces `episodes/E01/renders/rough-main.mp4` (one file per configured variant). Watch it.

7. **Refine** — second-pass review against the script; renames `rough-*` → `refined-*` when you're
   happy:
   ```
   Refine E01
   ```

8. **(Optional) Overlays, then a delivery copy:**
   ```
   Visualize E01      # preview first; only run the master when previews look right
   Compress E01       # HEVC delivery copy into {variant}-episodes/
   ```

Redoing a step? Skills cache — say e.g. *"Re-render E01 from scratch — wipe segments and rough
files first."* Check `STATUS.md` (say "regenerate status") for where every episode stands.

## Production conventions

- **Spoken text in blockquotes (`>`); cue markers in code spans** (`[CAMERA]`, `[SHOW: ...]`). Strip cues before loading into the teleprompter.
- **Variants:** default one cut per episode. Configure more only for A/B tests or multi-audience cuts.
- **Pacing:** ~130 WPM effective (script words ÷ finished length). 4 min ≈ 520 words, 5 ≈ 650, 6 ≈ 780.
- **Recording environment:** consistent camera angle / lighting / wardrobe across a shoot so inserts and re-records cut cleanly. Use a clean, fresh account for any on-screen app footage.

## Requirements

- **FFmpeg** (`brew install ffmpeg`, or your distro's package). On Apple Silicon the default encode
  path uses the hardware VideoToolbox encoder. On a **Linux / cloud box** set
  `render.default_codec` to `"libx264"` in `pipeline.config.json` — that's the portable software
  path (the hardware codec doesn't exist off macOS). Compression already uses cross-platform
  `libx265`.
- A **Deepgram API key** in `.env` (`DEEPGRAM_API_KEY`) for transcription — get one at
  <https://console.deepgram.com>.
- **Node** + `npm install` in `remotion/`, only if you use the optional overlay step.
- The **OBS skills** (`episode-record-setup`, `episode-prompter-cues`) are macOS/OBS-only. If you
  already have footage you never touch them — that's the drop-in edit path.
