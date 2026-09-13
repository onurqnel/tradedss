# Development

Setting up the repository, running the checks, and driving the local database,
the demo dataset and the two presentation servers. What the product does is in
the [README](../README.md); the fixed decisions are in the
[architecture decisions](architecture-decisions.md) and the real verification
runs in the [worklog](worklog.md).

## Toolchain

CPython 3.14, uv 0.12.10, and a Node.js that satisfies the
`^20.19.0 || >=22.12.0` range in `web/package.json`, with a compatible npm.

```sh
make install
make check
make test
make web-build
```

## What each command runs

`make install` runs a frozen `uv sync` for Python and `npm ci` from
`web/package-lock.json` for the web app; it may download packages.
`make python-install` and `make web-install` install one side only.

`make check` runs Ruff, strict mypy, the configuration check, strict TypeScript,
Oxlint and Prettier. It is static only: no browser test, no database.

`make test` runs the `tests/reference/` suite with pytest — the `decimal-v1` and
`utc-v1` contract tests, the contract and manifest tests, the archive,
bar-grammar, claim, fixture and generator tests, and the `postgres`-marked
migration, storage, ingestion and CLI tests. It is independent of `make check`
and fails when a test fails or when nothing is collected (pytest exit code 5).

`make web-build` writes `web/dist/`. All of `install`, `check` and `test` run in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) on push and pull
request, where no database service exists.

## What a passing run does not prove

Without `POSTGRES_*` in the environment the `postgres` tests are reported as
skipped with a reason, **which is not a pass**. `SWING_REQUIRE_DATABASE=1 make
test` turns that skip into a failure and is the form recorded in the worklog.

Every pytest run uses `--tb=short` (`addopts`): the long traceback printed the
connection parameters, password included, when a connection failed.

Passing tests pin the contracts, the schema, the runner and the ingestion path —
not the numeric engine or replay. The `decimal-v1` and `utc-v1` grammars and the
field sets behind every hash are specified in the
[architecture decisions](architecture-decisions.md), not here.

## Local database

Copy `.env.example` to the ignored `.env`, set a private `POSTGRES_PASSWORD`
and, when another PostgreSQL already holds port 5432 on the host, a free
`POSTGRES_PORT` (for example `55432`). Then:

```sh
docker compose up -d db          # PostgreSQL 17 on 127.0.0.1:$POSTGRES_PORT
make db-upgrade                  # uv run --frozen --offline swing db upgrade
uv run --frozen --offline swing --help
SWING_REQUIRE_DATABASE=1 make test
```

`make db-upgrade` and `make test` source `.env` as a POSIX shell fragment inside
their own recipe: every name in it, a value there wins over the calling shell,
and a value with spaces or `$` needs quoting. No other target sees it and Python
never opens `.env`. To work outside those two targets, export the names yourself
with `set -a; . ./.env; set +a`.

`swing db upgrade` holds one advisory lock for the run and checks the recorded
history against the checkout before applying anything: a version the checkout
lacks, a renamed file or a changed applied file is refused and nothing runs. It
then applies the pending files of `migrations/` and prints one
`NNNN name applied|skipped` line as soon as each is committed. An empty or
comment-only file, a file with transaction control, a `.SQL`-like suffix or a
non-UTF-8 file is refused at discovery, naming the file.

A missing variable exits 2 naming the variable and nothing else. Every
migration, ingestion or database error exits 1 with a `swing: …` line and no
traceback. `swing --help` opens no connection.

The `postgres` tests create one throwaway `swing_test_<pid>_<n>` database per
test (one per module for read-only ingestion tests) on the configured server and
drop it afterwards. `docker compose down -v` deletes the local data.

If the Docker daemon's default runtime is unusable, put a `runtime:` override in
an ignored `compose.local.yaml` and run
`docker compose -f compose.yaml -f compose.local.yaml up -d db`.

## Loading the demo dataset

