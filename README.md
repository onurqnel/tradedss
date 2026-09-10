# swing-trade

MVP skeleton for the decision-support system described in the English
[design set](docs/design/README.md); the calculation engine is Python. The
repository holds the typed contracts and their validated constructors, the
`decimal-v1` and `utc-v1` policy modules, the core PostgreSQL schema with its
migration runner, the `swing db upgrade` and `swing ingest` commands, the
synthetic demo dataset under `fixtures/demo/` with its file-only ingestion into
the raw archive and PostgreSQL, local infrastructure, a minimum CI, the
React/FastAPI presentation skeleton and the developer checks; there is no
calculation, replay or report behaviour yet. The next target is the local demo of
[06-mvp-scope.md](docs/design/06-mvp-scope.md). GitHub issues
[#9, then #1–#8](https://github.com/onurqnel/swing-trade/issues) are the work order,
the [architecture decisions](docs/architecture-decisions.md) hold the dated
decisions and the [worklog](docs/worklog.md) the real verification runs.

## Current status

| Layer | Ready | Missing |
|---|---|---|
| Presentation | `web/` React screen, `src/swing/api/` FastAPI service, connection check and Playwright configuration | Real watchlist/signal results; the browser suite is missing, `web/tests/` is absent from the working tree ([#8](https://github.com/onurqnel/swing-trade/issues/8)) |
| Development infrastructure | Python/npm lock files, static checks, `make test` pytest suite (contracts, migrations, storage, archive, ingestion, fixtures, CLI), CI running `make check` and `make test` on push/PR (without a database: the `postgres` tests skip there), web build, PostgreSQL Compose service, `migrations/0001_core.sql` and `0002_ingestion_text.sql` with the psycopg runner, the environment-only connection contract, `make db-upgrade`, the content-addressed raw archive (`SWING_RAW_DIR`) | The demo, replay and verify commands ([#5](https://github.com/onurqnel/swing-trade/issues/5)) |
| Core | Module boundaries, raw/computed data types, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules bound at the input boundary by `contracts.py` (bars, sessions, instruments, setups, manifests and their hashes, ingestion and text records), the extraction schema with its code checks, the dataset manifest schema, the synthetic dataset `fixtures/demo/` with hand-documented expected examples, `swing ingest` | Versioned session calendar and time-zone data ([#7](https://github.com/onurqnel/swing-trade/issues/7)); numeric calculation ([#3](https://github.com/onurqnel/swing-trade/issues/3)), aggregation and replay ([#4](https://github.com/onurqnel/swing-trade/issues/4)), report generation |

Target data flow: Python computes → PostgreSQL stores → FastAPI serves → React
displays; today only the React → FastAPI link works, and the API and web hold
no second implementation of the numeric engine. `swing --help`,
`swing db upgrade` and `swing ingest` exist; the design's future `swing demo`,
`swing replay` and `swing verify` commands are not implemented.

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
runs the `tests/reference/` suite with pytest: the `decimal-v1` and `utc-v1`
contract tests, the #1 contract and manifest tests, the #2 archive, bar-grammar,
claim, fixture and generator tests, and the `postgres`-marked migration,
storage, ingestion and CLI tests. It is independent of `make check` and fails
when a test fails or nothing is collected (pytest exit code 5). Without
`POSTGRES_*` in the environment the `postgres` tests are reported as skipped
with a reason, which is not a pass; `SWING_REQUIRE_DATABASE=1 make test` turns
that skip into a failure and is the form recorded in the worklog. Run the
`postgres` tests with `--tb=short`: pytest's long traceback prints the
connection parameters, password included, when a connection fails. Passing
tests pin the contracts, the schema, the runner and the ingestion path: not the
numeric engine or replay.
All three run in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) on push
and pull request, where no database service exists. `make web-build` writes
`web/dist/`. `make python-install`/`make web-install` install one side only.

`parse_instant_text` in `timebase.py`, the only `utc-v1` entry point that
reads time from text, accepts `YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)` only
and raises `TimePolicyError` rather than truncate or complete a value (grammar
in the [ADR](docs/architecture-decisions.md)). `src/swing/calculation/contracts.py`
binds both policies at the input boundary: every instant of a bar, session,
instrument, setup or manifest passes `to_utc_instant`, OHLCV enters as
`MarketDecimalText` through `to_policy_decimal` without quantizing, pivot and
epsilon are fixed by `quantize_contract_value`, and the bar content hash and
the two manifest hashes are sha256 over canonical JSON (sorted keys, no
whitespace); the field sets are in the ADR section of 2026-09-10.

### Local database

Copy `.env.example` to the ignored `.env`, set a private `POSTGRES_PASSWORD`
and, when another PostgreSQL already holds port 5432 on the host, a free
`POSTGRES_PORT` (for example `55432`). Then:

```sh
docker compose up -d db          # PostgreSQL 17 on 127.0.0.1:$POSTGRES_PORT
make db-upgrade                  # uv run --frozen --offline swing db upgrade
uv run --frozen --offline swing --help
SWING_REQUIRE_DATABASE=1 make test
set -a; . ./.env; set +a         # or export the five POSTGRES_* names yourself
uv run --frozen --offline swing ingest --manifest fixtures/demo/manifest.json --raw-dir .local/raw
```

`make db-upgrade` and `make test` read `.env` through the Makefile and export
only `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD` into the process environment; Python never opens `.env`.
Keep those values free of `$`, `#` and quotes, or export them in the shell
instead (`set -a; . ./.env; set +a`) before `uv run --frozen --offline swing
db upgrade`. `swing db upgrade` applies the pending files of `migrations/` and
prints one `NNNN name applied|skipped` line each; a second run prints
`skipped`, a changed applied file is rejected, and a missing variable exits 2
naming the variable and nothing else. `swing --help` opens no connection. The
`postgres` tests create one throwaway `swing_test_<pid>_<n>` database per test
on the configured server and drop it afterwards. `docker compose down -v`
deletes the local data.

`swing ingest` loads a dataset manifest: it checks every input file against the
hash the manifest records before writing anything, stores the bytes under their
sha256 in the raw archive (`--raw-dir`, else `$SWING_RAW_DIR`, else
`.local/raw`), records the raw object, loads the rows of each input in one
transaction with its `ingestion_attempt`, and registers the dataset last. It
prints one `<kind> <ref> rows=… inserted=… existing=… raw=stored|present` line
per input and a `dataset … manifest_hash=…` line. A second run of identical
bytes inserts nothing and reports `existing`; a file that fails the
`fixture-csv-v1` grammar is rejected as a whole, keeping its raw object and a
`rejected` attempt with the error text (exit 1). The dataset, its parameters,
traps and expected examples are described in
[`fixtures/demo/README.md`](fixtures/demo/README.md); the generator is
`scripts/generate_demo_fixtures.py`. A claim payload must fit
`schemas/extraction.schema.json` and pass the code checks in
`src/swing/ingestion/text.py` (instants through `parse_instant_text`, evidence
inside the note); `extractor_type=fixture` lives on the extraction run, never in
the payload, and a claim's text is never turned into a number. If the Docker daemon's default runtime is unusable,
put a `runtime:` override in an ignored `compose.local.yaml` and run
`docker compose -f compose.yaml -f compose.local.yaml up -d db`.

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
test value and starts no container. `UV`, `NPM` and `COMPOSE`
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
| `src/swing/ingestion/` | `market_data.py` (the `fixture-csv-v1` bar and instrument file grammar), `text.py` (claim schema plus code validation), `dataset.py` (manifest-driven ingestion); untrusted-input rules |
| `src/swing/calculation/` | Pure Python engine boundary, separate raw/computed types and the #1 contract dataclasses in `types.py`, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules, `contracts.py` validated constructors and canonical hashes |
| `src/swing/replay/`, `src/swing/reporting/` | Future manifest-based reuse of the same engine; future report generation and the static placeholder that the legacy `make dev` serves on `http://127.0.0.1:8000/` |
| `src/swing/infrastructure/` | `settings.py` (environment-only `POSTGRES_*`), `database.py` (UTC-session psycopg connection and the write adapters), `migrations.py` (the runner), `archive.py` (the content-addressed raw archive) |
| `src/swing/cli.py` | The `swing` console entry point: `--help`, `db upgrade`, `ingest` |
| `src/swing/api/` | FastAPI application factory, liveness route and HTTP schemas |
| `web/` | React/TypeScript, Vite proxy, HTTP client and Playwright configuration; the `web/tests/` directory it expects is currently absent |
| `migrations/`, `schemas/`, `setups/`, `fixtures/demo/` | `0001_core.sql`, `0002_ingestion_text.sql` and the runner rules; the extraction and dataset-manifest schemas; the documented location for future setup rules; the synthetic demo dataset with its manifest and README |
| `tests/reference/`, `tests/typecheck/`, `scripts/` | Contract, manifest, settings, migration, storage, archive, grammar, claim, fixture, ingestion and CLI tests with hand-written expected values (no engine behaviour test); static type boundary; the configuration check and the fixture generator |
| `compose.yaml`, `.env.example` | Local PostgreSQL and a secret-free configuration template |
| `docs/design/`, `docs/architecture-decisions.md`, `docs/worklog/` | English design set, dated decisions, one verification entry per session |
| `CLAUDE.md`, directory `CLAUDE.md` files, `.claude/` | Agent rules for the repository and within `src/swing/*/` and `web/`; `.claude/settings.json` permissions and the `work-issue` skill |

Claude Code sessions follow [CLAUDE.md](CLAUDE.md) and the `CLAUDE.md` of every
directory they touch; `/work-issue N` runs the issue protocol in
`.claude/skills/work-issue/SKILL.md`. No agent commits or pushes unless asked.
