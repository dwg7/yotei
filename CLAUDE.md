# CLAUDE.md

Guidance for Claude working on Project Yotei.

Read `README.md`, then `documentation/README.md` and what it lists.

## Language

Chat with Hidenori in Japanese. Everything in this repository is English (EqualTiles and plugin authors,
and Mapterhorn upstream, may read it). One language per document.

## Rules for this machine (slate)

- This repo lives on `/Volumes/gsi2024-5/yotei`. Work files stay on that disk.
- `/Volumes/Migrate-2025-04/github/hfu-mapterhorn/pipelines/source-store` and everything under
  `hfu-mapterhorn` is **read-only** for Yotei. Do not run any pipeline script there. Do not touch
  `pmtiles-store`: the 2go run owns it.
- 2go (the next real bridge generation) has priority for CPU, memory and I/O. Run heavy jobs with
  `nice`, and ask before starting one while a 2go aggregation is running.
- Check `hostname` first. This project's sessions run directly on slate; `ssh slate` from slate is wrong.
- Deleting anything outside `/Volumes/gsi2024-5/yotei` needs Hidenori's explicit approval. Confirm
  before deleting inside it as well, unless it is a scratch file you made in this session.
- Sending anything to a public place (GitHub issues, Hugging Face, source.coop, stars) needs
  Hidenori's approval of the final text.

- `tools/blend.py` and `tools/check_blend.py` need scipy: `/opt/homebrew/bin/python3 -m venv --system-site-packages .venv`
  then `.venv/bin/python -m pip install scipy`, and run them with `.venv/bin/python -I`.

## Working practice

- Decisions are numbered (Y1, Y2, ...) in `documentation/DECISIONS.md`. Measured numbers and estimates are labelled.
- Before a risky design or before phase 3, get an independent review.
- Before committing a `.md` file, grep it for stray tool-call markup (the same check the bridge
  repo uses; its patterns are not written out here so that this file stays clean).
- Public repository `dwg7/yotei`; `docs/` is the GitHub Pages site and is built, not edited (`tools/build_docs.mjs`).
- Uploads: `aws s3 cp --profile source-coop` to `s3://smartmaps/foil4gr1/yotei/<area>.equat`. Never print credentials.
- No personal details in the repository (addresses, phone numbers, application forms).
