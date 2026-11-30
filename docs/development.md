# Development

Setting up, checking and running the project locally. Decisions in force:
[current decisions](current-decisions.md).

## Toolchain

CPython from `.python-version`, the uv that `[tool.uv] required-version` in `pyproject.toml` pins,
and a Node.js within `engines.node` of `web/package.json`.

```sh
make install     # frozen uv sync (dev group included) + npm ci in web/
make check       # Ruff, strict mypy, config check, strict TypeScript, Oxlint, Prettier; static only
make test        # pytest over tests/reference/, postgres-marked tests included
make web-build   # writes web/dist/
```

`make test` fails when nothing is collected (pytest exit 5). Without `POSTGRES_*` the `postgres`
tests skip, which is not a pass: `SWING_REQUIRE_DATABASE=1 make test` makes a skip a failure. The
runtime needs no dev tool: in a separate clone, `uv sync --frozen --offline --no-dev` then
`uv run --no-dev --frozen --offline swing …`.

## Local database

Copy `.env.example` to the ignored `.env`, set a private `POSTGRES_PASSWORD` and, when port 5432 is
taken, a free `POSTGRES_PORT` (for example `55432`).

```sh
docker compose up -d db          # PostgreSQL 17 on 127.0.0.1:$POSTGRES_PORT
make db-upgrade                  # swing db upgrade
SWING_REQUIRE_DATABASE=1 make test
```

Only `make db-upgrade`, `make test`, `make demo` and `make evening` source `.env`, inside their own
recipe (a value there wins over the shell). Elsewhere export it yourself:
`set -a; . ./.env; set +a`. Python never opens `.env`. `make LOAD_ENV=: test` runs the suite
without `.env`, as CI does.

`swing db upgrade` refuses a version the checkout lacks, a renamed or a changed applied file before
anything runs, then prints `NNNN name applied|skipped` per file. Each `postgres` test uses a
throwaway `swing_test_<pid>_<n>` database. `docker compose down -v` deletes the local data. If the
Docker default runtime is unusable, put a `runtime:` override in an ignored `compose.local.yaml` and
run `docker compose -f compose.yaml -f compose.local.yaml up -d db`.

## Loading the demo dataset

```sh
set -a; . ./.env; set +a
uv run --frozen --offline swing ingest --manifest fixtures/demo/manifest.json --raw-dir .local/raw
```

`swing ingest` validates everything before the first write, stores each file under its sha256 in the
raw archive (`--raw-dir`, else `$SWING_RAW_DIR`, else `.local/raw`) and loads each input in one
transaction. A second run of identical bytes inserts nothing; a file at fault is rejected whole and
the run exits 1. The datasets are described in
[`fixtures/demo/README.md`](../fixtures/demo/README.md),
[`fixtures/leader_reclaim/README.md`](../fixtures/leader_reclaim/README.md) and
[`fixtures/momentum_breakout/README.md`](../fixtures/momentum_breakout/README.md); their generators
are `scripts/generate_demo_fixtures.py`, `scripts/generate_leader_reclaim_fixtures.py` and
`scripts/generate_momentum_breakout_fixtures.py`.

## Fetching real data

`scripts/fetch_alpaca.py` writes the evening scan's real data as a dataset `swing demo` loads
unchanged: Alpaca's SIP daily bars on the three price bases, its splits and cash dividends, and
Cboe's VIX file. Only the owner runs it, or the evening job on Vercel
([Deploying the evening job](deployment.md)).

The input directory holds:

- `instruments.csv`, `identifier_history.csv`, `sector_membership.csv` and `index_membership.csv` in
  the fixture grammar (as under `fixtures/leader_reclaim/instruments/`); each instrument but the
  volatility one needs exactly one symbol valid and known at the fetch.
- One `note.md` and its `claim.json` (as under `fixtures/leader_reclaim/text/`); a new note needs a
  new `source_revision_id` and `extraction_run_id`.
- `config.json`:
  `{"sectors": {"<sector>": "<proxy id>"}, "benchmark": "<id>", "index": "<QQQ's id>", "volatility": "<VIX's id>", "language": "en"}`.

Run it in a shell that never starts Claude Code, with the paper-only key pair set for that one
command, never in the history, an exported variable or `.env`:

