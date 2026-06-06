# Keyterms — project vocabulary template

This file holds the project-specific proper nouns Deepgram should spell
correctly: brand names, product names, jargon, and people that come up in your
scripts. Deepgram's `keyterm` parameter is a transcription-time bias — each entry
tells the model "if you hear something close to this, prefer this exact
spelling." Without it, unusual names drift (a brand becomes a common word, a
product name gets split or hyphenated). Add a term whenever an episode
introduces a word the model would plausibly mis-hear.

**Replace the placeholders below with your own terms.** The path to this file is
configurable via `pipeline.config.json` (`transcribe.keyterms_file`); the
`transcribe_episode.py` script pulls the `KEYTERMS` list from it at runtime.

## Active list

```python
KEYTERMS = [
    # — Replace these with your project's brands, products, jargon, people —
    "Acme",              # example brand name
    "FooWidget",         # example product name
    "Quux",              # example jargon / coined term
    "Jane Doe",          # example person
    "Deepgram",          # example tooling reference
]
```

## When to add a term

- Any new product/feature name introduced in an episode
- Brand, company, or person names that appear in the script body
- Terms the existing transcript clearly mis-rendered (check
  `episodes/{episode}/transcripts/` after a run — if you see the wrong spelling,
  the term is missing or misspelled here)

## When to remove a term

- A term you added for one episode that won't appear in others (rare — leaving
  it in is harmless)
- A term the model now handles correctly without bias (also rare — keyterms cost
  nothing at request time)

## Casing

Deepgram's keyterms are case-insensitive for matching but case-preserving for
output. Use the casing you want to see in the transcript.
