# 2026-09-07: Python skeleton, tooling, and the first six issues

## Work

- Read the full design, README, prompt, and repository state before changing
  files. No framework or configuration conflict was found; the pre-existing
  untracked design and prompt files were kept.
- Created the Python package boundaries, the raw/computed type contracts, the
  local PostgreSQL configuration, and the developer check structure.

## Verification

- Installed CPython 3.14.7 and uv 0.12.10 into the initially empty `.venv`.
  `uv lock --check --offline` passed and `uv pip check` reported all 16
  installed packages compatible. The documented frozen install command
  `make UV=.tools/bootstrap/bin/uv install` also passed.
- `make UV=.tools/bootstrap/bin/uv check` passed: Ruff 0.16.6 lint/format,
  strict mypy 1.20.2 on 13 source files including the negative type-boundary
  fixture, and local parsing of three TOML files and the JSON schema.
- `make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check` passed with
  Compose 5.5.0. The downloaded binary matched the published SHA-256. No image
  was pulled, no container started, no database connected.
- `make UV=.tools/bootstrap/bin/uv dev` served on loopback; a GET to
  `http://127.0.0.1:8000/` returned HTTP 200 and the explicit placeholder page.
  This is not an application or API test.
- `git diff --check` passed. Ignore rules cover local environment files,
  credentials, local Codex configuration, virtual environments, caches, and
  generated output.

uv and Compose were not on the machine. Temporary tools live in the ignored
`.tools/` directory; the global installation was not changed. The Compose
download location follows the
[official install guide](https://docs.docker.com/compose/install/linux/),
checked 2026-09-07. For a permanent setup install the usual developer tools or
use the explicit `UV`/`COMPOSE` overrides.

## GitHub issues created

Verified that `origin` is `onurqnel/swing-trade`, issues are enabled, the
repository is not archived, and the current identity has write access. No
issues existed before creation. All six bodies contain scope, acceptance
criteria, dependencies, and explicit limits, and were re-read after creation.

| Priority | Issue | Depends on |
|---|---|---|
| P0 | [#1 — Data/time contracts and core PostgreSQL schema](https://github.com/onurqnel/swing-trade/issues/1) | — |
| P0 | [#2 — Synthetic fixtures and idempotent local ingestion](https://github.com/onurqnel/swing-trade/issues/2) | #1 |
| P0 | [#3 — Daily Python funnel and versioned setup](https://github.com/onurqnel/swing-trade/issues/3) | #1, #2 |
| P0 | [#4 — Closed-bar aggregation and reclaim replay](https://github.com/onurqnel/swing-trade/issues/4) | #2, #3 |
| P1 | [#5 — Offline demo CLI and provenance-linked reports](https://github.com/onurqnel/swing-trade/issues/5) | #3, #4 |
| P1 | [#6 — Point-in-time replay and offline acceptance set](https://github.com/onurqnel/swing-trade/issues/6) | #2, #3, #4, #5 |

## Not done

Only configuration and developer tooling ran; no business logic or provider
API call executed. No commit, push, PR, Actions, or cloud automation was
created.
