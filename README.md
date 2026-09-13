# swing-trade

MVP skeleton for the decision-support system described in the English
[design set](docs/design/README.md); the calculation engine is Python. The
repository holds the typed contracts and their validated constructors, the
`decimal-v1` and `utc-v1` policy modules, the core PostgreSQL schema with its
migration runner, the `swing db upgrade` and `swing ingest` commands, the
synthetic demo dataset under `fixtures/demo/` with its file-only ingestion into
the raw archive and PostgreSQL, local infrastructure, a minimum CI, the
React/FastAPI presentation skeleton and the developer checks, and since
2026-09-11 the pure daily funnel engine (initial universe, stages 1-5, ranking,
frozen setup) with the single versioned setup `setups/base_reclaim_v1.json`,
and since 2026-09-13 the stage-6 reclaim (closed 30-minute intervals from the
session bounds, minute aggregation, the state machine with its events) and the
original-run replay with the canonical comparison contract; persistence of
evaluations and events, the demo, replay and verify commands and reports do
not exist yet. The next target is the local demo of
[06-mvp-scope.md](docs/design/06-mvp-scope.md). GitHub issues
[#9, then #1–#3, #10, #4, #11, #12, #5, #6, #7, #13, #8, #14, #15](https://github.com/onurqnel/swing-trade/issues) are the work order,
the [architecture decisions](docs/architecture-decisions.md) hold the dated
decisions and the [worklog](docs/worklog.md) the real verification runs.

## Current status

| Layer | Ready | Missing |
|---|---|---|
| Presentation | `web/` React screen, `src/swing/api/` FastAPI service, connection check and Playwright configuration | Real watchlist/signal results; the browser suite is missing, `web/tests/` is absent from the working tree ([#8](https://github.com/onurqnel/swing-trade/issues/8)) |
| Development infrastructure | Python/npm lock files, static checks, `make test` pytest suite (contracts, migrations, storage, archive, ingestion, fixtures, CLI), CI running `make check` and `make test` on push/PR (without a database: the `postgres` tests skip there), web build, PostgreSQL Compose service, `migrations/0001_core.sql` to `0004_closed_bar_readiness.sql` with the psycopg runner, the environment-only connection contract, `make db-upgrade`, the content-addressed raw archive (`SWING_RAW_DIR`) | The demo, replay and verify commands ([#5](https://github.com/onurqnel/swing-trade/issues/5)) |
| Core | Module boundaries, raw/computed data types, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules bound at the input boundary by `contracts.py` (bars, sessions, instruments, setups, manifests and their hashes, ingestion and text records), the extraction schema with its code checks, the dataset manifest schema, the synthetic dataset `fixtures/demo/` with hand-documented expected examples, `swing ingest`, the daily funnel engine (`features.py`, `series.py`, `funnel.py`, `reasons.py`, `setup.py`) with `setups/base_reclaim_v1.json`, its schema and loader, the corporate-action and session-list parsers, the stage-6 modules (`sessions.py`, `aggregation.py`, `reclaim.py`, `result.py`) and the replay package (`record.py`, `original.py`, `comparison.py`) | Versioned session calendar and time-zone data ([#7](https://github.com/onurqnel/swing-trade/issues/7)); storing evaluations, snapshots, setup instances and events, report generation and the demo, replay and verify commands ([#5](https://github.com/onurqnel/swing-trade/issues/5)); the stage-6 completeness signal ([#13](https://github.com/onurqnel/swing-trade/issues/13)) |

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
that skip into a failure and is the form recorded in the worklog. Every pytest
run uses `--tb=short` (`addopts`): the long traceback printed the connection
parameters, password included, when a connection failed. Passing tests pin the
contracts, the schema, the runner and the ingestion path: not the numeric
engine or replay.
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

`make db-upgrade` and `make test` source `.env` as a POSIX shell fragment
inside their own recipe (every name in it; a value there wins over the calling
shell; quote a value with spaces or `$`); no other target sees it and Python
never opens `.env`. Or export the names in the shell (`set -a; . ./.env;
set +a`) before `uv run --frozen --offline swing db upgrade`. `swing db
upgrade` holds one advisory lock for the run, checks the recorded history
against the checkout first (a version the checkout lacks, a renamed or a
changed applied file is refused and nothing is applied), applies the pending
files of `migrations/` and prints one `NNNN name applied|skipped` line as
soon as it is committed; an empty or comment-only file, a file with
transaction control, a `.SQL`-like suffix or a non-UTF-8 file is refused at
discovery naming the file. A missing variable exits 2 naming the variable and
nothing else; every migration, ingestion or database error exits 1 with a
`swing: …` line and no traceback. `swing --help` opens no connection. The
`postgres` tests create one throwaway `swing_test_<pid>_<n>` database per test
(one per module for read-only ingestion tests) on the configured server and
drop it afterwards. `docker compose down -v` deletes the local data.

`swing ingest` loads a dataset manifest: it validates the manifest (schema,
contract, hash, the recorded collection and storage rights, the receipt
metadata), refuses a `(dataset_id, dataset_version)` already registered under
another hash, checks every input file against the hash the manifest records,
all before writing anything; then it stores the bytes under their sha256 in
the raw archive (`--raw-dir`, else `$SWING_RAW_DIR`, else `.local/raw`),
records the raw object, loads the rows of each input (in receipt order within
a kind) in one transaction with its `ingestion_attempt`, and registers the
dataset last. It prints one `<kind> <ref> rows=… inserted=… existing=…
raw=stored|present` line per input and a `dataset … manifest_hash=…` line. A
second run of identical bytes inserts nothing and reports `existing`; a
re-delivery that contradicts a stored row is a conflict, never `existing`. A
file at fault (grammar, contract, a row later than its raw object, a NUL
byte, a conflict) is rejected as a whole, keeping its raw object and a
`rejected` attempt with the error text, and the run stops there (exit 1); a
manifest, configuration or infrastructure fault leaves no attempt row. The dataset, its parameters,
traps and expected examples are described in
[`fixtures/demo/README.md`](fixtures/demo/README.md); the generator is
`scripts/generate_demo_fixtures.py`. A claim payload must fit
`schemas/extraction.schema.json` and pass the code checks in
`src/swing/ingestion/text.py` (instants through `parse_instant_text`, evidence
inside the note); `extractor_type=fixture` lives on the extraction run, never in
the payload, and a claim's text is never turned into a number. If the Docker daemon's default runtime is unusable,
put a `runtime:` override in an ignored `compose.local.yaml` and run
`docker compose -f compose.yaml -f compose.local.yaml up -d db`.

### Daily funnel engine (#3)

`swing.calculation.funnel.evaluate_daily(inputs, setup, as_of=..., run=...)` is
the single daily entry point for the live scan and, later, for replay (#4). It
is pure: no clock, file, database or network. Its inputs are

- `DailyInputs`: the instruments, the dated sector memberships, the
  sector-to-proxy map and the benchmark id, the ordered session list
  (`SessionWindow` values; today from `fixtures/demo/sessions.csv` through
  `parse_session_file`, later from #7's calendar), every daily `BarRevision` it
  may consider on the three price bases, the corporate actions known so far
  (`None` when no source exists, which makes stage 5 UNKNOWN for every stock)
  and the one `feed` the run evaluates (bars of another feed are left out);
- a `SetupDefinition` from `swing.infrastructure.setups.load_setup_file`, which
  checks `setups/base_reclaim_v1.json` against `schemas/setup.schema.json` and
  recomputes its `definition_hash`;
- the cutoff `as_of` (tz-aware, inside the setup's validity) and a
  `RunIdentity` (`calculation_run_id`, `dataset_manifest_hash`, `created_at`),
  because the engine mints no id and reads no clock.

The engine selects, per logical bar key, the closed `ok` revision with the
latest `ready_at` not after `as_of`, aligns bars to the session list (a
missing session bar makes every window that contains it UNKNOWN), takes `d` as
the last session closed at `as_of` and the next session as the expiry, and
evaluates the initial universe (the setup's `instrument_types`, raw close,
20-session median raw dollar volume, 200 sessions of history; an instrument of
another type fails with a reason code), stage 1 (proxy RS20 above the setup's
`min_relative_strength` against the benchmark on the total-return basis,
breadth of members above SMA50, at most three sectors),
stage 2 (relative R60 on the total-return basis, `ceil(0.20 × n)` leaders,
`C > SMA50 > SMA200`), stage 3 (base width, ATR5/ATR20, volume ratio), stage 4
(up/down raw dollar volume, flat days excluded) and stage 5 (stages 1-4 passed,
close at most 3% below `max(H20)`, every known split reflected in the adjusted
series within the adjusted close's own rounding and none pending for the next
session). Every threshold comes from the setup file, every comparison uses the
eight-decimal contract value (epsilon and the ATR ratio are rounded once from
the unquantized ATR), and a stage is FAIL when a known component fails, UNKNOWN
when one is missing, else PASS. Missing data never raises: a missing benchmark,
proxy or historical bar makes the affected evaluations UNKNOWN with the name of
what could not be determined (`prior_stages`, `leader_status`, a feature).

The output is an immutable `CandidateSnapshot`: `as_of`, the cutoff and next
session dates, run, dataset and setup identity, one `SectorEvaluation` per
sector, one `FunnelEvaluation` per stage and instrument (status, reason code
from `swing.calculation.reasons.ReasonCode`, `ComputedNumericResult` values
with run/dataset/setup/`as_of` provenance, the applied thresholds, the names of
missing features), PASS/FAIL/UNKNOWN counts per stage, the ranked watchlist
(sector strength, relative return, base width ascending, liquidity, then
`instrument_id`; at most 20 rows) with one frozen `SetupInstance` per row
(pivot `max(H20)`, boundary `min(L20)`, `epsilon = 0.1 × ATR20`, `as_of`,
expiry at the next session's close) and the ids of survivors beyond the
display limit. `candidate_snapshot_document` renders the semantic part as
canonical JSON (run id, setup-instance ids and `created_at` excluded) and
`candidate_snapshot_hash` is its sha256; #4 extends the document with events
and #5/#6 compare it. Nothing is stored yet: the tables and adapters for
evaluations, snapshots and setup instances arrive with #5. The setup file is
an unreviewed hypothesis (`approved_by` null); its format is described in
[`setups/README.md`](setups/README.md).

### Stage 6, events and replay (#4)

`swing.calculation.reclaim.evaluate_reclaim(inputs, as_of=..., run=...)` is
the stage-6 entry point, pure like the daily one. `ReclaimInputs` carries the
`CandidateSnapshot`, the ordered session list, every minute `BarRevision` it
may consider, the corporate actions known so far (`None` makes every row
UNKNOWN) and the one feed and price basis (`raw` for the minute bars). For
each watchlist row the engine finds the session that closes at the frozen
setup's expiry, derives its closed 30-minute intervals from that session's
UTC bounds (`sessions.closed_intervals`: 13 for a regular session, 7 for a
13:00 early close, none for a holiday; a `MarketSession` holiday and an absent
date both yield none, and the DST shift is inside the bounds) and aggregates
the minute revisions that were closed, `ok` and ready at the cutoff into
`DerivedBar`s (`aggregation.py`: first open, highest high, lowest low, last
close, summed volume, unquantized; a missing minute leaves the interval
unavailable, never a partial bar; `derive_session_bar` builds the same
session's daily bar for the consistency check against the shipped daily
rows). The state machine walks the bars in order with strict inequalities:
WAIT_ABOVE to ABOVE on a close above P + ε, ABOVE to LOST on a close below
P − ε, LOST to RECLAIMED on a close above P + ε with exactly one
`SignalEvent`; a close inside the band changes nothing; a close below the
invalidation boundary is INVALID `base_broken`; an unavailable interval
reached before a terminal state is a gap, INVALID `interval_missing`, only
once the session is complete, that is once its last interval is available
(#12; `missing` then names every unavailable start); a split known at the
cutoff that moves the frozen share
unit is INVALID `split_pending` (effective after the setup's session and on or
before the reclaim session) or `split_unresolved` (effective on or before `d`
but learned after the daily cutoff); every interval consumed without an event
is EXPIRED `session_ended`. Data not yet ready leaves the row UNKNOWN
`interval_pending` naming the unavailable interval starts, whatever the clock
says, because a bar that ended before the expiry can still become ready; a
minute that arrives after the session's last bar therefore turns
`interval_missing` into a later outcome, so #5 never persists that reason as
final; a session whose last interval never becomes available keeps its rows
pending. No bar exists for an interval whose end lies after the cutoff,
whatever a minute's `ready_at` claims, `make_bar_revision` refuses a value
with more than eight decimals or too wide to render, so the rendered close is
the compared close, and the engine reads the `raw` minute basis only. The
status is PASS for RECLAIMED, FAIL for INVALID and EXPIRED, UNKNOWN otherwise;
`intervals_available` counts the bars derived at the cutoff whatever stopped
the row, a split or an absent corporate-action source included.

A `SignalEvent` carries the setup identity (setup id, version, definition
hash, the daily cutoff, the expiry, pivot, epsilon), the observation (session
date, interval, `event_time` = the interval end, the bar's `ready_at`, the
close) and the lineage (feed, price basis, timeframe, the derived bar's
`source_hash` over its minute revision hashes, the closing minute's bar key
and content hash). `event_kind` is the `EventKind` vocabulary
(`reclaim_observed`). Its `idempotency_key` is the sha256 of the canonical
JSON of the identity fields only, so two runs with different run ids, and a
reprocessing after a corrected revision, yield the same key; the run id and
the setup-instance id are execution identity outside the canonical document.
`signal_event_document` refuses an event whose stored key its own identity
fields do not reproduce. The bar key text `instrument|feed|timeframe|start|
basis` is injective because an instrument id or feed containing `|` is
refused at the contract boundary.

`swing.calculation.result.canonical_result_document(EvaluationResult(snapshot,
reclaim))` is the single semantic document of a run under
`canonical-output-v1`: the #3 snapshot document unchanged under `snapshot`,
and a `reclaim` block (cutoff, session date, feed, basis, timeframe, one
evaluation per row with state, status, reason code, missing names, interval
counts, the consumed bars and the events) or `null` for a daily-only run;
`canonical_result_hash` is its sha256. Neither contains a run id, an instance
id or a clock time.

`swing.replay` replays an original run (design 02, run mode 1). A `RunRecord`
(`record.py`, document `run-record-v1`, read by `load_run_record`) holds the
#1 `CalculationRunManifest`, whose `as_of` is the run's whole information
boundary (the stage-6 cutoff when stage 6 ran), the execution metadata kept
apart (run id, clock times), the `RunConfiguration` whose canonical sha256 is
the manifest's `configuration_hash` (`snapshot_as_of`, the daily cutoff; the
feed; the benchmark; the sector proxies; the content hashes of the session
list and the corporate-action file; the stage-6 timeframe and price basis, or
`null` for a daily-only run), the dataset manifest's hashed fields inline and
the original `result_hash`; every recorded hash is recomputed on load and a
mismatch is a `RecordError`, as are a daily-only record whose `as_of` is not
its `snapshot_as_of`, a stage-6 configuration other than the 30-minute
timeframe on the `raw` basis, an `input_kind` outside the manifest
vocabulary (`contracts.DATASET_INPUT_KINDS`, since #12) and a file nested too
deeply to decode.
`replay_original_run(record, read_object=archive.read, setup=..., run=...)`
checks the run mode, the policy and contract versions, the setup hash and
that the run identity names the record's dataset manifest (else
`incompatible`, naming the mismatch), resolves every input, the session list
and the corporate-action file by content hash from the raw archive, one
object per (kind, ref, hash) so two revisions listed under one ref are both
parsed under their own hash (a missing, damaged or unparsable object is
`non_reproducible` naming every ref, nothing is substituted, and a correction
stored later is not in the record and cannot be selected), runs
`evaluate_daily` at `snapshot_as_of` and `evaluate_reclaim` at the manifest's
`as_of`, and reports `reproduced`, `diverged` or `unverified` (no recorded
hash) with the result and its hash; a contract violation while evaluating is
`non_reproducible`, never a crash. The current checkout's code revision, its
dirty flag and its lock hash, when the caller passes them, are compared and
reported beside the result, never inside the comparison; a dirty tree on
either side matches no revision. `resolve_recorded_inputs` and
`evaluate_recorded_inputs` are
the two halves #5's `swing demo` uses to produce the original run, so a
replay repeats the same calls; the demo must also store `sessions.csv` and
`corporate_actions.csv` in the raw archive. `comparison.compare_documents`
lists every difference of two canonical documents by path
(`reclaim.evaluations[0].events[0].close`) for `swing verify`; an empty tuple
means equal hashes. Nothing is stored and no command exists yet (#5); the
calendar versions stay with #7.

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
| `src/swing/ingestion/` | `market_data.py` (the `fixture-csv-v1` bar, instrument, corporate-action and session-list file grammar), `text.py` (claim schema plus code validation), `dataset.py` (manifest-driven ingestion); untrusted-input rules |
| `src/swing/calculation/` | Pure Python engine: separate raw/computed types, the #1 contract dataclasses and the #3 output contracts in `types.py`, `numeric.py` (`decimal-v1`) and `timebase.py` (`utc-v1`) policy modules, `contracts.py` validated constructors and canonical hashes, `features.py` (returns, SMA, ATR, median, width, accumulation), `series.py` (point-in-time revision selection, session alignment, windows), `setup.py` (typed setup definition and hash), `reasons.py` (stage, status, reason codes and reclaim states), `funnel.py` (universe, stages 1-5, ranking, frozen setup, canonical snapshot document), `sessions.py` (closed intervals from the session bounds), `aggregation.py` (minute to 30-minute and daily bars), `reclaim.py` (the stage-6 state machine, events and the idempotency key), `result.py` (the canonical result document and hash) |
| `src/swing/replay/` | `record.py` (the `run-record-v1` run record and its hashed configuration), `original.py` (resolve the retained inputs by hash, run the same engine, report the outcome), `comparison.py` (differences of two canonical documents by path) |
| `src/swing/reporting/` | Future report generation and the static placeholder that the legacy `make dev` serves on `http://127.0.0.1:8000/` |
| `src/swing/infrastructure/` | `settings.py` (environment-only `POSTGRES_*`), `database.py` (UTC-session psycopg connection and the write adapters), `migrations.py` (the runner), `archive.py` (the content-addressed raw archive), `setups.py` (schema-checked setup file loader) |
| `src/swing/cli.py` | The `swing` console entry point: `--help`, `db upgrade`, `ingest` |
| `src/swing/api/` | FastAPI application factory, liveness route and HTTP schemas |
| `web/` | React/TypeScript, Vite proxy, HTTP client and Playwright configuration; the `web/tests/` directory it expects is currently absent |
| `migrations/`, `schemas/`, `setups/`, `fixtures/demo/` | `0001_core.sql` to `0004_closed_bar_readiness.sql` and the runner rules; the extraction, dataset-manifest and setup-definition schemas; `base_reclaim_v1.json`, the single versioned setup; the synthetic demo dataset with its manifest and README |
| `tests/reference/`, `tests/typecheck/`, `scripts/` | Contract, manifest, settings, migration, storage, archive, grammar, claim, fixture, ingestion, CLI, setup-definition, daily-feature, daily-funnel, session, aggregation, reclaim and replay tests with hand-written expected values; static type boundary; the configuration check and the fixture generator |
| `compose.yaml`, `.env.example` | Local PostgreSQL and a secret-free configuration template |
| `docs/design/`, `docs/architecture-decisions.md`, `docs/worklog/` | English design set, dated decisions, one verification entry per session |
| `CLAUDE.md`, directory `CLAUDE.md` files, `.claude/` | Agent rules for the repository and within `src/swing/*/` and `web/`; `.claude/settings.json` permissions and the `work-issue` skill |

Claude Code sessions follow [CLAUDE.md](CLAUDE.md) and the `CLAUDE.md` of every
directory they touch; `/work-issue N` runs the issue protocol in
`.claude/skills/work-issue/SKILL.md`. No agent commits or pushes unless asked.
