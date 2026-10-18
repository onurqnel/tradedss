# Development

Setting up the repository, running the checks, and driving the local database,
the demo dataset and the two presentation servers. What the product does is in
the [design set](design/README.md); the decisions in force are in the
[current decisions](current-decisions.md), and the real verification runs in
the [worklog](worklog.md).

## Toolchain

CPython from `.python-version`, the uv that `[tool.uv] required-version` in
`pyproject.toml` pins, and a Node.js within `engines.node` of
`web/package.json`, with an npm that supports that Node.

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

`make install` includes the dev group, and the runtime needs none of it. In a
separate clone, after `uv sync --frozen --offline --no-dev`,
`uv run --no-dev --frozen --offline swing …` runs `db upgrade`, `demo`, `replay`
and `verify` without pytest, mypy or Ruff (the
[clean no-dev walkthrough of 2026-09-14](https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/worklog/2026-09-14-issue-6-acceptance-suite.md)).
Run that sync in a clone: in the working checkout it removes the dev tools from
`.venv` until the next `make install` or plain `uv run`, which syncs the default
groups, dev included.

`make check` runs Ruff, strict mypy, the configuration check, strict TypeScript,
Oxlint and Prettier. It is static only: no browser test, no database.

`make test` runs the `tests/reference/` suite with pytest, the
`postgres`-marked tests included;
[tests/reference/README.md](../tests/reference/README.md) describes what each
file covers. It is independent of `make check` and fails when a test fails or
when nothing is collected (pytest exit code 5).

`make web-build` writes `web/dist/`. All of `install`, `check` and `test` run in
[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) on push and pull
request, where no database service exists.

## What a passing run does not prove

Without `POSTGRES_*` in the environment the `postgres` tests are reported as
skipped with a reason, **which is not a pass**. `SWING_REQUIRE_DATABASE=1 make
test` turns that skip into a failure and is the form recorded in the worklog.

Every pytest run uses `--tb=short` (`addopts`): the long traceback printed the
connection parameters, password included, when a connection failed.