```sh
read -rs APCA_API_KEY_ID; read -rs APCA_API_SECRET_KEY   # typed, never echoed
APCA_API_KEY_ID=$APCA_API_KEY_ID APCA_API_SECRET_KEY=$APCA_API_SECRET_KEY \
  uv run --frozen --offline python scripts/fetch_alpaca.py <input dir>
unset APCA_API_KEY_ID APCA_API_SECRET_KEY
```

Fetch a session's evening from its 20:15 New York time, before the next session's close
([the window](current-decisions.md#stage-6-sessions-and-calendar)). The fetch writes
`.local/alpaca/<fetch instant>/` (dataset `owner-evening`, feed `owner-evening-v1`), archives every
response under `$SWING_RAW_DIR` and lists it in `responses.csv`; both default paths are under the
current directory, so run it from the repository root, where `make evening` looks. A missing key
variable, or a key value holding whitespace or a control character, exits 2; any other failure
exits 1 and writes no dataset. A fetch killed while it archives leaves its dataset with responses
unarchived: delete that directory and fetch again. The conversions are design 02's
[provider notes](design/02-data-model.md#provider-notes-alpaca-and-cboe).

```sh
make evening     # swing demo of leader_reclaim_v1 on the newest fetch (or EVENING=<fetch>/manifest.json)
make evenings    # every kept fetch's evening again, oldest first, after a format change
```

`make evening` writes to `$SWING_ARTIFACT_DIR/owner-evening/<fetch instant>` (else
`artifacts/owner-evening/…`), where the API lists it. Keep `.local/alpaca` and `.local/raw` so
`make evenings` can rebuild History. Both need the database up.

## The demo, replay and verify

```sh
make demo                                              # swing demo on fixtures/demo
uv run --frozen --offline swing replay --run-manifest artifacts/demo/run.json \
  --output artifacts/replay --raw-dir .local/raw
uv run --frozen --offline swing verify --left artifacts/demo --right artifacts/replay
make report-preview                                    # http://127.0.0.1:8000/report.html
```

The main setup and `momentum_breakout` each run on their own dataset:

```sh
uv run --frozen --offline swing demo --setup setups/leader_reclaim_v1.json \
  --manifest fixtures/leader_reclaim/manifest.json --output artifacts/leader_reclaim
uv run --frozen --offline swing demo --setup setups/momentum_breakout_v1.json \
  --manifest fixtures/momentum_breakout/manifest.json --output artifacts/momentum_breakout
```

`swing demo` checks the output directory first, loads the session calendar (`--calendar`, default
`calendars/nyse-v1.json`), ingests, evaluates stages 1–6, stores the run and writes the set; the
cutoffs default to the manifest's `fixture.cutoff` block (`--snapshot-as-of`, `--as-of` override
them). A `canonical-output-v3` setup has no stage 6: its run evaluates stages 1–5 daily-only and
refuses `--as-of`.
`swing replay` writes its set in every status. `make report-preview`
(`REPORT_DIR`, default `artifacts/demo`; `REPORT_PORT`, default 8000) serves one complete set on
127.0.0.1 only.

Exit codes: `db upgrade`, `ingest` and `demo` 0 when done; `replay` 0 only for `reproduced`;
`verify` 0 for equal results; `measure` 0 when it wrote its set; `track verify` 0 for an intact
chain, 1 for a broken one or `no entries`; 2 for a usage error or a missing
or malformed `POSTGRES_*` setting (named, never its value); 1 for anything else, printed as one
`swing: …` line, never a traceback.

### Artifact contract

| File | Set | Contract |
|---|---|---|
| `run.json` | demo | `run-record-v3`: `record_version`, `manifest` (with `manifest_hash`, `calendar_version`, `tzdata_version`), `execution`, `configuration` (`calendar_hash`, `reclaim.completion_wait_seconds`, `market_instruments` when set), `dataset_manifest`, `result_hash`; every hash recomputed on load |
| `result.json` | both | `canonical-output-v1` (`-v2` under the `gates` `leader_and_market`, `-v3` under `move_and_base`) in canonical JSON bytes hashing to the recorded result hash; absent from a replay without a result |
| `replay.json` | replay | `replay-v1`: `replay_version`, `status`, `problems`, `recorded`, `replay`, `result_hash`, `resolved_inputs`, `code_revision_matches`, `dependency_lock_matches`; a result exactly when `status` is `reproduced`, `diverged` or `unverified` |
| `report.json` | both | `report-v2`: `report_version`, `kind`, `banner`, `run`, `replay`, `outcome`, `stage_counts`, `candidates`, `beyond_limit`, `instruments`, `sectors`, `stage_6`, `source_note`, every row with its `provenance`. A `canonical-output-v2` run writes `report-v5`: the same plus `funnel`, `market` (`statement`; `index` and `volatility` with `value`, `edge`, `reference`, `missing`, `status`; `reason_code`, `reason_text`), `ranking.missing`, `context` labels and blocks, and events' `reference_levels`. Its `funnel.steps[0]` leaves out the instruments the universe fails on their type, which `stage_counts` counts. A `canonical-output-v3` run writes `report-v6`: `report-v2`'s keys plus `funnel` and `gain_ranks` (`window`, `ranked`, `unknown`, `ranks`), each candidate's `ranking` its `ranking_return` and its `setup` no level. Older sets hold `report-v4` (no leg `status`) or `report-v3` (no `funnel`) |
| `report.html` | both | the same report as escaped static HTML: no script, link, image or external asset |
| `setup.json` | both | the exact bytes of the setup file the run froze or the replay evaluated |
| `set.json` | published set | `set-v1`: `kind`, `members` (each other member's name and sha256), `set_version`; written by the evening-set store's publish, never by `swing demo` or `swing replay`, whose `--output` refuses a directory holding it |
| `forward.json` | measure | `forward-measure-v1`: `measure_contract`, `dataset_manifest_hash`, `dataset_as_of` (the cutoff the bars were selected at), `cutoff_session`, `calendar_hash` (the calendar file's sha256), `rule`, `runs` (`result_hash`, `session_date`), `rows` (one per watchlist row and horizon), `statistics` (per horizon and control, with its `series`), `verdict`, `bound`; canonical JSON, so the same inputs write the same bytes |
| `forward.csv` | measure | one line per row and horizon: the `rows` fields but `result_hash`, an unknown value an empty field |

## Forward returns

```sh
uv run --frozen --offline swing measure --runs artifacts/owner-evening \
  --manifest .local/alpaca/<newest fetch>/manifest.json --output artifacts/forward
```

`--runs` names a directory of original run sets, one per evening; `--manifest` a later fetch, whose
total-return bars carry the windows after each run's `d`. It prints each horizon against each
control (known, pending and unknown rows, sessions, mean excess) and the verdict, `insufficient`,
`no_evidence` or `evidence_of_edge`, with its bound
([rule and what a real measurement records](current-decisions.md#forward-measurement)).

## The track record

```sh
uv run --frozen --offline swing track verify --setup-id momentum_breakout --dir <entries>
```

`--dir` reads each `*.json` and `*.json.gz` (a `track` object as the dashboard downloads it)
directly in the directory, and each time stamp token beside one, `*.tst` and `*.tst.gz`;
`--database` reads the tables through `POSTGRES_*` instead. An intact chain prints, for each entry
with a token, `<setup> <d> <version>: time stamp <UTC time>, imprint matches`, then one line,
`<setup>: entries=… first=… last=… gaps=… signals=…`, each signal's last stated outcome
(`not_triggered`, `open`, `closed`, `pending`, `unknown`; `unstated` before any), `stamped=…` and
`unstamped=…`, `gaps` the calendar's sessions between the first and the last entry that hold none.
Otherwise it prints the first failing entry or file
([rules](current-decisions.md#storage-settings-and-migrations)). `build_entry` makes an entry from
a stored result; `DatabaseTrack(connection)` and `BucketTrack(SupabaseStorage(…))` store one
(`put`) and its token (`put_time_stamp`, the token from `request_time_stamp`) and list a setup's
(`entries`, `time_stamps`).

A token's signature is the owner's check, `openssl` against FreeTSA's two committed certificates,
the entry and its token gunzipped side by side; it prints `Verification: OK` and exits 0:

```sh
openssl ts -verify -data <entries>/<d>.<version>.json -in <entries>/<d>.<version>.tst -token_in -CAfile certs/freetsa-cacert.crt -untrusted certs/freetsa-tsa.crt
```

The certificates are FreeTSA's `https://freetsa.org/files/cacert.pem` (its root, until
2041-03-07) and `https://freetsa.org/files/tsa.crt` (its signer, until 2040-02-02);
`openssl x509 -in <file> -noout -fingerprint -sha256` prints for each:

- `certs/freetsa-cacert.crt`:
  `A6:37:9E:7C:EC:C0:5F:AA:3C:BF:07:60:13:D7:45:E3:27:BB:BA:A3:8C:0B:9A:F2:24:69:D4:70:1D:18:AA:BC`
- `certs/freetsa-tsa.crt`:
  `32:E8:41:A9:5C:C1:16:41:01:FF:DE:41:29:8E:F2:FC:75:C1:C4:37:2E:F0:95:E8:8A:6B:BD:47:DF:B1:91:FC`

[`fixtures/time_stamp/README.md`](../fixtures/time_stamp/README.md) holds the same check on the
tests' token, issued by a throwaway authority.

## The API and the web app

```sh
make app       # both at once: make -j2 api-dev web-dev
make api-dev   # http://127.0.0.1:8001/api/evenings, /api/health, /api/docs
make web-dev   # http://127.0.0.1:5173/
```

Both listen on loopback only and are not production servers. Other ports:
`make API_PORT=8002 WEB_PORT=5174 app`. The API serves `$SWING_ARTIFACT_DIR/owner-evening` (else
`artifacts/owner-evening` under its start directory) read only:

- `GET /api/evenings`: a page of sets, newest first; `?before=<id>` asks the page older than that
  set.
- `GET /api/evenings/newest`: the newest set's name.
- `GET /api/evenings/{id}`: that set's `report.json`; 404 for an unknown name, 409 for a refused
  set.

The answers are in the [HTTP API decisions](current-decisions.md#http-api).

Web routes: `#/` the landing (any unknown address too), `#/evening` the newest evening,
`#/evening/<id>`, `#/evening/<id>/row/<instrument>`, `#/history`, `#/about`, `#/terms`, `#/login`; a
production build asks the production API (`swing.api.production`, not this one), whose evening
routes need a sign-in ([public site](current-decisions.md#web-app)). A new component or package
enters only by [`web/CLAUDE.md`](../web/CLAUDE.md). The legacy `make dev` serves the static
placeholder of `src/swing/reporting/static/` and proves nothing.

## The evening-set store and Supabase Storage

`swing.infrastructure.evenings` holds the evening-set store; `LocalEvenings(root)` and
`SupabaseEvenings(SupabaseStorage(url, publishable_key, token))` pass one contract suite
(`tests/reference/test_evening_store.py`). `publish_run(storage, dataset=…, archive=…, stored=…)`
copies a run's evidence to the bucket `raw`. The token is the job user's, from
`sign_in(url, publishable_key, email, password)`; the buckets, the user and its policies are in
[Deploying the evening job](deployment.md#2-supabase). The site's accounts go through
`SupabaseAuth(url, publishable_key)` (`sign_in`, `refresh`, `sign_up`, `sign_out`).

## Browser tests

```sh
npm --prefix web exec -- playwright install chromium   # once
make web-test
```

Playwright first runs `scripts/make_evening_test_sets.py`, which writes four synthetic evening sets
from `fixtures/leader_reclaim` under `artifacts/web-test/owner-evening` (no database), then starts
the API on port 18001, Vite on 15173 and, after `vite build` into `web/dist/`, the production build
under `vite preview` on 15174 for `web/tests/production.spec.ts`, which asks the production API on
18002: `scripts/serve_production_test_api.py`, the production app over the reference tests' fake
Supabase holding the same sets (all four ports must be free; it never reuses a running server). Each
scenario runs on the `desktop` and `mobile` (375×812) projects; `web/tests/screen.ts` checks every
awaited state. Output goes to `web/test-results/`. A missing test is a failure, and so is a skip
other than a test its spec keeps to one project or a spec the
[current decisions](current-decisions.md) skip.

## Compose and tool overrides

`make compose-check` validates the Compose file with a non-secret test value and starts no container;
run it after any Compose edit. `UV`, `NPM` and `COMPOSE` override the tool locations; with no `uv` on
PATH make uses `.tools/bootstrap/bin/uv` on its own. A direct `uv` call outside make needs
`UV_CACHE_DIR=$PWD/.cache/uv`, the cache `make install` fills; without it an offline sync can fail:

```sh
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check
make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check  # no plugin
```
