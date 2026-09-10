# Architecture decisions

Source: the English design set under [`design/`](design/README.md),
translated and condensed on 2026-09-09 from the Turkish design document kept
in git history (`git show 7f767f1:swingtrade-system-design.md`). This file
records what the design fixes, which tools the skeleton chose, and what is
deliberately deferred. The runnable demo of
[`design/06-mvp-scope.md`](design/06-mvp-scope.md) is the next
implementation target, not a finished delivery. The work order is GitHub
issue #9 first, then #1–#8, with the work-order table in `design/06-mvp-scope.md`;
real verification runs are in the [worklog](worklog.md).

## Fixed by the design

- **The calculation engine is Python.**
  [`design/01-architecture.md`](design/01-architecture.md) and
  [`design/05-technology-and-risks.md`](design/05-technology-and-risks.md)
  define one Python numeric package shared by live evaluation and historical
  replay; [`design/06-mvp-scope.md`](design/06-mvp-scope.md) specifies a
  Python CLI. The design pins neither the Python implementation nor the
  minor version.
- Keep the modular application, PostgreSQL, versioned raw data, run manifests
  and deterministic HTML/JSON explanations.
- LLMs extract untrusted claims only. They never compute indicators or make
  trade decisions. Source commentary starts with a ranking weight of zero, and
  the trade decision stays with the human user. The LLM watchlist grade of
  2026-09-09 below is a displayed column with the same zero weight.
- FastAPI and React/TypeScript are the presentation layer proposed in
  [`design/05-technology-and-risks.md`](design/05-technology-and-risks.md).
  The design deferred them; at the user's explicit request only the
  presentation skeleton was brought forward (2026-09-07 below). Real result
  endpoints wait for the core MVP. TypeScript is not the engine language.

## Tool choices left open by the design

