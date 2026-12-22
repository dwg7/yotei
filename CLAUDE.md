# CLAUDE.md

Guidance for Claude working on Project Yotei.

Read `README.md`, then `documents/README.md` and what it lists.

## Language

Chat with the maintainer in Japanese. Everything in this repository is English (EqualTiles and plugin authors,
and Mapterhorn upstream, may read it). One language per document.

## Rules

- The source GeoTIFF store is read-only. Scripts here never write into it.
- Sending anything to a public place (issues, source.coop, other hosts) needs the maintainer's approval of the final
  text.
- Deleting anything outside the repository needs the maintainer's explicit approval.
- `tools/blend.py` and `tools/check_blend.py` need scipy (see documents/BUILD.md).
- Machine-specific rules and paths are kept out of git, in `CLAUDE.local.md` and `local.env`.

## Working practice

- Decisions are numbered (Y1, Y2, ...) in `documents/DECISIONS.md`. Measured numbers and estimates are labelled.
- Before a risky design or before phase 3, get an independent review.
- Before committing a `.md` file, grep it for stray tool-call markup (the same check the bridge
  repo uses; its patterns are not written out here so that this file stays clean).
- Public repository `dwg7/yotei`; `docs/` is the GitHub Pages site and is built, not edited (`tools/build_docs.mjs`).
- Uploads: `aws s3 cp --profile source-coop` to `s3://smartmaps/foil4gr1/yotei/<area>.equat`. Never print credentials.
- No personal details in the repository (addresses, phone numbers, application forms).
