# 2026-09-07: First GitHub publish and issue sync

## Work

- The user approved updating the issue descriptions and pushing the local
  skeleton to `onurqnel/swing-trade`. `main` and `origin/main` were on the
  same initial commit with no divergence after `git fetch origin`.
- Rewrote the six issue bodies to describe the React/FastAPI skeleton, the two
  lock files, the install/development commands, and the missing `web/tests/`
  scenarios. Core acceptance criteria and dependencies were kept verbatim.
  Before updating, each body was checked against the version read during
  preparation; afterwards all six were re-read and compared with the prepared
  text.
- Updated the `devplan.md` starting instruction so development continues from
  the skeleton in the repository. No business behaviour or integration added.
- Pushed `5b1f1fd` (`Add Python, FastAPI and React scaffold with development
  docs`) with 56 files to `origin/main`, and confirmed through the GitHub API
  that `devplan.md`, `src/`, `web/`, the lock files, and the other skeleton
  paths exist on the default branch.

## Verification

- `make check` (local UV/NPM overrides), `make web-build`,
  `make compose-check`, and `uv lock --check --offline` passed. No browser test
  success is claimed, since no scenarios exist.
- The 56 candidate files contained no common credential patterns. The GitHub
  MCP template is disabled and refers only to an environment variable.
  `.env`, temporary tools, dependencies, caches, and build/test output are
  ignored.

## Not done

The presentation skeleton does not count as completion of the core MVP; the
next implementation issue is #1. No new test result, database connection, or
numeric calculation success was claimed.
