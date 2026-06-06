---
name: episode-prompter-cues
description: >
  Insert OBS scene-switch directives (STOP / SWITCH / START · NEW TAKE) into an
  episode script so the prompter tells you when to stop recording, switch
  scenes, and roll the next take. Reads section headers and existing cue markers
  ([CAMERA] / [SHOW: …]) to infer Camera vs Screen, then writes directive blocks
  at every transition. Use this when the user says "add cues to E02", "prep for
  recording", "directive my script", "make this prompter-ready", or any
  variation. Only relevant for projects that film with OBS (obs.enabled in
  pipeline.config.json); a drop-in project with existing footage skips this.
  Idempotent — safe to re-run; skips scripts already directed.
---

# Episode Prompter Cues — Scene Directives for Filming

Only relevant for projects that film with OBS (`obs.enabled: true` in `pipeline.config.json`). A drop-in project with existing footage skips this skill.

Inserts STOP / SWITCH / START scene-direction blocks into a script's
prompter-facing markdown so you can read the script linearly on the prompter and
know exactly when to stop the OBS recording, switch scenes (Camera ↔ Screen),
and start a new take.

## What gets inserted

Three flavors of directive block, set off by horizontal rules and H2 headers so
they hit the prompter unmissably without being read aloud:

**Start of episode (only once, before the first section):**
```markdown
---

## 🎬 START · SCENE: Camera

**Begin recording. Camera scene full-frame. <First section name> first.**

---
```

**Scene change (Camera → Screen or vice versa):**
```markdown
---

## 🎬 STOP · SWITCH · START

**New scene: Screen.** Stop recording. Switch to Screen scene. Start new take.
**<Optional one-line note about this beat>.**

---
```

**New take, same scene (paired variant takes, retakes):**
```markdown
---

## 🎬 NEW TAKE — stay on Camera

**Stop. Reset. <Next take / variant outro / etc.> now. Still on Camera scene.**

---
```

**End of episode:**
```markdown
---

## 🎬 STOP · ✅ E{nn} COMPLETE

**Stop recording. Episode {nn} done. Confirm all clips landed in the recordings folder before closing OBS.**

---
```

## Scene inference

For each section, the skill counts `[CAMERA]` markers vs `[SHOW: …]` markers in the
section body and assigns the dominant one as the scene. Falls back to section-name
heuristics if the section has no explicit cues:

| Section name contains | Default scene |
|---|---|
| `COLD OPEN`, `INTRO`, `OUTRO`, `WCGW`, `WHAT COULD GO WRONG`, `TRY ON YOUR OWN` | Camera |
| `BODY`, `SETUP`, `ARTIFACT`, `AUDIT`, `AFTER`, `SEGMENT`, `TRY RIGHT NOW` | Screen |

Content-based detection wins when present — name-based is only the fallback.

## Paired-take detection

Within a section, lines matching `**TAKE 1A — …**`, `**TAKE 1B — …**`,
`**TAKE 2A — …**`, `**TAKE 2B — …**` are treated as paired takes (e.g. optional
per-variant intros/outros, retakes). A `NEW TAKE` directive is inserted between
consecutive paired takes (same scene).

## Idempotency

If the script already contains `## 🎬 START` / `## 🎬 STOP · SWITCH · START`
/ `## 🎬 NEW TAKE` headings, the skill detects them and refuses to re-insert.
Pass `--force` to wipe and regenerate (creates a `.pre-directives.bak` backup).

## Usage

```bash
# Insert directives in E02
python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02

# Dry-run — show what would change without writing
python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02 --dry-run

# Force regenerate (wipes existing directives, makes a backup first)
python .claude/skills/episode-prompter-cues/scripts/insert_cues.py --episode E02 --force

# Batch across all scripts (one invocation per episode — wrap in a shell loop if needed)
```

## Output

- The script file at `scripts/{ep}-*.md` is edited in place.
- A `.pre-directives.bak` is written before any modification (overwrites on `--force`).
- The script prints a list of inserted directives so you can sanity-check.

## What this skill does NOT do

- Touch the `>` blockquote spoken text — only inserts new top-level paragraphs.
- Touch the `[CAMERA]` / `[SHOW: …]` cue markers — those stay where they were.
- Add directives inside the `### 📋 Recording notes` or `### 📋 Filming aid` sections.

## Referenced files

- `scripts/insert_cues.py` — the script
