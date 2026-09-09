# 2026-09-07: React/FastAPI presentation skeleton

## Work

- At the user's explicit request created `web/` and `src/swing/api/`, and
  updated the architecture decisions, development plan, README, and scope
  instructions.
- Added the FastAPI application factory, a separate HTTP schema, and
  `/api/health`. A running API is not presented as database or calculation
  readiness.
- Added the React/TypeScript screen, the Vite `/api` proxy, Zod response
  validation, and connection-check/retry/timeout states. No price, count,
  date, candidate, or signal is fabricated for missing data.
- `make install` installs from both lock files. `make check` now includes the
  web static checks. Added `api-dev`, `web-dev`, `web-build`, and `web-test`;
  the older static `make dev` and the Compose configuration were kept.

## Verification

All commands ran with the local tool overrides
`UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js'`.

- `make install` passed. `uv.lock` resolves 29 packages; `npm ci` installed 36
  web packages. Because the system npm 12 is incompatible with Node 20.20.2,
  npm 10.9.4 was installed only under the ignored `.tools/npm/`.
- `make check` passed: Ruff lint/format, strict mypy on 17 Python source files,
  TOML/JSON checks, strict TypeScript, Oxlint, and Prettier.
  `uv lock --check --offline` passed.
- `make web-build` passed and produced `web/dist/` with React 19, Vite 8.2.2,
  and TypeScript 6.
- `make web-test` passed: 8 tests in 11.3 s on Playwright 1.63.0 / Chromium
  1243. Desktop and mobile covered the real API/proxy, the unknown-data view,
  recovery from failure, a wrong HTTP contract, and the 5 s timeout.
  Screenshots showed no horizontal overflow or overlapping content. The first
  attempt failed on a sandbox port restriction and a missing Chromium; after
  the standard Playwright install the tests passed.
- `make api-dev` and `make web-dev` listen only on `127.0.0.1:8001` and
  `127.0.0.1:5173`. `/api/health` through the web proxy returned `status=ok`,
  `scope=api`, `mode=scaffold`.
- `git diff --check` passed. Web dependencies, build/test output, and temporary
  tools stay outside Git.

## Not done

PostgreSQL was not started. No real data, numeric calculation, ingestion,
replay, broker, or external provider call ran. This is not end-to-end
acceptance of the core MVP. No commit, push, or external automation.
