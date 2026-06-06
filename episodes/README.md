# episodes/

One subfolder per episode, created by the `episode-scaffold` skill — you don't make these by
hand. Each `episodes/{episode}/` holds that episode's pipeline data:

```
episodes/{episode}/
├── session.json     — pointer to footage (recordings_dir + take_pattern) + section roster
├── transcripts/     — Deepgram output, cuts.json, cuts.md, review dirs
├── renders/         — rough-{variant}.mp4 → refined-{variant}.mp4 → -with-overlays + segments/
├── assets/          — per-episode props
└── b-roll/          — per-episode b-roll
```

Ships empty (this README aside) — it's a template. Media files inside are gitignored; the folder
structure is reproducible from `session.json` + `cuts.json` + the raw footage. Say "Scaffold E01"
to create your first one.
