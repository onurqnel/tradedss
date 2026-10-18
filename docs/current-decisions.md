# Current decisions

The record of the decisions in force, area by area. A new or changed decision goes straight into its
area with a dated one-line reason, `(YYYY-MM-DD, #N: reason)`, and replaces the line it changes. A
rule taken before #43 cites its section of the frozen [ADR][adr] by issue (`#N`) or 2026 date
(`MM-DD`). The design's numbers and rules are in [`design/`](design/README.md); which source governs
what is in the root [`CLAUDE.md`](../CLAUDE.md#read-first). **Open**: left for later on purpose,
with what it waits on.

## Fixed by the design

- **The calculation engine is Python.** Design [01](design/01-architecture.md) and
  [05](design/05-technology-and-risks.md) define one Python numeric package shared by live
  evaluation and historical replay; [06](design/06-mvp-scope.md) specifies a Python CLI. The design
  pins neither the Python implementation nor the minor version.
- Keep the modular application, PostgreSQL, versioned raw data, run manifests and deterministic
  HTML/JSON explanations.
- LLMs extract untrusted claims only. They never compute indicators or make trade decisions. Source
  commentary starts with a ranking weight of zero, and the trade decision stays with the human user.
  The LLM watchlist grade ([Untrusted text and claims](#untrusted-text-and-claims)) is a displayed
  column with the same zero weight.
- FastAPI and React/TypeScript are the presentation layer proposed in design 05. The design deferred
  them; at the user's explicit request the presentation skeleton was brought forward, and since #52
  it serves the evening sets read only ([HTTP API](#http-api)). Other result endpoints stay
  [Deferred](#deferred), a post-MVP phase in [design 06](design/06-mvp-scope.md#after-the-core-mvp).
  TypeScript is not the engine language.

## Tool choices left open by the design

| Choice | Reason and limit |
|---|---|
| CPython 3.14 | Matches the local runtime; the minor version is an implementation choice. |
| uv (version pinned by `[tool.uv] required-version` in `pyproject.toml`) and Hatchling | The design already asks for `pyproject.toml` and `uv.lock`; a small installable `src/` package with locked dependencies. |
| PostgreSQL 17 and psycopg 3 | One database, plain SQL adapters and numbered SQL migrations; no ORM or migration framework at this stage. |
| Standard-library `Decimal` | Context and quantize policy fixed by `decimal-v1` ([Contracts](#contracts-decimal-v1-and-utc-v1)). No array library chosen. |
| jsonschema | Runtime validation of the manifest, claim, setup and calendar files against the checked-in Draft 2020-12 schemas under `schemas/`, through the one loader `swing.infrastructure.schemas`; `$schema` URLs are never fetched ([#2][fix], [#10][r10]). |
| tzdata (packaged) | IANA zone data read from the locked package through `timebase.packaged_zone`, never from `TZPATH`; each run's manifest records `tzdata_version()` ([#7][c7]). |
| Ruff and strict mypy | Static verification only. The `DTZ` rules flag naive datetime construction; `tests/typecheck/trust_boundary.py` is the negative fixture for the raw/computed type boundary. |
| FastAPI, Pydantic and Uvicorn | HTTP contract and local server under `src/swing/api/`. |
| React/TypeScript and Vite | Separate npm package under `web/`; relative `/api` requests go through the development proxy. No numeric code in the web app. |
| Zod, Oxlint and Prettier | HTTP response validation, web lint and formatting on top of strict TypeScript. |
| Tailwind CSS v4 and shadcn/ui | The look of `web/` (2026-10-16, #45: the owner wants a modern look from 21st.dev): `@tailwindcss/vite`; shadcn/ui primitives in style `radix-nova` under `web/src/components/ui/`, `cn()` on clsx and tailwind-merge, Slot from `@radix-ui/react-slot`, Select from `@radix-ui/react-select` (2026-10-17, owner: the page-size list in the app's look); a neutral palette with one accent colour as `--primary`, dark by `prefers-color-scheme`; the root font size 112.5% (18 px) and the page's column `max-w-6xl`, 1296 px at that size (2026-10-17, owner: every card a little wider than `max-w-5xl`, then wider again with a larger type); Geist Mono as the one font of the whole app, bundled from `@fontsource-variable/geist-mono` (2026-10-17, the owner's ask; it replaced the system font). A component enters by the `web/CLAUDE.md` intake rule; the shadcn CLI runs only through `npx` at a pinned version, outside the lock. |
| Playwright | Desktop and mobile configuration against the real local API/proxy; the suite, its scenarios and how to run it: [`development.md`](development.md#browser-tests); its decisions: [Web app](#web-app). `make web-test` stays outside CI. |
| Local raw files | Enough for the [`design/06-mvp-scope.md`](design/06-mvp-scope.md) fixtures. Parquet and DuckDB wait for real data volume; a run's archive stays local while it runs, and its cloud copy is the `raw` bucket below (2026-10-18, #59). |
| Supabase Storage over its REST API, through stdlib `urllib` | The cloud home of the evening sets and of a run's evidence ([Evening-set store](#storage-settings-and-migrations)) (2026-10-18, #59: #51 runs the evening job on Vercel, read-only but `/tmp`; the owner's round: REST, since S3 PutObject always overwrites, and no SDK for three calls). |
| Loopback static server | The legacy `make dev` serves the report placeholder with `http.server`; it proves nothing about the application. |

## Directory mapping

| Design responsibility | Path |
|---|---|
| Market and licensed text collection | `src/swing/ingestion/` |
| The single pure numeric package | `src/swing/calculation/` |
| Historical replay with the same engine | `src/swing/replay/` |
| Explanations and HTML/JSON reports | `src/swing/reporting/` |
| Command orchestration: demo, replay, verify | `src/swing/runs.py` |
| PostgreSQL, raw archive and evening-set store adapters (local and Supabase Storage) | `src/swing/infrastructure/` |
| HTTP presentation layer | `src/swing/api/` |
| React/TypeScript interface | `web/` |
| Versioned database, extraction, setup and calendar contracts | `migrations/`, `schemas/`, `setups/`, `calendars/` |
| Synthetic demo and independent expected results | `fixtures/demo/`, `tests/reference/` |

Every module under `src/swing/` holds working code; the package `__init__.py` files hold
docstrings only. `swing ingest` loads local files only, and no module calls a model; only
`ingestion/alpaca.py`, run by the owner's `scripts/fetch_alpaca.py`, calls a provider (2026-10-16,
#44: the evening scan on real data; its rules: design 02 "Provider notes").

## Deferred

- GitHub Actions beyond the minimum CI ([Agent tooling](#agent-tooling-docs-ci-and-checks)) and
  every hosted or scheduled agent automation: scheduled reviews, review actions, Dependabot,
  production jobs. Claude Code hooks defined in the project settings ([2026-09-09][cc]); plugin
  hooks that only add context and read-only subagents started by skills left this list on 2026-09-14
  ([Plugin skills][pl]).
- Live feeds, LLM calls, social ingestion, real result APIs, systemd/VPS deployment, queue workers,
  notifications, multi-user access and provider SDKs. Items that left this list are named in the
  dated ADR sections ("Scope leaving Deferred"), since #43 in a dated line here: the owner-run
  historical fetch (2026-10-16, #44); the read-only evening routes (2026-10-16, #52). Broker orders
  are outside the product scope.
- The `universe_snapshot` and `corporate_action_revision` tables and the as-of read adapters for
  bars and memberships (decision 8 of [#5][d5]): the stored canonical document holds the universe
  evaluations, the raw archive pinned by the run configuration holds the corporate actions, and the
  original run reads the archive, not the database.
- A point-in-time review skill (the design's `point-in-time-replay-review`), until real verification
  scripts exist for it to run. The `/work-issue` skill added on 2026-09-09 is a working protocol for
  one issue, not a review tool; the `CLAUDE.md` files carry the concrete rules.
- Observability and cost guards: live bar age, close-to-evaluation and notification latency, the
  ingestion-quality counters, corrected bars, queue wait, the budget warning and controlled stop,
  retention-job latency ([05](design/05-technology-and-risks.md#observability-post-mvp)). A fetch
  counts absent symbols and sessions and stops on a provider error (2026-10-16, #44: real data).
- Off-host backup and restore drills against the recovery objectives of design 05 [Measurement, gap
  risk and recovery
  (post-MVP)](design/05-technology-and-risks.md#measurement-gap-risk-and-recovery-post-mvp); leased
  job locks and queue workers for the future job table; the human-review queue of the ingestion
  pipeline.
- The earnings- and news-driven gap risk as an open field requiring user review (never an emitted
  "no risk"), and the measurement of symbol precision and extraction quality on human-labelled
  held-out samples. Both are design requirements.
- The LLM watchlist grade column ([Untrusted text and claims](#untrusted-text-and-claims)): a
  post-MVP grade per watchlist row, stored as proposal data and shown beside the deterministic rank,
  never a ranking input.
- Licensing ([Open decisions](design/06-mvp-scope.md#open-decisions)): the owner's reading of
  2026-10-16 is the default there, Fuat shown the results at the owner's risk (#52); Cboe's terms
  unread. The provider is Alpaca (2026-10-16, #44: the owner's choice of 2026-10-15), design 05.
- Nothing from the removed `.codex/` directory is carried forward ([2026-09-09][cc]).

Working boundary (root `CLAUDE.md`, "Architecture and scope": no live market or LLM calls):
dependency downloads and explicitly requested GitHub issue operations are setup activities, and HTTP
checks against the local presentation skeleton are inside the boundary.

## Contracts, decimal-v1 and utc-v1

The normative text of both contracts (taken 09-08: [decimal-v1][dec], [utc-v1][utc]; here since
2026-10-15, #43: the ADR froze), implemented by `numeric.py` and `timebase.py`.

- **decimal-v1.** `Decimal` from validated decimal text or `int`, never `float`;
  `LLMExtractedRawData.raw_value_text` never becomes a result. Each pure calculation runs under a
  fresh `localcontext` of `Context(prec=28, rounding=ROUND_HALF_EVEN, Emin=-999999, Emax=999999,
  capitals=1, clamp=0, flags=[], traps=[InvalidOperation, DivisionByZero, Overflow, Underflow,
  FloatOperation])`; `getcontext()`/`DefaultContext` are never modified, the caller's context never
  trusted; `Inexact` and `Rounded` untrapped, flags clean on every call, a trapped signal raised as
  `NumericPolicyError`. Raw inputs are kept; intermediates run at 28 digits unquantized; final
  feature, threshold and setup values are quantized once, at the contract boundary, to
  `Decimal("0.00000001")` with `ROUND_HALF_EVEN`, and every filter, rank and carried pivot or ε
  compares those values, in the one implementation the daily scan and replay share. Text and hashes
  use `format(value, "f")`: no exponent, eight digits, only a numeric zero's minus sign removed; a
  raw source's text and hash never change. NaN and infinity are refused; an invalid operation,
  overflow or quantize error is never a result; missing data stays UNKNOWN or `None`, never 0. The
  manifest records `numeric_policy_version=decimal-v1`; another precision, quantum or rounding is a
  new version with a new independent reference rationale, and an old replay keeps its old contract.
  - **utc-v1.** Every instant (`as_of`, bar bounds, event, publication, receipt, readiness) is
  tz-aware: `tzinfo is None` or `utcoffset() is None` is refused, never read as UTC or local time or
  completed with `replace(tzinfo=UTC)`; an unknown optional time stays `None`. An offset is
  normalised by `astimezone(UTC)` at the input boundary, its `OverflowError` raised as
  `TimePolicyError`; UTC is compared, stored and hashed. Adapters read `datetime.now(UTC)`; the
  engine reads no clock and takes `as_of`. The session date is a separate `date` under the versioned
  calendar and `America/New_York`; a local time the source cannot resolve (ambiguous or
  non-existent) is refused, `fold` never guessed. The canonical text is
  `YYYY-MM-DDTHH:MM:SS.ffffffZ`; finer input is refused, not truncated, the raw text kept, and every
  offset rendering of one instant hashes alike. Text enters only through `parse_instant_text()`,
  grammar `YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)`, which raises `TimePolicyError` for more than
  six fraction digits, no offset, a space separator, a comma fraction, basic format
  (`20260908T134530Z`), week dates, seconds-less times, `24:00` and `+05:60`; `.1` = 100000 µs, and
  `-00:00` is UTC. The manifest records `time_policy_version=utc-v1` with the calendar and tzdata
  versions; a run's clock time and UUID never enter the result hash.

### Type boundary

`LLMExtractedRawData` and `ComputedNumericResult` in `src/swing/calculation/types.py` are separate,
final, frozen dataclasses. A raw numeric claim stays text: no conversion function, arithmetic method
or shared numeric base class. These are static contracts, not a runtime safety boundary; runtime
validation of external values is `contracts.py` ([#1][core]), which reads market numbers only as
`MarketDecimalText`.

- **Hashes** ([#1][core], [#11][r11]). Canonical JSON (sorted keys, no whitespace, ASCII escapes)
  under sha256; `canonical_numeric_text` is the one numeric form; a bar revision hashes its six
  source texts as received. The dataset manifest hash includes the `feed`; the run manifest hash
  never includes the run id, the clock times or the result hash; a dirty tree is recorded, never
  presented as the commit; a run record requires the calendar and tzdata versions ([#7][c7]).
- **Constructors** ([#11][r11], [#12][r12]). Every vocabulary maps an unknown value to
  `ContractError`; bar values carry at most eight decimals within 28 digits; instrument ids and
  feeds refuse `|`; a run id (`run-` plus a uuid4 hex) refuses `:`, so `<run id>:<instrument id>` is
  injective ([#5][d5]). The schema owns NULL-ness, vocabularies, ordering and ranges; the
  constructors own non-empty text, the decimal-v1 quantum and the hash texts.
- **Input kinds** ([#14][ik], [#40][im]). `types.InputKind` owns the seven kinds; every dispatch
  over it is an exhaustive `match` ending in `assert_never`, with mypy's `exhaustive-match` on.

## Storage, settings and migrations

- **Settings** ([#1][core], [#11][r11], [#5][d5]). The five `POSTGRES_*` names come from the process
  environment only; an empty value is unset and the password stays out of every text. Only the
  `test`, `db-upgrade`, `demo` and `evening` recipes source `.env`, each in its own shell
  (2026-10-18, #56: the evening scan stores its run as the demo does).
- **Database** ([#1][core], [#11][r11]). Compose PostgreSQL 17 on loopback, on a network that is not
  `internal`. Every connection sets and checks `TimeZone=UTC`; every instant passes `to_utc_instant`
  before it is bound. A refused session raises `DatabaseSessionError` without a chained cause and
  pytest runs with `--tb=short`, so no traceback prints the password. Each `postgres` test gets a
  throwaway database and skips without the variables; a skip is not evidence, and
  `SWING_REQUIRE_DATABASE=1` turns it into a failure.
- **Migrations** ([#1][core], [#11][r11]). Contiguous `NNNN_name.sql` files under a sha256 checksum;
  an applied file is immutable, so a constraint changes through a new file. A run holds the session
  advisory lock `7233001` throughout, checks the recorded history before any file runs, and applies
  each file with its record in one transaction; `swing db upgrade` is the only caller.
- **One idempotency policy per addressing scheme** ([#11][r11]). `database.ENSURED` names each
  table's identity, compared columns and first-observation metadata; `_ensure` inserts `ON CONFLICT
  DO NOTHING`, raising `StoredRecordConflict` if the stored row differs. `raw_object` compares size
  and media type, `bar_revision` its `interval_end`, `quality_status` and values, never receipt
  metadata; `claim` and `signal_event` compare nothing; identity rows compare every non-key column,
  `setup_version` only `definition_hash` ([#5][d5]). A dataset identity known under another hash is
  refused before writing. Revisions are selected by `series.select_bars`'s rule, never by id.
  `index_membership` keys on `known_at` too, so a later row is a revision ([#40][im]).
- **Results** ([#5][d5]). `0005` adds the result and evaluation tables; `persist_run` writes one run
  in one transaction and re-hashes the stored document, which holds values and thresholds. CHECKs
  hold the status rules, the finality (0006, [#13][c13]) and the funnel reasons (0007, [#19][s19]);
  `feature_value` and `market_session` stay unwritten ([#7][c7]).
- **Raw archive** ([#2][fix]). `SWING_RAW_DIR/<hh>/<sha256>`, written once and re-hashed on store
  and on read; a mismatch is an error, never a replacement. An archive names every hash it stored
  (`RawArchive.stored`); `swing demo`'s result and the fetch return those, and `publish_run` copies
  exactly them, write-once, to the `raw` bucket as `raw/<hh>/<sha256>`, then the dataset directory
  under `datasets/<dataset_version>/`, its manifest.json last (2026-10-18, #59: a run
  works in a local directory and publishes after; no remote archive backend, so replay and #50's
  measurement read a local archive until a later decision).
- **Evening-set store** (2026-10-18, #59: candidates 1, 3 and 4 of the review of that day; the
  owner's three rounds). `EveningStore` lists sets newest first with a change token, reads a set's
  members as bytes and publishes a set; `LocalEvenings` is the evening root's layout, its token
  the lstat signature, and `SupabaseEvenings` the `evenings` bucket: `sets/<name>/<member>` and the
  set manifest `manifests/<name>.json`, uploaded last, a set listed once its manifest is there
  and read as the manifest and every object under its prefix, which the reader judges.
  A set is named by its fetch instant, and a publish is write-once in both adapters: a name that
  holds a set is refused, an incomplete set is refused before anything is stored, and a Storage
  object is never replaced (the server refuses a second POST to a name, HTTP 400
  `KeyAlreadyExists`, and equal stored bytes count as already there). The Supabase adapter stores
  every object gzip (level 9, mtime 0) under its name plus `.gz`, plain locally, every hash over
  the plain bytes; it calls only `https://<ref>.supabase.co`, repeats no server text but its short
  code and cuts the key and the token from every error. The job holds the publishable key and a
  dedicated Auth user's password; the runner (#51) signs in and passes the token, and the policies
  give that user INSERT and SELECT on `evenings` and `raw` and nobody UPDATE or DELETE.
  **Unverified on a project**: the behaviour is read from the Storage server's code (tag v1.83.5)
  and the documentation, the owner's choice of proceeding before #51's spike, which confirms it.

## Market-data ingestion (file-only boundary)

- **File-only** ([#2][fix], [#11][r11]). `swing ingest` and `ingest_dataset` call no provider,
  model, network or subprocess. Every file's bytes are checked against the manifest before the first
  write; inputs load kind by kind, one transaction each; bars load under the manifest's `feed`.
- **Bar files** ([#2][fix]). `fixture-csv-v1`: header-matched columns, decimal text with at most
  eight decimals, instants through `parse_instant_text`. Any malformed part rejects the whole file,
  which keeps its `raw_object` and a `rejected` attempt; so does a row received or ready after its
  raw object ([#11][r11]). A missing session is absent, never a zero bar.
- **Errors** ([#11][r11]). Manifest, schema and infrastructure failures are an `IngestionError`
  naming the input; only a file's own faults become its `rejected` attempt.
- **One feed per run** ([#10][r10]): a bar of another feed is never a revision of the same bar.
- **Dataset writer** (2026-10-16, #46: M4-01 adds a third producer of one layout, and the
  generator's writers cut or invented receipt times). `swing.ingestion.dataset_writer.write_dataset`
  writes a dataset directory from one `DatasetContent`, or nothing: in a temporary sibling it writes
  and loads `manifest.json` first, so the schema refuses a reference outside the directory before
  any file is written, then checks the rest with `check_dataset` (the file checks of `swing ingest`
  short of the database, through each loader's own parse step, which builds every record the loader
  stores) and the data-only parsers, and renames a new target into place; an existing target keeps
  its other files. Bar rows carry their receipts and a bar file is received and ready when its last
  row is; instants are written to the microsecond, prices as given from `Decimal` or `int` only.

## Untrusted text and claims

- **Claims** ([#2][fix]). Schema first, then code: instants through `parse_instant_text`, the
  evidence a non-empty span of the note. The result is `LLMExtractedRawData` only
  ([Type boundary](#type-boundary)); the note is archived byte-identical.
- **Rights** ([#2][fix], [#11][r11]). A source whose collection or storage right is false is refused
  before any write; the display right gates the reports; model transmission stays false.
- **LLM watchlist grade** ([09-09][llm]), post-MVP. A tool-free call may grade each row, fed only
  its computed values, reason codes and the dated context at `as_of`, under design 04's five
  injection controls; the grade is stored as proposal data on an `extraction_run` and shown as its
  own zero-weight column, apart from the computed reasons and escaped. Replay never calls the model;
  a missing grade shows as missing; a ranking weight needs its own dated decision after time-ordered
  validation. **Decision needed:** the grade scale and field set, once a real extraction run exists.

## Synthetic demo dataset

- **Generator** ([#2][fix], [#14][ik]). `scripts/generate_demo_fixtures.py` reproduces
  `fixtures/demo/` byte for byte: arithmetic price series, `raw`, `split_adjusted` and
  `total_return` files, a 2-for-1 split (`SYN-A6`), a 0.50 dividend (`SYN-A7`), 260 NYSE sessions
  plus 2026-08-28 ([#7][c7]).
- **Receipt and traps** ([#2][fix]). `ready_at` is the bar end + 60 s; data after the cutoff
  `2026-08-27T20:05:00Z` is ready only later. `SYN-B1` closes at 4.99, 5.01, then 5.02 in a
  correction under `fixture.later_revisions`, so a leak flips it into the universe; `SYN-A2`'s last
  minute ships open, then closed. Sector `SYN-A` has ten members, nine in the engine's universe.
- **Manifest** ([#11][r11]). Hash `de0b542f…50b8`; the `fixture` block outside the hash carries the
  cutoffs and the data-only `corporate_actions_file` ([#5][d5]). It stays frozen for
  `leader_reclaim` ([10-07][lr]).

## Daily funnel and versioned setups

- **Engine and status** ([#3][fun], [#10][r10]). `evaluate_daily` writes nothing; missing data makes
  the affected evaluations UNKNOWN, never an aborted run. Every stage runs for every universe
  member: FAIL on a known failure, else UNKNOWN on a missing input (named), else PASS, the first
  failing, else unknown, check being its reason; a zero denominator is UNKNOWN. For
  `base_reclaim_v1`, stage 5 requires stages 1–4 PASS ([10-07][lr]).
  - For `leader_reclaim`, stage 2 PASS and the market gate: in code since M3-03 as the `gates` key.
- **Universe gate and gap rule** ([#10][r10]). A stock whose universe evaluation is FAIL or UNKNOWN
  is outside every sector population, so one stock's missing data can move another's status. A
  missing session bar inside a window makes that feature UNKNOWN ([#3][fun]).
  - **Open** ([10-10][fu]): both reopen with a later setup-research issue's survivorship decision.
  - Under `universe.index_ids` ([#40][im]): a binding counts when its last row known at `as_of` is
    valid then; v1 names none and keeps NYSE + NASDAQ.
- **Price bases** ([#3][fun]). Raw for the universe close and dollar volume; split-adjusted for
  close, SMA, EMA ([10-07][lr]), ATR, base, pivot, boundary, width, volume ratio and direction;
  total-return for R20/R60 and the relative-strength differences. Derived ratios are quantized
  once ([#10][r10]).
- **Sector selection** ([#3][fun], [#10][r10], [#19][s19]). Qualify: RS20 > 0 and breadth ≥ 55%;
  order: RS20, then sector id. A passing sector at position `p`, with `u` UNKNOWN sectors that could
  outrank it, is selected with `selection_rank = p` when `p + u ≤ max_sectors`, UNKNOWN
  `sector_cut_unknown` when `p ≤ max_sectors < p + u`, else FAIL `sector_beyond_cap`. A membership
  is valid on `[valid_from, valid_to)` ([09-30][pf]).
- **Leader cut** ([#3][fun], [#10][r10]). `ceil(0.20 × n)` (or `floor`), or the fixed count a
  count-form file names ([10-07][lr]), by `R60(stock) − R60(proxy)`, then id; with `u` unknown,
  positions between `count − u` and `count` are UNKNOWN `leader_cut_unknown`. The count form's one
  trend leg is `C > EMA_n`, strict, over design 07's `5n`-close EMA ([10-07][lr]).
- **Splits** ([#3][fun], [#10][r10]). A split by the cutoff session must reconcile raw and adjusted
  closes through the cumulative factor within the adjusted close's quantum, else FAIL
  `split_unresolved`; one due by the next session is FAIL `split_pending`; no source makes stage 5
  UNKNOWN for all; dividends never gate.
- **Ranking and cutoff** ([#3][fun]). `base_reclaim_v1` ranks by design 01
  [Deterministic ranking](design/01-architecture.md#deterministic-ranking); its first 20 rows freeze
  a `SetupInstance`. `d` is the last session closed by `as_of`; the next listed close is the expiry,
  and without one stage 5 is UNKNOWN `next_session_unknown`. The setup's validity bounds apply to
  `as_of`.
  - `leader_reclaim`: relative return, then id (M3-03) and `max_rows` 33 (M3-09), both in code.
- **Revision selection** ([#3][fun], [#20][t20]). `series.select_bars` takes closed `ok` revisions
  ready by the cutoff, then the greatest `ready_at`, `received_at` and `content_hash`; two revisions
  equal on all three but differing in `interval_end` are refused, naming the key.
- **Setup file** ([#3][fun], [#10][r10]). Validated by schema and in code: decimal-text thresholds,
  field orders, the re-derived hash. A `hypothesis` file is recorded as such, never refused, until
  the owner approves it. `base_reclaim_v1` stays byte-identical (`definition_hash` `ffaaf7a9…ca61`)
  for the demo and the golden master ([10-07][lr]).
- **`leader_reclaim`** is the project's main setup ([10-07][lr]); its rules are in [design
  07](design/07-leader-reclaim.md), whose Gates table names each gate's row, and since M3-09
  `setups/leader_reclaim_v1.json` holds them: raw close at least $5, common stock and 250 sessions,
  the $20M floor at 0; a Nasdaq-100 member (the universe key, M3-07); top 3 per sector and close
  above EMA50, the EMA as design 07 defines it (the leader section's count form, M3-01); the market
  gate, QQQ above its EMA50 and VIX below 17, once per run on `d` at stage 5, a missing value making
  every stock UNKNOWN and a known failure winning (the optional market section, M3-02); everything
  else zero-weight context, never filtering or ranking (the `gates` key, M3-03), computed in code
  where a definition exists and never frozen (in code: the optional context section since M3-04,
  [10-13][cx], and beside each event since M3-05, [10-13][rl]). The 30-minute reclaim, the base-low
  invalidation and the split and next-session checks stay as in v1; the market cap needs no gate,
  and "2 kez" is left to the trader ([10-10][fu]). **Open:** Brent stays context until a series is
  defined; design 07 lists the rest.
- **Gate funnel** (2026-10-17, #54: `stage_counts` counts every stage over the whole universe, so
  it reads as no funnel). Under the `gates` key `evaluate_daily` counts with `gate_funnel`, per
  step of `leader_and_market` (universe, leader, the market, stage 5; `FunnelStep`, never a
  `Stage`), the instruments that passed every earlier step and how many of them pass, fail or are
  unknown; the run's market verdict decides every leader, and an UNKNOWN stops an instrument apart
  from a FAIL; stages 1, 3 and 4 are named as context. The snapshot carries it outside the
  canonical document: `result.json`, both golden masters and the pinned bytes stay. An instrument
  the universe fails on its type (`universe_instrument_type_excluded`: a sector fund, the
  benchmark, the market's index or volatility) reaches no step (2026-10-18, #58: the Stocks table
  leaves those rows out, and Evren counted them among the eliminated; the owner's open point 2
  (a)). No key changes, so report-v5 stays, and a kept evening shows the new counts once
  `make evenings` makes it again.
- **Market legs** (2026-10-18, #55: the owner wants the VIX leg's verdict even on an evening the
  index closes the gate; their D1 and open point 3). `market_legs` gives each leg of the market
  gate its own PASS, FAIL or UNKNOWN by the gate's strict comparisons on the eight-decimal values,
  a missing value making its leg UNKNOWN, and `market_verdict`'s pair reads them, unchanged. The
  snapshot carries both legs, since #57 inside the run's market gate (below).
- **Market gate** (2026-10-18, #57: with no universe member no stage-5 row exists, so the report
  showed no verdict although the engine had decided the gate; the owner's open point 1 (c)). The
  snapshot carries the run's market gate, `MarketGate`: both legs, the (status, reason) pair stage
  5 reads, and the values compared in stage 5's order, each quantized once and stamped with the
  index's or the volatility index's id or named missing, beside the setup's maximum. It sits
  outside the canonical document, as the gate funnel: `result.json`, `run-record-v3`, both golden
  masters and the pinned bytes stay.

## Stage 6, sessions and calendar

- **Calendar and zones** ([#7][c7]). A run derives its sessions from `calendars/nyse-v1.json`
  (parsed strictly: UTF-8, no repeated key) over the dataset's coverage; a date outside the calendar
  is a `ContractError`, never guessed. Zone data comes from the locked `tzdata` package
  (`timebase.packaged_zone`, never `TZPATH`), the one file read inside `calculation/`;
  `timebase.local_instant` is the one wall-clock entry.
- **Bars** ([#4][s4], [#12][r12], [#28][w28]). Intervals come from a `SessionWindow`: 13 for a
  regular session, 7 for a 13:00 early close, none for a holiday, which has no window; a span that
  is not a whole number of them is a `ContractError`. A 30-minute bar exists only when every minute
  has a closed revision and the interval ends by the cutoff (`interval_bars_from_minutes`); no
  partial bar. `RECLAIM_TIMEFRAME`, `RECLAIM_PRICE_BASIS` (`raw`) and `RECLAIM_COMPLETION_WAIT`
  (60 s) are contract constants ([#13][c13]).
- **State machine** ([#4][s4]). Strict inequalities: above P + ε, below P − ε, then above P + ε
  again is RECLAIMED with one event; a close below the invalidation boundary is INVALID
  `base_broken`; RECLAIMED and INVALID are terminal; no event in the walk is EXPIRED.
- **Completeness** ([#13][c13]). A session is complete at `close_at` plus the wait. Before that
  instant an unavailable interval is UNKNOWN `interval_pending`, from it INVALID `interval_missing`,
  and every input is read as of the instant, so later data changes nothing. A row whose setup
  expires by the snapshot's `as_of` is refused.
- **Guard and splits** ([#13][c13], [#6][a6], [#4][s4]). A minute between listed sessions (as of the
  instant) makes the row UNKNOWN `session_unknown`; minutes ready later go unseen, and
  extended-hours minutes make rows unknown until an adapter filters them (`ponytail:` in
  `sessions.py`). Without a corporate-action source no row triggers; a split due by the reclaim
  session is INVALID `split_pending`, one by `d` learned after the daily cutoff INVALID
  `split_unresolved`; dividends never gate.
- **Event and finality** ([#5][d5], [#13][c13]). The event key hashes the nine identity fields only,
  so a corrected revision cannot add a second event ([#4][s4]). Final: RECLAIMED, INVALID
  (`base_broken`, `split_pending`, `split_unresolved`, `interval_missing`) and EXPIRED; every
  UNKNOWN is open; any other triple is a `ContractError` (`finality.py`, CHECK 0006).
  - **Open** ([10-10][fu]): the no-trade minute and pre-instant finality wait on the owner.
- **Data-quality failures** ([#6][a6]): design 03's trigger list, design 06 criterion 4, a holiday
  and a wrong session or zone, each mapped to a test.
- **No exits** ([10-10][fu]): no entry, stop, exit or P&L is simulated; exits and stops stay manual.
- **Reference levels** ([10-13][rl]): beside each `leader_reclaim` event, the lowest raw minute low
  through the trigger, `d`'s low frozen at stage 5 and those minutes' VWAP, null without volume.

## Replay and verify

- **Result** ([#4][s4], [09-30][pf]). `canonical-output-v1` wraps the snapshot and the `reclaim`
  part; its sha256 is the result hash, and execution identity (run id, instance ids, clock times)
  never enters it. A rule change that adds no field keeps the version; a stored run reaching the
  changed case then replays as `diverged`.
  - `leader_reclaim` results are `canonical-output-v2` (in code since M3-03); v1 results stay
    byte-identical. Replay and verify accept each version against its setup (in code since M3-06).
- **Run record** ([#4][s4], [#7][c7], [#13][c13]). `run-record-v3`, refusing v1 and v2 by name.
  `RunConfiguration` (`snapshot_as_of`, feed, benchmark, proxies, `calendar_hash`, the
  corporate-action hash, the stage-6 constants) gives the `configuration_hash` (fixture: 406 bytes,
  `b8f4452e…c156`). The manifest's `as_of`, the stage-6 cutoff when stage 6 ran, is the run's whole
  information boundary. Every recorded hash is recomputed on load; a configuration feed other than
  the dataset's is refused ([#11][r11]).
  - The index and volatility ids ([10-07][lr]), present only when set, so v3 and its
    configuration hold (in code since M3-06).
- **Outcomes** ([#4][s4], [#7][c7]). `incompatible`, `non_reproducible` (a missing or damaged
  object, a parse or contract error, another calendar or tzdata release; nothing substituted),
  `reproduced`, `diverged`, `unverified`. A dirty tree matches no revision ([#12][r12]).
- **Golden masters** ([09-30][pf], [10-15][lrh]). `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and
  `LEADER_RECLAIM_RESULT_HASH` (`7a16b632…0c3b`) are engine-produced pins: a new value comes only
  in its own change, after the owner has reviewed the `compare_documents` difference.

## CLI, runs and result persistence

- **Commands** ([#1][core], [#11][r11], [#5][d5]).
  `swing db upgrade | ingest | demo | replay | verify`: exit 2 for usage or a bad `POSTGRES_*`
  setting, 1 for any other failure, never a traceback.
- **Runs** ([#5][d5]; 2026-10-16, #47: the demo's wiring of the original run ran only in PostgreSQL
  tests). `replay.original.record_original_run` is the original run in one call through the
  replay's own calls: it mints the run id, reads the clock at the start and the finish, and derives
  the setup's identity and output contract and the tzdata release; its `RunContext` holds the code
  revision and dirty flag as plain values, so no module of the replay and reporting import guards
  loads a network or process module, checked in a fresh interpreter each. `runs.py` refuses a
  stage-6 cutoff before the daily one, checks the output before any database work, ingests, makes
  that call, stores the run, then swaps the artifact set in whole: its own `--output` only, since a set the
  evening-set store published holds `set.json`, which that output refuses, and is never replaced
  (2026-10-18, #59). `swing replay` reads no database
  (`run.json`, the frozen `setup.json`, the archive) and exits 0 only for `reproduced`. A signal
  event keeps its first run's row, with the run's clock as `created_at`. Provenance reads HEAD and
  the dirty state with git, the only spawned process, and never makes up a revision.
- **Artifacts** ([#5][d5], [#13][c13], [#7][c7]; 2026-10-16, #49: a set missing a member still
  verified). Code contracts: `run-record-v3`, `canonical-output-v1`/`-v2`, `replay-v1`,
  `report-v2`/`-v5` (2026-10-18, #55: report-v5 for v2 runs, below; [`development.md`](development.md)
  "Artifact contract"). An output directory
  holds one set of one kind; `verify` reads only canonical bytes that hash to the record, and the
  commands write a set only through `commit_demo_set` and `commit_replay_set`, which refuse an
  incomplete set and a result that does not hash to its record. The demo's ≤ 10 s target is
  measured under emulation ([#6][a6]). A set is validated from its members' bytes,
  `check_complete_set`, one read for an evening the API serves where three were (the preview's
  placeholder line reads the directory again for its reason) (2026-10-18, #59: candidate 4); a published set holds `set.json` (`set-v1`: the kind and each other member's
  sha256), which the store's publish writes and every reader then checks, so a member of another
  run is refused by name; a set `swing demo` writes stays five members (the owner's round:
  written at publish, so no existing set or test changed).
- **Market ids** ([10-07][lr]). `swing demo` takes them from the fixture block (since M3-06).

## Reporting and artifacts

- **Boundary** ([#5][d5]). `reporting/` renders what the engine computed and storage returned and
  imports neither; a computed cell is `ComputedText`, minted from computed values only. Every row
  carries its run's identifiers, both cutoffs and its raw inputs; a replay row adds `computed_by`.
- **HTML** ([#5][d5]). One escaping builder; no script, link, image or external asset. The outcome
  separates candidates, a valid empty result, insufficient data and a data failure. A replay is
  "Replay observation of run R — not a live entry signal" and shows no source notes; elsewhere they
  are a separate zero-weight section, shown only with the display right and when ready at `as_of`.
  One fixed sentence per reason code, never "money flow" or an institution's name. Versions:
  `report-v2` ([#7][c7]); for v2 runs `report-v5`: `report-v3` ([#41][rv]) plus `funnel`, the gate
  funnel the snapshot carries (null when it carries none), in the JSON only (2026-10-17, #54: the
  owner's F4 and F5, the report version following the output version; that was report-v4), and
  each market leg's `status`, the engine's verdict the snapshot carries, in the JSON and as a
  status column of the page's legs table (2026-10-18, #55: the owner's D1 and open points 2 and 3,
  both legs served; report-v5 alone, the daily-performance draft cancelled); older sets keep
  report-v4 or report-v3. The market section is built from the gate the snapshot carries, never a
  stage-5 row, so it shows the gate on an evening with no universe member and the gate's own
  reason on one with no leader; it has no statement but "The run recorded no market values." for a
  v2 snapshot carrying no gate, which only a hand builds, and the page's reason row reads "reason
  of the market gate" (2026-10-18, #57: the owner's open points 1 (c) and 2; report-v5 stays, no
  key added or removed).
- **Evening sets** (2026-10-18, #56: History held only what the owner's routine wrote by hand;
  owner decisions H2 and H5). `make evening` writes the demo of `leader_reclaim_v1` on a fetch,
  by default the newest under `.local/alpaca`, to `owner-evening/<fetch instant>`: one evening
  per fetch, a re-run replacing its set while the database keeps every run. The fetches and the
  raw archive are kept; after a format change `make evenings` makes every kept fetch's evening
  again, oldest first, going on past a failure, so History shows past evenings as the current
  engine computes them. A failed evening or a missing fetch ends either target with make's own
  exit 2 (the owner's round of 2026-10-18: GNU make exits 2 for any failed recipe). There is no
  old-version reader and no frozen set, and a re-generation works only while the code still
  ingests an old fetch's dataset format. A set the store publishes is never replaced: a re-run
  replaces only the set `swing demo --output` writes, and a published one holds `set.json`, which
  that output refuses; regenerating published (cloud) evenings is a later issue (2026-10-18, #59:
  object storage cannot swap a set; the owner's open points 1 and 4).

## HTTP API

`create_app` touches no external system; `/api/health` (`status=ok`, `scope=api`, `mode=scaffold`)
is API liveness only ([09-07][ps]). `GET /api/evenings` and `/api/evenings/{id}` (2026-10-16, #52:
evening scans on the web) serve `$SWING_ARTIFACT_DIR/owner-evening`'s sets as the preview does,
through the evening-set store's `LocalEvenings` (`swing.infrastructure.evenings`; 2026-10-18, #59):
newest first, report.json unchanged, a refused set with its reason
([details](development.md#the-api-and-the-web-app)). No route writes, computes but a candidate
count, or directly imports a database, calculation or ingestion module. The listing keeps each
set's entry, never its report bytes, in a `functools.cache` (an `lru_cache` without a bound)
under the store, the set's name and the store's change token, for `LocalEvenings` the lstat
signature (the name, mode, inode, size, mtime and ctime of its directory and of each member), a
set that cannot be stat'ed read afresh and
`/api/evenings/{id}` uncached (2026-10-18, #56: every listing re-checked every set, 39 ms a real
one and 10 s at 250 evenings; owner decision H3). The ctime is in the key since the review of
2026-10-18: `commit_output`'s restore moves a set aside and back by rename, which keeps the other
five values, so a listing that read the set in that gap could have kept its refusal; every rename
changes the ctime, and no user-space call sets it.

## Web app

The client calls relative `/api` through the development proxy (no broad CORS; Vite reads only
`web/`, and `SWING_API_PROXY_TARGET` never reaches the browser) and validates every response with
Zod; it shows no API health state (2026-10-17, owner: the connection badge and its retry removed,
each view shows its own failed request with a retry). The browser suite
asserts in every state no horizontal overflow, every request to `127.0.0.1` ([#8][b8]) and every
word with a digit inside the served data (2026-10-16, #52: real results replaced the no-digit
check), the instrument table's page sizes 10, 20, 50 and 100 and the evening pipeline's rules
text the fixed exceptions, each word excused once (2026-10-17, owner: a rows-per-page select;
the rules text the same day, below), and a served number with the zeros past its cents dropped counts as served, the form of the price column and the market gate (2026-10-17, owner: "130.00", not "130.00000000"; the gate the same day); Turkish labels per code, digit-free, beside the report's sentence; no `d`, which the
report lacks. `react/no-danger` fails `make web-check` (2026-10-16, #45: no external asset and no
raw HTML). Every package added to
`web/` is pinned exactly at its newest version at least 7 days old (`npm_config_before`), the shadcn
CLI's installs included (2026-10-16, #45: a compromised release is usually caught within days).
The menu over every view, the landing hero's too, is the root layout of Tailwind Plus's Studio
template rebuilt in `web/src/menu.tsx` on the installed `motion`: a glass strip over a sheet with
round top corners, the logo and a toggle floating on it; the toggle pulls the sheet down in a
layout animation to show a glass panel of four tabs, Results, Stocks, History and a placeholder
Watchlist that is no link; a link closes it at once, a new view remounts it closed, and under
reduced motion nothing moves. The sheet has no colour of its own, so the Aurora is its ground. On
the evening view no title, connection badge or heading sits above the content, which opens with
the evening pipeline (below) (2026-10-18, owner: Studio's navbar pasted in place of the folding
pill, without its Contact pill or offices; the Aurora kept; the landing footer's glass; the
landing under it too; 2026-10-17 for the evening view's top). The evening's instruments are a table whose rows slide in, rebuilt the same
way (2026-10-17, owner: the look of 21st.dev's animated table rows, without its framer-motion,
its delete button or its computed total), with a column per stage named alone, the section "Stocks" and its first column
"Stock" (owner, the same day: English names, no "(bağlam)" in a header), then "Fiyat", the universe stage's `raw_close` text as served with the zeros past its cents dropped and never a non-zero digit ("130.00000000" reads "130.00", "130.12340000" "130.1234"; the screen check counts that form as served), or "eksik" where the report lists it missing (2026-10-17, owner: the price of 21st.dev's financial markets table; its daily performance and a daily-close sparkline are not shown, since the report serves neither and the owner cancelled their issue draft unfiled on 2026-10-17), Geçti green and Kaldı red on a deciding stage, a context stage grey and reading Olumlu with a faint green edge or Olumsuz with a faint red one, in the table and on the row's page, since it decides nothing (owner, the same day), Bilinmiyor amber, a context stage's with a faint amber edge, and an amber badge in the cell of a stage the row never reached, where "—" stood (2026-10-18, owner: the unknowns as badges like Olumlu and Olumsuz, in yellow; the rules panel's amber), reading "Ulaşmadı" (2026-10-18, #58: as Bilinmiyor it also meant a stage never reached, while the funnel's Bilinmiyor node counts the engine's unknown alone; the owner's open point 1 (a)), scrolling sideways on a phone (2026-10-17,
owner: the stage names belong in the header, not in every cell; the cut check spares a box that
scrolls), opening a row's page on a click anywhere on the row, its stock's link kept for the keyboard, a screen reader and a new tab (2026-10-17, owner: the whole row leads to the detail), paged by shadcn's Select (`@radix-ui/react-select`) of 10, 20, 50 or 100 rows
(20 by default), the page and size in the address so the back button and a reload keep them,
and the page's first and last instrument as its range, never a count, the paging above the table
(2026-10-17, owner: the look of 21st.dev's table pagination; the same day the paging moved above
the table, and the Select replaced the native select, whose list did not match the app's look),
and a Stock search after the size that keeps the rows whose ticker holds it, in any case, from
the first page, "Aramayla eşleşen stock yok" where none does; the view's own, not in the address
(2026-10-17, owner: a Stock search bar in that space). The table leaves out a row the universe
excludes on type (`universe_instrument_type_excluded`: a sector fund, the benchmark, the market's
index or volatility), an input of the scan rather than a stock, which the funnel does not count
either (2026-10-18, #58: [Gate funnel](#daily-funnel-and-versioned-setups)) and whose row page stays
(2026-10-18, owner: XLB to XLY do not belong among the stocks). The evening view
shows no evening information (set, watched session, cutoffs, run, data and setup), the row's
Kaynaklar keeping it (2026-10-17, owner: the block meant nothing to them; replaces the evening's
facts keeping the run, data and setup references); the market gate, the stage funnel and the
candidates, shown only when the evening has one, share one card, the gate on top (2026-10-17,
owner: the gate over the chart, no separate cards); the evening
view shows no outcome, its kind and sentence left to the history and its notices to the funnel's
counts (2026-10-17, owner: the outcome card dropped, the remaining candidates in the chart's card); no section of the
evening view shows a heading, each keeping its name as its `aria-label` (2026-10-17, owner: the
headings are unnecessary), and the setup stage reads "Kurulum" (2026-10-17, owner: "Kurulum &
Piyasa" renamed, the market gate shown apart from it in the Piyasa kapısı section). That section
reads its verdict first, then
one table of the two legs under a single Değer, Koşul, Referans header: each number in cents over
its value name, wrapping on a phone, the condition as a strict sign and its words ("> üstünde olmalı")
(2026-10-17, owner: the repeated Değer/Koşul/Referans
blocks with the verdict last were confusing). In a report-v5 the verdict is each leg's served
verdict as a large fixed sentence in the shape of the reason labels, the index first: "Piyasa
endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor." and "Oynaklık endeksi (VIX),
kurulumun üst sınırının altında kapanıyor." in the table's Geçti green, their "kapanmıyor" forms
in its Kaldı red, "Piyasa endeksinin kapanışı ya da ortalaması bilinmiyor." and "Oynaklık
endeksinin (VIX) kapanışı bilinmiyor." in its Bilinmiyor amber (2026-10-18, #58: the table's
unknown turned amber after #55 had chosen the muted grey; the owner's open point 1); the page
compares no value with its threshold (2026-10-18, #55: the owner's D1 and D2 and open points 1 and 2 gave a short "VIX koşulu
tutuyor." under the reason label; on the review the owner chose the long shape in place of the
label, and the index sentence too, since an evening with no leader has no stage-5 row carrying
the market reason, so the label alone read as not recorded over a green VIX sentence). Without a
served leg, a report-v4 or older or a report-v5 written before #57 for an evening with no stage-5
row, the verdict is the market
reason's Turkish label large, in the table's Kaldı red when the reason closes the gate
(`market_index_not_above_ema`, `market_volatility_not_below_max`), the report's statement under
it and the report's sentence for the reason not shown (2026-10-17, owner: the English line
replaced). The cards, the
menu's strip and panel and the evening's footer are liquid glass, one `glass` utility in
`web/src/styles.css`: a thin tint of the card colour that blurs the Aurora behind it, a light ring
and a bright top edge (2026-10-17, owner: the boxes more transparent; the menu and the footer
2026-10-18). The menu's links are in English and its logo goes home: Results and Stocks open the
newest evening's results card at its market gate and its instrument table (`?bolum=`), even from
a view already shown (2026-10-17, owner; the gate since it tops the card, the same day). The
evening view ends with the landing's empty glass footer (2026-10-18, owner).
The report's banner lines (Rapor notları) are not shown (2026-10-17, owner).
A report-v4's "Aşamalar", and since #55 a report-v5's, is EvilCharts' ECharts sankey, added from
`https://evilcharts.com/r/echarts-sankey-chart.json` (Legion Dev, MIT) with its two registry
dependencies under `web/src/components/evilcharts/`, `echarts` 6.1.0 and `motion` 14.1.0 pinned:
a step's `passed` flows into the next step (the last into "Geçti"), its `failed` and `unknown`
into its own "Elenen" and "Bilinmiyor" nodes, every flow and label number a served count, a zero
flow left out; SVG, `aria-hidden`, labels only from Tailwind's `sm` up, inside a figure whose `aria-label`
holds each step's served "Ulaştı, Elenen, Bilinmiyor" and the context stages, with no list or
context line on screen, and under it "Geçen Hisse Olmadı", large, centred and red, when the last
step's served `passed` is 0 (2026-10-17, owner: the step texts removed, the red line instead,
"Elenen" for "Kaldı" in the chart only, the table keeping "Kaldı"); report-v2 and report-v3 keep
the stage list (2026-10-17, #54: the owner's look after the plain bar funnel, the URL the
owner's choice, the 21st.dev route needing an API key; amends #52's E2, "no chart", and #54's
"no package"). The vendored files change only for `react/no-danger` and the strict TypeScript
options.
The evening views (`#/evening`, `#/evening/<id>`) open, right below the menu, with the evening
pipeline of `leader_reclaim` v1: the evening scan's six step cards, a gate's solid and the
context step's dashed, over a native `<details>` rules panel per step, closed on load and without
headings (`web/src/rules.tsx`; 2026-10-17, owner: the owner's diagram and text, "on top of UI
right below navbar", read as the evening views; the next session's row, the legend and the
setup line removed the same day). It is static text, not a result, holding off screen the setup
and its definition hash (`data-rules`), which `web/tests/rules.spec.ts` holds to the one
`leader_reclaim` file in `setups/`, so a changed definition or a new version rewrites it, and the
screen check excuses each of its digit words once (owner, the same day: neither a served
definition, which needs its own issue, nor digit-free wording). Where the owner's text and the
setup or designs 03 and 07 differed, the sources' wording stands and the step order is kept;
step 6 gets a panel once the owner supplies its text (owner, the same day).
The app opens on a landing hero at `#/`, where an unknown address lands too, and the newest
evening moved to `#/evening` (its sections at `#/evening?bolum=…`, its table's page at
`#/evening?sayfa=…`), the open pill's icon going home to the hero (2026-10-18, owner: 21st.dev's
Hero Section by reuno-ui, pasted, as the main landing page over the Aurora; its own page rather
than a hero above the newest evening, which keeps the evening view opening on its pipeline). It is
rebuilt in `web/src/landing.tsx`, the paste's keyframes in `web/src/styles.css`: no registry URL
was named and the item states no licence, so no registry item and no package, the paste's
`tw-animate-css` included, enter, and the paste's olive gradient, grid pattern and palette gave
way to the Aurora and the app's tokens. Its text is English under `lang="en"`, so its capitals
are English, and holds no digit: the title "Trade Decision Support System" in bold, right on the
guide line a fifth of the way down, then "Every evening, every stock through the setup's gates.",
"Gates gives verdicts and reasons." over "Unknown stays unknown." on a line of its own, and "No
orders · no broker keys · no guessed data · decision support, not advice." (owner, the same day:
English over a Turkish draft, the paste's StackPilot copy being demo data; the title's "Welcome
to TradeDSS — " dropped and the title moved onto the line, its short rule going with it; the
second line, at first "Passed, failed or unknown — each gate with its reason.", reworded and its
last sentence put on a line of its own, the wording the owner's own edit in the file). Its words
rise out of a blur one by one, guide lines draw in, dots pulse and drift and a click leaves a dot
that pulses once, nothing moving under reduced motion (owner, the same day: every effect of the
paste kept); the glow that followed the pointer is gone, and every decoration of the hero, the
guide lines and their dots, the corner marks, the drifting dots, the closing line's rule and dots
and a click's dot, is a light bluish white, `blue-100` on dark and `blue-300` on light, in place
of the app's green, which only the words' hover glow keeps (owner, the same day).
The hero stands under the menu like every view, rising under its floating header so it still
fills the window (2026-10-18, owner: first without a menu, then under the new one). Below the hero an empty page follows (owner, the same day: 21st.dev's
Cinematic Footer, pasted, "scroll to reveal" for the rest of the page; every item of it removed,
then a white page in the light theme tried and dropped). It has nothing of its own, so the
page's fixed Aurora shows through it as behind the hero, and it carries the hero's guide lines
and dots, held until the page is half in view so they draw in as the hero's do; it is
decoration, hidden from the accessibility tree. Rebuilt in `web/src/landing.tsx` like the hero,
so no package enters: no gsap, no `dangerouslySetInnerHTML`, no font from another host, none of
the demo copy. On it "Let's get started" stands a little above the middle guide line: half a
second after the page comes into view its words rise like the hero's, hold one and a half
seconds and sink back by the same keyframes run backwards, last word first, and the chat
rises in from `startedGone`, when all of it is gone; under reduced motion it never shows
(2026-10-18, owner: in sync with the chat; then every animation of the landing at twice its
speed).
That page is the onboarding chat (`web/src/chat.tsx`), v0 scripted: the opening, four suggested
questions, a link to the newest evening and every answer are fixed English text without a
digit, and a typed question finds its answer by keyword or gets the honest unknown; no model is
called while "LLM calls" stays Deferred. The bot's lines decrypt through `EncryptedText`
(`web/src/components/ui/encrypted-text.tsx`, rebuilt from a 21st.dev paste, no package added,
the real text read out once), 8 ms a letter, in the visitor's colour; the conversation scrolls
inside the page, so the page and its lines never move, and an empty glass footer stands at the
page's foot. It writes in the hero title's spaced capitals, semibold only in the suggestions and
the question box (2026-10-18, owner: the landing's second page becomes a chat; sign-up, the
model router and logging free text undecided).

## Agent tooling, docs, CI and checks

- **Tooling and CI** ([09-08][ci]). Claude Code is the only agent tooling ([09-09][cc]). CI runs
  `make install`, `make check` and `make test` on push and pull request, read-only, SHA-pinned,
  without services or browser tests; a green run is not numeric correctness.
- **Docs** ([09-24][doc]; 2026-10-15, #43: agents got lost in 281,000 words of history). This file
  is the record; the ADR, the worklog entries before #43 and the reviews are under the tag
  `docs-archive-2026-10` (`git show docs-archive-2026-10:docs/<path>`); no file or entry has a
  size cap, each still written short (2026-10-17, the owner: the caps squeezed the records); a
  link points at a section here, a tag URL only at evidence with no home in the tree. The
  English design set replaced the Turkish document (`git show 7f767f1:swingtrade-system-design.md`,
  [09-09][en]); the per-area table in
  [`design/README.md`](design/README.md#which-files-to-read-per-area) is the one reading list,
  naming each area's section here.
- **Work order** ([09-14][wo]). [The table](design/06-mvp-scope.md#work-order) is the only copy: IDs
  are never reused (one ID moved: M4-03 became M7-02 on 2026-10-18, when the owner put #51 and
  its two siblings in the new milestone M7 Cloud), the row order is the order, blocked-by links carry real dependencies, every
  closed row keeps one line (2026-10-15, #47–#49, when 06 had a 15,000-character cap), and an issue
  that must be split stays open as the parent; with none open, the owner picks the next
  ([09-24][doc]).
- **Skills** ([09-14][pl], [09-14][ca]). One skill per job (root `CLAUDE.md`). Deferred:
  project-settings hooks, planning-with-files' autonomous and gated modes, writing skill subagents.
- **Visibility** ([10-07][lr]): Fuat's rules need a private repository; no trade record enters it.

### Local infrastructure and agent tooling

- `compose.yaml`: PostgreSQL only, a named volume, a loopback port and a locally supplied password;
  `make check` never touches the database, the `postgres` tests of `make test` do.
- `.claude/settings.json` (committed, secret-free) is the list: verification commands and read-only
  `gh` queries allowed; `.env` files, secrets and keys, the claude.ai connectors and the MCP tools
  of synced plugins and of Gmail, Google and GitHub plugin servers denied; unused plugins disabled
  ([09-25][sp]). `git diff`, `log` and `show` have no allow rule and their `--output` forms are
  denied, as is any command naming the fetch script (2026-10-16, #44: defence in depth beside a key
  no agent holds); `scripts/check_scaffold.py` fails on a wildcard allow rule for them or a missing
  `--output` deny. `.env` stays unread only because Claude Code applies `Read(.env)` denies to git's
  path arguments, which the #18 probe re-checks; a new file's whitespace check is `git diff
  --no-index --check /dev/null <file>` ([#18][gr]).
- `/work-issue` is the only project skill: user-triggered, with two read-only review subagents and
  no hooks. There is no database, market-data or GitHub MCP server; `gh` is used directly.

[ps]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#presentation-skeleton-2026-09-07
[dec]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08
[utc]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08
[ci]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#minimum-ci-2026-09-08
[cc]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#claude-code-replaces-codex-2026-09-09
[en]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#english-design-set-2026-09-09
[llm]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#llm-watchlist-grade-2026-09-09
[core]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#core-contracts-schema-migration-runner-and-the-swing-cli-2026-09-10
[fix]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#synthetic-fixtures-and-file-only-ingestion-2026-09-10
[fun]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#daily-funnel-and-base_reclaim_v1-2026-09-11
[r10]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#daily-funnel-review-follow-up-2026-09-11-issue-10
[s4]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#closed-bar-aggregation-the-reclaim-state-machine-and-original-replay-2026-09-13-issue-4
[r11]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#review-follow-up-of-1-and-2-2026-09-13-issue-11
[r12]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#stage-6-and-replay-review-follow-up-2026-09-13-issue-12
[d5]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#demo-cli-run-persistence-and-reports-2026-09-13-issue-5
[pl]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#plugin-skills-planning-with-files-ponytail-and-mattpocock-skills-2026-09-14
[ca]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#context-audit-plugin-guard-hosted-runner-scope-and-six-plugins-disabled-2026-09-14
[wo]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#work-order-plan-ids-milestones-and-blocked-by-links-2026-09-14
[a6]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#offline-acceptance-suite-the-stage-6-session-guard-and-the-demo-timing-2026-09-14-issue-6
[c7]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#session-calendar-nyse-v1-and-packaged-tzdata-2026-09-15-issue-7
[c13]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#stage-6-completeness-instant-2026-09-15-issue-13
[b8]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#browser-scenarios-2026-09-16-issue-8
[ik]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#one-inputkind-vocabulary-2026-09-22-issue-14
[doc]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#post-mvp-documentation-refresh-2026-09-24
[sp]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#synced-plugins-disabled-2026-09-25
[gr]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#git-allow-rules-2026-09-25-issue-18
[pf]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#pre-feed-decision-round-the-sector-cut-two-comparison-edges-and-the-golden-master-re-pin-2026-09-30
[lrh]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#the-second-golden-master-2026-10-15-issue-42-follow-up-c1
[s19]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#stage-1-sector-cut-unknown-2026-09-30-issue-19
[t20]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#revision-tie-refused-and-the-membership-valid_to-pin-2026-09-30-issue-20
[lr]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#fuats-setup-leader_reclaim-gates-zero-weight-context-and-stop-reference-levels-2026-10-07
[w28]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#closed_intervals-takes-a-sessionwindow-only-test-only-aggregation-helpers-removed-2026-10-09-issue-28
[fu]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#fuats-follow-up-answers-and-16-closed-2026-10-10
[cx]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#the-context-section-and-block-2026-10-13-issue-37
[rl]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#the-reference-levels-beside-each-v2-event-2026-10-13-issue-38
[im]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#the-dated-index-membership-and-the-universe-gate-2026-10-14-issue-40
[rv]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md#report-v3-2026-10-15-issue-41
[adr]: https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/architecture-decisions.md
