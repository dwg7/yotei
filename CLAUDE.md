# CLAUDE.md

Guidance for Claude working on Project Yotei.

Read `README.md`, then `documents/README.md` and what it lists.

## Language

Chat with the maintainer in Japanese. Everything in this repository is English (EqualTiles and plugin authors,
and Mapterhorn upstream, may read it). One language per document.

## Rules

- The source GeoTIFF store is read-only. Scripts here never write into it.
- Sending anything to a public place (issues, source.coop, other hosts) needs the maintainer's approval of the final
  text. Commit messages and pull request texts of this repository are the exception (see below).
- Deleting anything outside the repository needs the maintainer's explicit approval.
- `tools/blend.py` and `tools/check_blend.py` need scipy (see documents/BUILD.md).
- Machine-specific rules and paths are kept out of git, in `CLAUDE.local.md` and `local.env`.

## Pull requests: the agent reviews and merges (maintainer's decision, 2026-12-24, Y37)

Be wrong early and fix early, instead of waiting for a check before merging. Changes go through a pull request, and the
agent working here reviews and merges it. This covers this repository only, not pull requests from outside
contributors, and not other people's repositories.

- Before merging: reread the diff, run the checks there are, and write in the pull request what was checked and what
  was not. A push here is public at once: check for secrets and personal details before pushing.
- After merging: check what it publishes (the Pages site). If it is broken, revert or fix through another pull request,
  record the mistake, and tell the maintainer briefly.
- Still the maintainer's approval: publishing, replacing or deleting data (uploads to Source Cooperative included),
  rewriting history or force-pushing, operating production hosts (Pages that publish on merge are part of the merge),
  anything sent to outside people, changes to cost, permissions or settings, and anything waiting for their go.
- For a change that affects published data, a review from another context is recommended, not required.
- The branch `local-history` and the `criteria-*` tags are never pushed.

## Working practice

- Decisions are numbered (Y1, Y2, ...) in `documents/DECISIONS.md`. Measured numbers and estimates are labelled.
- Before a risky design or before phase 3, get an independent review.
- Before committing a `.md` file, grep it for stray tool-call markup (the same check the bridge
  repo uses; its patterns are not written out here so that this file stays clean).
- Public repository `dwg7/yotei`; `docs/` is the GitHub Pages site and is built, not edited (`tools/build_docs.mjs`).
- Uploads: `aws s3 cp --profile source-coop` to `s3://smartmaps/foil4gr1/yotei/<area>.equat`. Never print credentials.
- No personal details in the repository (addresses, phone numbers, application forms).
