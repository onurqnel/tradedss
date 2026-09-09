# 2026-09-08: Architecture decisions translated and condensed

## Work

- Rewrote `docs/architecture-decisions.md` in English: 283 lines / 18.9 kB of
  Turkish became 253 lines / 15.1 kB. Every decision and parameter was kept:
  the design-fixed choices, the tool table, the type boundary, the directory
  mapping, Compose and Codex configuration, the deferred list, the
  presentation skeleton, `decimal-v1`, `utc-v1` and the minimum CI.
- Dropped narrative and repetition: how each request arrived, the
  documentation check dates and the Vite/uv/setup-node/OpenAI links, the
  repeated `web/tests/` paragraphs (now one table row pointing to #8), the
  sentence about developer documents having been translated into Turkish, and
  the "this record does not mean the engine is implemented" caveats. The
  separate "Policy code state and utc-v1 text grammar" section was merged into
  the `decimal-v1` and `utc-v1` sections as their grammar and status
  paragraphs, so each decision reads together with its current state.
- Every statement was checked against the working tree before writing:
  `.codex/config.toml`, `.github/workflows/ci.yml`, `compose.yaml`,
  `pyproject.toml`, `numeric.py`, `timebase.py`, `types.py`, the API routes
  and schemas, `web/vite.config.ts`, `web/src/api/client.ts`,
  `web/playwright.config.ts`, and the absence of `web/tests/`. No statement in
  the Turkish text was found to be outdated.

## Verification (local UV/NPM overrides, with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make install` | 0 | `Checked 32 packages`; `npm ci` added 36 packages |
| `make check` | 0 | Ruff `All checks passed!`, 43 files formatted, strict mypy `Success` on 21 source files, 3 TOML files and 1 schema, web `tsc`/Oxlint/Prettier |
| `make test` | 0 | `collected 111 items` → `111 passed in 0.11s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |
| Local link check on the rewritten file | 0 | 6 local targets; 5 resolved, `../devplan.md` absent at check time (see below) |

Markdown-only change; the web build, browser tests and Compose check were not
rerun.

## Not done

- `README.md`, `devplan.md`, the root `AGENTS.md` and the design document were
  not touched by this session. While these checks ran, a concurrent session
  changed the working tree: `README.md` and `devplan.md` deleted,
  `swingtrade-system-design.md` moved to `docs/`. The design-document link in
  the rewritten file follows the file's current location; the
  development-plan link had no target at check time.
- No commit or push.