Passing tests pin the contracts, the schema, the engine and replay against
hand-computed values, the demo evaluation's result hash against the golden
master with or without a database, and, with a database, the demo, replay and
verify walkthrough; they do not prove the economic value of any rule. The
`decimal-v1` and `utc-v1` grammars and the hash rules are specified in the
[current decisions](current-decisions.md#contracts-decimal-v1-and-utc-v1), each hash's full field
set in the code that builds it, not here.

The golden master is a regression pin the engine itself produced. A new
literal is accepted only in its own change, apart from the code that moves it,
and only after the owner has reviewed the `compare_documents` difference
between the old and the new fixture document ([current decisions](current-decisions.md#replay-and-verify)).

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

`make db-upgrade`, `make test`, `make demo` and `make evening` (so each evening
of `make evenings`) source `.env` as a POSIX shell fragment inside their own
recipe: every name in it, a value there wins over the calling shell, and a value
with spaces or `$` needs quoting. No other target sees it and Python never opens
`.env`. To work outside those targets, export the names yourself with
`set -a; . ./.env; set +a`.

`swing db upgrade` holds one advisory lock for the run and checks the recorded
history against the checkout before applying anything: a version the checkout
lacks, a renamed file or a changed applied file is refused and nothing runs. It
then applies the pending files of `migrations/` and prints one
`NNNN name applied|skipped` line as soon as each is committed. An empty or
comment-only file, a file with transaction control, a `.SQL`-like suffix or a
non-UTF-8 file is refused at discovery, naming the file.

`swing --help` opens no connection. The exit codes of every subcommand are at
the end of [The demo, replay and verify](#the-demo-replay-and-verify).

The `postgres` tests create one throwaway `swing_test_<pid>_<n>` database per
test (one per module where the module's tests share one setup) on the configured
server and drop it afterwards. `docker compose down -v` deletes the local data.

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
`scripts/generate_demo_fixtures.py`. The `leader_reclaim` dataset (#42) is
described in [`fixtures/leader_reclaim/README.md`](../fixtures/leader_reclaim/README.md),
and its generator is `scripts/generate_leader_reclaim_fixtures.py`.

## Fetching real data

`scripts/fetch_alpaca.py` (#44) writes the evening scan's real data as a dataset
that `swing demo` loads unchanged: Alpaca's SIP daily bars on the three price
bases, its splits and cash dividends, and Cboe's VIX file. Only the owner runs
it. An agent writes and tests it offline, and the project settings deny it the
command.

The input directory holds the owner's files:

- `instruments.csv`, `identifier_history.csv`, `sector_membership.csv` and
  `index_membership.csv` in the fixture grammar, as under
  `fixtures/leader_reclaim/instruments/`. Each instrument but the volatility one
  needs exactly one symbol valid and known at the fetch.
- One `note.md` and its prepared `claim.json`, as under
  `fixtures/leader_reclaim/text/`. The note's revision and the claim's run take
  their instants from the claim's `published_at` and `received_at`, so a new
  note needs a new `source_revision_id` and `extraction_run_id`, neither a
  fixture's (`note-0001-r1`, `lr-note-0001-r1`, `xr-fixture-0001`, `xr-lr-0001`).
- `config.json`, whose ids are instruments of `instruments.csv`:
  `{"sectors": {"<sector>": "<proxy id>"}, "benchmark": "<id>", "index": "<QQQ's id>", "volatility": "<VIX's id>", "language": "en"}`.

Run it in a shell that never starts Claude Code, with the key pair of the
paper-only account set for that one command, so neither value enters the
shell history, an exported variable or `.env`:

```sh
read -rs APCA_API_KEY_ID; read -rs APCA_API_SECRET_KEY   # typed, never echoed
APCA_API_KEY_ID=$APCA_API_KEY_ID APCA_API_SECRET_KEY=$APCA_API_SECRET_KEY \
  uv run --frozen --offline python scripts/fetch_alpaca.py <input dir>
unset APCA_API_KEY_ID APCA_API_SECRET_KEY
```

The earliest useful run is 20:15 New York time: a session's daily bar is
final after the 20:00 extended close plus the free plan's 15-minute delay, and
an earlier run ends at the previous session. Cboe's file may gain that day's
VIX row later, and without it the market gate is UNKNOWN for every stock.

The fetch writes `.local/alpaca/<fetch instant>/`, a new `dataset_version` of
dataset `owner-evening` per run, under feed `owner-evening-v1`. Every response
is archived under `$SWING_RAW_DIR` (else `.local/raw`) and listed in the
dataset's `responses.csv` with its URL, sha256, `X-Request-ID` and receipt;
`fetch` also returns the hashes it archived, which a publish copies
([The evening-set store](#the-evening-set-store-and-supabase-storage)). It
prints the directory, `d`, the suggested cutoff, each absent instrument, the
absent sessions per basis and the next command, the evening scan (#56), with the
database up:

```sh
make evening        # make UV=… evening with a local uv
```

`make evening` runs `swing demo --setup setups/leader_reclaim_v1.json` on the
newest fetch under `FETCH_ROOT` (default `.local/alpaca`), or on the one
`EVENING=<fetch>/manifest.json` names, as the printed line does, and writes its
set to `$SWING_ARTIFACT_DIR/owner-evening/<fetch instant>` (else
`artifacts/owner-evening/…`), where the API lists it. With no fetch it stops
with a message (exit 2). A re-run on the same fetch replaces that evening's set;
the database keeps every run. A set the evening-set store published holds
`set.json` and is never replaced: `swing demo --output` refuses its directory.

Keep the fetches and the raw archive (`.local/alpaca`, `.local/raw`): when a
change makes the reader refuse older sets (a new record or report version) or
changes what a kept version holds (since #58 the funnel leaves out an instrument
the universe fails on its type), run `make evenings`, which makes every kept
fetch's evening again, oldest first, so
History shows past evenings as the current engine computes them. It needs the
database up, and each re-run stores a new run. It goes on past a failed evening
and then fails (make exits 2), with no fetch it stops as `make evening` does, and
it works only while the code still ingests an old fetch's dataset format.

Without minute data every watchlist row stays UNKNOWN `interval_pending` at
stage 6. A missing variable exits 2. Any other failure exits 1, names it and
writes no dataset: a refused key or subscription (Alpaca's 403), a redirect, a
malformed response, an empty corporate-action window. The conversions are
design 02's [provider notes](design/02-data-model.md#provider-notes-alpaca-and-cboe).

## The demo, replay and verify

With the database up and migrated (`make db-upgrade`), the walkthrough is:

```sh
make demo                                              # swing demo, .env sourced in the recipe
uv run --frozen --offline swing replay --run-manifest artifacts/demo/run.json \
  --output artifacts/replay --raw-dir .local/raw       # the raw root `make demo` printed
uv run --frozen --offline swing verify --left artifacts/demo --right artifacts/replay
make report-preview                                    # http://127.0.0.1:8000/report.html
```

`make demo` runs `swing demo --manifest fixtures/demo/manifest.json --output
artifacts/demo --raw-dir "${SWING_RAW_DIR:-.local/raw}"` and prints the run id
and result hash, the candidate and event counts (events recorded by this run and
already recorded), the raw archive and the artifact directory. `swing demo`
checks the output directory before it touches the database, reads the manifest
and the setup file, loads the session calendar (`--calendar`, default
`calendars/nyse-v1.json`, checked against `schemas/calendar.schema.json` and its
definition hash), checks the corporate actions against the hash the manifest
declares and stores both in the raw archive, then ingests the manifest
(idempotent), evaluates stages 1–6 through the same recorded-input path a replay
uses, stores the run in one transaction and then writes the artifact set. The run's sessions are the calendar's trading days over
the dataset's coverage, in New York time read from the locked `tzdata` package;
`run.json` records `calendar_version` and `tzdata_version` (the package's IANA
release, for example `2026c` for tzdata 2026.3). The daily and the stage-6
cutoff default to the manifest's `fixture.cutoff` block; `--snapshot-as-of` and
`--as-of` override them. The run configuration names the market gate's index and
volatility ids only when the fixture block's optional `market_instruments` names
them (#39); the demo's names none. A second run stores a second run but no second event:
the report names the run that recorded the event first.

The main setup runs on its own dataset (#42), with `.env` exported as in
[Loading the demo dataset](#loading-the-demo-dataset):

```sh
uv run --frozen --offline swing demo --setup setups/leader_reclaim_v1.json \
  --manifest fixtures/leader_reclaim/manifest.json --output artifacts/leader_reclaim
```

Its setup names the `gates` key, so the run is `canonical-output-v2` and its report
`report-v5`, and its fixture block names both market ids; replay and verify it as above,
with its own directories.

`swing replay` needs no database and no `.env`: its evidence is `run.json`, the
setup file and the raw archive, so pass the same `--raw-dir` as the demo. The
setup file is the `setup.json` beside the given `run.json`, the bytes the run
froze, unless `--setup` names another; without either the replay is refused,
naming the missing `setup.json`, and never falls back to `setups/`. A setup file
that is not the recorded one makes the replay `incompatible`, as does a record
naming another output contract than the loaded setup produces (v2 under a
`gates` key, else v1; #39). The replay re-derives the sessions from the calendar
the record pins by hash. It is `non_reproducible` when the archive lacks that
calendar (naming its hash) or when the retained calendar or the installed tzdata
release is not the recorded version (naming both values). The retained calendar
is read as the demo reads its file: strict UTF-8 JSON in which no object repeats
a key, so a copy with a byte-order mark or a second `holidays` key is
`non_reproducible` too. A `run-record-v1` or `run-record-v2` file, or a record
without the two versions, is refused before any replay, naming the file. It
writes its set in every status and exits 0 only for `reproduced`. `swing verify`
exits 0 when the two `result.json` documents are equal, printing the output
contract version they name and their hash (#39), and 1 otherwise, printing every
differing path with both values (at most 50, then a count) or the status and
problems of a side that has no result. `make demo` rewrites an older local set
that verify and replay refuse.

An output directory holds one set of one kind: a symlink, a file or a directory
holding anything else is refused before any database work, so `--output .` never
writes into the repository and a replay never overwrites the demo set it
replays. A set is written into a temporary directory beside the target and
swapped in whole. A refused or failed run leaves no new output directory behind:
it removes its temporary directory and every parent of `--output` it created.
Two things can stay. The raw archive keeps the objects a demo stored before it
failed; they are content addressed and are reused by the next run. And a
previous set moved aside as `.<name>.*.old` stays there when a failed swap
cannot move it back, in which case the error names where it lies, or when it
cannot be removed after a successful swap, in which case nothing reports it.

`make report-preview` (`REPORT_DIR`, default `artifacts/demo`; `REPORT_PORT`,
default 8000) serves one complete set on 127.0.0.1 only: every other path is
404, a symlinked member is never followed, and a directory that is not a
complete set gets the placeholder, which says "No report generated" and proves
nothing about the demo. The command names why `swing verify` would refuse the
directory, if it would.

### Artifact contract

These are the files the acceptance tests read (`test_cli_demo.py`,
`test_mvp_acceptance.py`).

| File | Set | Contract |
|---|---|---|
| `run.json` | demo | `run-record-v3`: `record_version`, `manifest` (the hashed run manifest with its `manifest_hash`, naming `calendar_version` and `tzdata_version`), `execution` (`calculation_run_id`, `started_at`, `finished_at`), `configuration` (with `calendar_hash`, the sha256 of the calendar file the run archived, `reclaim.completion_wait_seconds`, the 60 s completion wait, and `market_instruments` only when the run names a market id, #39), `dataset_manifest`, `result_hash`; every hash is recomputed on load ([current decisions](current-decisions.md#replay-and-verify)); a `run-record-v1` or `run-record-v2` file is refused by name |
| `result.json` | both | `canonical-output-v1` (`canonical-output-v2` under a setup's `gates` key, #36; the run manifest names the same version, #39) in canonical JSON bytes whose sha256 is the recorded result hash ([current decisions](current-decisions.md#replay-and-verify)); absent from a replay set without a result |
| `replay.json` | replay | `replay-v1`: `replay_version`; `status` (`reproduced`, `diverged`, `unverified`, `non_reproducible`, `incompatible`); `problems` (texts); `recorded` (`calculation_run_id`, `run_manifest_hash`, `result_hash`); `replay` (`calculation_run_id`, `started_at`, `finished_at`, `code_revision`, `code_revision_dirty`, `dependency_lock_hash`); `result_hash` (null without a result); `resolved_inputs` (int); `code_revision_matches` and `dependency_lock_matches` (bool or null); a result (a `result_hash` and a `result.json`) exactly when `status` is `reproduced`, `diverged` or `unverified`, a `reproduced` `result_hash` equals `recorded.result_hash`, a `diverged` one differs from a non-null `recorded.result_hash`, and an `unverified` replay has a null `recorded.result_hash` |
| `report.json` | both | `report-v2` (`run` names `calendar_hash`, `calendar_version` and `tzdata_version`; [current decisions](current-decisions.md#reporting-and-artifacts)): `report_version`; `kind` (`original`, `replay`); `banner`; `run`; `replay` (null for a demo); `outcome` (`kind` one of `candidates`, `valid_empty`, `insufficient_data`, `data_failure`, with `headline` and `notices`); `stage_counts`; `candidates`; `beyond_limit` (the instruments that cleared every stage but rank beyond the row limit, in engine order, each `instrument_id`, `reason_code` `rank_beyond_limit` and `reason_text`; empty when nothing was cut); `instruments`; `sectors`; `stage_6` (null without a stage-6 result, else rows with `final`, `finality` and their events); `source_note`. `run` holds the recorded run's identifiers, and its `setup.matches_record` is false when a replay was given a setup file that is not the recorded one, whose `status` then reads `not the recorded setup` with `approved_by` and `approved_at` null. Every row of `candidates`, `instruments`, `sectors` and `stage_6.rows` has a `provenance` object: the recorded run, manifest, setup, dataset, code, lock and configuration identifiers, both cutoffs, the raw inputs of its instrument (a sector row: its proxy), and `computed_by`, null in an original report and in a replay the replay's `calculation_run_id`, `code_revision`, `code_revision_dirty` and `dependency_lock_hash`. A run recorded as `canonical-output-v2` writes `report-v5` instead ([current decisions](current-decisions.md#reporting-and-artifacts); its sets written before #55 hold `report-v4`, the same without each leg's `status`, and those written before #54 `report-v3`, also without `funnel`), the same document plus keys: `funnel` (`steps`, each `step`, `reached`, `passed`, `failed` and `unknown`, none of them counting an instrument the universe fails on its type since #58, and `context`, the stages no step reads; null when a replay produced no result), `market` (the market gate the run's snapshot carries, #57: `statement`, null unless the snapshot carries no gate, which only a hand-built snapshot does; `index` and `volatility`, each `value`, `edge`, `reference`, `missing` and `status`, the engine's verdict of the leg, `pass`, `fail` or `unknown`, both null when the snapshot carries no gate; `reason_code` and `reason_text`, the gate's own; null when a replay produced no result; a set written before #57 read the values and the reason from a stage-5 row, so it serves no leg on an evening with no universe member, no reason on one with no leader, and a statement on a passing gate) and `missing` in each candidate's `ranking` (empty, or the names of a null `sector_relative_strength` or `base_width`), and only where they apply `context` (the context label) on the stage cells of stages 1, 3 and 4, on their `stage_counts` entries and on every sector row, `label` on stage 5's `pivot_distance` and on each v1 reference threshold, a candidate's `context` block (`label`; `values`, each `name`, `value`, `unit` and `missing`, the sector proxy's share with a `label`) and an event's `reference_levels` (`session_low_to_signal`, `previous_session_low`, `session_vwap_to_signal`, `missing`, `label`, `vwap_label`) |
| `report.html` | both | the same report as escaped static HTML: no script, link, image or external asset |
| `setup.json` | both | demo: the exact bytes of the setup file the run froze; replay: the exact bytes of the setup file the replay evaluated under, by default the demo set's own `setup.json` beside `run.json` (the bytes the run froze), else the `--setup` file |
| `set.json` | a published set only | `set-v1` (#59): canonical JSON of `kind` (`demo`, `replay`), `members` (each other member's name and sha256) and `set_version`, written by the evening-set store's publish; every reader of a complete set then refuses a member whose hash differs, naming it. `swing demo` and `swing replay` never write it, and their `--output` refuses a directory holding it |

`swing demo` and `swing replay` write their sets only through `commit_demo_set`
and `commit_replay_set` (#49), which render `run.json` or `replay.json` and both
report files from typed parts and refuse, before anything is written, a run
record that names no result hash, a `result.json` given for a record that names
no result or missing for one that names a result, a `result.json` that does not
hash to the recorded result hash, and a `replay.json` whose status and result
hash break the `replay-v1` rule `read_side` enforces.

`swing verify` reads each side through `read_side`, which refuses a status and
result combination the `replay-v1` row does not allow, a `result.json` that is
not canonical or does not hash to the recorded value, a `result.json` beside a
record that names none, and a text in `run.json`, `replay.json` or
`result.json` that is not valid Unicode (a lone surrogate escape), each as an
error naming the file.

Exit codes of every `swing` subcommand: `db upgrade` and `ingest` 0 when done;
`demo` 0 when the run is stored and its set written; `replay` 0 only for
`reproduced`; `verify` 0 for equal results; 2 for a usage error (argparse
prints the usage and the error) or a missing or malformed `POSTGRES_*` setting,
whose message names the variable, never a value; 1 for every other outcome or
error, an error printed as one `swing: …` line. None of them prints a
traceback.

## The API and the web app

Run both in one terminal from the repository root, or each in its own:

```sh
make app       # both at once: make -j2 api-dev web-dev
make api-dev   # http://127.0.0.1:8001/api/evenings, /api/health, /api/docs
make web-dev   # http://127.0.0.1:5173/
```

Both listen on loopback only and are not production servers; stop them with
Ctrl-C. Swagger UI on `/api/docs` loads its assets from a CDN. If a port is
taken, use `make API_PORT=8002 api-dev` and
`make API_PORT=8002 WEB_PORT=5174 web-dev` (or `… app`); Vite does not move to
another port on its own.

The API serves the evening artifact sets read only (#52). Its root is
`$SWING_ARTIFACT_DIR/owner-evening`, else `artifacts/owner-evening` under the
directory the API starts in, where `make evening` writes one set per fetch
([Fetching real data](#fetching-real-data)), so `make api-dev` from the
repository root reads the owner's evenings:

- `GET /api/evenings` lists every real subdirectory of the root whose name does
  not start with a dot, newest first by name; a file or a symlink is no set. A
  set the preview would serve (every member a regular file, and
  `check_complete_set` accepting its bytes: the record and the result as
  `read_side` checks them, every member of its kind, and `set.json`'s binding
  when it holds one) comes with its report's `run`
  (`calculation_run_id`, the daily cutoff `snapshot_as_of`, the stage-6 cutoff
  `as_of`), `outcome` (`kind`, `headline`), `stage_6.session_date` and its
  number of candidate rows; any other entry is `refused` with the reason, the
  root's path cut to the set's name.
- `GET /api/evenings/{id}` returns that set's `report.json` bytes unchanged. A
  name the listing does not show is 404, a refused set 409 with the reason in
  `detail`. A set `swing demo` wrote binds no report.json to its record, so a
  report.json without the run, outcome, stage-6 or candidate fields is refused on
  its own.

The listing keeps each set's entry until the set changes on disk: the name,
mode, inode, size, mtime or ctime of its directory or of a member, as lstat sees
them, which a `make evening` re-run always changes, and so does a set moved
aside and back (#56). So only the first listing after an API start reads and
checks every set, about 39 ms a real one, and at about 250 sets it outlasts the
page's 10-second limit once; the retry is fast. React sends relative `/api`
requests through the Vite proxy and validates each response with Zod. The page
is in Turkish, its landing hero in English, and has four views behind hash
addresses, so the back button works:

- `#/`, and any address not below: the landing hero (`web/src/landing.tsx`),
  its bold title "Trade Decision Support System" right on the guide line a fifth
  of the way down, a headline and a closing line, their words rising in one by
  one over the Aurora while guide lines draw in and dots pulse and drift; a
  click leaves a dot that pulses once, and under reduced motion nothing moves;
  under the menu; below it a page on the page's own Aurora, as behind
  the hero, with the hero's guide lines and dots drawing in once it is half in
  view, "Let's get started" rising and sinking, then the scripted onboarding
  chat (`web/src/chat.tsx`), its conversation scrolling inside the page;
- `#/evening` the newest evening and `#/evening/<id>` any one, its sections showing
  no heading (each keeps its name, such as "Piyasa kapısı" or "Stocks", as its
  `aria-label`) and no evening information (the row's Kaynaklar keeps the
  cutoffs and the run, data and setup references), in this order: the market
  gate's verdict, each leg's own verdict as a large sentence, the index
  first (green when it holds, red when not, amber when unknown; a report-v4
  or older shows the gate's reason label instead), and its two legs (each
  value, the condition it must meet and its reference),
  the stage funnel and the candidates (shown only when there are any; with
  none, "Geçen Hisse Olmadı" large and red under the sankey) in one card, then the "Stocks" table of every stock (a row the universe excludes on type,
  `universe_instrument_type_excluded`, is left out: a sector fund, the benchmark, the market's
  index or volatility, an input of the scan that the funnel does not count either and whose row
  page stays), a "Stock" column and one per
  stage named alone (Geçti green, Kaldı red, Bilinmiyor amber, every context stage grey, a context stage reading
  Olumlu with a faint green edge, Olumsuz with a faint red one or Bilinmiyor with a faint amber one, there and on the row's
  page, an amber Ulaşmadı where the row holds no cell for a stage it never reached),
  which a phone scrolls sideways and whose rows slide in unless the system
  asks for reduced motion, again on every page and size, staggered over 500 ms
  whatever the size; it shows 10, 20, 50 or 100 rows a
  page (20 by default, chosen in a Select above the table, a Stock search beside it keeping the
  rows whose ticker holds the text, from the first page) with the page's first and last
  instrument as its range,
  and keeps the page in a query (`#/evening?sayfa=2&satir=50`,
  `#/evening/<id>?sayfa=…`), so the back button and a reload return to it;
- `#/evening/<id>/row/<instrument>`: one row's stages with their values,
  thresholds and reasons, its setup levels when it is a candidate, its run,
  data and setup references with its raw inputs, and its stage-6 row with every
  event field, the stored one included;
- `#/history`: every evening, newest first, with its watched session, daily
  cutoff, outcome and candidate count.

The menu (Tailwind Plus's Studio navbar, `src/menu.tsx`) sits at the top of
every view: a glass strip over the page's sheet, the logo and a toggle floating
on it. The toggle pulls the sheet down to show a glass panel with Results,
Stocks, History and a placeholder Watchlist; the logo goes home, to the landing
hero, and a link closes the menu at once. Nothing else sits above the content:
the evening view has no heading at all, and there is no title or connection
badge. The evening view ends with an empty glass footer.

A code (outcome, stage, status, reason, stage-6 state, event, finality, edge,
unit) shows a fixed Turkish label from `web/src/labels.ts` and, where the report
holds one, the report's English sentence beside it as "Rapor metni"; a value is
the report's text, never reformatted. The report holds no `d`, so the views show
the watched session (`stage_6.session_date`, the session after `d`, "bilinmiyor"
when the session list ends at the cutoff) and the daily cutoff. Loading, a
failed request (an HTTP error, a response Zod refuses, or the 10-second timeout
of the data requests), no evening set yet, an unknown evening and a refused set
are distinct screens, each failure with its own retry. The page does not call
`/api/health`; its `status=ok`, `scope=api`, `mode=scaffold` means only that the
HTTP service is running, not that PostgreSQL, ingestion or calculation is ready.

The page is styled with Tailwind CSS v4 (`@tailwindcss/vite`; the entry and the
theme tokens are in `web/src/styles.css`) and the shadcn/ui primitives in
`web/src/components/ui/` (`web/components.json`, style `radix-nova`); dark mode
follows the system setting. A new component or package enters only by the rules
in [`web/CLAUDE.md`](../web/CLAUDE.md). `make web-check` fails on any
`dangerouslySetInnerHTML` (Oxlint's `react/no-danger`).

`make dev` serves the static placeholder of `src/swing/reporting/static/` on
loopback and proves nothing about the application.

## The evening-set store and Supabase Storage

`swing.infrastructure.evenings` holds the evening-set store (#59): a store lists
its sets newest first with a change token, reads a set's members as bytes and
publishes a set under a name no set holds. A publish checks the set as every
reader does (`check_complete_set`), adds its `set.json` (the
[artifact contract](#artifact-contract)) and refuses an incomplete set or a name
that holds a set, so a published set is never replaced. Two adapters pass one
contract suite (`tests/reference/test_evening_store.py`):

- `LocalEvenings(root)`, the evening root the API serves, its token the set's
  lstat signature; a publish writes the set beside the root under a dot name and
  renames it into place.
- `SupabaseEvenings(SupabaseStorage(url, publishable_key, token))` in
  `swing.infrastructure.supabase`, the bucket `evenings`: `sets/<name>/<member>`
  and the manifest `manifests/<name>.json`, uploaded last, its object id the
  token; a set without its manifest is an unfinished publish and is not listed.
  A read takes the manifest and every object under `sets/<name>/`, and the
  reader judges them, so a manifest that is no manifest is refused by name.

`publish_run(storage, dataset=…, archive=…, stored=…)` copies a run's evidence to
the bucket `raw`: each object the run stored (the fetch's returned hashes and
`DemoResult.stored`, never a walk of the archive) as `raw/<hh>/<sha256>`, then
the dataset directory under `datasets/<dataset_version>/`, its manifest.json
last. A second publish of the same run stores nothing new, and a name holding
other bytes stops it.

The adapter talks to Storage's REST API through the standard library: the
fetch's three-handler opener (no redirect, no proxy), only
`https://<ref>.supabase.co`, the publishable key as `apikey` and the job user's
access token as `Bearer`, both unredirected. Every object is gzip (level 9,
mtime 0) under its name plus `.gz`, typed `application/gzip`, and is gunzipped on
read; every hash names the plain bytes. Storage refuses a second upload to a
name (HTTP 400, code `KeyAlreadyExists`, race-free), and the adapter then counts
an object holding equal bytes as already there and refuses any other. An error
names the operation, the object, the HTTP status and Storage's short code; it
never repeats a server's text, never holds the key or the token, and chains no
cause. The tests answer every request from a hand-written fake of the API, as
Storage's server code (tag v1.83.5) answers: no socket, no account, no real key.

The job's credential (the owner's round of 2026-10-18; the deploy is #51's) is a
dedicated Supabase Auth user beside the two login accounts, its email and
password Secrets of the job project; the runner signs in
(`POST /auth/v1/token?grant_type=password`, a one-hour token). Both buckets stay
private. The policies on `storage.objects`, unverified until #51's spike applies
them:

```sql
create policy "job adds objects" on storage.objects for insert to authenticated
  with check (bucket_id in ('evenings', 'raw') and (select auth.uid()) = '<job user id>');
create policy "job reads objects" on storage.objects for select to authenticated
  using (bucket_id in ('evenings', 'raw') and (select auth.uid()) = '<job user id>');
```

No policy grants UPDATE or DELETE, so the server itself refuses an overwrite (an
upsert needs SELECT, INSERT and UPDATE) and a delete; the viewers' read of
`evenings` comes with #60. The secret key bypasses every policy and is never the
job's.

## Browser tests

Before Playwright starts the API, `scripts/make_evening_test_sets.py` writes
four synthetic evening sets from `fixtures/leader_reclaim`, with no database,
under the ignored `artifacts/web-test/owner-evening`, and the API reads them
through `SWING_ARTIFACT_DIR=artifacts/web-test`: `4-candidates` (LR-1 and LR-3),
`3-market-closed` (MKT-IDX closing below its EMA50: a valid empty result),
`2-data-shortage` (the daily cutoff one second before MKT-VOL's bar is ready)
and `1-refused` (a `result.json` that no longer hashes to its record). The
script refuses a directory holding anything else, so it never writes beside the
owner's sets. Each scenario runs on the `desktop` and the `mobile` (375×812)
project.

[`web/tests/evenings.spec.ts`](../web/tests/evenings.spec.ts) holds twenty-one
scenarios, ten on the README's hand values: the newest evening's list, its six stocks
without the four etf rows, with no
title, badge or heading above it, the two green leg sentences as the market
gate's verdict (#55), and its gate funnel from those six stocks (#58), the sankey's node labels
on the desktop project, none on the mobile one (#54); LR-1's detail with its
event and reference levels, and the way back; LR-3's expiry, LR-X's universe
failure and an unknown row; the past evenings in order, with the market-closed
evening opened from them, its red index sentence and green VIX sentence as the verdict, its closed gate in the funnel and the sankey ending in
"Elenen 2" with no Kurulum node, no candidate section and the red "Geçen Hisse Olmadı"; the data shortage, the green index sentence and the amber unknown VIX sentence, its unknown gate in the
funnel and the leaders' Kurulum Bilinmiyor beside LR-X's Ulaşmadı in the same amber; the refused set and an unknown evening; an empty listing; a listing
held, then failing, then retried; a report held, then not a report, then
retried; a stored event and a null watched session written into the served
report, which no database-free set holds. The eleventh opens the menu: the
sheet's 40 px corners, the Aurora as its ground and the glass footer, a layout
animation on a click, the focus moving to the panel's toggle and back, no Tab
stop in the hidden header or the closed panel, the keyboard, and under reduced
motion no frame between closed and open (counted in the page). The twelfth doubles the newest report's instruments (each copy
named with "-B") so ten rows a page make two pages, then checks the range, the
arrows, the page in the address through a row and back and a reload, and a size
off the list. The thirteenth, on the same doubled report (six stocks leave too short a page to
scroll Stocks to the top): the menu's Results and Stocks open the newest
evening's results card at its market gate and instrument table, from the newest evening's top,
from another view and again from the top, each closing the menu with no frame between open and
closed, and the logo goes back to the hero, under the same menu, closed. The
fourteenth: a price drops only the zeros past
its cents, never a digit, and reads "eksik" where the report lists it missing. The fifteenth routes the newest set's report into its
report-v3 form, which keeps the stage list (#54). The sixteenth keeps, from a
Stock search, the rows whose ticker holds the text, from the first page; the
seventeenth opens a stock's detail from a click anywhere on its row. The
eighteenth serves the newest set's VIX leg as "fail" beside its own 15.50 under
17 and reads the VIX leg's "kapanmıyor" sentence in Kaldı's red, so the page
shows the served verdict and compares nothing; the nineteenth routes the
report into its report-v4 form, the passing gate's statement included, which
shows the reason label and no leg sentence (#55). The twentieth serves the
market-closed set with its market reason hidden, as a set written before #57
serves an evening with no leader, and reads the same red index sentence beside
the green VIX sentence, with no "not recorded" label (#55's review). The
twenty-first serves the market-closed set as an evening with no universe member,
every row stopped at a failed universe and the funnel passing none, and reads
the gate's two sentences and its values as on any evening, with no "Kaydedilmedi"
(#57).

[`web/tests/rules.spec.ts`](../web/tests/rules.spec.ts) holds two scenarios on
the evening pipeline (`web/src/rules.tsx`): it opens the evening views right
below the menu, with its six cards in order, the context step's card dashed,
no next-session row, legend or setup line, and in `data-rules` the setup and
definition hash of the one `leader_reclaim` file in `setups/`, and shows on no
other view; every rules panel is closed on load and
opens by a click, Enter or Space, with its check ids in order, 3a to 3c for
step 3, and the screen check passes with every panel open.

[`web/tests/landing.spec.ts`](../web/tests/landing.spec.ts) holds four
scenarios on the landing hero and five on its chat. The hero's: the app opens on it, its bold title ending on
the guide line a fifth of the way down, English with English capitals
("DECISION" under the page's Turkish `lang`), with no evening pipeline,
results, under the menu, which opens there to the same links, and the menu's
logo from another view and an unknown address lead back to it, and the
headline's last row holds "Unknown stays unknown." alone; the headline's words
rise in reading order from 1.6 s, nothing follows the pointer, and a click
leaves one dot that goes; the one page below, its decoration hidden from the
accessibility tree, with the hero's six lines, five dots and eight marks, paused
while it is a quarter in and running once it fills the window, without a
background of its own and in the hero's line colour on a light and a dark
screen, says "Let's get started" and starts the chat once that is gone; under
reduced motion nothing in the hero, the page or the chat animates and a click
leaves no dot. The chat's: it greets in English with two questions and the way
to the newest evening; its opening ends just above the upper guide line and its
suggestions stand over a narrower question box centred where the middle lines
cross; a suggestion asks its question and brings the next ones, the keyboard
carries on and the window never moves; it writes in the hero title's type,
semibold only in the suggestions and the box; a typed question finds its
answer by keyword, and one it cannot place gets the honest unknown.

Every state a test waits for is checked by `web/tests/screen.ts` for no
horizontal overflow (`scrollWidth <= clientWidth`) and no element whose content
is wider than its box (a card clips what overflows it; a box that scrolls
sideways, `overflow-x` `auto` or `scroll`, is not cut, and an SVG element, which
has no CSS box of its own, is left out, #54), for no request or
WebSocket so far to a host other than `127.0.0.1`, such as an external font,
stylesheet or image, and for every word of `#root`'s text that holds a digit
being a whole word or number of the served data, the bodies of the evening
responses the page received: the page shows no price, count or time of its own
(#52; the scaffold asserted no digit at all). The exceptions are the size the
instrument table's page-size select shows (`[data-page-size]`; its open list is drawn
outside `#root`) and each digit
word of the evening pipeline's rules text (`[data-rules]`), read together with
the page's text and excused once, so the same number anywhere else still fails.

Install Chromium once with
`npm --prefix web exec -- playwright install chromium`, then run `make web-test`.
Playwright starts the API with the `.venv` Python on port 18001 and Vite on
15173, stops both afterwards and never reuses a running server, so both ports
must be free (`API_PORT` and `WEB_PORT` affect only the development commands).
A pass ends with `36 passed` and exit 0. `Error: No tests found`, a skipped or
a missing test is a failure. Output goes to `web/test-results/`. Presentation
tests do not verify the engine.

## Compose and tool overrides

`make compose-check` validates the database configuration with a non-secret test
value and starts no container. Run it after any Compose edit.

`UV`, `NPM` and `COMPOSE` override the tool locations. With no `uv` on PATH,
make uses `.tools/bootstrap/bin/uv` on its own, so a bare `make app` or
`make check` works in this workspace; `UV=` is for another location. Example
with this workspace's temporary tools in the ignored `.tools/` directory (use a
normal installation on a fresh checkout):

```sh
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check
make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check  # no plugin
```
