# Current decisions

The decisions in force, area by area. A new or changed decision goes into its area as one line with
`(YYYY-MM-DD: reason)` and replaces the line it changes. Reasons and history before 2026-10-18 are
under the tags `docs-archive-2026-10-18` and `docs-archive-2026-10` (`git show <tag>:docs/<path>`).
The setups' numbers and rules are in [`design/`](design/README.md). **Open**: left for later on
purpose, with what it waits on.

## Tool choices left open by the design

| Choice | Rule |
|---|---|
| CPython 3.14, uv (pinned by `[tool.uv] required-version`) and Hatchling | A small installable `src/` package with locked dependencies. |
| PostgreSQL 17 and psycopg 3 | Plain SQL adapters and numbered SQL migrations; no ORM or migration framework. |
| Standard-library `Decimal` | Under decimal-v1 ([Contracts](#contracts-decimal-v1-and-utc-v1)); no array library. |
| jsonschema | The manifest, claim, setup and calendar files against the Draft 2020-12 schemas in `schemas/`, through `swing.infrastructure.schemas`; `$schema` URLs are never fetched. |
| tzdata (packaged) | The zone data ([Stage 6](#stage-6-sessions-and-calendar)). |
| Ruff and strict mypy | Static checks only; `DTZ` flags naive datetimes; `tests/typecheck/trust_boundary.py` is the type boundary's negative fixture. |
| FastAPI, Pydantic and Uvicorn | The HTTP layer under `src/swing/api/`. |
| React/TypeScript, Vite, Zod, Oxlint and Prettier | `web/`, a separate npm package. |
| Tailwind CSS v4 and shadcn/ui (`radix-nova`) | The look of `web/`: a neutral palette with one accent as `--primary`, root font 112.5 % from `sm` up, column `max-w-6xl`, Geist Mono bundled from `@fontsource-variable/geist-mono`. A component enters by the `web/CLAUDE.md` intake rule. |
| Playwright | Desktop and mobile against the real local API and proxy, and against the production build under `vite preview`. |
| Local raw files | Parquet and DuckDB wait for real data volume. |
| Supabase Storage over REST, through stdlib `urllib` | The cloud home of the evening sets and of a run's evidence; no SDK. |
| Vercel Hobby and Supabase Free | The [evening job](#evening-job): one Python function and its daily cron in Vercel's job project; the site, the static build of `web/` and the API's function, in its web project ([Web app](#web-app)); PostgreSQL 17, Storage and Auth in Supabase. |

Every module under `src/swing/` holds working code; a package `__init__.py` holds a docstring only.

## Deferred

- GitHub Actions beyond the minimum CI and every hosted or scheduled agent automation (scheduled
  reviews, review actions, Dependabot); production jobs but the evening job; Claude Code hooks in
  the project settings; planning-with-files' autonomous and gated modes; skill subagents that write.
- Live feeds, LLM calls, social ingestion, real result APIs, queue workers, notifications,
  access beyond the owner's and Fuat's accounts, and provider SDKs. Not deferred: the owner-run
  historical fetch and the read-only evening routes (2026-10-16), the evening job on Vercel
  (2026-10-20: the evening scan runs unattended), the evening views on tradedss.com for those two
  accounts (2026-10-22: Fuat sees the results in his own browser), the
  [evening job's alarm](#evening-job) (2026-10-31), the track record's
  [time stamp request](#storage-settings-and-migrations) (2026-11-30: a public authority's signed
  time proves to anyone that an entry existed then). Broker orders are outside the product.
- The `universe_snapshot` and `corporate_action_revision` tables and the as-of read adapters for bars
  and memberships: the stored canonical document holds the universe evaluations, the raw archive
  pinned by the run configuration the corporate actions; the original run reads the archive.
- A point-in-time review skill, until real verification scripts exist for it to run.
- Observability and cost guards for the live pipeline: bar age, close-to-evaluation and notification
  latency (target p95 ≤ 120 s), data- and ingestion-quality counters, token cost per source (warn at
  80 % of budget, stop at the limit), retention-job latency; off-host backup with a monthly restore
  drill (RPO ≤ 15 minutes, RTO ≤ 4 hours); leased job locks; the ingestion
  pipeline's human-review queue. A fetch already counts absent symbols and sessions and stops on a
  provider error.
- The earnings- and news-driven gap risk as an open field requiring user review (never an emitted
  "no risk"), and measuring symbol precision and extraction quality on human-labelled held-out
  samples.
- The LLM watchlist grade column ([Untrusted text and claims](#untrusted-text-and-claims)).
- Licensing ([Open decisions](design/06-mvp-scope.md#open-decisions)): the owner's reading there
  is the default. The data providers are Alpaca and, for VIX, Cboe.

Dependency downloads, explicitly requested GitHub issue operations and HTTP checks against the
local app are not the live calls root `CLAUDE.md` rules out ("Architecture and scope").

## Contracts, decimal-v1 and utc-v1

The normative text of both contracts, implemented by `numeric.py` and `timebase.py`.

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
validation of external values is `contracts.py`, which reads market numbers only as
`MarketDecimalText`.

- **Hashes.** Canonical JSON (sorted keys, no whitespace, ASCII escapes) under sha256;
  `canonical_numeric_text` is the one numeric form; a bar revision hashes its OHLCV texts as
  received and its `is_closed`. The dataset manifest hash includes the `feed`; the run manifest hash
  never includes the run id, the clock times or the result hash; a dirty tree is recorded, never
  presented as the commit; a run record requires the calendar and tzdata versions.
- **Constructors.** Every vocabulary maps an unknown value to `ContractError`; bar values carry at
  most eight decimals within 28 digits; instrument ids and feeds refuse `|`; a run id (`run-` plus a
  uuid4 hex) refuses `:`, so `<run id>:<instrument id>` is injective. The schema owns NULL-ness,
  vocabularies, ordering and ranges; the constructors own non-empty text, the decimal-v1 quantum and
  the hash texts.
- **Input kinds.** `types.InputKind` owns the seven kinds; every dispatch over it is an exhaustive
  `match` ending in `assert_never`, with mypy's `exhaustive-match` on.

## Storage, settings and migrations

- **Settings.** An empty `POSTGRES_*` value is unset and the password stays out of every text. An
  optional `POSTGRES_SSLROOTCERT` names a root certificate and makes every connection TLS
  `verify-full` against it; unset, libpq's default stays (2026-10-19: libpq's `prefer` never checks
  the server).
- **Database.** Compose PostgreSQL 17 on loopback, on a network that is not `internal`; in
  production Supabase's, through its shared pooler in session mode (IPv4, port 5432, user
  `postgres.<ref>`), so session advisory locks and prepared statements work (2026-10-19). Every
  connection sets and checks `TimeZone=UTC`; every instant passes `to_utc_instant` before it is
  bound. A refused session raises `DatabaseSessionError` without a chained cause and pytest runs
  with `--tb=short`, so no traceback prints the password.
- **Migrations.** [`migrations/README.md`](../migrations/README.md) holds the rules;
  `swing db upgrade` and the evening job, before each fire's decision, are the callers (2026-10-19:
  no production password on the owner's machine).
- **One idempotency policy per addressing scheme.** `database.ENSURED` names each table's identity,
  compared columns and first-observation metadata; `_ensure` inserts `ON CONFLICT DO NOTHING`,
  raising `StoredRecordConflict` if the stored row differs. `raw_object` compares size and media
  type, `bar_revision` its `interval_end`, `quality_status` and values, never receipt metadata;
  `claim` and `signal_event` compare nothing; identity rows compare every non-key column,
  `setup_version` only `definition_hash`, `track_record_entry` its bytes, `track_record_time_stamp`
  its token. A dataset identity known under another hash is refused
  before writing. Revisions are selected by `series.select_bars`'s rule, never by id.
  `index_membership` keys on `known_at` too, so a later row is a revision.
- **Results.** `persist_run` writes one run in one transaction and re-hashes the stored document,
  which holds values and thresholds. CHECKs hold the status rules, the finality and the funnel
  reasons; `feature_value` and `market_session` stay unwritten. `stored_run_for` finds a setup's
  stored run by its result's `snapshot.session_date`, the engine's own `d` (2026-10-19: no
  migration).
- **Raw archive.** `SWING_RAW_DIR/<hh>/<sha256>`, written once and re-hashed on store and on read; a
  mismatch is an error, never a replacement. An archive names every hash it stored
  (`RawArchive.stored`); a run works in a local directory, and `publish_run` then copies exactly
  those objects, write-once, to the `raw` bucket as `raw/<hh>/<sha256>`, and the dataset directory
  under `datasets/<dataset_version>/`, eight uploads in flight at once; the dataset's
  manifest.json goes alone once every other object has answered, and a failed upload stops the
  publish before it (2026-10-22: one at a time, a fire's some 700 uploads took about 0.2 s each).
  Replay reads a local archive.
- **Evening-set store.** `EveningStore` lists sets newest first with a change token, reads a set's
  members as bytes and publishes a set. `LocalEvenings` is the evening root (token: the lstat
  signature); `SupabaseEvenings` is the `evenings` bucket: `sets/<name>/<member>` and the manifest
  `manifests/<name>.json`, uploaded last, a set listed once its manifest exists. A set is named by
  its fetch instant; a publish is write-once in both adapters: an existing name or an incomplete set
  is refused before anything is stored, and a Storage object is never replaced (a second POST is
  HTTP 400 `KeyAlreadyExists`; equal stored bytes count as present). Supabase objects are gzip
  (level 9, mtime 0) under `<name>.gz`, every hash over the plain bytes; the adapter calls only
  `https://<ref>.supabase.co`, repeats only the server's short code and cuts the key and the token
  from every error. The job holds the publishable key and a dedicated Auth user's password, signs in
  by Auth's password grant and reads the owner's dashboard uploads in the private bucket `inputs` as
  they are; the policies give that user INSERT and SELECT on `evenings` and `raw`, SELECT on
  `inputs`, the site's two accounts SELECT on `evenings` alone, nobody UPDATE or DELETE (2026-10-22:
  the evening views read the evening sets and nothing else). A Supabase read asks the manifest, the
  member list, then the members at once, and one `SupabaseStorage` holds at most 8 requests in
  flight however its callers' pools nest (2026-10-31: sequential reads made every view wait, and
  a listing's nested pools would reach 40). A Supabase set whose prefix holds a `set.json.gz`, or
  whose manifest or member does not gunzip, reads as incomplete and is listed refused
  (2026-11-06: one damaged member failed a whole listing page, and a stray set.json replaced the
  published manifest). A request Storage throttles (HTTP 429) or fails on its side (500, 502,
  503, 504 or its own 544 `DatabaseTimeout`) is sent again after 0.5, 1, 2, 4 and 8 s, then
  fails; any other answer, another 5xx included, is final (2026-10-20: a burst of uploads met
  `SlowDown`; 2026-11-22: a fire's evidence publish stopped on one HTTP 500 `InternalError`, and
  an upload sent again finds a stored try's object there). Six tries of a 504 or 544 that comes
  only after the server's own wait, each up to the 60 s socket timeout, can carry a fire past its
  300 s, and the deadline then alarms without its status line (2026-11-22: the owner accepted it;
  none has been seen).
- **Track record** (`calculation/track.py`, `infrastructure/track.py`). One `track-record-v1` entry
  per evening and setup version, canonical JSON: the run (`d`, setup id and version, definition
  hash, result hash), the evening's signals (rank, instrument, trigger, stop), the outcome of each
  signal the entry before it follows (status, entry price, exits, result), and the sha256 of the
  entry before it in the setup's one chain, whatever its version, null for the first. An open,
  pending or unknown outcome is stated again in every entry, a closed or not-triggered one once; the
  chain's order is the session, then the version's name as text (`v10` before `v2`). An entry is
  written once by setup, session and version (equal bytes count as present, other bytes are refused,
  nothing is replaced), as its exact bytes, in the table `track_record_entry` and in the private
  bucket `track` as `<setup>/<d>.<version>.json`, which only the job user may INSERT and SELECT,
  each beside its [time stamp](#storage-settings-and-migrations) token once granted; an
  entry written later for a missed evening forks the chain. `swing track verify` checks one setup's
  chain from a directory or the table: each entry canonical, on a calendar session, held once,
  naming the entry before it, stating the outcome of each signal that entry follows, in order, and
  no other. It prints counts, or names the first failing entry by setup, session and version, never
  an instrument or a price; a link to no entry there names the entry before it as changed or one
  between them as missing, which a chain cannot tell apart. A missed evening shows as a gap once a later entry exists; a removed last entry
  shows as an earlier last session, or by the token it left (2026-11-29: the owner wants each
  method's record kept from its first evening, losers included, shown to nobody and provably
  unchanged; the owner's four answers, each the recommended one: the bucket `track`, the command
  beside `swing verify`, an open outcome stated every evening, two versions of one evening in their
  names' text order).
- **Time stamp** (`calculation/timestamp.py`, `infrastructure/track.request_time_stamp`). An
  entry's sha256 goes as a DER `TimeStampReq` (version 1, SHA-256, the certificate requested, no
  nonce) in one POST to exactly `https://freetsa.org/tsr`, a constant, through stdlib `urllib`
  with no redirect followed and a 10 s socket timeout; another address sends nothing. A granted
  reply's token stamping that sha256 is kept as the authority's bytes beside its entry, written
  once as the entry is: the table `track_record_time_stamp` and `<setup>/<d>.<version>.tst` in the
  bucket. Any failure is one printed line `time stamp: <reason>`, no token and no retry; a later
  entry's token covers the entry through the chain. The package reads a token's time and imprint,
  never its signature, which the owner's `openssl ts -verify` checks against FreeTSA's
  certificates in `certs/` ([development](development.md#the-track-record)). `swing track verify`
  prints each token's time and imprint match before the counts, which gain `stamped` and
  `unstamped`, and names an imprint mismatch, a token that does not read, a second token beside one
  entry and a token beside no entry (2026-11-30: the secret key could rewrite and relink every
  entry; the owner's eight answers, each the recommended one: FreeTSA at a constant address, a
  minimal DER reader, no nonce, 10 s, its certificates committed, a table of its own, a token
  beside no entry named, the four test seams).

## Market-data ingestion (file-only boundary)

- **File-only.** `swing ingest` and `ingest_dataset` call no provider, model, network or subprocess.
  Every file's bytes are checked against the manifest before the first write; inputs load kind by
  kind, one transaction each; bars load under the manifest's `feed`.
- **Providers.** No module calls a model; only `ingestion/alpaca.py`, run by the owner's
  `scripts/fetch_alpaca.py` or by the evening job, calls a provider (rules: design 02
  [Provider notes](design/02-data-model.md#provider-notes-alpaca-and-cboe)). A provider's error
  text keeps its first 300 characters, each key value cut whole, the longest first, and a key's
  start that the read cut short cut as well (2026-11-10: nested keys or a long echoing body let
  part of a key through). A key value holding whitespace or a control character is refused by its
  variable's name before any provider request (2026-11-10: a stored trailing newline reached an
  error text in a quoted form no cut matched).
- **Bar files.** `fixture-csv-v1`: header-matched columns, decimal text with at most eight decimals,
  instants through `parse_instant_text`. Any malformed part rejects the whole file, which keeps its
  `raw_object` and a `rejected` attempt; so does a row received or ready after its raw object. A
  missing session is absent, never a zero bar.
- **Errors.** Manifest, schema and infrastructure failures are an `IngestionError` naming the input;
  only a file's own faults become its `rejected` attempt.
- **One feed per run**: a bar of another feed is never a revision of the same bar.
- **Dataset writer.** `dataset_writer.write_dataset` writes a dataset directory from one
  `DatasetContent`, or nothing: in a temporary sibling it writes and loads `manifest.json` first,
  checks the rest with `check_dataset` (the file checks of `swing ingest` short of the database) and
  renames a new target into place; an existing target keeps its other files. A bar file is received
  and ready when its last row is; instants are written to the microsecond, prices from `Decimal` or
  `int` only.

## Untrusted text and claims

- **Claims.** Schema first, then code: instants through `parse_instant_text`, the evidence a
  non-empty span of the note. The result is `LLMExtractedRawData` only
  ([Type boundary](#type-boundary)); the note is archived byte-identical.
- **Rights.** A source whose collection or storage right is false is refused before any write; the
  display right gates the reports; model transmission stays false.
- **LLM watchlist grade**, post-MVP. A tool-free call may grade each row from its computed values,
  reason codes and dated context at `as_of`, under design 04's injection controls; the grade is
  stored as proposal data on an `extraction_run` and shown escaped as its own zero-weight column.
  Replay never calls the model; a missing grade shows as missing; a ranking weight needs its own
  decision after time-ordered validation. **Open:** the grade scale and fields, once a real
  extraction run exists.

## Daily funnel and versioned setups

- **Engine and status.** `evaluate_daily` writes nothing; missing data makes the affected
  evaluations UNKNOWN, never an aborted run. Every stage runs for every universe member: FAIL on a
  known failure, else UNKNOWN on a missing input (named), else PASS, the first failing, else
  unknown, check being its reason; a zero denominator is UNKNOWN. Stage 5's prerequisites are design
  03's, design 07's under the `gates` `leader_and_market`, design 08's under `move_and_base`.
- **Universe gate and gap rule.** A stock whose universe evaluation is FAIL or UNKNOWN is outside
  every sector population, so one stock's missing data can move another's status. A missing session
  bar inside a window makes that feature UNKNOWN. **Open:** both reopen with a later setup-research
  issue's survivorship decision. Under `universe.index_ids` a binding counts when its last row known
  at `as_of` is valid then; v1 names none and keeps NYSE + NASDAQ.
- **Price bases.** Raw for the universe close and dollar volume; split-adjusted for close, SMA, EMA,
  ATR, base, pivot, boundary, width, volume ratio, direction, the largest rise and higher lows
  (2026-11-23: both read highs and lows as levels), the stop and the ADR it is compared with
  (2026-11-24: the stop is `d`'s low, a level); total-return for R20/R60, the ranking return,
  the gain ranks and the relative-strength differences.
- **Sector selection.** Qualify: the setup's `sector` thresholds (design 03 stage 1); order: RS20,
  then sector id. A passing sector at position `p`, with `u` UNKNOWN sectors that could outrank it,
  is selected with `selection_rank = p` when `p + u ≤ max_sectors`, UNKNOWN `sector_cut_unknown`
  when `p ≤ max_sectors < p + u`, else FAIL `sector_beyond_cap`. A membership is valid on
  `[valid_from, valid_to)`.
- **Leader cut.** `ceil(0.20 × n)` (or `floor`), or the fixed count a count-form file names, by
  `R60(stock) − R60(proxy)`, then id; with `u` unknown, positions between `count − u` and `count` are
  UNKNOWN `leader_cut_unknown`. The count form's one trend leg is `C > EMA_n`, strict, over design
  07's `5n`-close EMA.
- **Splits.** Design 03's
  [corporate-action status](design/03-funnel-and-reclaim.md#the-frozen-setup) applies; a split
  resolves when raw and adjusted closes reconcile through the cumulative factor within the adjusted
  close's quantum; dividends never gate.
- **Ranking and cutoff.** `base_reclaim_v1` ranks by design 01
  [Deterministic ranking](design/01-architecture.md#deterministic-ranking), `leader_reclaim` by
  [design 07](design/07-leader-reclaim.md#stage-5-ranking-and-stage-6), `move_and_base` by the
  ranking window's total return, then id; the first `max_rows` rows each freeze a
  `SetupInstance`. `d` is the last session closed by `as_of`; the next listed close is
  the expiry, and without one stage 5 is UNKNOWN `next_session_unknown`. The setup's validity bounds
  apply to `as_of`.
- **Revision selection.** `series.select_bars` takes closed `ok` revisions ready by the cutoff, then
  the greatest `ready_at`, `received_at` and `content_hash`; two revisions equal on all three but
  differing in `interval_end` are refused, naming the key.
- **`leader_reclaim`** is the main setup; its rules are in [design 07](design/07-leader-reclaim.md)
  and `setups/leader_reclaim_v1.json`.
- **`momentum_breakout`**'s rules, sources and features are in
  [design 08](design/08-momentum-breakout.md) (2026-11-23: one design file for the method). Its
  rising average looks back one session (`k = 1`), its higher lows compare equal parts and its
  gain rank ranks the known members and counts the unknown ones (2026-11-23: `k = 1` makes
  "rising" the newest close above the close `n` sessions earlier, equal parts need no swing-low
  width, and an unknown member changes nothing while the rank gates nothing). **Open:** whether
  an unknown return makes a gain rank it could change UNKNOWN, as at the leader cut, waits for a
  gate on the rank; none exists.
- **`move_and_base`** (2026-11-24: the owner's six answers, each the recommended one) is the
  `gates` form of `momentum_breakout`. Stage 2 is the move, the leader section's third form;
  stage 3 is the base (width, ATR ratio, higher lows) and the trend (`d`'s close above each simple
  average, each rising), in that order; stages 1 and 4 are context, and so is stage 3's volume
  ratio, recorded when known and never compared (his pages state no volume rule). No market gate
  (his pages give no number). Stage 5's trigger is the pivot (he names no daily level), its stop
  `d`'s low; a stop width `(P − S) / P` at or below 0 or above the ADR fails (his R25). Rows rank
  by the ranking window's total return, then id, read at stage 5 so that an unknown one never
  makes the move unknown; the gain ranks sit beside the snapshot, never in a stage's `missing`, as
  they gate nothing. The form's keys sit in the section of the stage
  reading them, the exits' in stage 5's `setup` (2026-11-26: stage 5 freezes the signal they
  close), are refused under another form, and the market and context sections are refused
  under it. It has no stage 6 (its entry is the daily trigger).
- **Sizing.** An optional `sizing` section of the definition, a nominal `account_size`, the
  `risk_per_trade` fraction and the `max_position` fraction, enters the definition hash and is read
  by no stage; the builder refuses an account at 0, a risk at 0 or the whole account and a position
  at 0 or above the whole account, as it bounds `sale_fraction`. `momentum_breakout_v1`'s numbers
  and the source of each are its file's approval note; the keys design 08 names no number for take
  `leader_reclaim_v1`'s values (2026-11-28: the owner's round, each answer the recommended one; the
  track record stamps the sizing from its first evening, and the computation comes later).
- **Gate funnel.** Under the `gates` key `gate_funnel` counts, per step of `leader_and_market`
  (universe, leader, market, stage 5) or of `move_and_base` (universe, move, base, stage 5;
  2026-11-24: named for what they gate; `FunnelStep`, never a `Stage`), the instruments that passed
  every earlier step and how many pass, fail or are unknown; under `leader_and_market` the run's
  market verdict decides every leader, an UNKNOWN stops an instrument apart from a FAIL, and the
  stages no step reads are context. An instrument the universe fails on its type
  (`universe_instrument_type_excluded`: a sector fund, the benchmark, the market's index or
  volatility) reaches no step. A repeated (stage, instrument) evaluation, or an instrument past a
  step without the next step's evaluation, is refused by name. One check in `setup.py`,
  `check_gates_and_context`, applies the gates and context rules for the builder and for
  `evaluate_daily`, so a definition built in code without the market section is refused as the
  builder refuses it (2026-11-06: an input or definition built in code was counted silently or ran
  stage 5 on the leader alone; 2026-11-10: the refusal was copied in both).
- **Market gate.** `market_legs` gives each leg its own PASS, FAIL or UNKNOWN by the gate's strict
  comparisons on the eight-decimal values (a missing value makes its leg UNKNOWN), and
  `MarketLegs.pair` derives the (status, reason) pair stage 5 reads from them, never stored beside
  them (2026-11-10: two hand fixtures held a pair their legs contradicted). The snapshot carries
  the run's `MarketGate`: both legs and the compared values, each quantized once and stamped with
  the index's or volatility index's id or named missing, beside the setup's maximum.
- The gate funnel and the market gate sit outside the canonical document and the run record.

## Stage 6, sessions and calendar

- **Calendar and zones.** A run derives its sessions from `calendars/nyse-v1.json` (parsed strictly:
  UTF-8, no repeated key) over the dataset's coverage; a date outside the calendar is a
  `ContractError`, never guessed. Zone data comes from the locked `tzdata` package
  (`timebase.packaged_zone`, never `TZPATH`), the one file read inside `calculation/`;
  `timebase.local_instant` is the one wall-clock entry. `session_calendar.final_session` (the last
  session whose daily bar is final by an instant: 20:15 local, after an early close too),
  `next_session` and `closed_not_final` (the final instant of a session closed but not yet final)
  are the session window of the fetch and the evening job; the fetch refuses that window as the job
  skips it, at its start and again at its last reply, the dataset's as_of (2026-10-21: inside it the
  fetch's `d` is the session before the run's cutoff session, so the dataset lacks every bar the run
  reads; 2026-11-10: a fetch started seconds before a close ended inside the window).
- **Bars.** Intervals come from a `SessionWindow` (design 03's counts; a holiday has no window); a
  span that is not a whole number of them is a `ContractError`. A 30-minute bar exists only when
  every minute has a closed revision and the interval ends by the cutoff
  (`interval_bars_from_minutes`); no partial bar. `RECLAIM_TIMEFRAME`, `RECLAIM_PRICE_BASIS` (`raw`)
  and `RECLAIM_COMPLETION_WAIT` are contract constants.
- **State machine.** Its rules are in
  [design 03](design/03-funnel-and-reclaim.md#stage-6-the-30-minute-reclaim-state-machine); a close
  below the invalidation boundary is INVALID `base_broken`; RECLAIMED and INVALID are terminal.
- **Completeness.** A session is complete at `close_at` plus the wait. Before that instant an
  unavailable interval is UNKNOWN `interval_pending`, from it INVALID `interval_missing`, and every
  input is read as of the instant, so later data changes nothing. A row whose setup expires by the
  snapshot's `as_of` is refused.
- **Guard and splits.** A minute between listed sessions (as of the instant) makes the row UNKNOWN
  `session_unknown`; minutes ready later go unseen, and extended-hours minutes make rows unknown
  until an adapter filters them (`ponytail:` in `sessions.py`). Without a corporate-action source no
  row triggers; a split due by the reclaim session is INVALID `split_pending`, one by `d` learned
  after the daily cutoff INVALID `split_unresolved`; dividends never gate.
- **Event and finality.** The event key hashes the nine identity fields only, so a corrected
  revision cannot add a second event. Final: RECLAIMED, INVALID (`base_broken`, `split_pending`,
  `split_unresolved`, `interval_missing`) and EXPIRED; every UNKNOWN is open; any other triple is a
  `ContractError` (`finality.py`, CHECK 0006), as is a snapshot naming one instrument twice
  (2026-11-10: its finality was the last row's, and only the database refused it). **Open:** the
  no-trade minute and pre-instant finality wait on the owner.
- **Data-quality failures**: design 03's trigger list, a holiday and a wrong session or zone, each
  mapped to a test.
- **Simulated trades** (`calculation/trade.py`): only `momentum_breakout`'s signals are
  simulated, read from a `canonical-output-v3` result (another contract is refused by name, never
  read as no signal), on a later dataset's raw bars; every other setup's entries, stops and exits
  stay manual. A signal lives one session, the session after `d`: not triggered when its high is
  not above the trigger `P`; else entered at `P`, or at the open above `P` however wide the gap,
  the initial risk `entry − S`; stopped at the stop `S` the same session, −1 in multiples of that
  risk, when its low is at or below `S`, as a daily bar cannot show which came first. That session
  after the later dataset's last final session is pending; without its raw bar, or with a split
  effective after `d` through it whenever learned, unknown; both counted, never filled or
  rescaled. **Exits** (`trade_outcomes`, under the setup section's `sale_session`,
  `sale_fraction` and `trail_window`, keys of `move_and_base` alone): each session from the
  entry's, in this order: a decided trail exit leaves at its open; the stop takes all that is
  held, at the open when it opens at or below the stop, else at the stop when its low reaches it;
  at the close of the `sale_session`-th session, the entry session the first, `sale_fraction`
  leaves and the stop moves to the entry price; from that close on, a close strictly below the
  simple average of the last `trail_window` raw closes, compared at eight decimals, decides the
  exit at the next session's open. The result is `Σ fraction × (exit − entry) / (entry − S)`,
  quantized once after the sum. Closed when all has left; pending while the sale's session or a
  decided exit's open lies after the last final session; open when the rest is held there after
  the sale; unknown at a missing bar or a split effective after the oldest close read through a
  session read; each counted, never filled. A forward return from a fixed reference price is a
  measurement, not a simulated trade ([Forward measurement](#forward-measurement)) (2026-11-25:
  the owner's method enters on the daily trigger; the owner's four answers, each the recommended
  one: one session as the frozen setup's expiry, a high strictly above, raw bars, a stop touched
  at or below; 2026-11-26: the owner's method sells half at the third session's close and trails
  the rest on the 10-session average; the owner's four answers, each the recommended one: the
  entry session counts as the first, the trail exit at the next open, a split among the averaged
  closes before the entry unknown too, pending before the sale and open after it).
- **Reference levels**: design 07's
  [Stop reference levels](design/07-leader-reclaim.md#stop-reference-levels) and its session VWAP
  to the signal ([Notation](design/07-leader-reclaim.md#notation)), null without volume.

## Replay and verify

- **Result.** `canonical-output-v1` wraps the snapshot and the `reclaim` part; its sha256 is the
  result hash, and execution identity (run id, instance ids, clock times) never enters it. A rule
  change that adds no field keeps the version; a stored run reaching the changed case then replays
  as `diverged`. Replay and verify accept each output version against its setup
  ([design 07](design/07-leader-reclaim.md)). `canonical-output-v3` (2026-11-24: the signal and
  the gain ranks are new fields) is `move_and_base`'s: v2's document with a nullable sector and
  relative return, each row's ranking return and stop, and the snapshot's gain ranks; `report-v6`
  renders it ([Reporting](#reporting-and-artifacts)).
- **Run record.** `run-record-v3`, refusing v1 and v2 by name. `RunConfiguration` (`snapshot_as_of`,
  feed, benchmark, proxies, `calendar_hash`, the corporate-action hash, the stage-6 constants, and
  the index and volatility ids only when set) gives the `configuration_hash` (fixture: 406 bytes,
  `b8f4452e…c156`). The manifest's `as_of`, the stage-6 cutoff when stage 6 ran, is the run's whole
  information boundary. Every recorded hash is recomputed on load; a configuration feed other than
  the dataset's is refused.
- **Outcomes.** `incompatible`, `non_reproducible` (a missing or damaged object, a parse or contract
  error, another calendar or tzdata release; nothing substituted), `reproduced`, `diverged`,
  `unverified`. A dirty tree matches no revision.
- **Golden masters.** `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`), `LEADER_RECLAIM_RESULT_HASH`
  (`7a16b632…0c3b`) and `MOMENTUM_BREAKOUT_RESULT_HASH` (`f350be22…061e`) are engine-produced
  pins, and the demo report bytes in `test_reporting.py` renderer-produced ones: a new value comes
  only in its own change, after the owner has reviewed the `compare_documents` difference. The
  demo dataset (`fixtures/demo/`, manifest hash `de0b542f…50b8`, reproduced byte for byte by
  `scripts/generate_demo_fixtures.py`) and `base_reclaim_v1` stay frozen for them (2026-11-30:
  the owner reviewed `momentum_breakout`'s first end-to-end result, two runs equal under
  `compare_documents` and each stock where its README's hand table puts it, before its pin).

## CLI, runs and result persistence

- **Commands.** `swing db upgrade | ingest | demo | replay | verify | measure | track verify`: exit
  2 for usage or a bad `POSTGRES_*` setting, 1 for any other failure, never a traceback;
  `cli.exit_code` gives a failure the same status for the evening job, and `run_demo` returns
  the engine's `d` and its market gate beside the counts and stored hashes (2026-10-19: the job's
  status line parses no text and recomputes no gate).
- **Runs.** `replay.original.record_original_run` is the original run in one call through the
  replay's own calls: it mints the run id, reads the clock at the start and the finish, and derives
  the setup's identity, output contract and tzdata release; its `RunContext` holds the code revision
  and dirty flag as plain values, so no replay or reporting module loads a network or process module
  (checked in a fresh interpreter each). `runs.py` refuses a stage-6 cutoff before the daily one,
  checks the output before any database work, ingests, makes that call, stores the run, then swaps
  its own `--output` set in whole. `swing replay` reads no database (`run.json`, the frozen
  `setup.json`, the archive) and exits 0 only for `reproduced`. A signal event keeps its first run's
  row, with the run's clock as `created_at`. The code identity is git's HEAD and dirty state when
  the package sits in a git checkout (git, given PATH and HOME alone, is the one process the
  package spawns), else the commit and lock hash a deploy baked into `code-identity.json`, else the
  run is refused; `provenance.run_context` builds the context of `swing demo`, `swing replay` and
  the evening job (2026-10-19: a deployed bundle has no git, and a baked file left in a checkout
  changes nothing; 2026-10-20: HOME keeps the developer's own ignore rules).
  `swing demo` takes the market ids from the fixture block. A setup whose output is
  `canonical-output-v3` runs daily-only, with no stage-6 configuration and its daily cutoff as the
  run's `as_of`, and refuses an explicit `--as-of` by name (2026-11-28: the form has no stage 6
  and stage 6 refuses its snapshot, so every such demo failed).
- **Artifacts.** Contracts: `run-record-v3`, `canonical-output-v1`/`-v2`/`-v3`, `replay-v1`,
  `report-v2`/`-v5`/`-v6`, `forward-measure-v1`
  ([Artifact contract](development.md#artifact-contract)). An output directory holds one set of one
  kind, written only through `commit_demo_set` and `commit_replay_set`, which refuse an incomplete
  set and a result that does not hash to its record, and `commit_measure_set` (2026-10-19: the
  measurement keeps the sets' guarantees); `verify` reads only canonical bytes that hash to the
  record; `check_complete_set` validates a set from its members'
  bytes. A published set holds `set.json` (`set-v1`: the kind and each other member's sha256),
  written at publish and checked by every reader, so a member of another run is refused by name; a
  set `swing demo` writes stays five members, and its output refuses a directory holding `set.json`.

## Reporting and artifacts

- **Boundary.** `reporting/` renders what the engine computed and storage returned and imports
  neither; a computed cell is `ComputedText`, minted from computed values only. Every row carries its
  run's identifiers, both cutoffs and its raw inputs; a replay row adds `computed_by`.
- **HTML.** One escaping builder; no script, link, image or external asset. The outcome separates
  candidates, a valid empty result, insufficient data and a data failure. A replay is "Replay
  observation of run R — not a live entry signal" and shows no source notes; elsewhere they are a
  separate zero-weight section, shown only with the display right and when ready at `as_of`. One
  fixed sentence per reason code, never "money flow" or an institution's name.
- **Versions.** `report-v2` for v1 runs; for v2 runs `report-v5`: `report-v3` plus `funnel` (the
  gate funnel, null when the snapshot carries none; JSON only) and each market leg's `status` (JSON
  and a status column of the legs table); older sets keep report-v4 or report-v3. The market section
  is built from the gate the snapshot carries, never a stage-5 row; a v2 snapshot without a gate
  reads "The run recorded no market values."; the reason row reads "reason of the market gate".
  For v3 runs `report-v6`, at fact level: report-v2's document plus `funnel` (in the HTML too) and
  `gain_ranks` (per window each member's recorded return and rank, the ranked and unknown
  counts); a candidate's `ranking` holds its ranking return and its `setup` no level; stage 5
  shows only the stop width, the ADR, the ranking return and the split check, and no threshold;
  stage 3 shows all its values, its ATRs, close and averages in price units included; stage 3's
  volume ratio and the stages the funnel names as context carry the context label, and their
  thresholds the reference label
  (2026-11-26: until a lawyer's opinion the output is passed or failed and why, never a trigger,
  stop, entry, exit or outcome; the owner's two answers, each the recommended one: the stop width
  as a ratio, without the pivot distance, which beside the close gives the trigger back, and the
  two stop reasons in fact words; 2026-11-29: stage 3's ATRs stay, as the epsilon their slow one
  gives back is no part of `momentum_breakout`'s trigger or stop).
- **Evening sets.** `make evening` writes the demo of `leader_reclaim_v1` on a fetch (by default the
  newest under `.local/alpaca`) to `owner-evening/<fetch instant>`: one evening per fetch, a re-run
  replacing its set while the database keeps every run. Fetches and the raw archive are kept; after
  a format change `make evenings` makes every kept fetch's evening again, oldest first, going on past
  a failure; a failed evening or a missing fetch ends either target with make's exit 2. There is no
  old-version reader and no frozen set; a re-generation works only while the code still ingests the
  old fetch's format. A published set is never replaced; regenerating published (cloud) evenings is
  a later issue.

## Forward measurement

- **Forward returns** (`calculation/forward.py`). Each stage-5 watchlist row of an original run:
  the entry is the open of the first session after `d`, the exit the close of the 5th, 10th and
  20th session after `d`, both total-return, `r = exit / entry − 1`; the same window for the run's
  benchmark and for every member the universe passed, the row's own stock included, averaged
  equally. A missing entry or exit bar makes the horizon UNKNOWN, an exit after the later
  dataset's `cutoff.session_date` pending: both counted, never filled. It reads bars after a run's
  `as_of` by design and never feeds a run. Every row counts, a stock on consecutive sessions
  included (2026-10-19: the per-session mean and the lag absorb the overlap).
- **Series and verdict** (`forward-measure-v1`, fixed before the first measurement on real data; a
  change is a new version). Each entry session's known excesses are averaged; the session series
  of `n` values gives the mean and the Newey–West standard error `√(S / n)`,
  `S = g(0) + 2 Σ (1 − k / (L + 1)) g(k)` over `k = 1 … L`, `L = h − 1` counted in series
  positions (a pair within `h − 1` sessions is within `h − 1` positions), `g(k)` the lag-`k`
  autocovariance divided by `n`; fewer than two sessions have no standard error. The verdict reads
  the 10-session excess against the universe mean; 5, 20 and the benchmark are reported only.
  Evidence of edge: at least 60 sessions and `mean − 1.645 × SE > 0`; no evidence: at least 60
  sessions and that bound ≤ 0; insufficient: fewer than 60 sessions, or more than 10 % of the known
  and UNKNOWN 10-session rows UNKNOWN (2026-10-19: the owner's pre-registered rule).
- **Command.** `swing measure` reads no database: the run sets under `--runs` (a replay set, two
  runs of one session, runs of two setups, of another feed than the dataset's or recorded under
  another calendar than `--calendar` are refused by name), the later dataset's bars as ready at
  its daily cutoff and the calendar; it writes a `measure` set, `forward.json` and `forward.csv`,
  refusing an instrument id a spreadsheet would open as a formula or that holds a control
  character (2026-10-20: the sessions are counted on the calendar the runs recorded; a CSV cell
  never carries a formula). A real measurement is recorded by its counts, means and verdict only:
  no symbol, price or row value enters the repository or an issue (2026-10-19: real data stays in
  the owner's own Vercel and Supabase projects and on the owner's machine).

## HTTP API

`create_app` touches no external system; `/api/health` (`status=ok`, `scope=api`, `mode=scaffold`)
is liveness only. `GET /api/evenings`, `/api/evenings/newest` and `/api/evenings/{id}` serve
`$SWING_ARTIFACT_DIR/owner-evening`'s sets through `LocalEvenings`. The listing answers a page, the
newest 20 sets older than `before`, a refused set with its reason, and `more`; `before` is compared
with the names and reaches no path (2026-10-31: a Storage listing grew 7 requests with every set,
to pass the client's 10 s at an estimated 50-70 sets). `newest` answers the newest name or null from
the store's listing alone, one Storage request (2026-10-31: the newest view must cost the same at
any number of sets). `/{id}` answers report.json unchanged and `X-Session-Date`, the `d` its verified
result records, `YYYY-MM-DD` or no header (2026-10-31: report.json holds no `d` and a published set
is never replaced; the reader already holds the result, so no further request). No evening route
writes, computes anything but a candidate count, or directly imports a database, calculation or
ingestion module. The listing caches each set's entry, never its report bytes, in a
`functools.cache` keyed by the store, the set's name and the store's change token: for
`LocalEvenings` the lstat signature (name, mode, inode, size, mtime and ctime of the directory and
each member; the ctime because a restore by rename keeps the other five). A set that cannot be
stat'ed is read afresh; `/api/evenings/{id}` is uncached.

`create_production_app`, the web project's function (`api/index.py`), serves the same routes over
the signed-in user's `SupabaseEvenings`; it refuses to start without `SUPABASE_URL` and
`SUPABASE_PUBLISHABLE_KEY`, reads no local root and serves no documentation. Its session routes take
a JSON object of the email and the password alone: `POST /api/login` (Auth's password grant),
`/api/signup` (Auth's sign-up, no session), `/api/logout` (`scope=local`, an expired token refreshed
first, the cookie cleared whatever Auth answers) and `GET /api/session` (204). One cookie, `session`
on `/api`, `HttpOnly`, `Secure`, `SameSite=Strict`, Max-Age 400 days and set again at every
refresh, holds the access token, the refresh token and the access token's expiry. Every other route
answers 401 without it, before any request to Supabase; a token with under 60 s left is refreshed
once first, a refused refresh clears the cookie, a rate-limited one (429) keeps it, and a renewed
pair reaches the browser on a failed request too, since a refresh token works once. A token Storage
refuses answers 401 and clears the cookie. A Supabase refusal reaches the page as its status and
short code alone. The Supabase listing keeps no cache and reads 8 sets at a time (2026-10-22: a
browser that signed in once stays signed in, and Supabase, not a JWT library, decides whether a
token is good).

## Web app

- The client calls relative `/api` through the development proxy (no broad CORS; Vite reads only
  `web/`; `SWING_API_PROXY_TARGET` never reaches the browser) and validates every response with Zod;
  each view shows its own failed request with a retry, no API health state.
- The browser suite asserts in every state: no horizontal overflow, every request to `127.0.0.1`,
  and every word with a digit is served data (a served number with the zeros past its cents dropped
  counts as served), except the fixed words, each excused once: the table's page sizes 10, 20, 50
  and 100 and the rules panel's digit words.
- Evening labels are Turkish per code, digit-free, beside the report's sentence; the landing and the
  chat are English and digit-free. `web/index.html` titles the document `TradeDSS` and declares it
  `lang="en"`; the evening views' `<main>` carries `lang="tr"` (2026-10-21: the public pages are
  English, under the brand's name).
- `react/no-danger` fails `make web-check`.
- Every package added to `web/` is pinned exactly at its newest version at least 7 days old
  (`npm_config_before`), shadcn CLI installs included. The vendored files under
  `web/src/components/evilcharts/` change only for `react/no-danger`, the strict TypeScript
  options and the sankey node label's `space` and `fontSize` props (2026-11-14: the owner wanted
  the funnel's labels on a phone).
- `web/src/menu.tsx` follows Tailwind Plus's Studio template under the owner's Tailwind Plus
  licence, and the parts after 21st.dev and Aceternity UI components stay as their headers name
  them; the shadcn and evilcharts files name their source and MIT licence in their headers, with
  no separate notices file (2026-12-08: the repository goes public, and the owner keeps the
  pasted UI code; 2026-12-09: the owner drops the notices file).
- The rules panel (`web/src/rules.tsx`) is static text, not a result; its setup and definition hash
  (`data-rules`) are held by `web/tests/rules.spec.ts` to the one `leader_reclaim` file in `setups/`,
  so a changed definition or a new version rewrites it. Where the owner's text and the setup or
  designs 03 and 07 differ, the sources' wording stands. It is commented out of the evening views
  and its spec skipped, so nothing holds it to the setup until it returns (2026-10-31: the owner
  asked to take it off the page for now).
- Every flow and label number of the stage sankey is a served count, a zero flow left out; the
  figure's `aria-label` holds each step's served counts.
- The Stocks table leaves out a row the universe excludes on type, as the gate funnel does; its row
  page stays.
- The evening view names its evening first in the results' card, above the market gate's table:
  `AKŞAM · <d>`, the report route's `X-Session-Date`, `BİLİNMİYOR` without one; no heading
  (2026-10-31: the owner asked to read which evening is shown; it comes with the report, so no
  listing can delay or lose it).
- The onboarding chat (`web/src/chat.tsx`) is v0 scripted: fixed text, keyword answers or the honest
  unknown; no model is called while LLM calls stay [Deferred](#deferred).
- **Landing copy.** No setup is called proven and none is for sale; the free plan shows the
  evening's result undelayed, and Pro carries no price, trial or link. The watchlist and the
  evening email read "to come" until sign-up opens (2026-11-14: the owner took the marketplace
  lines, the delayed free list and the trial off the page, and left what waits for sign-up to the
  day it opens).
- **Public site.** The newest evening's name is fetched at the first evening view, or at page load
  on a public page other than `#/login` in a browser whose last answer found a session (the hint
  below), which then asks its report too, so an evening view opens with its data; in any other
  browser the landing, About and Terms ask the API for nothing (2026-10-31: the owner asked to start
  loading from the landing, and a browser without a session would only get a 401). The name is asked
  again behind the page at a new view or a return to the tab, once five minutes have passed since
  the last ask: a new name opens that evening by itself and refreshes a loaded History, and a failed
  check leaves the page as it is (2026-10-31: a tab left open across the publish showed the old
  evening, and the owner chose no notice to press).
- The listing is History's: its first page fetched at its first view and kept, each older page at a
  "Daha eski akşamlar" press. A served report stays by its id in memory for the page's life; a
  failed, refused or missing answer is not kept, and a lost session drops every report (2026-10-31:
  a published set is never replaced, and each return to a view read the whole set again).
- In a production build (`import.meta.env.PROD`) the evening views ask the API as in development: a
  401 puts the Login page at the address, kept, until a sign-in loads the view, and a Log out control
  sits above them; until the API's first answer they load out of sight behind a skeleton, theirs if
  the browser's last answer found a session (a non-secret `localStorage` hint, removed by Log out and
  any 401), else the Login page's (2026-10-22: a browser without a session saw them flash before the
  Login page, and the owner asked for skeletons); the Login page at `#/login` asks
  `GET /api/session` once and sends a signed-in browser on to `#/evening`; its forms send the email
  and the password alone, each refusal its own English message; a sign-up the API accepts replaces
  the address with `#/login`, whose Sign in form holds that email, focuses Password and says
  "Sign-up successful." until its next submit or a switch to Sign up (2026-10-22: a new account's
  next step is signing in, and Back must not reopen an emptied Sign up form).
- A development build keeps a Login page that sends nothing (2026-10-22: the local app has no
  sign-in).
- The web project `tradedss` serves the production build and the API's function at `tradedss.com`;
  the owner deploys it with `scripts/deploy_vercel.py --web`, which sends HEAD's `web/` tree beside
  `api/index.py`, `src/`, `pyproject.toml` (uv pin dropped), `uv.lock`, `README.md` and
  `.python-version`, built by `web/vercel.json` (the function in `iad1`, `/api/(.*)` rewritten to
  it), and refuses `--web` with another project or `tradedss` without it (2026-10-20: a swapped pair
  would replace one production deployment with the other; 2026-10-22: the API shares the site's
  origin).
- **Analytics.** The public site loads Vercel Web Analytics and Speed Insights by two `defer`
  script tags in `web/index.html`, which the web project serves from its own origin (`/_vercel/…`);
  no package, since the packages' development mode loads from another host (2026-10-20: the owner
  enabled both on `tradedss`).
- **Theme.** A script in `web/index.html` sets the `dark` class on `<html>` before the first paint:
  dark unless the menu's theme toggle saved light in `localStorage`, whatever the system's colour
  scheme (2026-11-10: the owner wants every visitor to see the dark theme first). The light theme
  has a muted grey-white ground, the guide and grid lines and the hero link's frame in the
  `--border` grey, and the focus ring in the decoration's pale blue (2026-10-22: the owner asked
  for a light/dark switch across the app and chose the light theme's colours; 2026-11-10: a darker
  ground, and the frame in the lines' grey).

## Evening job

- **Fire.** Vercel's cron calls `GET /evening` on the job project's one function (`app.py`, which
  serves `scripts/evening_job.py`) at `0 11 * * *` UTC, at some minute of that hour on Hobby. A
  request without `Authorization: Bearer $CRON_SECRET` gets 401 before anything else; the owner
  starts a missed morning with the same request, and nothing retries (2026-10-18).
- **Decision.** A fire takes the job's session advisory lock `7233002` (held elsewhere: skip),
  applies the pending migrations, then runs `d`, the last session final by now, only before the
  session after it opens and only when `stored_run_for` finds no run for `d`; every other fire
  skips with its reason. So Friday's evening runs on Saturday's fire, and Sunday's or Monday's
  fire runs it only when Saturday's was missed (2026-10-20: the issue's window rule).
- **Evening.** In one process: the owner's seven input files from the `inputs` bucket, the fetch,
  `swing demo` of `setups/leader_reclaim_v1.json`, the evening set, then the run's evidence. Each
  call is handed only its own secret: the fetch the key pair as headers, the demo the database
  settings, the sign-in the job user's password. A failed step ends the evening; an upload that
  fails after the run is stored leaves the evening failed, with no re-run (2026-10-20: the set goes
  first, so it stays visible; 2026-10-22: a later fire has no bytes to send, the evidence lived in
  the failed fire's temporary directory). A fire's target is under 150 s, half the function's
  limit, its evidence uploaded in under 55 s (2026-10-22: a fire took 245 s, and a Storage a
  third slower would end one mid-upload).
- **Status line.** One line per fire, from the typed results only: `evening d=<d>
  fetch=<exit> demo=<exit> publish=ok|failed candidates=<n> events=<n> market=open|closed|UNKNOWN`,
  `-` for what was not reached (`market=-` without a gate); `evening skip: <reason>`; or `evening
  failed before the decision: <error type>`. A missing key or Supabase variable is the fetch
  step's exit 2, as a missing key is the fetch's; a key value the fetch refuses is the step's
  exit 1, where the fetch's own command exits 2 (2026-11-10: the job meets the refusal inside its
  fetch step, as the fetch's `FetchError`). The line is printed to the function log and
  returned as the answer, 500 when the evening failed. Every other printed text has the job's
  secret values cut out, the longest first (2026-11-10: a value inside another left the rest of
  the longer).
- **Alarm.** After its status line and before its answer a fire sends at most one ping to a
  Healthchecks.io check (free plan, email only, no watcher of our own), which alarms on a fail ping
  and when no healthy ping has come by 12:05Z: schedule `0 11 * * *` UTC and 65 minutes of grace,
  the last minute a fire can start plus its 300 s, over an hour before any open. Success, no body,
  when the evening passed or a run for `d` exists; fail, with the status line and the failed step's
  printed line, when the evening failed; none for a held lock or a manual call outside the window;
  chosen from `Outcome` and `Skip.stored`, never the reason's text. A raised error, a killed
  function and no fire send nothing, so the deadline alarms. A ping never changes the fire: one try
  through stdlib `urllib` with a 10 s socket timeout; any failure, a 200 whose body is not `OK`
  among them (the service's answer for an unknown check), is one printed line without the address,
  and a lost success ping is an accepted false alarm. `EVENING_ALARM_URL` must be exactly
  `https://hc-ping.com/<uuid>`; anything else sends nothing and prints one line. A fail ping's text
  leaves the job with its secret values cut out, and can still hold a data URL with its symbols, a
  provider's error text, one malformed record, the pooler host or the database user, risks the
  owner accepted ([licence item](design/06-mvp-scope.md#open-decisions)) (2026-10-31: the job wrote
  nothing for nine days and nothing told the owner; Hobby keeps a log one hour, Vercel's alerts need
  Pro, and a job-sent email misses every way a fire stays silent; 2026-11-15: the owner accepted the
  host and the user too, which open nothing without the password).
- **Deploy.** `scripts/deploy_vercel.py` refuses a dirty checkout, exports HEAD with `git archive`,
  writes `code-identity.json` (the commit and the `uv.lock` hash) and drops the uv pin in the
  export only, then runs `vercel deploy --prod` there, the token taken from `VERCEL_TOKEN`; the
  upload is `.vercelignore`'s allowlist (2026-10-19: the CLI ignores `.gitignore`, so a checkout
  would upload `.env` and `.local/`; 2026-10-20: Vercel's builder runs uv 0.10.11). The project
  settings refuse an agent every command line naming the deploy script or the Vercel CLI, as
  they do the fetch, and `scripts/check_scaffold.py` checks the rules are there (2026-10-20).
  Neither Vercel project is connected to Git: no GitHub App and no preview deployments; and no
  `vercel login` on the owner's machine (2026-10-18: the App asks for write on Contents,
  Administration and Workflows, and a login writes a token file an agent could read).
- **Projects.** Vercel Hobby (300 s on 1 vCPU / 2 GB), the function in the Supabase project's
  region (`iad1` for `us-east-1`). Supabase Free, with the Data API off and new tables not exposed;
  PostgreSQL is reached `verify-full` against the committed Supabase Root 2021 CA. The job
  project's Secrets: the key pair, `POSTGRES_PASSWORD`, the job user's password, `CRON_SECRET`
  (2026-10-20) and `EVENING_ALARM_URL` (2026-10-31).

## Agent tooling, docs, CI and checks

- **Tooling and CI.** Claude Code is the only agent tooling. CI runs `make install`, `make check`
  and `make test` on push and pull request, read-only, SHA-pinned, without services or browser
  tests.
- **Docs** (2026-10-18: the owner wants minimal docs). Docs, code comments and a task's verification
  table follow root `CLAUDE.md` "Working protocol"; there is no worklog. The per-area table in
  [`design/README.md`](design/README.md#which-files-to-read-per-area) is the one reading list.
- **Work order.** Only [06's Work order](design/06-mvp-scope.md#work-order) holds the order and its
  rules.
- **Skills.** One skill per job (root `CLAUDE.md`). planning-with-files' hooks are off through
  `PLANNING_DISABLED=1` in `.claude/settings.json` (2026-11-10: they re-injected the plan on every
  prompt and tool call, about 2 KB a call); a session reads the plan files itself.
  mattpocock-skills follow this repo's layout: terms, the work order and labels as root
  `CLAUDE.md` and [`agents/issue-tracker.md`](agents/issue-tracker.md) bind them (2026-11-15: by
  default they add a second glossary, labels and issues outside the work order).
- **Visibility.** The repository is public; no trade record enters it (2026-12-08: Fuat agreed to
  his rules, his answer and his name being public, and the owner's job applications cite the code).

### Local infrastructure and agent tooling

- `compose.yaml`: PostgreSQL only, a named volume, a loopback port and a locally supplied password;
  `make check` never touches the database, the `postgres` tests of `make test` do.
- `.claude/settings.json` (committed, secret-free) is the list: verification commands and read-only
  `gh` queries allowed; `.env` files by name (2026-09-25: a `Read(.env.*)` glob would also deny the
  committed `.env.example`), secrets and keys, the home directory's `.zsh*`, `.zprofile`, `.bash*`
  and `.profile` files and the Vercel CLI's token file (2026-11-15: they can hold API keys), the
  claude.ai connectors and the MCP tools of synced plugins and of Gmail, Google and GitHub plugin
  servers denied; unused plugins disabled, the Artifact tool off and `find-skills` hidden
  (2026-11-10: none was used here and each loaded context every session).
  `git diff`, `log` and `show` have no allow rule and their `--output` forms are denied;
  `scripts/check_scaffold.py` fails on a wildcard allow rule for them or a missing `--output` deny. `.env` stays unread only because Claude Code applies
  `Read(.env)` denies to git's path arguments; a new file's whitespace check is
  `git diff --no-index --check /dev/null <file>`.
- `/work-issue` is the only project skill: user-triggered, with two read-only review subagents and
  no hooks.
