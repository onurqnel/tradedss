# swing-trade

MVP skeleton for the decision-support system described in the English
[design set](docs/design/README.md); the calculation engine is Python. The
repository holds types, module placeholders, the `decimal-v1` and `utc-v1`
policy modules with their contract tests, local infrastructure, a minimum CI,
the React/FastAPI presentation skeleton and the developer checks; there is no
calculation or ingestion behaviour yet. The next target is the local demo of
[06-mvp-scope.md](docs/design/06-mvp-scope.md). GitHub issues
[#9, then #1–#8](https://github.com/onurqnel/swing-trade/issues) are the work order,
the [architecture decisions](docs/architecture-decisions.md) hold the dated
decisions and the [worklog](docs/worklog.md) the real verification runs.

## Current status

| Layer | Ready | Missing |
|---|---|---|
| Presentation | `web/` React screen, `src/swing/api/` FastAPI service, connection check and Playwright configuration | Real watchlist/signal results; the browser suite is missing, `web/tests/` is absent from the working tree ([#8](https://github.com/onurqnel/swing-trade/issues/8)) |
| Development infrastructure | Python/npm lock files, static checks, `make test` pytest contract tests, CI running `make check` and `make test` on push/PR, web build and PostgreSQL Compose configuration | Application tables and the database adapter |
| Core | Module boundaries, raw/computed data types, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules, draft extraction schema | The policy modules landed but no production code calls them; wiring them into the input boundary is [#1](https://github.com/onurqnel/swing-trade/issues/1); versioned session calendar and time-zone data ([#7](https://github.com/onurqnel/swing-trade/issues/7)); ingestion, numeric calculation, replay and report generation |

Target data flow: Python computes → PostgreSQL stores → FastAPI serves → React
displays; today only the React → FastAPI link works, and the API and web hold
no second implementation of the numeric engine. The design's future
`swing demo`, `swing replay` and `swing verify` CLI commands are not recorded
in `pyproject.toml` and not implemented.

## Local development

Use CPython 3.14, uv 0.12.10 and a Node.js that satisfies the
`^20.19.0 || >=22.12.0` range in `web/package.json`, with a compatible npm.

```sh
make install
make check
make test
make web-build
```

`make install` runs a frozen `uv sync` for Python and `npm ci` from
`web/package-lock.json` for the web app; it may download packages.
`make check` runs Ruff, strict mypy, the configuration check, strict
TypeScript, Oxlint and Prettier: static only, no browser test. `make test`
runs the `decimal-v1` and `utc-v1` contract tests under `tests/reference/`
with pytest; it is independent of `make check` and fails when a test fails or
nothing is collected (pytest exit code 5). Passing tests pin the two policy
contracts only: not the numeric engine, the database or replay. All three run
in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) on push and pull
request. `make web-build` writes `web/dist/`. No check needs a service after
installation; `make python-install`/`make web-install` install one side only.

`parse_instant_text` in `timebase.py`, the only `utc-v1` entry point that
reads time from text, accepts `YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)` only
and raises `TimePolicyError` rather than truncate or complete a value (grammar
in the [ADR](docs/architecture-decisions.md)); wiring it into ingestion is #1.

Run the API and the web app in two terminals from the repository root:

```sh
make api-dev   # http://127.0.0.1:8001/api/health, /api/openapi.json, /api/docs
make web-dev   # http://127.0.0.1:5173/
```

Both listen on loopback only and are not production servers; stop them with
Ctrl-C. Swagger UI on `/api/docs` loads its assets from a CDN. If a port is
taken, use `make API_PORT=8002 api-dev` and
`make API_PORT=8002 WEB_PORT=5174 web-dev`; Vite does not move to another port
on its own. React sends relative `/api` requests through the Vite proxy,
validates the response with Zod and retries after an error or the 5-second
timeout. The `status=ok`, `scope=api`, `mode=scaffold` response means only
that the HTTP service is running, not that PostgreSQL, ingestion or
calculation is ready; there is no watchlist/signal endpoint and no fabricated
market data.

The Playwright configuration exists, but `web/tests/` does not. On 2026-09-08
`make web-test` was actually run: Playwright started the API server and then
exited non-zero with `Error: No tests found`. The scenarios are tracked in
[#8](https://github.com/onurqnel/swing-trade/issues/8); the earlier eight
passing scenarios are history recorded in the
[worklog](docs/worklog/2026-09-07-presentation-skeleton.md), not current
coverage. Once scenarios exist, install Chromium with
`npm --prefix web exec -- playwright install chromium` and run `make web-test`.
Playwright starts the API with the `.venv` Python on port 18001 and Vite on
15173, stops both afterwards and never reuses a running server, so both ports
must be free (`API_PORT` and `WEB_PORT` affect only the development commands).
Output goes to `web/test-results/`; presentation tests do not verify the engine.

`make compose-check` validates the database configuration with a non-secret
test value and starts no container. For future database work copy
`.env.example` to the ignored `.env`, set a private local password and run
`docker compose up -d db`; tables and the migration runner do not exist yet,
and `docker compose down -v` deletes the local data. `UV`, `NPM` and `COMPOSE`
override the tool locations; example with this workspace's temporary tools in
the ignored `.tools/` directory (use a normal installation on a fresh checkout):

```sh
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check
make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check  # no plugin
```

## Layout

| Path | Responsibility |
|---|---|
| `src/swing/ingestion/` | Market/text adapter boundaries; untrusted-input rules |
| `src/swing/calculation/` | Pure Python engine boundary, separate raw/computed types, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules |
| `src/swing/replay/`, `src/swing/reporting/` | Future manifest-based reuse of the same engine; future report generation and the static placeholder that the legacy `make dev` serves on `http://127.0.0.1:8000/` |
| `src/swing/infrastructure/` | Plain database and local archive adapter boundaries |
| `src/swing/api/` | FastAPI application factory, liveness route and HTTP schemas |
| `web/` | React/TypeScript, Vite proxy, HTTP client and Playwright configuration; the `web/tests/` directory it expects is currently absent |
| `migrations/`, `schemas/`, `setups/`, `fixtures/demo/` | Migration rules, the draft extraction schema, and documented locations for future rules and independent fixtures |
| `tests/reference/`, `tests/typecheck/`, `scripts/` | `decimal-v1`/`utc-v1` contract tests with hand-written expected values (no engine behaviour test); static type boundary and configuration checks |
| `compose.yaml`, `.env.example` | Local PostgreSQL and a secret-free configuration template |
| `docs/design/`, `docs/architecture-decisions.md`, `docs/worklog/` | English design set, dated decisions, one verification entry per session |
| `CLAUDE.md`, directory `CLAUDE.md` files, `.claude/` | Agent rules for the repository and within `src/swing/*/` and `web/`; `.claude/settings.json` permissions and the `work-issue` skill |

Claude Code sessions follow [CLAUDE.md](CLAUDE.md) and the `CLAUDE.md` of every
directory they touch; `/work-issue N` runs the issue protocol in
`.claude/skills/work-issue/SKILL.md`. No agent commits or pushes unless asked.