| Choice | Reason and limit |
|---|---|
| CPython 3.14 | Matches the local runtime; the minor version is an implementation choice. |
| uv 0.12.10 and Hatchling | The design already asks for `pyproject.toml` and `uv.lock`; a small installable `src/` package with locked dependencies. |
| PostgreSQL 17 and psycopg 3 | One database, plain SQL adapters and numbered SQL migrations; no ORM or migration framework at this stage. |
| Standard-library `Decimal` | Context and quantize policy fixed by `decimal-v1` below. No array library chosen. |
| Ruff and strict mypy | Static verification only. The `DTZ` rules flag naive datetime construction; `tests/typecheck/trust_boundary.py` is the negative fixture for the raw/computed type boundary. |
| FastAPI, Pydantic and Uvicorn | HTTP contract and local server under `src/swing/api/`. |
| React/TypeScript and Vite | Separate npm package under `web/`; relative `/api` requests go through the development proxy. No numeric code in the web app. |
| Zod, Oxlint and Prettier | HTTP response validation, web lint and formatting on top of strict TypeScript. |
| Playwright | Desktop and mobile configuration against the real local API/proxy. `web/tests/` does not exist in the working tree ([#8](https://github.com/onurqnel/swing-trade/issues/8)); an earlier passing run is history, not current coverage. |
| Local raw files | Enough for the [`design/06-mvp-scope.md`](design/06-mvp-scope.md) fixtures. Parquet, DuckDB and object storage wait for real data volume. |
| Loopback static server | The legacy `make dev` serves the report placeholder with `http.server`; it proves nothing about the application. |

## Type boundary

`LLMExtractedRawData` and `ComputedNumericResult` in
`src/swing/calculation/types.py` are separate, final, frozen dataclasses. A raw
numeric claim stays text: no conversion function, arithmetic method or shared
numeric base class. These are static contracts, not a runtime safety boundary;
runtime validation of external values is the `contracts.py` module of the
2026-09-10 section below, which reads market numbers only as
`MarketDecimalText`.

## Directory mapping

| Design responsibility | Path |
|---|---|
| Market and licensed text collection | `src/swing/ingestion/` |
| The single pure numeric package | `src/swing/calculation/` |
| Historical replay with the same engine | `src/swing/replay/` |
| Explanations and HTML/JSON reports | `src/swing/reporting/` |
| PostgreSQL and raw archive adapters | `src/swing/infrastructure/` |
| HTTP presentation layer | `src/swing/api/` |
| React/TypeScript interface | `web/` |
| Versioned database, extraction and setup contracts | `migrations/`, `schemas/`, `setups/` |
| Synthetic demo and independent expected results | `fixtures/demo/`, `tests/reference/` |

`calculation/` replaced the first draft's `engine/` at the user's request; the
design document uses the same name. There is no second engine. Apart from the
two policy modules below and the #1 contracts, schema, runner and CLI of
2026-09-10, the core source files are placeholders or types. Nothing pretends
to be a runnable strategy, ingestion path or demo.

## Local infrastructure and agent tooling

- `compose.yaml`: PostgreSQL only, a named local volume, a project network,
  a loopback-bound published port and a locally supplied password. The
  network is no longer `internal` (2026-09-10 below): Docker publishes no host
  port for an internal-only network. `make check` never connects to the
  database or starts a container; the `postgres` tests of `make test` do,
  when `POSTGRES_*` is set.
- `.claude/settings.json` is committed and secret-free. Its permission rules
  allow the repository's own verification commands (`make install`,
  `make check`, `make test`, `make compose-check`, `make web-build`,
  `make web-test`, `make config-check`, `uv run --frozen --offline pytest`,
  `uv lock --check`) and read-only `git` and `gh issue`/`gh run` queries
  (`list`, `view`, `watch`), and deny reading `.env`, `.env.local`,
  `.env.development`, `.env.production`, `.env.test`, `.env.staging`,
  `.envrc`, `secrets/`, `credentials/`, `*.pem` and `*.key`. Since
  2026-09-10 (issue #9, P1) it also denies every tool of the claude.ai
  Gmail, Google Drive and Google Calendar connectors by server name and sets
  `disableClaudeAiConnectors`, and disables the user-scope `github`,
  `supabase`, `vercel`, `stripe`, `sentry` and `resend` plugins for this
  project. `.claude/settings.local.json` and `.claude/*.local.*` are ignored
  by git. `scripts/check_scaffold.py` parses the file as JSON.
- `.claude/skills/work-issue/SKILL.md` is the only project skill. It fixes
  the reading order, the measure-first and hand-computed-expected-value
  steps, the verification command set with exit codes, the worklog entry
  shape and the Done / Not done report for one GitHub issue. Only the user
  triggers it (`disable-model-invocation: true`). No hooks, no subagents.
- No database or market-data MCP server. Any API token stays in the process
  environment, never in a file the agent reads.

## Deferred

- GitHub Actions beyond the minimum CI below and every hosted or scheduled
  agent automation: scheduled reviews, review actions, Dependabot, production
  jobs. Claude Code hooks and subagents (2026-09-09 below).
- The demo, replay and verify CLI commands, fixture generation, numeric
  rules, the reclaim state machine, report generation, live feeds, LLM calls,
  social ingestion, real result APIs, systemd/VPS deployment, queue workers,
  notifications, multi-user access and provider SDKs. The local demo is the
  issue backlog (#2–#8; the work order is in
  [`design/06-mvp-scope.md`](design/06-mvp-scope.md)); the core schema,
  migration runner and `swing db upgrade` left this list on 2026-09-10.
  Broker orders are outside the product scope.
- A point-in-time review skill (the design's `point-in-time-replay-review`),
  until real verification scripts exist for it to run. The `/work-issue`
  skill added on 2026-09-09 is a working protocol for one issue, not a
  review tool; the `CLAUDE.md` files carry the concrete rules.
- Observability and cost guards: live bar age, close-to-evaluation and
  notification latency (initial target p95 ≤ 120 s, distinct from #6's
  ≤ 10 s demo target), the data-quality and ingestion-quality counters, the
  warn-at-80%-of-budget / controlled-stop rule and retention-job latency
  listed in
  [`design/05-technology-and-risks.md`](design/05-technology-and-risks.md).
  They start with the first real data integration; no issue owns them.
- Off-host backup and monthly restore drills against the production targets
  RPO ≤ 15 min / RTO ≤ 4 h; leased job locks and queue workers for the future
  job table; the human-review queue of the ingestion pipeline. None of these
  is in #1–#8.
- The earnings- and news-driven gap risk as an open field requiring user
  review (never an emitted "no risk"), and the measurement of symbol
  precision and extraction quality on human-labelled held-out samples. Both
  are design requirements without an owning issue.
- The LLM watchlist grade column (2026-09-09 below): a post-MVP grade per
  watchlist row, stored as proposal data and shown beside the deterministic
  rank, never a ranking input. No owning issue.
- Licensing and provider choices; they do not block the synthetic skeleton.
  The open decisions are listed in `design/06-mvp-scope.md`.
- Nothing from the removed `.codex/` directory is carried forward
  (2026-09-09 below).

Working boundary: dependency downloads and explicitly requested GitHub issue
operations are setup activities. No external market or LLM provider is called.
HTTP checks against the local presentation skeleton are inside this boundary.
Record every check and its real limit in the worklog.

## Presentation skeleton (2026-09-07)

At the user's explicit request `web/` and `src/swing/api/` were built before
the core demo. The numeric engine, the PostgreSQL schema and real result
reading stayed out of scope. The target flow remains Python → PostgreSQL →
FastAPI → React; only the HTTP link between the last two layers exists.

- The FastAPI factory `create_app` builds without touching any external
  system. `/api/health` returns `status=ok`, `scope=api`, `mode=scaffold`: API
  liveness only, not database or calculation readiness. There is no business
  endpoint and no fake watchlist presented as an empty result.
- HTTP schemas live in `api/schemas.py`; the raw-claim and computed-result
  dataclasses stay separate. The API runs no calculation or ingestion module.
- React, Vite and strict TypeScript. The client uses relative `/api` and
  validates the response with Zod. A healthy connection is shown only after
  the response passes schema validation; on an error or the 5-second timeout
  the user can retry.
- The development proxy forwards `127.0.0.1:5173` to `127.0.0.1:8001`. No
  broad CORS; Vite file access is limited to `web/`. `SWING_API_PROXY_TARGET`
  configures the Vite process only and never reaches the browser. Ports are
  Makefile variables; the defaults are loopback.
- `make api-dev` and `make web-dev` are the new commands; `make dev` remains
  the legacy static placeholder. No Compose service or production deployment.
- `uv.lock` and `web/package-lock.json` pin dependencies. `make install`
  installs both, `make check` adds TypeScript, Oxlint and Prettier to the
  Python checks, and `make web-build` and `make web-test` are separate.
- The UI bundles local assets; only the optional Swagger page loads FastAPI's
  default CDN assets.

## decimal-v1: Decimal context and quantize policy (2026-09-08)

**Decision: `decimal-v1`**, fixed before #1 started. It is the precondition for
the daily calculation and replay producing the same canonical result hash.

- Numeric inputs enter as `Decimal` from the decimal text of validated market
  data or from `int`. Nothing passes through `float`, and
  `LLMExtractedRawData.raw_value_text` is never turned into a computed result.
- Every pure calculation runs under a fresh copy of the context below via
  `localcontext(...)`. The global `getcontext()` / `DefaultContext` are never
  modified and the caller's context is never trusted:

  ```python
  Context(
      prec=28,
      rounding=ROUND_HALF_EVEN,
      Emin=-999999,
      Emax=999999,
      capitals=1,
      clamp=0,
      flags=[],
      traps=[InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation],
  )
  ```

  Only the listed traps are on; `Inexact` and `Rounded` do not raise for
  finite-precision division and quantize. Flags start clean on every call.
- Raw inputs are preserved and intermediate steps run at 28 significant digits
  without quantizing. Final feature, threshold and setup values are fixed at
  the contract boundary to eight decimal places with
  `value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_EVEN, context=ctx)`.
  Filtering, ranking and the stored pivot/ε carried into the next session use
  these values. The daily scan and replay must use the single implementation
  in `src/swing/calculation/`.
- The JSON/hash form is `format(value, "f")` of the quantized value: no
  exponent notation, eight digits kept, only the minus sign of a numeric zero
  removed. The raw source archive's text and hash never change.
- `NaN` and infinities are rejected; an invalid operation, overflow or quantize
  error is never a successful result. Missing data stays `UNKNOWN`/`None`,
  never zero.
- The manifest pins these parameters with `numeric_policy_version=decimal-v1`.
  A change of precision, quantum or rounding changes the policy version and
  the independent reference rationale; an old replay uses the old contract.

Status: implemented in `src/swing/calculation/numeric.py` (`numeric_context`,
`numeric_localcontext`, `to_policy_decimal`, `quantize_contract_value`,
`canonical_numeric_text`) with hand-written tests in `tests/reference/`, landed
on `main` before #1 (commits `2f23115`, `c2044d8`). Trapped signals raise
`NumericPolicyError`, because `DecimalException` is an `ArithmeticError`, not a
`ValueError`. No production code calls these functions yet; #1 calls them at
the input boundary and keeps `types.py` nominal. Source:
[Python 3.14 decimal](https://docs.python.org/3.14/library/decimal.html).

## utc-v1: time-zone policy (2026-09-08)

**Decision: `utc-v1`.** Every instant, including `as_of`, bar start/end, event,
publication, receipt and readiness times, must be a tz-aware `datetime`.

- If `value.tzinfo is None` or `value.utcoffset() is None`, the input is
  rejected. An unknown optional time stays `None`. A naive value is never
  assumed to be UTC or the machine's local zone and never completed with
  `replace(tzinfo=UTC)`.
- An instant with an explicit offset is normalised with `astimezone(UTC)` at
  the input boundary. Comparisons, storage and hashes use UTC. Adapters that
  need a clock use `datetime.now(UTC)`; the pure engine reads no clock and
  takes `as_of` as a parameter.
- The session date is a separate `date` field. Local session arithmetic uses a
  versioned calendar and `America/New_York` time-zone data. An ambiguous or
  non-existent DST time the source cannot resolve is rejected; `fold` is never
  guessed.
- Canonical time text is `YYYY-MM-DDTHH:MM:SS.ffffffZ`: UTC with exactly six
  microsecond digits. Finer input is rejected, not truncated, and the raw
  source is kept. Different offset renderings of one instant give the same
  hash input. The manifest carries `time_policy_version=utc-v1` with the
  calendar and time-zone data versions. A run's own clock time and UUID never
  enter the result hash.
- Text enters through one grammar, `parse_instant_text()`:
  `YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)`. Everything `fromisoformat` would
  silently rewrite raises `TimePolicyError`: more than six fraction digits,
  offset-less text, a space separator, a comma fraction, basic format
  (`20260908T134530Z`), week dates, seconds-less times, `24:00` and `+05:60`.
  Fewer than six fraction digits are a decimal fraction (`.1` = 100000 µs);
  `-00:00` is accepted as UTC. The space separator is rejected on purpose:
  utc-v1 defines one interchange form, and because raw text is preserved the
  rejection is lossless. `to_utc_instant()` turns the `OverflowError` from
  `astimezone` (an `ArithmeticError`) into `TimePolicyError`.

Ruff's `DTZ` family is enabled, but neither `DTZ` nor a `datetime` annotation
proves at runtime that an external value is tz-aware; the dataclasses remain
nominal contracts.

Status: implemented in `src/swing/calculation/timebase.py` (`to_utc_instant`,
`to_optional_utc_instant`, `canonical_instant_text`, `parse_instant_text`,
`reject_ambiguous_local_time`) with tests in `tests/reference/`, landed with
the decimal-v1 code. The CPython measurements behind each rejection are in the
[2026-09-08 worklog entry](worklog/2026-09-08-iso8601-parser-and-first-ci.md).
No production code calls these functions yet. #1 wires naive rejection and UTC
normalisation into input validation before the engine is written, with
acceptance checks for naive values, `tzinfo` objects that return no offset,
equivalent offsets and DST boundaries; #4 verifies replay hash equality with
the same manifest. The versioned session calendar, the `America/New_York` data
and the manifest's `calendar_version`/`tzdata_version` fields are
[#7](https://github.com/onurqnel/swing-trade/issues/7), together with the
measured blocker (no `tzdata` package, no `+VERSION` under
`/usr/share/zoneinfo`). Sources:
[aware and naive objects](https://docs.python.org/3.14/library/datetime.html#determining-if-an-object-is-aware-or-naive),
[Ruff DTZ rules](https://docs.astral.sh/ruff/rules/#flake8-datetimez-dtz).

## Minimum CI (2026-09-08)

**Decision:** [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs
one job on push and pull request: CPython from `.python-version`, uv 0.12.10,
Node.js 24, actions pinned to commit SHAs, then `make install`, `make check`
and `make test`. Local and CI share the same entry points: Ruff including
`DTZ`, formatting, strict mypy, configuration and web static checks, then the
`tests/reference/` contract tests. `make test` fails the workflow when a test
fails and when nothing is collected (pytest exit code 5).

Permissions are `contents: read`, checkout does not persist credentials, and
the job times out after 10 minutes. No services, production jobs, schedules,
LLM calls, browser tests or separate build job. This narrow workflow replaces
the earlier blanket deferral of GitHub Actions; every other automation stays
deferred. A green run is not numeric correctness or replay acceptance; run
status is recorded in the [worklog](worklog.md).

## Claude Code replaces Codex (2026-09-09)

**Decision:** Claude Code is the only agent tooling for this repository; the
Codex configuration is removed rather than kept alongside it. The project
rules are tool-independent and were only ever carried by the instruction
files, so nothing in the design or the code changes.

What changed on 2026-09-09, uncommitted until the owner reviews:

- Every `AGENTS.md` became `CLAUDE.md` by `git mv`: the root file,
  `src/swing/{calculation,ingestion,replay,api}/` and `web/`. The root file
  was rewritten in English (under 150 lines) with every earlier rule kept in
  meaning, plus the durable agent rules of the retired design section 8:
  broker orders and credentials out of scope; a directory `CLAUDE.md` only
  where rules diverge, with the root rules still applying inside it; read-only
  access does not prevent secret reading, so an agent runner never gets a
  production `.env`, broker key, broad cloud identity or the Docker socket; a
  `tests/reference/` expected value is never changed in the same change as
  the code it checks; a script beats an MCP server for fixed-input jobs; one
  file owner and acceptance criteria per parallel task; exit 0 or a green run
  is not proof of a correct result, and a result arriving for review does not
  approve the side effects that produced it; the ADR and worklog, not a
  session summary, are the record. The working protocol (`/work-issue`,
  measure first, tests with hand-computed values, exit codes, Done / Not
  done) is in the same file.
- `.codex/config.toml` removed (`git rm`). `.gitignore`: the `.codex/*` and
  `!.codex/config.toml` lines replaced by `.claude/settings.local.json` and
  `.claude/*.local.*`. `scripts/check_scaffold.py`: the TOML list is now
  `pyproject.toml` and `uv.lock`, `.claude/settings.json` is parsed as JSON,
  and the printed counts are computed, not hard-coded. `.env.example` no
  longer names a Codex token variable; any API token stays in the process
  environment.
- Added `.claude/settings.json` and `.claude/skills/work-issue/SKILL.md`,
  described under "Local infrastructure and agent tooling" above.

What stays deferred: hooks (a hook is a convenience, not a security
boundary), subagents, hosted or scheduled agent automation, review actions,
Dependabot, and any database or market-data MCP server. The disabled GitHub
MCP template that `.codex/config.toml` carried is not recreated; `gh` is
used directly. Worklog history entries keep their Codex references as
written.

## English design set (2026-09-09)

**Decision:** the Turkish design document is replaced by an English set of
six files under [`design/`](design/README.md), translated and condensed on
2026-09-09. The Turkish original stays only in git history,
`git show 7f767f1:swingtrade-system-design.md` (545 lines); the working-tree
copy `docs/swingtrade-system-design.md` is deleted. Each English file names
its former section, describes the target design rather than implementation
status, links this file instead of restating the `decimal-v1`, `utc-v1` and
minimum CI parameters, and ends with a "Clarifications added in the English
edition" list for the owner to review.

| Turkish source (lines) | English file |
|---|---|
| Status preamble (1–23) and section 1 (24–71) | [`design/01-architecture.md`](design/01-architecture.md) |
| Section 2 (72–114) | [`design/02-data-model.md`](design/02-data-model.md) |
| Section 3 (115–157) | [`design/03-funnel-and-reclaim.md`](design/03-funnel-and-reclaim.md) |
| Section 4 (158–205) | [`design/04-source-ingestion.md`](design/04-source-ingestion.md) |
| Sections 5 (206–234) and 7 (264–293) | [`design/05-technology-and-risks.md`](design/05-technology-and-risks.md) |
| Section 6 (235–263), cost estimate | Dropped. Its **Decision needed** licensing and budget items are the Open decisions of `design/06-mvp-scope.md`; the 2026-09-07 price survey stays in history. |
| Section 8 (294–437), Codex operations plan | Dropped. Its durable agent rules are in the root `CLAUDE.md`; the six priority numeric checks of 8.7 (lines 427–432) are in [`tests/reference/README.md`](../tests/reference/README.md). |
| Section 9 (438–545) and the open decisions | [`design/06-mvp-scope.md`](design/06-mvp-scope.md) |

- `README.md` was recreated in English and condensed as the setup and
  status entry point. `devplan.md` was not recreated: its ordering table is
  the "Work order" table in `design/06-mvp-scope.md`, and GitHub issues
  #1–#8 are the single work order. The issues stay the source for procedure
  and definition of done; the design files are the source for numbers and
  rules, and where an issue is more precise the English file adopts the
  issue's precision and says so.
- `design/README.md` carries the section-to-file mapping above and the
  per-issue reading list, because every live pointer in the issues is by
  section number.
- The post-MVP requirements of
  [`design/05-technology-and-risks.md`](design/05-technology-and-risks.md)
  (observability, cost guards, backup/restore, leased job locks, the
  human-review queue, the gap-risk review field, extraction-quality
  measurement) are recorded under "Deferred" above so their absence from
  #1–#8 is explicit.
- This file's own references now point at the English files. The
  `decimal-v1`, `utc-v1`, minimum CI and presentation skeleton sections are
  unchanged apart from those references and the glossary term `watchlist`.
- **Stage count (2026-09-09).** The funnel has six stages: 1–5 are the daily
  funnel and the frozen setup (#3), 6 is the intraday 30-minute reclaim (#4),
  as `design/03-funnel-and-reclaim.md` numbers them. Issue #3's title and
  "Design coverage" line are corrected to "stages 1–5 of the six-stage
  funnel"; the design files are unchanged.

## LLM watchlist grade (2026-09-09)

**Decision:** once the daily funnel and the deterministic ranking of
[`design/01-architecture.md`](design/01-architecture.md) have produced the
watchlist, a tool-free LLM call may grade each watchlist row. The grade is
stored as proposal data on an extraction run and displayed as its own column
beside the deterministic rank. It has zero weight in the funnel, the ranking
order, the reason codes, the setup definition and the stage-6 reclaim, and the
trade decision stays with the human user. The fixed zero-weight rule above is
unchanged; this section takes the decision the design left open about how the
LLM is used once the watchlist exists.

Origin: on 2026-09-08 the owner put three roles to the owner's mentor, in
rising risk order: a per-stock rationale note that does not touch the
ranking; a flag on stocks with negative claims; the LLM as one of the ranking
criteria. The mentor answered on 2026-09-09 that the final decision stays
human for now and that the system should rank and grade for the humans, who
decide. The owner read that answer on 2026-09-09 as a displayed grade column,
not as a ranking input; "rank" is satisfied by the display order of the grade
column in the report and the UI, never by the engine's ranking.

The grade inherits the design's rules for every other extraction:

- Input is the row's computed values, reason codes and the validated dated
  source context for that `as_of`; nothing learned after `as_of`.
- The five prompt-injection controls of
  [`design/04-source-ingestion.md`](design/04-source-ingestion.md) apply
  together, and the grading process has no SQL, shell, broker or
  data-provider tools.
- The grade is stored on an `extraction_run` with model identity, prompt and
  schema version and input/output hashes
  ([`design/02-data-model.md`](design/02-data-model.md)). Replay renders the
  stored grade and never calls the model again.
- A missing or failed grade is shown as missing, never as a neutral or
  passing grade.
- The grade is rendered apart from the computed reasons, like social
  commentary, with server-side HTML escaping (#5's rule).
- Any future ranking weight for the grade is a separate dated decision,
  reachable only through a versioned rule after its contribution has been
  measured on the time-ordered validation that
  [`design/03-funnel-and-reclaim.md`](design/03-funnel-and-reclaim.md)
  prescribes, never a random split. That measurement is the Deferred
  extraction-quality item above.

**Decision needed:** the grade scale and the schema field set, decided when
a real extraction run exists.

Status: post-MVP with no owning issue; no model call and no grade field
in issues #1–#8. The mentor's reply was recorded from the owner's summary;
the exchange itself is not in the repository.

## Core contracts, schema, migration runner and the `swing` CLI (2026-09-10)

**Decision:** issue #1 is implemented on the scaffold; the choices below are the
ones the design left open, taken by the owner on 2026-09-10 (the first three by
explicit question) and recorded here. Scope leaving Deferred: the core schema,
the migration runner and the runtime CLI entry point.

- **Settings contract.** Python reads `POSTGRES_HOST` (default `127.0.0.1`),
  `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD` from
  the process environment only (`swing.infrastructure.settings`); an empty
  value counts as unset, every missing name is reported at once, and the
  password is excluded from `repr`, `str` and every error text. No module
  parses `.env`; the Makefile does `-include .env` and exports exactly those
  five names into `make test` and `make db-upgrade`, so the shell loads the
  file, never the agent or the application. A present `.env` overrides
  shell-exported values under `make`; values must stay free of `$`, `#` and
  quotes, or be exported in the shell instead.
- **Database.** Compose PostgreSQL 17 stays the local database, published on
  loopback at `POSTGRES_PORT`; on a host whose own PostgreSQL holds 5432 the
  owner sets another port in `.env`. The Compose network lost `internal: true`
  because Docker (measured on 29.7.2) creates no host port binding for an
  internal-only network, so the documented host-to-Compose connection could
  not exist. Every connection sets `options=-c TimeZone=UTC` and checks the
  session parameter, so `timestamptz` values load as `datetime.UTC`; every
  instant passes `to_utc_instant` before it is bound, because psycopg dumps a
  naive datetime as `timestamp` and the server completes it silently.
- **Tests without a database.** Tests marked `postgres` create one throwaway
  database per test (`CREATE DATABASE swing_test_<pid>_<n>` on an autocommit
  admin connection, `DROP DATABASE … WITH (FORCE)` afterwards). Without the
  variables they are reported as skipped with a reason naming them, so the
  minimum CI stays service-free; `SWING_REQUIRE_DATABASE=1` turns the skip
  into a failure and is the form the worklog records. A skip is not evidence.
- **Migration runner.** Files `NNNN_name.sql`, contiguous from `0001`; the
  checksum is the sha256 of the bytes; the runner owns
  `schema_migration(version, name, checksum, applied_at)`; each file and its
  record are one transaction under `pg_advisory_xact_lock(7233001)`; an
  applied file with a changed checksum is rejected; a file is sent as one
  plain string (simple query protocol: many statements, literal `%`); the
  connection must be idle. `swing db upgrade` is the only caller.
- **Contracts and hashes.** `types.py` stays nominal and gains the enum
  vocabularies (`PriceBasis`, `Timeframe`, `QualityStatus`, `SessionKind`,
  `RunMode`) and the frozen dataclasses of the first-migration subset;
  `contracts.py` holds the validated constructors and is pure. The bar logical
  key is `(instrument_id, feed, timeframe, interval_start, price_basis)`; the
  revision identity is `bar_revision_id` plus a content hash over the source
  texts `close, high, is_closed, low, open, volume` as received, never a
  quantized value (second hash family of design 02); the same content under
  the same key is one observation (`ON CONFLICT DO NOTHING`), a corrected
  value a second row. `raw_object` is content-addressed by its sha256. The
  canonical document form is JSON with sorted keys, no whitespace and ASCII
  escapes, hashed with sha256; instants render as `canonical_instant_text`,
  dates as `YYYY-MM-DD`, contract values as `canonical_numeric_text`. The
  dataset manifest hashes `coverage_end, coverage_start, dataset_id,
  dataset_version, inputs[{content_hash, input_kind, input_ref}],
  instrument_ids, numeric_policy_version, time_policy_version` with members
  sorted; the calculation-run manifest hashes `as_of, calendar_version,
  canonical_output_contract_version, code_revision, code_revision_dirty,
  configuration_hash, dataset_manifest_hash, dependency_lock_hash,
  numeric_policy_version, run_mode, setup_definition_hash, setup_id,
  setup_version, time_policy_version, tzdata_version`, never the run id, the
  clock times or the result hash. `code_revision` is a full 40-hex commit and
  `code_revision_dirty` a required boolean, so a dirty tree is recorded, not
  presented as the commit. `calendar_version` and `tzdata_version` stay
  `None` until #7 supplies values; `canonical_output_contract_version` is
  `canonical-output-v1`, the name #5/#6 compare under. `run_mode` 1 is the
  only value the MVP writes.
- **Entry point.** `[project.scripts] swing = "swing.cli:main"`;
  `swing --help` and `swing db upgrade [--migrations-dir]` (default
  `./migrations`). Importing the module opens no connection; a configuration
  error exits 2 naming the variables, a migration or connection error exits 1,
  and no successful placeholder command exists. #5 extends this parser.
- **Machine-local overrides.** An ignored `compose.local.yaml` may pin a
  container runtime (this host's Docker defaults to an absent nvidia runtime);
  it is passed with `-f` and never committed.

Status: implemented and verified on 2026-09-10 (worklog entry of that date);
184 tests, 13 tables plus `schema_migration`; the advisory lock is exercised by
two connections in one process. The producers of `code_revision`,
`dependency_lock_hash` and `configuration_hash` are #5's; the calendar values
are #7's; the remaining tables of design 02 arrive with #2–#4.