```sh
set -a; . ./.env; set +a         # or export the five POSTGRES_* names yourself
uv run --frozen --offline swing ingest --manifest fixtures/demo/manifest.json --raw-dir .local/raw
```

`swing ingest` loads a dataset manifest. It validates first and writes nothing
until every check has passed: the manifest against its schema, contract and
hash, the recorded collection and storage rights, the receipt metadata, a
`(dataset_id, dataset_version)` already registered under another hash, and every
input file against the hash the manifest records.

It then stores the bytes under their sha256 in the raw archive (`--raw-dir`,
else `$SWING_RAW_DIR`, else `.local/raw`), records the raw object, loads the
rows of each input — in receipt order within a kind — in one transaction with
its `ingestion_attempt`, and registers the dataset last. It prints one
`<kind> <ref> rows=… inserted=… existing=… raw=stored|present` line per input
and a `dataset … manifest_hash=…` line.

A second run of identical bytes inserts nothing and reports `existing`. A
re-delivery that contradicts a stored row is a conflict, never `existing`. A
file at fault — grammar, contract, a row later than its raw object, a NUL byte,
a conflict — is rejected as a whole, keeping its raw object and a `rejected`
attempt with the error text, and the run stops there (exit 1); a manifest,
configuration or infrastructure fault leaves no attempt row.

A claim payload must fit `schemas/extraction.schema.json` and pass the code
checks in `src/swing/ingestion/text.py` (instants through `parse_instant_text`,
evidence inside the note); `extractor_type=fixture` lives on the extraction run,
never in the payload, and a claim's text is never turned into a number.

The dataset, its parameters, traps and expected examples are described in
[`fixtures/demo/README.md`](../fixtures/demo/README.md); the generator is
`scripts/generate_demo_fixtures.py`.

## The API and the web app

Run them in two terminals from the repository root:

```sh
make api-dev   # http://127.0.0.1:8001/api/health, /api/openapi.json, /api/docs
make web-dev   # http://127.0.0.1:5173/
```

Both listen on loopback only and are not production servers; stop them with
Ctrl-C. Swagger UI on `/api/docs` loads its assets from a CDN. If a port is
taken, use `make API_PORT=8002 api-dev` and
`make API_PORT=8002 WEB_PORT=5174 web-dev`; Vite does not move to another port
on its own.

React sends relative `/api` requests through the Vite proxy, validates the
response with Zod and retries after an error or the 5-second timeout. The
`status=ok`, `scope=api`, `mode=scaffold` response means only that the HTTP
service is running — not that PostgreSQL, ingestion or calculation is ready.
There is no watchlist or signal endpoint and no fabricated market data.

`make dev` serves the static placeholder of `src/swing/reporting/static/` on
loopback and proves nothing about the application.

## Browser tests

The Playwright configuration exists, but `web/tests/` does not, so `make
web-test` starts the API server and then exits non-zero with
`Error: No tests found`. The scenarios are tracked in
[#8](https://github.com/onurqnel/swing-trade/issues/8); the earlier passing
scenarios are history recorded in the
[worklog](worklog/2026-09-07-presentation-skeleton.md), not current coverage.

Once scenarios exist, install Chromium with
`npm --prefix web exec -- playwright install chromium` and run `make web-test`.
Playwright starts the API with the `.venv` Python on port 18001 and Vite on
15173, stops both afterwards and never reuses a running server, so both ports
must be free (`API_PORT` and `WEB_PORT` affect only the development commands).
Output goes to `web/test-results/`; presentation tests do not verify the engine.

## Compose and tool overrides

`make compose-check` validates the database configuration with a non-secret test
value and starts no container. Run it after any Compose edit.

`UV`, `NPM` and `COMPOSE` override the tool locations. Example with this
workspace's temporary tools in the ignored `.tools/` directory (use a normal
installation on a fresh checkout):

```sh
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check
make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check  # no plugin
```
