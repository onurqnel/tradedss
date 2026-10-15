# Architecture decisions

Source: the English design set under [`design/`](design/README.md),
translated and condensed on 2026-09-09 from the Turkish design document kept
in git history (`git show 7f767f1:swingtrade-system-design.md`). This file
is the dated record of the decisions taken on top of the design: each dated
section is written once, with its reasons and evidence, and never edited. The
MVP of [`design/06-mvp-scope.md`](design/06-mvp-scope.md) is delivered within
the limits the dated sections below record; the order of issues is the
[work-order table](design/06-mvp-scope.md#work-order) there, and real
verification runs are in the [worklog](worklog.md).

The decisions in force, area by area with every replacement applied, are in
[`current-decisions.md`](current-decisions.md); the six standing sections
that opened this file moved there on 2026-10-09.

## Fixed by the design

Moved on 2026-10-09 to
[current decisions](current-decisions.md#fixed-by-the-design).

## Tool choices left open by the design

Moved on 2026-10-09 to
[current decisions](current-decisions.md#tool-choices-left-open-by-the-design).

## Type boundary

Moved on 2026-10-09 to
[current decisions](current-decisions.md#type-boundary).

## Directory mapping

Moved on 2026-10-09 to
[current decisions](current-decisions.md#directory-mapping).

## Local infrastructure and agent tooling

Moved on 2026-10-09 to
[current decisions](current-decisions.md#local-infrastructure-and-agent-tooling),
shortened there. The text below is this section as it stood that day, kept
as the record of the settings decisions that have no dated section here.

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
  `uv lock --check`), `git status` and `gh issue`/`gh run` queries
  (`list`, `view`, `watch`), and deny reading `.env`, `.env.local`,
  `.env.development`, `.env.production`, `.env.test`, `.env.staging`,
  `.envrc`, `secrets/`, `credentials/`, `*.pem` and `*.key`. Since
  2026-09-10 (issue #9, P1) it also denies every tool of the claude.ai
  Gmail, Google Drive and Google Calendar connectors by server name and sets
  `disableClaudeAiConnectors`, and disables the user-scope `github`,
  `supabase`, `vercel`, `stripe`, `sentry` and `resend` plugins for this
  project, since 2026-09-14 also `superpowers`, and later that day
  `obsidian`, `frontend-design`, `skill-creator`, `claude-md-management`,
  `code-simplifier` and `playwright` (the two 2026-09-14 sections below).
  Since 2026-09-25 it also disables the fifteen plugins synced from
  claude.ai and denies the tools of their MCP servers and of any plugin
  server for Gmail, Google services or GitHub (2026-09-25 below).
  Since 2026-09-25 (issue #18) `git diff`, `git log` and `git show` have no
  allow rule: Claude Code's built-in read-only set runs their read-only
  forms, and deny rules stop their `--output=<file>` writes ("Git allow
  rules", 2026-09-25 below).
  `.claude/settings.local.json` and `.claude/*.local.*` are ignored by git.
  `scripts/check_scaffold.py` parses the file as JSON and fails on a
  wildcard allow rule for `git diff`, `git log` or `git show` or a missing
  `--output` deny rule.
- `.claude/skills/work-issue/SKILL.md` is the only project skill. It orders
  the steps for one GitHub issue, from reading to the Done / Not done report,
  and names the plugin skills its steps call; the measure-first, test-first,
  verification, worklog and report rules those steps apply are the root
  `CLAUDE.md`'s. Only the user triggers it (`disable-model-invocation: true`).
  Its review step starts two read-only subagents, and it defines no hooks
  (2026-09-14 below).
- The user-scope plugins `planning-with-files`, `ponytail` and
  `mattpocock-skills` serve this repository with one skill per job under the
  "Plugin skills" section of the root `CLAUDE.md`; the first two run hooks
  that only add context (2026-09-14 below).
- No database or market-data MCP server ("Claude Code replaces Codex
  (2026-09-09)" below). The MCP-server and API-token rules for agents are in
  the root `CLAUDE.md`, "Untrusted input, secrets and tools".

## Deferred

Moved on 2026-10-09 to
[current decisions](current-decisions.md#deferred).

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

## Synthetic fixtures and file-only ingestion (2026-09-10)

**Decision:** issue #2 is implemented on the #1 contracts. The four choices the
design left open were put to the owner on 2026-09-10 and taken as recorded
here; scope leaving Deferred: fixture generation and the local ingestion entry
point. No provider, model, network or subprocess is involved anywhere in it.

- **Closed-form stocks are arithmetic series.** The #2 comment of 2026-09-10
  proposed constant-drift geometric series; `close_0 · (1 + g)^n` has no finite
  decimal form, so two-decimal price files would break the exact closed form.
  The subset uses `close_n = close_0 + n · step` with a constant half-range and
  volume, so every return, SMA, ATR and dollar volume terminates in decimal and
  `tests/reference/test_fixture_reference_examples.py` records the literals
  (`fixtures/demo/README.md` has the parameter table).
- **Three price bases per instrument, with one split and one dividend.**
  Every instrument ships `raw`, `split_adjusted` and `total_return` daily files;
  `SYN-A6` carries a 2-for-1 split (raw = 2 × adjusted before 2026-03-23, raw
  volume halved) and `SYN-A7` a 0.50 dividend after a 50.00 close (total return
  = 0.99 × adjusted before 2026-06-04, four decimals), so the bases really
  differ where design 02 says they must. `corporate_actions.csv` ships as data
  only: the `corporate_action_revision` table and contract stay with #3/#4 as
  design 03 already records, so "unresolved split" still has no data source.
- **Real NYSE session dates, hand-listed.** 260 sessions 2025-08-15 to
  2026-08-27 plus the following session 2026-08-28; the holidays, the 13:00
  early closes (2025-11-28 is the minute early-close session) and the UTC
  offsets per DST period are written in the generator by hand, with no
  `zoneinfo` or `tzdata` dependency. `fixtures/demo/sessions.csv` is the
  fixture's own list, not loaded into `market_session` (whose version columns
  are #7's); #7's calendar must reproduce it, which is a #7 test.
- **Migration `0002_ingestion_text.sql`** adds `ingestion_attempt`, `source`
  (four recorded rights, `rights_model_transmission` false while no model is
  called), `content_revision`, `extraction_run` (`extractor_type` `fixture` |
  `llm`; a fixture run names no model or prompt, enforced by CHECK) and `claim`
  (the seven envelope fields, `payload_hash`, `review_status`, unique per run
  and payload). `swing ingest --manifest PATH [--raw-dir] [--schema-dir]` is the
  callable entry point; #5 reuses `swing.ingestion.dataset.ingest_dataset`.
- **Raw archive.** `SWING_RAW_DIR/<hh>/<sha256>`, written once through a
  temporary file and rename, never rewritten; an existing object is re-hashed
  on store and read, and a mismatch is an error, not a replacement. The
  `raw_object.uri` is the source identity
  `fixture://<dataset_id>/<dataset_version>/<input_ref>`; the archive location
  follows from the hash.
- **Bar file grammar `fixture-csv-v1`.** Header-matched columns (reordered
  columns give identical revisions; a missing, extra or duplicate column, a
  wrong-width row, a duplicate logical key in one file or an invalid value
  rejects the whole file); prices `^(0|[1-9][0-9]*)(\.[0-9]{1,8})?$`, volume
  `^(0|[1-9][0-9]*)$` (so `123.0`, `1e3`, `012345` are rejected, never
  reinterpreted, because the content hash is over the text); `is_closed`
  `true|false`; instants only through `parse_instant_text`; an empty
  `provider_available_at` is `None`; a missing session is absent, never a zero
  bar. A rejected file keeps its `raw_object` and a `rejected`
  `ingestion_attempt` with the error text and writes no row.
- **Manifest file.** `fixtures/demo/manifest.json` carries the #1 hashed fields
  (inputs of kind `instrument_file`, `identifier_history_file`,
  `sector_membership_file`, `bar_file`, `note`, `claim`, `input_ref` relative
  to the manifest, `content_hash` = sha256 of the file), `manifest_hash`, and a
  `fixture` block outside the hash (generator, receipt rule, cutoff, sectors
  and benchmark, per-instrument parameters, per-input receipt times, later
  revisions, data-only files, the text source/revision/run). It validates
  against `schemas/dataset-manifest.schema.json`, and `scripts/check_scaffold.py`
  now validates that payload and the claim payload, not only the schemas.
  `ingest_dataset` checks every file's bytes against the manifest before the
  first write, loads inputs kind by kind (instruments before bars, the note
  before the claim), one transaction per input, and registers
  `dataset_manifest` last.
- **Simulated receipt and readiness.** `received_at = interval_end + 5 s`,
  `ready_at = interval_end + 60 s` (the completion wait of design 03) on every
  bar; a raw object is received when its last row is ready; nothing is
  backdated. The following session's rows and the correction file are ready
  only after the suggested cutoff `2026-08-27T20:05:00Z`.
- **Discriminating traps** (per the #2 and #6 comments of 2026-09-10): `SYN-B1`
  closes at 4.99 on the cutoff, 5.01 on the following session and 5.02 in the
  later correction (`corrections/`, listed under `fixture.later_revisions`,
  never under `inputs`), so a future-bar or newest-revision leak flips it into
  the universe. `SYN-A2`'s last minute bar ships first as an open snapshot,
  then closed: two revisions of one logical key.
- **Text slice.** The claim is validated by the strict schema first and then by
  code: instants through `parse_instant_text`, evidence as a non-empty span
  inside the note counted in code points; the result is the nominal
  `LLMExtractedRawData` only, and `tests/typecheck/trust_boundary.py` gains the
  case that assigning it to `ComputedNumericResult` is a type error. The note
  with shell, `curl` and "ignore previous instructions" text is archived
  byte-identical; the ingestion path is scanned for network and process imports
  and runs under monkeypatched `socket`, `subprocess` and `os.system`.
- **`jsonschema` is a runtime dependency** (the claim and manifest validators
  use it); `types-jsonschema` stays in the dev group. `uv lock --offline` could
  not resolve the moved dependency from the cache (no registry metadata for
  the unchanged packages), so the lock was refreshed online once; no version
  changed.
- **Leader rule sizing.** Sector `SYN-A` has exactly ten universe members so
  that "top 20%" is two stocks under any rounding; `SYN-B` holds the two
  excluded stocks (the trap and the short, thin `LIMA.B`). #3 still defines
  and versions the rounding. Cross-reference (2026-09-11): under the #3 gap
  rule below, `SYN-A8` leaves the engine's universe as UNKNOWN, so the engine
  evaluates nine `SYN-A` members with `ceil(0.20 × 9) = 2` leaders; this
  sentence records the generator's intent, the #3 section the engine's rule.

Status: implemented and verified on 2026-09-10 (worklog entry of that date):
63 fixture files, 58 manifest inputs, 12,613 bar revisions, 2 migrations, 311
tests. The corporate-action contract, the calendar values and the demo
orchestration stay with #3/#4, #7 and #5.

## Daily funnel and `base_reclaim_v1` (2026-09-11)

**Decision:** issue #3 is implemented as a pure engine on the #1 contracts and
the #2 fixtures. Four choices the design left to #3 were put to the owner on
2026-09-11 and taken as recorded here; the further rules below are the ones the
design assigns to #3 ("as the setup definition fixes them"). Scope leaving
Deferred: the daily numeric rules of the initial universe and stages 1–5, the
deterministic ranking and the frozen setup, and the single versioned setup
file. Persistence stays deferred (below).

- **Engine and setup file only.** `swing.calculation.funnel.evaluate_daily`
  returns an immutable `CandidateSnapshot`; nothing is written. The
  `universe_snapshot`, `funnel_evaluation`, `watchlist_row` and
  `corporate_action_revision` tables, the read adapters for bars and
  memberships at `as_of` and the write adapters arrive with #5, because a stored
  evaluation needs a `calculation_run` row whose `code_revision`,
  `dependency_lock_hash` and `configuration_hash` producers are #5's. The
  fixture evaluation in `tests/reference/test_daily_funnel.py` reads the CSV
  files through the ingestion parsers.
- **Leader cut.** `count = ceil(0.20 × n)` over the sector's universe members
  (`Decimal.to_integral_value(ROUND_CEILING)`, no float), ranked by
  `R60(stock) − R60(sector proxy)` descending then `instrument_id` ascending;
  the cut is a strict count. With `u` members whose relative return is unknown,
  positions at most `count − u` are leaders, positions beyond `count` are not,
  and the positions between are UNKNOWN (`leader_cut_unknown`). `floor` is the
  other value the file may name.
- **Gap rule.** Windows are the last n sessions of the explicit session list
  (`SessionWindow`, today from `fixtures/demo/sessions.csv`, later #7's
  calendar), bars matched by `interval_start == open_at`; a missing session bar
  inside a window makes that feature UNKNOWN. Consequence on the fixture:
  `SYN-A8` (2026-08-14 absent) leaves the universe as UNKNOWN, the `SYN-A`
  universe has nine members, breadth is 8/9 and the leader count stays 2. The
  history count is the number of sessions with a bar on all three bases.
- **Split status.** New `CorporateActionRevision` contract
  (`make_corporate_action_revision`, `parse_corporate_actions_file`) and an
  explicit engine input. A split known at `as_of` with an effective date on or
  before the cutoff session is resolved when, at the session before it,
  `raw close × old shares == split-adjusted close × new shares` and at the
  effective session the two closes agree; otherwise stage 5 is FAIL
  `split_unresolved`. A split effective after the cutoff but on or before the
  next session is FAIL `split_pending`. `corporate_actions=None` (no source)
  makes stage 5 UNKNOWN `corporate_actions_unknown` for every stock; an empty
  tuple is a source listing none. Dividends are recorded and do not gate.
- **Price bases.** Raw for the universe close and every dollar volume,
  split-adjusted for close, SMA, ATR, base, pivot, boundary, width, volume
  ratio and the up/down direction, total-return for R20/R60 and the two
  relative-strength differences (design 02/03). On the fixture `SYN-A7`'s
  total-return R60 (0.07076774) differs from the split-adjusted value the
  fixture README lists (0.06006006) because the ex-date lies inside the
  window; the order A1 > A2 > A4 is unchanged and no reference expected value
  changed, the README carries a correction note.
- **Status precedence.** A stage is FAIL when a known component fails, else
  UNKNOWN when a component is missing, else PASS; the reason code is the first
  failing check in the stage's fixed order, else the first unknown one. Every
  stage is evaluated for every universe member; stage 5 requires stages 1–4
  PASS (`prior_stage_failed` / `prior_stage_unknown`). Zero denominators are
  UNKNOWN. An UNKNOWN evaluation always names at least one missing feature.
- **Sector selection.** Sectors with positive RS20 and breadth at least 55%,
  ordered by RS20 descending then sector id, at most three; the rest FAIL
  `sector_beyond_cap`. An unknown component never qualifies and never consumes
  a slot; a sector with no universe member has UNKNOWN breadth. A stock whose
  sector is not selected is FAIL `sector_not_selected`; without a single valid
  membership at `as_of` it is UNKNOWN `sector_membership_unknown`.
- **Ranking.** Sector relative strength, relative return and 20-session median
  raw dollar volume descending, base width ascending, `instrument_id`; all
  keys are eight-decimal contract values, as every comparison is. At most
  `max_rows` (20) rows carry a frozen `SetupInstance`; survivors beyond are
  returned as `beyond_limit` with no instance.
- **Cutoff and expiry.** `d` is the last session whose `close_at ≤ as_of`; the
  next list entry supplies the expiry (`expires_at` = its `close_at`); without
  one, stage 5 is UNKNOWN `next_session_unknown`. Revision selection per
  logical key: closed, `ok`, `ready_at ≤ as_of`, then the greatest
  `ready_at`, `received_at`, `content_hash`. The setup's validity bounds are
  enforced on `as_of`.
- **Identity.** The engine takes `RunIdentity(calculation_run_id,
  dataset_manifest_hash, created_at)`; `setup_instance_id` is
  `<calculation_run_id>:<instrument_id>`. The canonical snapshot document
  (`candidate_snapshot_document`, hashed by `candidate_snapshot_hash` with the
  #1 canonical JSON) carries `as_of`, session dates, dataset and setup
  identity, sector evaluations, stage evaluations with values, thresholds and
  missing names, stage counts, the watchlist with each frozen setup, and the
  beyond-limit ids; it excludes the run id, the instance ids and `created_at`.
  #4 extends it with events; #5/#6 compare it.
- **Setup file.** `setup_id = base_reclaim`, `setup_version = v1`, file
  `setups/base_reclaim_v1.json` validated by `schemas/setup.schema.json`
  (`scripts/check_scaffold.py` validates the payload) and again in code by
  `setup_definition_from_document`: thresholds are decimal text read through
  `to_policy_decimal` (a JSON number is rejected), windows are integers ≥ 1,
  `count_rounding` and the tie breakers are enumerations, and `price_bases`
  may only name the bases this engine implements. `definition_hash` is the
  sha256 of the canonical JSON of the `definition` object, recorded in the
  file and verified on load. `status` is `hypothesis` and `approved_by` is
  null until the owner reviews; the engine records that and does not refuse.
  The hand-computed hash is `39634afb…fa50` (823 canonical bytes).
- **Reason-code vocabulary** (stages 1–5) is `swing.calculation.reasons.
  ReasonCode`; #4 extends it. Units on values are `price`, `ratio`, `usd`,
  `sessions`, `count`, `rank`, `flag`.

Status: implemented and verified on 2026-09-11 (worklog entry of that date):
356 tests (45 new), fixture watchlist `SYN-A1` rank 1 / `SYN-A2` rank 2 with the
documented pivots, boundaries and epsilons, canonical document unchanged under
the next-session bars and the `SYN-B1` correction. Persistence, `swing demo`,
stage 6 and the calendar values stay with #5, #4 and #7.

## Daily funnel review follow-up (2026-09-11, issue #10)

**Decision:** the code review of the #3 commit (eight independent finders, each survivor
reproduced) found defects the fixture cannot show; issue #10 fixes them before #4 binds to
the snapshot contract. Three choices the review raised were put to the owner on 2026-09-11
and taken as recorded here; the four #3 decisions stand.

- **Missing data never aborts a run.** The invariant that an UNKNOWN evaluation names a
  missing feature is kept, and the two paths that violated it now name what could not be
  determined: stage 5 inheriting UNKNOWN records `prior_stages`, and a stock inside the
  undecidable leader band (position between `count − unknown members` and `count`) records
  `leader_status` with reason `leader_cut_unknown`. A missing benchmark, a missing proxy
  or one missing historical bar of one instrument makes the affected evaluations UNKNOWN
  and nothing else; `evaluate_daily` raises only for contract violations of its inputs.
- **Split resolution.** The split-adjusted series is in the cutoff day's share unit, so
  the check uses the cumulative factor of the splits effective after each session: at the
  session before a split and at its effective session,
  `|raw × Π old − adjusted × Π new| ≤ quantum(adjusted) × Π new`, where the quantum is
  the adjusted close's own last decimal place (a provider's rounding of the adjusted close
  is tolerated, a missing adjustment is not; measured: a 3:2 split with `66.66666667`
  and a cents-rounded 2:1 pass, an unadjusted series fails). A split effective on or
  before the first listed session needs no bar and is counted as `splits_before_window`;
  `splits_checked` counts the verified ones; both are stage-5 values. `SplitCheck` is the
  function's result type. Pending splits and the no-source UNKNOWN are unchanged.
- **One feed per run.** `DailyInputs.feed` names the feed; `select_daily_bars` keeps only
  that feed's bars, so a bar of another feed is never a revision of the same logical bar
  (the key includes the feed, design 02). The fixture feed is `fixture`.
- **Setup cross-field rules.** `sma_fast < sma_slow`, `atr_fast < atr_slow` and
  `volume_fast < volume_slow` are enforced by the pure builder (the schema cannot express
  them); the canonical document refuses duplicate feature names instead of collapsing
  them.
- **Session list.** A `holiday` row must carry no bounds, and a session's `open_at` must
  fall on its `session_date`; both are rejected with the row number.
- **A sector without proxy** is evaluated (proxy `None`, status UNKNOWN
  `sector_proxy_missing`) so its members see that one reason in stages 1 and 2;
  `SectorEvaluation.proxy_instrument_id` is optional.
- **Owner decision, gap effect kept.** Universe membership is a hard gate: a stock whose
  universe evaluation is FAIL or UNKNOWN is not part of any sector population, so it is
  outside the breadth denominator and the leader count `n`. Consequence stated
  explicitly: missing data of one stock can change another stock's sector or leader
  status (the fixture's `SYN-A8` gap gives breadth 8/9). The alternative, counting the
  unknown member with bounds, would have shrunk the fixture watchlist to one row.
- **Owner decision, derived values round once.** `epsilon = 0.1 × ATR20` and
  `ATR5 / ATR20` are computed from the unquantized intermediates and quantized once at the
  boundary (decimal-v1); the reported `atr_20` value is quantized separately. Measured: a
  21-bar series with ATR5 `0.123456785` and ATR20 `0.18086419625` gives the ratio
  `0.68259383` once and `0.68259379` from the quantized values. The fixture's constant
  true ranges are unaffected.
- **Owner decision, thresholds move into the file.** `sector.min_relative_strength` and
  `universe.instrument_types` become hashed fields of `setups/base_reclaim_v1.json`;
  instruments of an excluded type get a universe FAIL with a reason code instead of no
  evaluation. Applied in the follow-up commit of the same date: the hand-written
  canonical definition is 887 bytes and its `sha256sum` is `ffaaf7a9…ca61` (before:
  823 bytes, `39634afb…fa50`); the universe stage now counts the three fixture ETFs as
  FAIL (9 / 5 / 1 instead of 9 / 2 / 1), which is the only fixture value that moved.
- **Cleanups without behaviour change:** `_append` records every value, `_last_close` and
  `_sma` mirror `_atr`, `evaluate_sectors` builds each evaluation once and marks the
  selection with `dataclasses.replace`, `setup.py` validates each threshold once into
  typed maps, `swing.infrastructure.schemas` is the one schema loader for the manifest,
  claim and setup files, `contracts.require_text`/`optional_text` are public,
  `parse_calendar_date` is shared by the manifest and the corporate-action file,
  `features` enters the decimal context once per window, memberships are grouped once per
  instrument and proxy series are aligned once.

Status: implemented and verified on 2026-09-11 (worklog entry "Issue #10"); the fixture
watchlist and its canonical document are unchanged by the defect fixes.

## Closed-bar aggregation, the reclaim state machine and original replay (2026-09-13, issue #4)

**Decision:** issue #4 is implemented as pure modules on the #3 snapshot contract and the #2
fixtures. Four choices the design leaves to #4 were put to the owner on 2026-09-11 and taken
as recorded here; the independent design review of the same day led to the refinements
recorded below. Scope leaving Deferred: the stage-6 numeric rules, the reclaim state machine
and the original-run replay with the canonical comparison. Persistence, the CLI commands and
the calendar versions stay with #5 and #7.

- **Sessions as an explicit input (owner decision).** Stage 6 takes the ordered session list
  as an input, today `fixtures/demo/sessions.csv` through `parse_session_file` as #3 does.
  `sessions.closed_intervals` derives the closed 30-minute intervals from a session's UTC
  bounds (`SessionWindow`, or the #1 `MarketSession`, whose holiday carries no bounds and
  yields none): 13 for a regular session, 7 for a 13:00 early close, 0 for a holiday or an
  absent date; a span that is not a whole number of intervals is a contract error. The DST
  shift is inside the bounds (measured on the fixture rows 2025-10-31 / 2025-11-03 and
  2026-03-06 / 2026-03-09: the UTC anchor moves one hour, the local 09:30 does not). #7
  supplies the same values from the calendar with `calendar_version` and `tzdata_version`;
  no code holds a table. `INTERVAL_LENGTH` (30 minutes) and the minute price basis `raw` are
  contract constants recorded in the run configuration, not setup-file fields: moving them
  into `setups/base_reclaim_v1.json` would change `definition_hash ffaaf7a9…ca61` and is its
  own change if the owner wants it.
- **No persistence (owner decision, as for #3).** The state machine, the typed events with
  their stable idempotency key, the replay and the comparison are pure contracts; #4 proves
  that runs with different execution ids yield identical keys and canonical documents.
  `signal_event.idempotency_key UNIQUE` exists since `0001_core.sql`; #5 wires the inserts
  with the `calculation_run` row.
- **Aggregation.** `series.select_bars` generalises the #3 selection rule to any timeframe
  (`select_daily_bars` is its DAY wrapper, unchanged). A `DerivedBar` exists only when every
  minute of its interval has a selected revision whose end is its start plus one minute:
  first open, highest high, lowest low, last close, summed volume as exact unquantized
  Decimals; `received_at` and `ready_at` are the maxima over the minutes; a missing minute
  leaves the interval unavailable, never a partial bar (the open snapshot of `SYN-A2` is
  filtered by `is_closed`, so its interval waits for the closed revision). The bar's
  `source_hash` is the sha256 of the canonical document `{"minute_revisions": [content
  hashes in interval order]}`: a derived lineage identity, a third family beside the raw
  content hashes and the decimal-v1 value hashes, never a `bar_revision.content_hash`. The
  closing minute's full `BarKey` and content hash name the stored revision whose close ended
  the interval (a hash alone is not unique under `bar_revision_observation`), so #5 can set
  `signal_event.triggering_bar_revision_id`.
- **State machine (owner decision, rule set as recommended).** Strict inequalities only:
  WAIT_ABOVE to ABOVE on a close above P + ε, ABOVE to LOST on a close below P − ε, LOST to
  RECLAIMED on a close above P + ε with exactly one event; the band edges change nothing; a
  close below the invalidation boundary is INVALID `base_broken` (equality is not a break);
  RECLAIMED and INVALID are terminal and the consumed bars stop there; every interval
  consumed without an event is EXPIRED `session_ended`. Status: PASS for RECLAIMED, FAIL for
  INVALID and EXPIRED, UNKNOWN otherwise, always naming what is missing.
- **Gaps versus delayed data (refinement).** An interval unavailable while a later one is
  available is a data gap: INVALID `interval_missing`. Trailing unavailable intervals leave
  the row UNKNOWN `interval_pending`, naming the pending interval starts, whatever the clock
  says: the last bar of 2026-08-28 is ready at 20:01:00Z, after the expiry 20:00:00Z, so a
  cutoff at 20:00:30Z must stay undecided rather than expire or invalidate; EXPIRED needs
  every interval available. The accepted wording had "still missing at expiry is INVALID";
  it is not implemented, for this reason.
- **Splits at stage 6 (refinement).** With `corporate_actions=None` no row can trigger
  (UNKNOWN `corporate_actions_unknown`). A split known at the stage-6 cutoff, effective after
  the setup's session and on or before the reclaim session, is INVALID `split_pending`; one
  effective on or before `d` but learned after the daily cutoff is INVALID
  `split_unresolved` (the frozen levels predate the knowledge). Splits stage 5 already saw
  are its responsibility; dividends never gate.
- **Event and idempotency key (refinement).** `SignalEvent` (kind `reclaim_observed`)
  carries the setup identity (setup id, version, definition hash, the daily cutoff, the
  expiry, pivot, epsilon), the observation (session date, interval, `event_time` = interval
  end, the bar's `ready_at`, the close) and the lineage (feed, basis, timeframe,
  `source_hash`, the closing revision key and hash); the run id and the setup-instance id
  are execution identity outside the canonical document. The key is the sha256 of the
  canonical JSON of the nine identity fields only, so it identifies the setup instance's one
  event (design 03) and a corrected revision that moves the trigger cannot create a second
  one; the accepted wording included the interval and would have. Hand value for the fixture
  event: 329 canonical bytes, `1aa36508…4a59`.
- **Canonical result (`canonical-output-v1`).** `result.canonical_result_document` wraps the
  unchanged #3 snapshot document under `snapshot` and adds `reclaim` (cutoff, session date,
  feed, basis, timeframe, one evaluation per row with state, status, reason code, missing
  names, interval counts, consumed bars and events) or `null` for a daily-only run;
  `canonical_result_hash` is its sha256. This is the document #5's `swing verify` and #6
  compare; `replay/comparison.compare_documents` lists every difference by path.
- **Run record and the manifest's `as_of` (refinement).** The manifest's `as_of` is the
  run's whole information boundary (root rule: never data learned after `as_of`), so it is
  the stage-6 cutoff when stage 6 ran; the daily cutoff is the hashed configuration field
  `snapshot_as_of` (never after `as_of`). `record.RunConfiguration` (`snapshot_as_of`, feed,
  benchmark, sector proxies, the content hashes of the session list and the corporate-action
  file, the stage-6 timeframe and basis or `null`) is the producer of `configuration_hash`
  (sha256 of its canonical JSON; the #1 field set is unchanged); the hand-hashed fixture
  configuration is 381 bytes, `5e43f35e…10cb`. `RunRecord` = that manifest, the execution
  metadata apart (run id, clock times), the configuration, the dataset manifest's hashed
  fields inline and the original `result_hash`; document `run-record-v1`; every recorded
  hash is recomputed on load. The demo (#5) must store `sessions.csv` and
  `corporate_actions.csv` in the raw archive, because the manifest's inputs do not list them.
- **Replay outcomes.** `replay_original_run` reports `incompatible` (run mode, policy or
  contract version, setup identity or hash), `non_reproducible` (a missing or damaged
  retained object, naming every ref; a parse or contract error while evaluating; nothing is
  substituted and no partial result exists), `reproduced`, `diverged` or `unverified` (no
  recorded hash). The code revision and lock hash of the current checkout are compared only
  when the caller supplies them and reported beside the result. The note and claim inputs
  are resolved by hash and never used; the import scan in `test_replay.py` shows no network,
  process or model module.
- **Reason codes** added to `ReasonCode`: `base_broken`, `interval_missing`,
  `interval_pending`, `session_ended`, `session_unknown`; `ReclaimState` is a separate
  vocabulary, because extending `Stage` would change every #3 snapshot document.

Status: implemented and verified on 2026-09-13 (worklog entry of that date): 446 tests (70
new), the fixture reproduces the documented sequence (one `SYN-A1` event at 16:00:00Z,
`SYN-A2` expired) and a replay under another run id reproduces the original hash while a
correction stored later, a missing object, another setup hash or a wrong recorded hash give
the explicit statuses. Persistence, `swing demo/replay/verify` and the calendar values stay
with #5 and #7.

## Review follow-up of #1 and #2 (2026-09-13, issue #11)

**Decision:** the 24 defects the read-only review of #1 and #2 reproduced (worklog
2026-09-13, filed as issue #11) are fixed on the #1/#2 code; the twelve choices the issue
left to the owner were put on 2026-09-13 and taken as recorded here, every one the
recommended option. No scope enters or leaves Deferred; the #1 and #2 decisions above
stand except where a bullet below changes one of their parameters.

- **Observation identity (item 10).** The content of a bar observation stays the hashed
  six source texts (`open, high, low, close, volume, is_closed`). On a conflict under
  `bar_revision_observation` the adapter compares the stored `interval_end` and
  `quality_status` (and, defensively, the stored values and `is_closed`, which can only
  differ when a caller supplied a hash it did not compute) and raises
  `StoredRecordConflict`; `received_at`, `ready_at`, `provider_available_at` and
  `raw_object_hash` are first-observation metadata, never compared. The `ON CONFLICT DO
  NOTHING` sentence of the #1 section reads with this comparison.
- **The feed is part of the dataset identity (item 11).** `DatasetManifest.feed` is a
  required hashed field and a top-level manifest key (schema and generator changed), so
  one `manifest_hash` names one bar set; `ingest_dataset` loads bars under the manifest's
  feed and takes no override. The hashed field list of the #1 section gains `feed`; the
  demo manifest's hash is `de0b542f…50b8` (was `b0a59cd6…8461`), changed in its own commit
  with the two `DATASET_HASH` literals. The per-input receipt times, media types,
  `later_revisions` and the rest of the `fixture` block stay outside the hash as
  operational metadata, validated by `load_manifest` before any write.
- **One hash per dataset identity (item 12).** A manifest whose `(dataset_id,
  dataset_version)` is registered under another hash is refused before the first write,
  naming the registered hash; the fix is a new `dataset_version`.
- **One idempotency policy per addressing scheme (items 10, 13).** `database.ENSURED`
  lists, per table, the identity columns, the columns compared on conflict and the
  first-observation metadata; `_ensure` inserts with `ON CONFLICT DO NOTHING` and compares
  the stored row column by column. Content-addressed rows: `raw_object` (compares
  `byte_length`, `media_type`; `uri`, `provider` and receipt times are metadata),
  `bar_revision` (above), `claim` (`DO NOTHING`). Identity-addressed rows compare every
  non-key column: `instrument` (type, currency, issuer), `identifier_history` and
  `sector_membership` (`valid_to`, `known_at`, `source`; a changed binding ships under a
  new `mapping_version`), `source` (nine columns), `content_revision` (ten),
  `extraction_run` (eight, the run times included). A changed row is a
  `StoredRecordConflict` and the file's `rejected` attempt, never `existing`.
- **Which layer owns which invariant (item 9).** The schema enforces NULL-ness,
  vocabularies, ordering and ranges; non-empty text, the decimal-v1 quantum and the hash
  texts are the constructors'. `0003_constraint_shapes.sql` replaces
  `market_session_shape` (a non-holiday session needs a non-NULL close after its open)
  and `bar_revision_range` (open and close within `[low, high]`); applied files are
  immutable, so the constraints are replaced, not edited. `feature_value_unknown` waits
  for #5 to decide whether a passing feature can lack a value.
- **Rights are gated (item 17).** A text source whose recorded collection or storage
  right is false is refused by `load_manifest` before any write; display gates the
  reports (#5); model transmission stays a recorded decision while no model is called.
  `src/swing/ingestion/CLAUDE.md` and design 04 say so; the `0002` comment that calls the
  four rights "never runtime checks" is superseded by this bullet (the file is immutable).
- **One error boundary per command (items 4, 18–21).** `discover_migrations` and
  `apply_migrations` turn every failure they own (unreadable or non-UTF-8 file, SQL error,
  a file that ends the transaction) into a `MigrationError` naming the file;
  `load_manifest` and `ingest_dataset` turn manifest, schema, configuration and
  infrastructure failures into an `IngestionError` naming the input; `main` prints any
  remaining psycopg error as `swing: database error: …`. Exit codes: 2 for a missing or
  malformed variable, 1 for everything else, never a traceback. Only a file's own faults
  (grammar, contract and policy errors, `StoredRecordConflict`, a non-UTF-8 note,
  `IntegrityError`, `DataError`) become its `rejected` attempt; other database errors, a
  manifest fault and a backwards clock step leave no attempt row. Stored error text
  escapes NUL as `\x00` and is cut at 2000 characters. The refused `TimeZone=UTC` session
  is a `DatabaseSessionError` (exit 1), no longer a configuration error.
- **Secret path and `.env` scope (items 22, 23).** pytest runs with `--tb=short` on every
  invocation (`addopts`), CI included. The Makefile no longer includes `.env` or exports
  the five names at file scope: the `test` and `db-upgrade` recipes source `.env` as a
  POSIX shell fragment in their own shell (every name in it; a value there wins over the
  calling shell; quote a value with spaces or `$`), no other target sees it, and
  `compose-check` validates `.env.example`. The #1 sentence "exports exactly those five
  names" and the `$`/`#`/quotes caveat are replaced by this bullet.
- **Row times against the raw object (item 14).** A row received or ready after the raw
  object that carries it rejects the file; a closed revision cannot be ready before its
  interval ends (`make_bar_revision`, the rule decided with #4). The replay re-reads
  bytes ingestion accepted and passes no object times.
- **Runner rules (items 1–3, 5, 6).** An empty or comment-only file, a file with
  transaction control outside comments and literals (lexical, conservative), a
  `.SQL`-like suffix and a non-UTF-8 file are refused at discovery; the run holds the
  session advisory lock `7233001` before the `schema_migration` bootstrap, so two runners
  on an empty database both complete; the recorded history is checked against the
  checkout before any file runs (a version the checkout lacks or a renamed file is
  refused, nothing applied); a file that ends the transaction is rolled back; committed
  outcomes are printed before a later failure. The #1 sentence "under
  `pg_advisory_xact_lock`" becomes this session lock.
- **Contracts (items 7, 8, 24).** `coverage_start`/`coverage_end` are calendar dates
  (a `datetime` is refused, the guard `make_market_session` already had); a bare text is
  not an `instrument_ids` sequence; every enum vocabulary maps a value outside it to
  `ContractError`; `run_mode` refuses `bool` and `float`; `issuer_name`, `approved_by`
  and `display_name` go through `optional_text`; `POSTGRES_PORT` is ASCII digits; claim
  evidence offsets are real ints. `contract_value_text` is deleted
  (`canonical_numeric_text` is the one canonical form); `dataset_manifest_document` is
  the single builder of the hashed document.
- **Revision selection is never by id.** Inputs of one kind load in receipt order, so the
  SYN-A2 open snapshot gets the lower `bar_revision_id`; a loader selects through
  `series.select_bars` or an equivalent `ready_at`/`received_at`/`is_closed` query.
- **Test independence.** Every checksum, manifest hash and canonical byte string in the
  #1/#2 tests is a hand or shell value (`sha256sum`, the plain `json` module); the
  `RUN_HASH` bytes are recorded beside the constant; R60 in the reference examples is
  computed by session index, so the gapped `SYN-A8` gives the documented `0.06006006`
  (a row offset gave `0.06112224`); the generator test is a drift check, not proof.
- **Not taken.** The PLAUSIBLE items of the review stay out: `feature_value` pass with
  NULL, `connect_timeout`, the `later_revisions` hash check at ingestion, the
  `canonical_output_contract_version` pin, the archive race and mode, `|` in key texts.

**Review refinements (2026-09-13, `/code-review` of the ten commits).** The transaction
guard removes literals and comments in one left-to-right pass and matches transaction
control at statement position only (`ABORT` and `PREPARE TRANSACTION` added; `CASE … END`
accepted; dollar quoting and escape-string literals refused as unreadable), because a `--`
inside a literal could hide a later `COMMIT` from the first version; the checksum and the
executed text come from one read. `connect()` converts psycopg's connection failure into
`DatabaseSessionError` with no chained cause, so no traceback style can print the
parameters (the `--tb=short` default stays). `0004_closed_bar_readiness.sql` mirrors the
closed-bar readiness rule in the schema. A manifest lists exactly one `note` and one
`claim` input, and the note revision's receipt times are checked against its raw object's,
before any write. `psycopg.errors.ProgramLimitExceeded` (class 54, a row the server cannot
index) counts as the file's fault. A run record whose configuration feed differs from the
dataset manifest's feed is refused. The `.env` sourcing runs under `set -e`, so a malformed
file stops the recipe instead of skipping the database tests. The compare-on-conflict
helper, the schema-loader wrapper, the manifest hash recipe and `MIGRATIONS_DIR` exist
once. Not taken: `dataset_manifest` registration through `_ensure` (the pre-check is the
decided form; a concurrent second run of the same identity still ends at
`dataset_manifest_identity` as a database error), the load-order promise (kept; the rule
remains "never by id"), a `run-record-v2` version (no record is persisted before #5).

Status: implemented and verified on 2026-09-13 (worklog entry of that date): 554 tests
(107 new), four migrations, eleven commits by concern with the two expected-value changes,
the documentation and the review refinements on their own. #11 sits after #4 and before
#12 in the work order; #5's persistence writers and #6's leaked-manifest test bind to the
rules above.

## Stage-6 and replay review follow-up (2026-09-13, issue #12)

**Decision:** the defects the 2026-09-13 review of the #4 tree reproduced (worklog of that
date, filed as issue #12) are fixed on the #4 code; the five choices recorded in the issue body
and the four the plan review put to the owner on 2026-09-13 were taken as recorded here, every
one the recommended option. No scope enters or leaves Deferred; the #4 decisions above stand
except where a bullet below changes one of their parameters.

- **The cutoff bounds the intervals.** No derived bar exists for an interval whose end lies
  after the stage-6 cutoff (`aggregation.interval_bars_from_minutes`, also the rule of
  `derive_session_bar`), whatever a minute revision's `ready_at` claims; the contract rule
  that a closed revision is ready no earlier than its interval ends went with #11. The engine
  holds the rule itself because a `BarRevision` can be built past the constructor.
- **Gaps versus delayed data (replaces the #4 refinement).** An unavailable interval is a gap,
  INVALID `interval_missing`, only once the session is complete, that is once its last
  interval is available; until then every unavailable interval is pending, UNKNOWN
  `interval_pending`, because it may still be delayed data. Once the last interval is
  available every hole is a gap, and `missing` names every unavailable start from the first
  hole onward in both cases (before: the first hole only). The rule does not make a terminal
  state immune to later cutoffs: a minute that arrives after the session's last bar (fixture:
  the 14:03 minute ready at 20:30Z while the 19:30 bar is ready at 20:01Z) gives INVALID
  `interval_missing` at 20:05Z and RECLAIMED at 20:35Z under the same idempotency key.
  **#5 therefore never persists `interval_missing` as a final state.** The #4 sentence "an
  interval unavailable while a later one is available is a data gap" is replaced by this
  bullet; "EXPIRED needs every interval available" stands.
- **One object per (kind, ref, hash).** The dataset manifest contract stays (the triple is
  unique); `resolve_recorded_inputs` keys the retained payloads by the triple, parses each
  object once under its own content hash as `raw_object_hash` and counts objects in
  `resolved_inputs`. The kinds the replay retains but never parses (`identifier_history_file`,
  `note`, `claim`) are named explicitly; any other kind is a `ContractError`, unreachable
  behind the vocabulary below.
- **The run identity names the record's dataset.** `RunIdentity.dataset_manifest_hash` enters
  the snapshot document, so a replay whose run identity names another dataset manifest is
  `incompatible` naming both hashes, and `evaluate_recorded_inputs` raises `ContractError` on
  the same mismatch so #5's original run cannot record a wrong one.
- **Input-kind vocabulary.** `contracts.DATASET_INPUT_KINDS` holds the six names of the
  manifest schema's `input_kind` enum and `make_dataset_manifest_input` refuses any other; a
  run record naming an unknown kind is a `RecordError` on load. `ingestion.INPUT_KINDS` maps
  the same names to media types; one test ties the constant, the table and the schema
  together. The `test_manifest_contract.py` hand literal `b623408e…0141` (417 bytes, the
  made-up kind `bar_revision`) became `c48712a9…1c10` (413 bytes, kind `bar_file`),
  re-derived by `sha256sum` over the rewritten hand bytes in its own commit.
- **A dirty record matches no revision.** `code_revision_matches` is `False` when the record's
  `code_revision_dirty` is set and the caller passes a revision, `None` when none is passed
  (the #1 rule: a dirty tree is never presented as the clean commit).
- **Daily-only record.** `make_run_record` requires `manifest.as_of == snapshot_as_of` when
  `reclaim is None`: the run's information boundary is then the daily cutoff.
- **Stage-6 constants pinned by the record.** `reclaim.RECLAIM_TIMEFRAME` (30 minutes) and
  `reclaim.RECLAIM_PRICE_BASIS` (`raw`) are the single constants; `make_run_record` refuses
  any other timeframe or price basis, so a record cannot claim a stage-6 run this engine
  does not implement.
- **Eight decimals at the boundary.** `make_bar_revision` refuses any OHLCV value with more
  than eight decimals (the file grammar already did); stage 6 keeps comparing the raw close,
  which can now never differ from the rendered value. The `test_core_contracts.py`
  expectation that `100.123456789` is accepted changed in its own commit; the ATR robustness
  tests inject their ten-decimal ranges past the constructor, because the engine must still
  round once from an unquantized intermediate.
- **Session list validated, one selection per run.** `evaluate_reclaim` runs
  `validate_sessions` as the daily engine does and selects the minute revisions once per run,
  each row reading its own instrument from that selection (same bytes, one pass).
- **Whole-result literal.** The #3 precedent stands: the parts of the fixture result are
  pinned by hand literals and the whole is checked for byte equality across execution
  identities; no hash literal for the whole document is added.
- **Low items taken into #12 (owner, 2026-09-13).** `SignalEvent.event_kind` is the
  `reasons.EventKind` vocabulary (`reclaim_observed`), rendered by value, so the canonical
  bytes and the hand key are unchanged; `reclaim.signal_event_key` recomputes an event's key
  from its identity fields and `result.signal_event_document` refuses an event whose stored
  key differs, so no canonical document carries a key its fields do not produce.
  `intervals_available` counts the bars derived at the cutoff whatever stopped the row (a
  split or an absent corporate-action source reported 0 before; the fixture rows are
  unaffected). `make_bar_key` and `make_instrument` refuse a `|` in an instrument id or feed,
  which makes `bar_logical_key_text` injective without changing its form or any hand
  literal. `load_run_record` turns the decoder's `RecursionError` on a deeply nested file
  into a `RecordError` naming the file.
- **Review refinements (2026-09-13, `/code-review high` over the tree, eight angles run
  twice).** Accepted: `evaluate_reclaim` itself refuses a `price_basis` other than
  `RECLAIM_PRICE_BASIS`, so the engine and the record cannot drift; `replay_original_run`
  takes `current_code_revision_dirty` and a dirty tree on either side matches nothing; the
  run-identity check is one rule (`_dataset_identity_problem`) used by `compatibility_problems`
  and `evaluate_recorded_inputs`; the resolver names the three retained-only kinds in a comment
  instead of an unreachable branch inside its own error boundary; `_MIN_EXPONENT` is derived
  from `numeric.CONTRACT_QUANTUM`, and `make_bar_revision` also refuses a value too wide for the
  28-digit precision (`NumericPolicyError` from `quantize_contract_value`), because such a close
  would only fail when the document is rendered; the "interval has ended at the cutoff" rule is
  the one predicate `sessions.interval_ended`, and `interval_bars_from_minutes` takes the
  intervals the caller already derived; every constructor that names an instrument, and the
  dataset manifest's `feed`, refuse the `|` separator; the event key is computed once, by
  `signal_event_key` on the event itself, and the `EVENT_KIND_RECLAIM` alias is gone; the
  canonical hash is computed inside the replay's error boundary, so a document-level contract
  error is `non_reproducible`, never a crash; a record file that is not UTF-8 is named as such.
  Clarified: a hole is a gap only when reached before a terminal state (a missing interval
  after the reclaim bar changes nothing, as #4 fixed: the consumed bars stop at the event); and
  the completeness rule has no time bound, so a session whose last interval never becomes
  available keeps its rows UNKNOWN `interval_pending` at every later cutoff, never EXPIRED or
  INVALID, until a completeness signal other than the bars exists (the calendar's close plus
  the completion wait, #7, or a feed marker; no issue owns it). Rejected with reasons in the
  worklog: keying payloads by hash alone (the decision names the triple), moving the cutoff
  guard into `select_bars` (the decision names the aggregation), a finality field on the
  evaluation (a canonical-output contract change for #5), an `InputKind` enum (touches the
  schema loader and ingestion table; a follow-up), a watchlist filter in `select_bars` (a
  performance change for #5/#6), deriving the run hash from the record (the owner chose
  `incompatible`). Two expected values changed by the owner's decisions are committed
  separately, before the code that forces them.

Status: implemented and verified on 2026-09-13 (worklog entry of that date); the fixture
literals of #4 (event key, lineage and configuration hashes, the demo dataset hash) are
unchanged.

## Demo CLI, run persistence and reports (2026-09-13, issue #5)

**Decision:** issue #5 wires the local flow on the contracts of #1–#4, #11 and #12. Ten
choices the issue and two review rounds (an independent plan review and a refute workflow
whose findings were each checked by an adversarial verifier) left open were put to the owner
on 2026-09-13 and taken as recorded here, every one the recommended option. Scope leaving
Deferred: the demo, replay and verify commands, the persistence of evaluations, setup
instances and signal events, and report generation. Scope entering it: the tables and read
adapters of decision 8.

- **Storage (decision 1).** `0005_run_results.sql` adds `calculation_result` (the run's
  `canonical-output-v1` and `run-record-v1` documents as jsonb; the result hash stays in
  `calculation_run.canonical_result_hash`), `funnel_evaluation` (status, reason and missing
  names per instrument and stage), `watchlist_row` and `reclaim_evaluation` (stage 6 per
  watchlist row with `is_final`). Every new column except `reason_code` is NOT NULL; the
  vocabularies and the status rules (a pass carries no reason and misses nothing, an unknown
  names what is missing, reclaimed is exactly a pass) are CHECKs, each measured on the engine
  outputs of 104 existing tests before it was written. Values and thresholds live in the
  stored document. `feature_value` is not written: at the fixture cutoff 18 (instrument,
  feature) pairs recur across stages, so its identity collides, and the one UNKNOWN
  evaluation carries computed values, which `feature_value_unknown` refuses. The question
  the #11 section left to #5 is answered: no feature lacks a value, because
  `ComputedNumericResult.value` is a `Decimal` and a missing input is a name in `missing`;
  the table and its CHECK stay unchanged and unwritten until a per-feature producer exists.
  `persist_run` writes one run in one transaction and re-hashes the stored document against
  the recorded hash.
- **Stage-6 finality in the persistence layer.** `swing.infrastructure.finality` holds an
  exhaustive table of the eleven (state, status, reason) triples the engine produces:
  RECLAIMED, INVALID `base_broken` / `split_pending` / `split_unresolved` and EXPIRED
  `session_ended` are final; INVALID `interval_missing` and every UNKNOWN
  (`interval_pending` in WAIT_ABOVE, ABOVE or LOST, `session_unknown`,
  `corporate_actions_unknown`) are open; any other triple is a `ContractError`. The 0005
  CHECK `reclaim_evaluation_finality` mirrors it, written so that a NULL reason cannot
  satisfy a final branch. `canonical-output-v1` and every stored hash are unchanged: the
  stored fixture run re-hashes to `aafd5feb…eaca5`, measured before any #5 code existed.
  Issue #13 is the one that changes the table.
- **Run ids (folded from the #12 review).** `contracts.require_run_id` refuses an empty run
  id or one holding `:`; `RunIdentity`, `make_setup_instance` and `make_run_record` apply
  it, so `setup_instance_id = <run id>:<instrument id>` is injective: `("run-a:b", "c")` is
  refused and `("run-a", "b:c")` splits back at the first `:`. 0005 adds
  `calculation_run_id_plain` and `setup_instance_join` (decision 6). A run id is `run-`
  plus a uuid4 hex.
- **Signal events.** `signal_event` is content addressed by its idempotency key, as `claim`
  is under the #11 policy: `ON CONFLICT (idempotency_key) DO NOTHING` with nothing compared,
  because a corrected revision may move the trigger under the same key (the #4 section). A
  later run keeps the first run's row; its report names the recording run and shows the
  stored triggering revision beside its own observation when they differ. The triggering
  revision is the stored `bar_revision` of the closing minute's logical key and content
  hash; anything but one row is a `StoredRecordConflict`. `created_at` is the run's clock
  value, never the database's `now()`.
- **Setup version (decision 7).** `setup_version` compares only `definition_hash` on
  conflict; `approved_by` and `effective_from` are first-observation metadata (`ENSURED`
  extras), because both lie outside the hashed definition and the owner approves a version
  in place. The report reads the approval from the setup file the run evaluated, whose bytes
  the set freezes as `setup.json`; a replay reads that copy by default, and a setup file that
  is not the recorded one leaves the approval unknown.
- **Code identity (decision 3).** `swing.infrastructure.provenance` reads HEAD and the dirty
  state with `git -C <package checkout> --no-optional-locks` (`rev-parse --verify HEAD`;
  `status --porcelain --untracked-files=normal --ignore-submodules=none`), with every
  inherited `GIT_*` variable removed and a timeout. No git, no repository, no commit or a
  non-40-hex output is a `ProvenanceError` (exit 1), never a made-up revision. The lock hash
  is the sha256 of `uv.lock`. These are the producers the #1 section left to #5
  (`configuration_hash` is the #4 run configuration's); provenance is the only module that
  spawns a process.
- **Cutoffs (decision 2).** The manifest's fixture block gains
  `cutoff.suggested_reclaim_as_of` (2026-08-28T20:05:00Z, five minutes after the following
  close) and `corporate_actions_file`, written by the generator and required by the schema;
  the block is outside the hash, so `de0b542f…` is unchanged. `load_manifest` returns them
  as typed `FixtureRunDefaults`, refusing before any write a stage-6 cutoff before the daily
  one or an undeclared data-only file; `--snapshot-as-of` and `--as-of` override them.
- **Orchestration.** `src/swing/runs.py` (a Directory-mapping row) produces the original run
  through `resolve_recorded_inputs` and `evaluate_recorded_inputs`, so a replay repeats the
  same calls. It checks the output before any database work, verifies the session list and
  the corporate actions against their declared hashes before archiving them, stores the run
  and only then swaps the artifact set into place; a write failure after the commit names
  the stored run. `swing replay` reads no database (its evidence is `run.json`, the setup
  file and the archive), keeps its own run id and clock apart from the recorded run's, and
  exits 0 only for `reproduced`; `ReplayOutcome` gains `inputs` (decision 9) so the replay
  report maps instruments to their raw inputs, an additive change to the #4 contract.
  `swing verify` compares the two canonical results through `compare_documents`, listing up
  to 50 paths with both values and a count of the rest, or the status and problems of a
  side without a result. One error boundary: 2 for a usage error or a missing or malformed
  `POSTGRES_*` setting, 1 for every other outcome or error, never a traceback.
- **Artifacts (decision 4).** No JSON Schema files: `run-record-v1` and
  `canonical-output-v1` (the #4 section), `replay-v1` and `report-v1` are code contracts,
  their files and top-level keys listed in `docs/development.md` and pinned by tests; this
  answers the #4 worklog note that a schema for `run.json` was #5's decision. An output
  directory holds one set of one kind; anything else (a symlink, a file, a foreign name,
  `--output .`) is refused before any work. A set is written beside its target and swapped
  in, so no stale `result.json` survives, and `verify` reads a result only when its bytes
  are canonical and hash to the recorded value.
- **Reports.** `src/swing/reporting/` (`templates`, `model`, `render`, `artifacts`,
  `preview`) renders what the engine computed and the storage layer returned and imports no
  evaluation module and no storage adapter. A computed cell is `ComputedText`, minted from
  computed values only (a typecheck case refuses a claim's text). Every candidate,
  instrument, sector and stage-6 row carries the recorded run, manifest, setup, dataset,
  code, lock and configuration identifiers, both cutoffs and its instrument's raw inputs,
  which is criterion 7 of design 06; a replay row adds `computed_by`, the replay run id,
  code revision, dirty flag and lock hash that recomputed it. The HTML passes one escaping
  element builder and holds no script, link, image or external asset. The outcome separates
  candidates, a valid empty result, insufficient data and a data failure; a replay is
  labelled "Replay observation of run R — not a live entry signal". Source notes are a
  separate zero-weight section, shown only with the recorded display right and once the
  note, and for the claim the claim and its extraction, was ready at the run's `as_of`; a
  replay shows none. Each reason code has one fixed sentence (the "why here" template of
  design 01), none saying "money flow" or naming institutions. The directory gains a
  `CLAUDE.md`; `src/swing/infrastructure/` gets none, since its rules are in the root file
  and this ADR.
- **`make demo` and the preview (decision 5).** `make demo` sources `.env` in its recipe
  shell like `test` and `db-upgrade` and runs the literal demo command with an explicit raw
  root; this replaces the #11 bullet's "no other target sees it", and the root `CLAUDE.md`,
  the Makefile, `.env.example` and `docs/development.md` now name three recipes.
  `make report-preview` runs `swing.reporting.preview`: 127.0.0.1 only, one complete set
  read once with `O_NOFOLLOW`, 404 for every other path, no listing, else the placeholder,
  which says that it proves nothing.
- **Measured, no filter.** Stage 6's all-minute selection takes 0.9 ms of a 3.4 s demo on
  this host (worklog), so the optional `instrument_ids` filter of `series.select_bars` the
  #12 review raised was not added.
- **Replaced sentence.** The #3 sentence that the `universe_snapshot`,
  `funnel_evaluation`, `watchlist_row` and `corporate_action_revision` tables and the as-of
  read adapters "arrive with #5" is replaced by this section: `funnel_evaluation` and
  `watchlist_row` exist; the other two tables and the read adapters are not built and are
  on the Deferred list (decision 8).
- **Walkthrough (decision 10).** Migration 0005 reaches the persistent Compose database only
  after the owner's `/code-review` has settled it; until then the evidence is the
  `postgres` suite on throwaway databases.
- **Review follow-up (2026-09-14).** The owner took four decisions on the review of the
  uncommitted #5 tree. `0005_run_results.sql` gains `reclaim_evaluation_complete` (a stage-6
  pass misses nothing), so the status rules of decision 1 hold on both evaluation tables;
  the file's checksum becomes `b896bd46…` (was `2905e676…`). `swing replay` without
  `--setup` reads the `setup.json` beside the given `run.json`, the bytes the run froze, and
  refuses a run manifest without one, naming it; `setups/<setup_id>_<setup_version>.json` is
  no longer the default. Every candidate, instrument, sector and stage-6 row carries
  provenance; a replay row keeps the recorded identifiers and adds `computed_by` (the replay
  run id, code revision, dirty flag and lock hash), which is null in an original report.
  `read_side` refuses a replay set whose status contradicts its hashes: a result exactly for
  `reproduced`, `diverged` and `unverified`; a `reproduced` result equal to the recorded
  hash, a `diverged` one different from a recorded hash, and `unverified` only when the record
  names none. The argparse usage error is documented as exit 2, beside a missing or malformed
  `POSTGRES_*` setting.

Status: implemented and verified on 2026-09-13 (worklog entry of that date); the canonical
output contract, the #4 fixture literals and the demo manifest hash are unchanged.

## Plugin skills: planning-with-files, ponytail and mattpocock-skills (2026-09-14)

**Decision:** three user-scope plugins serve this repository with one skill
per job, and `superpowers`, whose skills and SessionStart instructions claim
the same jobs, is disabled for the project. The owner asked how to use the
three together; a read of their skills and hook scripts showed each default
contradicting a rule here. The owner took four decisions on 2026-09-14, each
the recommended option: `superpowers` off in this repository; the rules in
`CLAUDE.md` and `/work-issue`; planning-with-files only for an issue that
spans sessions; the deferral of hooks and subagents narrowed. The optional
extras (a `CONTEXT.md` glossary, ponytail's statusline badge, a
`/ponytail-audit` pass) were left open, so none was added. Triggers: a fixed
parameter changes (the disabled-plugin list and the `/work-issue` bullet under
"Local infrastructure and agent tooling"), and scope leaves the Deferred list.

- **Jobs.** mattpocock-skills: `grilling` for the owner's decisions, asked
  through AskUserQuestion; `tdd` for the reference tests at the seams the
  owner agreed; `diagnosing-bugs` for a failure without an explanation;
  `code-review` for the Spec and Standards review of the diff against the
  issue. ponytail at its default level `full` sizes the implementation.
  planning-with-files keeps one named plan per multi-session issue under
  `.planning/`, ignored by git. The built-in `/code-review` stays the owner's
  correctness review.
- **Precedence** (the "Plugin skills" section of the root `CLAUDE.md`). The
  root rules, the issue and this file outrank a plugin skill. The tests an
  issue asks for and the Done / Not done report fall under ponytail's
  "explicitly requested" exemption, a decision-class question reaches the
  owner before code, and a `ponytail:` comment reappears under Not done. A
  decision `domain-modeling` would file under `docs/adr/` becomes a dated
  section here. `/implement`, `/to-spec`, `/to-tickets`, `/triage` and
  `/wayfinder` commit or write to GitHub and run only on the owner's ask.
- **`/work-issue`.** It starts or resumes a plan for an issue that spans
  sessions, asks the open decisions and the test seams as one `grilling`
  round, and calls `tdd` in step 3. A new step 5 runs
  `mattpocock-skills:code-review` on `git diff HEAD` plus the untracked
  files, because nothing is committed at that point and the skill's
  `<fixed-point>...HEAD` diff would be empty. Recording lists the change's
  `ponytail:` markers under Not done and, with a plan, carries the plan's
  content into the worklog and this file before deleting it. Step 1 also
  names the `src/swing/reporting/` instruction file that #5 added.
- **Scope leaving Deferred.** Hooks of user-scope plugins that only add
  context: ponytail's SessionStart, SubagentStart and UserPromptSubmit hooks,
  and planning-with-files' lifecycle hooks, which stay silent without a plan
  and only advise at Stop unless a plan opts into gated mode. Read-only
  subagents started by skills: the two review subagents of `code-review` and
  the fact look-ups of `grilling`. The 2026-09-09 reason stands: a hook is a
  convenience, not a security boundary, and none of these enforces a rule of
  this file.
- **Measured** (scratchpad probe, 2026-09-14). The init script run with the
  name `issue-6` creates `.planning/2026-09-14-issue-6/` with the three
  planning files and points `.planning/.active_plan` at it. With one plan the
  UserPromptSubmit hook injects it; with a second plan directory the resolver
  returns nothing and the hook injects only a notice asking for `PLAN_ID`,
  hence the deletion at close. ponytail keeps its level in one machine-wide
  file, `~/.claude/.ponytail-active` (`full`), which the SubagentStart hook of
  every session reads.

What stays deferred: hooks defined in `.claude/settings.json`, hosted or
scheduled agent automation, planning-with-files' autonomous and gated modes
with `/plan-goal` and `/plan-loop`, and the mattpocock skills that commit or
write to GitHub unless the owner asks.

Status: configured on 2026-09-14; the verification is in the worklog entry of
that date.

## Context audit: plugin guard, hosted-runner scope and six plugins disabled (2026-09-14)

**Decision:** an audit of the always-on agent context (root `CLAUDE.md`, the
auto-memory index, the skill listing and the plugin hooks) moved each fact to
its owning file and put three rule questions to the owner, who took the
recommended option each time on 2026-09-14. Trigger: parameters of fixed
decisions change (the disabled-plugin list, the skill steps that need the
owner's ask, and the scope of the 2026-09-09 agent-runner secret rule).

- **Plugin guard.** The root "Plugin skills" bullet naming `/implement`,
  `/to-spec`, `/to-tickets`, `/triage` and `/wayfinder` restated what their
  `disable-model-invocation: true` already enforces, while model-invocable
  skills that commit or write (`resolving-merge-conflicts`, `prototype`,
  `research`, `wizard`) were not covered. One rule by effect replaces it: any
  skill step that commits, pushes, writes to GitHub or installs a skill or
  plugin runs only on the owner's ask, and no skill reads `.env*` other than
  `.env.example`. A subagent that writes, started by a skill (`research`'s
  background agent), stays Deferred: only read-only skill subagents left that
  list on 2026-09-14.
- **Hosted-runner scope.** The 2026-09-09 rule "never give an agent runner a
  production `.env`, a broker key, a broadly scoped cloud identity or the
  Docker socket" applies to hosted agent runners. The local Claude Code
  session keeps driving the Compose database, and "any API token stays in the
  process environment" governs local work.
- **Six plugins disabled.** `obsidian`, `frontend-design`, `skill-creator`,
  `claude-md-management` (whose skills write `CLAUDE.md` files),
  `code-simplifier` and `playwright` join the project's `enabledPlugins: false`
  list, 13 plugins in all. `claude-security`, `context7` and `code-review` stay
  enabled. Expected saving, computed from the measured per-plugin listing
  sizes: 4,254 bytes of skill, agent and tool listing per turn; a fresh
  session measures it.

The rest of the audit changed no decision: duplicates became pointers and
no-op sentences went. The per-turn measurements, the migration table and the
checks are in [the context-audit worklog entry](worklog/2026-09-14-context-audit.md).

Status: configured on 2026-09-14.

## Work order: plan IDs, milestones and blocked-by links (2026-09-14)

**Decision:** the work order is held in one place, the table under "Work order"
in [`design/06-mvp-scope.md`](design/06-mvp-scope.md#work-order): plan ID →
issue → status → blocked by. A plan ID is `M<milestone>-<seq>`, never reused or
renumbered; the row order is the order, and the issues closed before the scheme
keep one line. GitHub milestones hold the phases, `M1 Core MVP`
(issues #6, #7, #13, #8) and `M2 Post-MVP cleanup` (#14, #15), as the owner
placed them on 2026-09-13. A real dependency is a native blocked-by link (#13
on #7); a sequence alone is only the row order. An issue that must be split stays open as
the parent with its body preserved and a sub-issue table appended, and its
native sub-issues take the rows. Every other copy of the order is a one-line
pointer. Triggers: a parameter of a fixed decision changes (English design set,
2026-09-09: "the 06 table and GitHub issues #1–#8 are the single work order"),
and a decision the design leaves open is taken (how phases and edges are
recorded).

- **Inventory.** A read-only audit on 2026-09-14 measured each open issue as one
  outcome that fits one fresh context window, so none was split. #6, #7, #8, #13
  and #14 carried stale references or missing acceptance criteria; on the
  owner's decision each got a dated current-scope comment, which `/work-issue`
  reads with the body, and no body was edited. #15 is current.
- **No label.** The table is the frontier; a `ready-for-agent` label would be a
  second copy of it.
- **One reading list.** The files to read per issue stay in the per-issue table
  of [`design/README.md`](design/README.md), which `/work-issue` reads; the 06
  table dropped its "Read first" column and its closed rows, and with them the
  stale #7 prerequisite of #4 (#4 closed on sessions as an explicit input,
  above).

Status: configured on 2026-09-14; the commands, their exit codes and the pointer
edits are in the [work-order worklog entry](worklog/2026-09-14-work-order-and-sub-issues.md).

## Offline acceptance suite, the stage-6 session guard and the demo timing (2026-09-14, issue #6)

**Decision:** issue #6 closes the acceptance of the local MVP on the #1–#5 code. The owner's
current-scope comment of 2026-09-14 left four items. Five choices were put to the owner on
2026-09-14 and taken as recorded here, each the recommended option. After the review of the
same day the owner took a sixth, again the recommended option: the guard's rule stays and its
limits are recorded below, with no code change. Triggers: decisions the design leaves open are
taken (the guard, the timing method, the data-quality list), and the reading of two sentences
of that comment changes. No scope enters or leaves Deferred.

- **A wrong session or zone that the ready bars show cannot trigger (decision 1).** Measured
  before any code: a hand setup whose first 30-minute close under the listed 13:30–16:00Z
  session breaks the base reclaimed at 15:30Z once the session row was shifted 30 minutes
  later, because the walk began after the breaking bar. Criterion 4 of the issue did not hold.
  `sessions.starts_between_sessions` now reports whether a selected minute of the row's
  instrument starts in `[previous listed close, open)` or `[close, next listed open)`; an
  absent neighbour leaves that side unbounded. `reclaim._evaluate_row` then returns
  WAIT_ABOVE / UNKNOWN / `session_unknown` with `missing=("session",)`, before the
  corporate-action and split checks, with the derived interval counts (the #12 rule). The
  triple is the existing open one: the reason vocabulary, `finality.py`, the 0005 CHECKs and
  `canonical-output-v1` are unchanged, and the fixture result still hashes to
  `aafd5feb…eaca5`. The report sentence for `session_unknown` names both causes. Limits (the
  second and third recorded after the review, where the owner kept the rule):
  - A session list and bars wrong in the same way stay invisible until #7's calendar.
  - The guard reads only the minutes ready at the cutoff. A row listed late whose pre-open
    minutes are delayed, or never arrive, walks the shifted stretch and can trigger, as it
    did before the guard.
  - A minute outside the session that becomes ready at a later cutoff turns a final outcome
    (RECLAIMED with its stored event, INVALID `base_broken` or `split_*`, EXPIRED) into the
    open `session_unknown`: an after-hours minute, a print stamped at the close, or the next
    session's regular minutes while the list ends at the reclaim session. Without the guard a
    later correction of an in-session minute already reopened a final row. Both feed the
    decision of #13 on a minute arriving after the completeness instant.
  - A feed's pre- or post-market minutes would make every row unknown until its adapter
    filters them (the `ponytail:` marker in `sessions.py`).
- **The 5.01 flip (decision 2).** At a daily cutoff after the 2026-08-28 close, SYN-B1 passes
  the universe at 5.01 and the universe counts become (10, 4, 1), but the watchlist is empty:
  `sessions.csv` ends on 2026-08-28, so no setup can freeze an expiry
  (`next_session_unknown`). The comment's "the watchlist stays SYN-A1, SYN-A2" holds for the
  correction flip at 2026-08-28T06:05Z only. The flip is asserted in the engine test and by
  `swing demo --snapshot-as-of 2026-08-28T20:05:00Z --as-of 2026-08-28T20:05:00Z`. That is a
  real later cutoff, not a leaked manifest, and the end-to-end empty-list path
  (`insufficient_data`, no stage-6 row).
- **Evidence removal (decision 5).** A run record lists the manifest's `inputs`, and
  `fixture.later_revisions` stays outside it, so removing the appended correction cannot give
  `non_reproducible` as the comment said. The suite asserts both halves: without the
  correction the replay stays `reproduced`; removing the original `bars/daily/SYN-B1.raw.csv`
  object while the correction is in the archive and the database is `non_reproducible`,
  naming the ref and the hash, never a switch to the later revision.
- **Data-quality failures (decision 4).** The issue's "all required data-quality failures"
  are the trigger list of design 03 ("an open or missing bar, a missing required interval,
  delayed data, an unresolved split, expiry or an unavailable revision cannot trigger"),
  criterion 4 of design 06, and the issue's holiday and wrong session or time zone. Each maps
  to its test in the worklog entry. Ingestion rejections stay with #2 and #11.
- **Demo timing (decision 3).** The ≤ 10 s target of criterion 9 is measured under an
  emulated limit. The CLI and a throwaway PostgreSQL 17 container share one physical core's
  two hyperthreads (`taskset -c 0,8`, `--cpuset-cpus 0,8`), with 2 GB of memory each and no
  swap (`systemd-run --user --scope -p MemoryMax=2G -p MemorySwapMax=0`,
  `--memory 2g --memory-swap 2g`). The timed command is `swing demo` on an empty migrated
  database, excluding the install and `db upgrade`. The verdict reads "met/missed under
  emulation on a 16-core host" and makes no claim about a 2 vCPU / 4 GB VM.

Status: implemented and verified on 2026-09-14
([worklog entry](worklog/2026-09-14-issue-6-acceptance-suite.md)); reviewed the same day, with
the limits above, three tests and documentation fixes
([review entry](worklog/2026-09-14-issue-6-review-and-fixes.md)). The calendar clause of
criterion 5 and the `calendar_version`/`tzdata_version` part of criterion 6 stay with #7, and
stage-6 outcomes are asserted at the recorded cutoff only until #13.

## Session calendar `nyse-v1` and packaged tzdata (2026-09-15, issue #7)

**Decision:** issue #7 supplies the versioned session calendar and the time-zone data version
that utc-v1 requires. The owner's current-scope comment of 2026-09-14 holds where the issue
body differs. Four choices were put to the owner on 2026-09-15 and taken as recorded here, each
the recommended option. Triggers: decisions the design leaves open are taken (the calendar
file, how a run pins it, its range, the session type), and a parameter of a fixed decision
changes (the run record becomes `run-record-v2`). No scope enters or leaves Deferred; the
utc-v1 section is not rewritten, and this section supersedes its status sentence about the
measured blocker.

- **Packaged tzdata (measured).** CPython 3.14.7's `ZoneInfo(key)` opens a file under
  `zoneinfo.TZPATH` (`/usr/share/zoneinfo` on this host) before it falls back to the `tzdata`
  package, so the system's data would be used whatever the lock says; the package's New York
  file is not byte-equal to the system's, although both are IANA `2026c`. `tzdata>=2026.3` is
  a direct runtime dependency (locked at 2026.3; before, only a win32 transitive entry).
  `timebase.tzdata_version()` returns the package's `IANA_VERSION` (`2026c`), and
  `timebase.packaged_zone(key)` reads the zone file from the package with
  `ZoneInfo.from_file`, never from `TZPATH`; a test with a decoy `TZPATH` shows the plain
  constructor reading the decoy and the packaged zone not. The requirement has no upper
  bound: a new release is a data update the lock and the hand literal `2026c` gate. The
  package ships no stubs and no `py.typed`, so its one import carries
  `# type: ignore[import-untyped]` and the value is narrowed through `object`.
- **Calculation reads the packaged zone data.** `src/swing/calculation/CLAUDE.md` keeps the
  package free of file-system I/O; the issue places the release function in
  `src/swing/calculation/`, and `zoneinfo` itself reads zone files. The exception is read-only
  data of the locked package, through `importlib.resources`, in `timebase.py` only; the
  calendar still enters as data.
- **Local wall clocks.** `timebase.local_instant(day, wall, zone)` is the one entry point of a
  local time: `reject_ambiguous_local_time`, then `to_utc_instant`; the calendar calls it for
  every open and close, and nothing else takes a wall clock. US transitions fall on Sundays,
  where no NYSE session lies, so the calendar-level test uses a hand calendar in
  `Africa/Cairo`, whose 2026 transitions fall on a Friday (00:30 does not exist on
  2026-04-24) and a Thursday (23:30 occurs twice on 2026-10-29), measured with tzdata 2026c.
- **Calendar file (decision 3).** `calendars/nyse-v1.json`, checked against
  `schemas/calendar.schema.json` by `scripts/check_scaffold.py`: `calendar_version`, `title`,
  `description`, `sources` (a URL and access date per range), the hashed `definition`
  (`exchange` XNYS, `time_zone` America/New_York, coverage 2025-08-15 to 2028-12-31, regular
  09:30–16:00, 32 holidays, 7 early closes at 13:00) and `definition_hash`, the sha256 of the
  canonical JSON of `definition` (`3002384e…6496e4`, 2270 bytes, computed with the plain json
  module and `sha256sum`). The 2026–2028 rows come from
  [NYSE hours and calendars](https://www.nyse.com/trade/hours-calendars) and the 2025 rows
  from NYSE's
  [2025 trading calendar](https://www.nyse.com/publicdocs/ICE_NYSE_2025_Yearly_Trading_Calendar.pdf),
  both accessed 2026-09-15; the page lists no 2028 New Year holiday (a Saturday) and the
  early close of 2028-07-03 in a footnote. `session_calendar.calendar_from_document`
  validates in code (weekdays, ascending dates inside the coverage, never a holiday and an
  early close, an early close between the open and the regular close, the recomputed hash);
  a date outside the coverage is a `ContractError`, unknown and never guessed.
  `swing.infrastructure.calendars.load_calendar_file` is the file boundary. Over the fixture
  window the calendar reproduces `fixtures/demo/sessions.csv` row for row (kinds, UTC bounds,
  the hand offsets) and every other weekday is a holiday: the test the #2 section assigned.
- **Session type (decision 1).** `SessionWindow` stays the engine's session type.
  `market_session(calendar, day)` returns the #1 `MarketSession` with both versions (`None` on
  a weekend, a `HOLIDAY` without bounds on a listed holiday) and `session_windows` projects
  the trading days; no engine module changed. The body's "local open/close" is the calendar's
  own wall clock; no function returns it separately.
- **Run pinning (decision 2).** `RunConfiguration.calendar_hash` (the sha256 of the calendar
  file's bytes, `1e36af51…0a5e`) replaces `session_list_hash`. `swing demo --calendar`
  (default `calendars/nyse-v1.json`) archives the calendar instead of `sessions.csv`, and the
  manifest records `calendar_version` and `tzdata_version`. The record becomes
  `run-record-v2`; a `run-record-v1` document is refused naming both versions, so a stored
  #5/#6 run no longer replays. `make_run_record` requires both versions; the #1 manifest
  contract keeps them optional. The hand configuration document is 377 bytes,
  `942c178a…7e6c` (was 381 bytes, `5e43f35e…10cb`). The report's run block names
  `calendar_hash` instead of `session_list_hash`. `FixtureRunDefaults.session_list` is gone;
  the manifest's `sessions_file` and its hash stay as fixture data, and the manifest hash
  `de0b542f…` is unchanged.
- **Range (decision 3).** A run derives its sessions over the dataset's
  `coverage_start..coverage_end`, so the demo's sessions equal the fixture list, the canonical
  result stays `aafd5feb…eaca5` and the #6 later-cutoff expectation (no session after
  2026-08-28, `next_session_unknown`) stands. The later dates serve no run yet.
- **Replay.** `resolve_recorded_inputs` reads the calendar by `calendar_hash` and re-derives
  the sessions. When the retained calendar's version or the installed tzdata release is not
  the recorded one, the replay is `non_reproducible` naming both values and is never
  evaluated on other data (design 06 criterion 6 and the owner's comment). The demo's own
  evaluation takes the same path, so a record never pairs a calendar hash with bytes other
  than those evaluated, although the demo reads the file once to load it and once for its
  bytes, as it does the setup file.
- **Test seams (decision 4).** `tests/reference/test_session_calendar_v1_contract.py` (the
  package release and the decoy, the local-time guard, the calendar's sessions, the fixture
  reproduction, the rules and the file boundary); `test_replay.py` (the derived sessions, a
  missing calendar, unavailable versions, the v1 refusal); the `postgres` demo test (the
  recorded versions and calendar hash, a calendar file that does not load).
- **Replaced sentences.** The utc-v1 status sentence naming the blocker (no `tzdata`
  package, no `+VERSION`) is superseded here. The #1 sentence that the two versions "stay
  `None` until #7 supplies values" now holds for the manifest contract only. The #6 limit
  "a session list and bars wrong in the same way stay invisible until #7's calendar": a run's
  list is now derived from the versioned calendar, and the `ponytail:` comment in
  `sessions.py` lost that clause. The `0005_run_results.sql` comment naming `run-record-v1`
  stays, because applied migrations are immutable. The #5 rule that `load_manifest` refuses
  an undeclared data-only file now covers `fixture.corporate_actions_file` only: the demo no
  longer reads `fixture.sessions_file`, so it is not checked against `data_only_files` (the
  schema still requires the key). The Directory mapping row of the versioned contracts
  gains `calendars/`.
- **Review follow-up (2026-09-15, the owner's choices after the correctness review).**
  - `report.json` becomes **`report-v2`**: the run block's `session_list_hash` became
    `calendar_hash`, the rename that made the run record `run-record-v2`, and a published
    `report-v1` had only gained keys before. This supersedes the `report-v1` name in the #5
    section's artifact list; a report written before #7 keeps its `report-v1` label.
  - One parse for the calendar file and its archived copy,
    `session_calendar.parse_calendar_json`: strict UTF-8 and no key repeated within an object,
    because a JSON parser keeps the last of two keys while a reader sees the first. The demo
    and a replay therefore read the same bytes the same way; a byte-order mark or a repeated
    key is refused, and in a replay it is `non_reproducible`. The setup loader keeps
    `json.loads` (outside #7).
  - `session_windows` refuses a range that ends before it starts, and counts its days, so a
    coverage ending on `date.max` cannot overflow.
  - In `resolve_recorded_inputs` the installed tzdata release is checked apart from the
    calendar parse, so a calendar that does not parse cannot hide an unavailable release,
    and a tzdata without a usable `IANA_VERSION` is `non_reproducible`, never an escaping
    error.
  - The run record loader names its file in a refusal, so `swing verify`, `swing replay` and
    the report preview say which `run.json` they refuse; the preview prints that reason
    beside its placeholder.

Status: implemented and verified on 2026-09-15
([worklog entry](worklog/2026-09-15-issue-7-session-calendar.md); review and fixes:
[worklog entry](worklog/2026-09-15-issue-7-review-and-fixes.md)). The `market_session` table
stays unwritten: its shape is #1's, and database tables are outside this issue.

## Stage-6 completeness instant (2026-09-15, issue #13)

**Decision:** issue #13 gives stage 6 a completeness signal other than the bars. The owner's
current-scope comments of 2026-09-14 and 2026-09-15 hold where the issue body differs. Four
choices were put to the owner on 2026-09-15 and taken as recorded here, each the recommended
option. Triggers: decisions the design leaves open are taken (the completeness rule, data after
it, the wait's home), and parameters of fixed decisions change (the #12 gap rule, the #5
finality table, the run record becomes `run-record-v3`). No scope enters or leaves Deferred.

- **The completeness instant (decision 1).** A reclaim session is complete at its `close_at`
  plus `reclaim.RECLAIM_COMPLETION_WAIT`, design 03's 60-second completion wait, an unmeasured
  starting value. `close_at` is the value stage 6 receives in its session list, which #7 derives
  from the versioned calendar; no clock is read. Before the instant an unavailable interval
  reached before a terminal state is UNKNOWN `interval_pending`. At or after it, that interval is
  INVALID `interval_missing`, whether or not the session's last interval ever arrives, and a walk
  over every bar without an event is EXPIRED `session_ended`. A middle hole with the last bar
  already present before the instant (a bar ready in under 60 s) is therefore pending, where #12
  alone made it a gap.
- **Data after the instant (decision 1).** At a cutoff at or after the instant a row reads every
  input as of the instant: minute revisions, corrections and split knowledge. The bound is
  inclusive, the rule `select_bars` already applies (`ready_at` not after the cutoff): a bar
  ready exactly at the instant counts, so SYN-A2's 19:30 bar, ready at 20:01:00Z, keeps SYN-A2
  EXPIRED from 20:01:00Z on. Data ready later stays in the store and the archive, where a later
  run finds it and a replay at the original cutoff never sees it; it never re-evaluates the row.
  Two cutoffs at or after the instant yield the same evaluation. Measured before the code: every
  fixture minute of 2026-08-28 is ready by 20:01:00Z, so the documented outcomes and the result
  hash `aafd5feb…eaca5` stay. `evaluate_reclaim` selects once per information cutoff (a cached
  function); every row of a snapshot expires with one session, so a run still selects once.
  `evaluate_reclaim` refuses a row whose setup expires at or before the snapshot's `as_of` (the
  funnel never freezes one), so the instant never precedes the daily cutoff and stage 6 never
  reads less than the frozen setup saw (review follow-up).
- **The session guard reads the same data (decision 3).** The #6 guard `starts_between_sessions`
  reads the minutes selected as of the instant too, so a minute outside the session learned after
  the instant no longer reopens a final row. The cost: minutes after the close that become ready
  after the instant go unseen. A session list shifted earlier than its bars is then caught only
  by its empty first intervals (pending before the instant, INVALID `interval_missing` from it
  on), not by the guard; the hand row listed an hour early changed from `session_unknown` to that
  outcome, in its own change. Since #7 a shifted list is a wrong calendar version.
- **The wait's home (decision 2).** `RECLAIM_COMPLETION_WAIT` is a contract constant beside
  `RECLAIM_TIMEFRAME` and `RECLAIM_PRICE_BASIS`. `ReclaimConfiguration.completion_wait` records it
  as `completion_wait_seconds` in the hashed run configuration, and `make_run_record` refuses any
  other value. The hand configuration document is 406 bytes, `b8f4452e…c156` (was 377 bytes,
  `942c178a…7e6c`), derived with `sha256sum`. The record becomes `run-record-v3`, and a
  `run-record-v2` document is refused by name, so a stored #7 run no longer replays, as #7 did
  with v1.
- **Finality (taken as the default, without a question).** `finality.py` marks INVALID
  `interval_missing` final: the engine produces it only from the instant on, where no later
  cutoff changes it. Every UNKNOWN triple stays open. `0006_stage6_completeness.sql` replaces the
  CHECK `reclaim_evaluation_finality` (0005 is applied and immutable) and validates the rows
  already stored, so a stored open `interval_missing` row stops the migration, naming the
  constraint; its checksum is `d03fb1b5…33de`. `canonical-output-v1` gains no field. The report
  sentence for `interval_missing` names the close and the wait and claims no finality, which
  reaches the report as data. An outcome reached before the instant keeps the finality the #5
  table gives it: when every bar is ready in under 60 s, a RECLAIMED or EXPIRED row before the
  instant is final although a correction or split learned before the instant can still change
  it, as before #13. The fixture's bars are ready exactly 60 s after their end, so it cannot
  produce that case.
- **Test seams (decision 4).** `test_reclaim.py` (hand cases before and at the instant, the
  fixture's late minute at the instant and one microsecond after it, a split learned after the
  instant, a print after the close), `test_results_persistence.py` (the table and the CHECK),
  `test_replay.py` (the configuration and the record), `test_migrations.py` and `test_cli.py`
  (the 0006 pin).
- **Replaced sentences.**
  - The #4 refinement that trailing unavailable intervals stay UNKNOWN `interval_pending`
    "whatever the clock says", and the #12 bullet "Gaps versus delayed data" with its "#5
    therefore never persists `interval_missing` as a final state", are replaced by the first two
    bullets.
  - The #12 "Review refinements" clause that the completeness rule has no time bound is answered
    here: the calendar close plus the wait.
  - The #5 finality bullet's open `interval_missing` and "Issue #13 is the one that changes the
    table" are superseded by the Finality bullet.
  - The #6 limit on a minute outside the session learned at a later cutoff is replaced by
    decision 3, and its Status clause "stage-6 outcomes are asserted at the recorded cutoff only
    until #13" by the tests above.
  - The #7 name `run-record-v2` becomes `run-record-v3`.
  - The `0005_run_results.sql` comment naming #13 stays, because applied migrations are
    immutable.
- **Changed expected values**, each its own change before the code:
  - `test_reclaim.py`: the hole test's cutoff moves from 16:05Z to 16:00:30Z, before the hand
    instant 16:01Z, with unchanged values; the delayed-minute case at 20:35Z stays INVALID; the
    row listed an hour early is INVALID `interval_missing`.
  - `test_results_persistence.py`: the finality sets `FINAL`, `OPEN` and `FINAL_INVALID`.
  - The configuration literal and the record-version strings in `test_replay.py`,
    `test_cli_demo.py`, `test_preview.py` and the `test_artifacts.py` docstring.

Status: implemented and verified on 2026-09-15
([worklog entry](worklog/2026-09-15-issue-13-completeness-instant.md); review and fixes:
[worklog entry](worklog/2026-09-15-issue-13-review-and-fixes.md)). The #4 and #12 hand
literals (the event key `1aa36508…` and the lineage hash `6d7849ad…`) and the demo result hash
are unchanged; the configuration literal changed as recorded above.

## Browser scenarios (2026-09-16, issue #8)

**Decision:** issue #8 adds the Playwright suite `web/tests/health.spec.ts` for the
presentation skeleton. The owner's current-scope comment of 2026-09-14 holds where the
issue body differs: the UI has three states ("Checking connection", "API connection
active", "API connection failed"), the timeout ends in the failed state, and the scenarios
assert labels, because the JSON fields are not rendered. Four choices were put to the owner
on 2026-09-16 and taken, each the recommended option. Trigger: decisions the design leaves
open are taken. No scope enters or leaves Deferred, and the Minimum CI decision keeps
`make web-test` out of CI.

- **No horizontal overflow (decision 1).** Every scenario asserts
  `document.documentElement.scrollWidth <= clientWidth` after each state it reaches, on
  both projects, so the 375-px `mobile` project checks every state.
- **Red evidence (decision 2).** The UI existed before its tests, so each scenario's red
  is an in-browser mutant. A scratch Playwright configuration outside the repository runs
  the real spec. `page.route` serves Vite's transformed `/src/api/client.ts`, `/src/App.tsx`
  or `/src/styles.css` with one string replaced. Each mutant must fail its scenarios, and an
  identity mutant must pass. No repository file is edited, and the harness is not kept.
- **The real response (decision 3).** The happy path installs no route. It asserts the
  `/api/health` response through the Vite proxy (HTTP 200, exactly `status=ok`,
  `scope=api`, `mode=scaffold`) besides the label. The eight static no-data strings are
  asserted in every state the suite waits for, not only on the happy path: the review of
  2026-09-17 showed that a failed state claiming cached data passed all 12 tests, so the
  check moved into the per-state helper next to the overflow and digit checks.
- **No number on screen (decision 4).** Every state asserts that the text of `#root`
  contains no digit; attributes, input values and anything mounted outside `#root` are not
  read. The scaffold renders none, so a fabricated price, count or timestamp rendered as
  text fails the suite. The assertion has to change when real results arrive.
- **Defaults taken without a question.**
  - The failure scenario runs twice, as an HTTP 500 and as an aborted request. The 500
    carries a valid health body, so only the `response.ok` check fails it. The retry is
    held in a route handler until "Checking connection" and the disabled refresh button
    are seen; the handler then continues it to the real API, which must answer HTTP 200,
    and the page must show "API connection active". Since the review of 2026-09-17 the
    held retry runs a second time, from the connected state, because a refresh that works
    only once and a button disabled once connected both passed all 12 tests.
  - The invalid-response scenario also runs twice: malformed JSON, and a valid body with
    `mode: 1`.
  - The stalled response never settles. It must show "Checking connection" with the refresh
    button disabled, then the failed label. The browser must cancel the request more than
    4 500 ms and less than 5 500 ms after its route handler ran, measured with
    `performance.now()` on the last routed request, because React's development StrictMode
    cancels the first one at once. The review replaced the planned bound (at least 5 000 ms
    from the start of `goto`), which a 4-second timeout could pass. After the timeout the
    same held retry must recover; it starts more than 5 s after the page loaded, so each
    attempt needs a timeout of its own.

Status: implemented and verified on 2026-09-16
([worklog entry](worklog/2026-09-16-issue-8-browser-scenarios.md)); the retry and timeout
checks were tightened on 2026-09-17
([worklog entry](worklog/2026-09-17-issue-8-retry-and-timeout-checks.md)), and the review of
the same day added the no-data check to every state and the second retry
([worklog entry](worklog/2026-09-17-issue-8-review-and-fixes.md)). A browser pass is
not evidence of numeric correctness.

## One `InputKind` vocabulary (2026-09-22, issue #14)

**Decision:** the six dataset input kinds are the members of `types.InputKind`, a `StrEnum`
read through `contracts._vocabulary` like `Timeframe` and `PriceBasis`. Two statements of the
#12 section above are superseded: the vocabulary's owner is `InputKind`, not
`contracts.DATASET_INPUT_KINDS`, which is deleted; and a kind the replay resolver neither
parses nor names as retained-only fails `make check`, instead of being a `ContractError`
behind a runtime branch. No scope enters or leaves Deferred; every canonical byte is unchanged.

- **One owner, five spellings.** `ingestion.dataset.INPUT_KINDS` (now
  `Mapping[InputKind, InputKindSpec]`, `MEDIA_TYPES` likewise), the ingestion dispatch
  `_loader_for`, the replay resolver `resolve_recorded_inputs` and the demo generator
  `scripts/generate_demo_fixtures.py` spell every member from the enum, and the two
  `contracts` constructors map text onto it; the schema enum of
  `schemas/dataset-manifest.schema.json` is a string list that reads nothing. The #12 test
  `test_the_input_kind_vocabulary_is_the_schema_enum_and_the_ingestion_table` pins the schema
  enum and the table to `frozenset(InputKind)` against its hand literal; the table stays a
  mapping, whose completeness mypy cannot prove (a `dict` literal with a missing key
  type-checks, measured), so that test remains its guard.
- **Exhaustive dispatch.** Both dispatches are a `match` over the members ending in
  `case _: assert_never(...)`. The resolver parses `instrument_file`, `sector_membership_file`
  and `bar_file` and names `identifier_history_file`, `note` and `claim` as retained-only in
  one case; `_loader_for` has a loader per kind, and its runtime
  `IngestionError("unknown input kind …")` fallback is gone. Measured with mypy 1.20.2: a kind
  removed from either `match` is
  `Argument 1 to "assert_never" has incompatible type "Literal[InputKind.CLAIM]"; expected "Never"  [arg-type]`
  in the resolver and `"Literal[InputKind.NOTE]"` in the dispatch, and a member-expression
  subject (`match item.input_kind:`) narrows like a name. `tests/typecheck/input_kind.py` keeps
  the report honest: its one function omits one kind under `# type: ignore[arg-type]`, which
  `warn_unused_ignores` reports as unused the moment mypy stops reporting the gap (measured
  both ways); the resolver itself is the positive case, so the file mirrors no complete `match`.
  Since the 2026-09-22 review, `enable_error_code = ["exhaustive-match"]` in `[tool.mypy]`
  also reports a `match` over the enum with a case missing and no wildcard
  (`Match statement has unhandled case for values of type "Literal[InputKind.CLAIM]"  [exhaustive-match]`,
  measured), so AC2 does not rest on the `assert_never` line alone.
- **Text enters at the contract.** `make_dataset_manifest_input` and `make_ingestion_attempt`
  take `InputKind | str` and map it through `_vocabulary`; the manifest loader and the record
  loader hand them JSON text as before, so `bar_files` is still a `ContractError` naming
  `input_kind` and still a `RecordError` on load (the #12 `bar_files` assertions, unchanged).
  `DatasetManifestInput`, `IngestionAttempt` and ingestion's `InputReport` carry the member;
  reporting's `RawInput` keeps `str`, because it renders text and imports no vocabulary.
- **Bytes unchanged.** A member renders as its value in `json.dumps`, an f-string and `str()`,
  and hashes and compares as its value (measured), so the demo manifest hash `de0b542f…50b8`,
  the hand literal `c48712a9…1c10`, every run-record document and the fixture tree
  (`test_regeneration_reproduces_the_checked_in_tree_byte_for_byte`; `GENERATOR_VERSION` stays
  `demo-fixtures-v1`) are as before. psycopg 3.3.5 selects its `str` dumpers for a member
  (`StrDumperUnknown` for text, `StrBinaryDumper` for binary, both writing `bar_file`), so the
  stored text of `dataset_manifest_input.input_kind` and `ingestion_attempt.input_kind` is
  unchanged and no migration follows.
- **Owner decisions (2026-09-22, one round, each the recommended option).** Delete
  `DATASET_INPUT_KINDS` rather than keep it as `frozenset(InputKind)`; type the ingestion
  attempt and the input report by `InputKind`; the generator spells the members; the AC2
  evidence is the static case plus the recorded probe.

Status: implemented and verified on 2026-09-22 (worklog entry of that date); no hash literal,
fixture or migration changed. Sources:
[`enum.StrEnum`](https://docs.python.org/3.14/library/enum.html#enum.StrEnum),
[`typing.assert_never`](https://docs.python.org/3.14/library/typing.html#typing.assert_never),
[mypy exhaustiveness checking](https://mypy.readthedocs.io/en/stable/literal_types.html#exhaustiveness-checking).

## Post-MVP documentation refresh (2026-09-24)

**Decision:** with every row of the work-order table closed at `c42de7d`, the
guidance was refreshed to describe the code as it is and to lead from an area
to its rules. The owner answered one round of questions on 2026-09-24, each
with the recommended option; the three answers below meet a trigger of the
root `CLAUDE.md` "Working protocol", and the rest changed no decision.
Triggers: a decision the design leaves open is taken (the next issue when no
row is open), and a parameter of a fixed decision changes (the reading list of
"Work order: plan IDs, milestones and blocked-by links (2026-09-14)" above).
No scope enters or leaves Deferred.

- **Work order.** The table under "Work order" in
  [`design/06-mvp-scope.md`](design/06-mvp-scope.md#work-order) stays the
  single copy of the order. When no row is open, the owner names the next
  issue, a case the 2026-09-14 rule left open. #16 waits on the owner's
  input.
- **One reading list per area.** The
  [per-area table](design/README.md#which-files-to-read-per-area) in
  `design/README.md` replaces the per-issue table as the one reading list,
  and step 1.4 of `/work-issue` reads it: the row of each area a change
  touches. This changes the "One reading list" parameter of the 2026-09-14
  work-order section, which stays as written.
- **ADR shape.** No separate index: the ADR column of the per-area table,
  each area's sections oldest to newest, is the index of current decisions,
  and a later section's "Replaced sentences" win. The head of this file
  points to it. A note inside a dated section counts as editing the record,
  so no "superseded by" note is added.

Status: configured on 2026-09-24; the changed files, the checks and their exit
codes are in the [worklog entry](worklog/2026-09-24-post-mvp-docs-refresh.md).

## Synced plugins disabled (2026-09-25)

**Decision:** on 2026-09-25 the owner had the project settings disable the
fifteen plugins synced from claude.ai and deny the tools of their MCP servers.
A `/context` run in a fresh session showed them loaded (skills 9.9k tokens,
5.3k on 2026-09-14) and their MCP servers reaching Gmail, Google Drive and
Google Calendar under names such as `mcp__plugin_small-business_gmail__*`,
which the connector deny of 2026-09-10 (`mcp__claude_ai_Gmail` and the two
others) does not cover, and GitHub, which the root `CLAUDE.md` keeps out.
Trigger: a parameter of a fixed decision changes (the disabled plugins and the
connector deny of "Local infrastructure and agent tooling" above). No scope
enters or leaves Deferred.

- **Two layers.** `enabledPlugins` names `claude-tag-data-viz`,
  `cowork-plugin-management`, `data`, `design`, `engineering`, `finance`,
  `investment-banking`, `legal`, `operations`, `pdf-viewer`,
  `product-management`, `productivity`, `sales`, `small-business` and
  `sp-global`, each as `<name>@synced` with `false`. `permissions.deny` adds
  `mcp__plugin_<name>_*` for the twelve of them that declare MCP servers, and
  `mcp__plugin_*_gmail__*`, `mcp__plugin_*_google*` and
  `mcp__plugin_*_github__*` for a plugin synced later. The deny layer holds
  whatever the plugin layer does: the documentation gives the
  `syncClaudeAiPlugins` switch user, local and managed scope only.
- **Measured.** In a scratch project, `"small-business@synced": false` shows
  that plugin `disabled` in `claude plugin list` while an unnamed synced plugin
  stays `loaded`; in this repository all fifteen read `disabled`. A mid-string
  deny glob (`mcp__plugin_*_context7__*`, scratch project) removes the
  matching tools from a headless session (95 tools to 93). A headless
  `claude -p` session loads no synced plugin at all, so their absence from an
  interactive session was left to the owner's `/context`. In the running
  session the change disconnected 72 tools of `pdf-viewer` and
  `small-business` (Gmail, Google Drive, Shopify). The owner's `/context` in a
  fresh interactive session then listed only `context7`'s MCP tools (1.4k
  tokens, 56.6k before) but still every skill of the synced plugins (Skills
  9.9k): the project switch closes their MCP servers, not their skills. For
  the skills the owner set `syncClaudeAiPlugins: false` in the git-ignored
  `.claude/settings.local.json` (local scope, this checkout only); after a
  restart `/context` listed none of their skills (Skills 7.1k).
- The plugins this repository uses stay enabled: `claude-security`,
  `code-review`, `context7`, `mattpocock-skills`, `planning-with-files` and
  `ponytail`; `context7`'s tools remain in the tool list.

Status: configured on 2026-09-25; the commands and their exit codes are in the
[worklog entry](worklog/2026-09-25-synced-plugins-disabled.md).

## Git allow rules (2026-09-25, issue #18)

**Decision:** on 2026-09-25 the owner had the project settings drop the allow
rules `Bash(git diff *)`, `Bash(git log *)` and `Bash(git show *)` and deny
`Bash(git diff *--output*)`, `Bash(git log *--output*)` and
`Bash(git show *--output*)`, and removed the user-scope `Bash(git diff:*)` from
`~/.claude/settings.json`, outside the repository. The wildcards let
`--output=<file>` overwrite any file without a prompt, under a head sentence
that called them "read-only `git` … queries"; the 2026-09-13 review and the
2026-09-15 assessment (C5) had also named a path to `.env`. Trigger: a
parameter of a fixed decision changes (the allow list of "Local
infrastructure and agent tooling" above, whose wording this section
corrects). No scope enters or leaves Deferred.

- **Documentation, re-read 2026-09-25.** Allow lists from every scope merge;
  rules are evaluated deny, then ask, then allow, whatever their specificity.
  Claude Code runs a built-in, non-configurable set of read-only commands,
  "read-only forms of `git`" among them, without a prompt in every mode.
  Read deny rules are documented for the file tools, `cat`, `head`, `tail`,
  `sed`, `tee` and redirect targets only. Bash rules match command text, and
  the sandbox is the documented OS-level boundary.
- **Measured** with Claude Code 2.1.266 and git 2.55.0 through
  `claude -p --permission-prompts none` in a git worktree of `bd803bb` under
  the session scratchpad, whose ignored `.env` held one dummy line; nothing
  ran against this repository's `.env`:
  - With the old rules, all 11 spellings that read `.env` (`/dev/null`,
    `--no-index`, paths outside the tree, `git -C .`, `--no-pager`, quotes, a
    variable) were denied by the existing `Read(.env)` rule. With the
    `Read(.env…)` rules removed, `git diff /dev/null .env` printed the dummy.
    The three `--output` forms wrote their files.
  - With the wildcards removed and the user scope off, the `--output` forms
    need approval, and every workflow form (`git diff --check`,
    `git diff HEAD`, `git diff HEAD --stat`, `git diff -- <dir>`,
    `git status --short`/`--porcelain`, `git log --oneline -3`,
    `git show --stat HEAD`, `git show HEAD:<path>`) runs through the built-in
    set, so no exact allow rule is needed. With the user-scope rule loaded,
    `git diff --output=<file>` still wrote.
  - With the final rules, with and without the user-scope rule, every
    measured form is denied or needs approval and every workflow form runs.
    Nine more `--output` spellings (`git -C . diff`, `git --no-pager diff`,
    `git -c … log`, quoted and space-separated forms) are denied or need
    approval; no file was written.
- **No replacement for the whitespace check.** `git diff --no-index --check
  /dev/null <new file>` still runs through the built-in set for a file no
  Read rule names, so the worklogs keep it. The owner's first round had chosen
  a `make check` step before this was measured; the second round dropped it.
- **Accepted by the owner:** (a) the `.env` reads stay closed because Claude
  Code 2.1.266 applies `Read(.env)` deny rules to `git`'s path arguments,
  which the documentation does not state; a later version can change that,
  and the worklog's probe re-checks it. (b) Ignored files that no Read rule
  names (for example `*.local.yaml`, `.env.backup`, `*.p12`) print through
  `git diff /dev/null <file>` and `cat` without a prompt; this predates #18.
- **Guard.** `scripts/check_scaffold.py` (`make config-check`, inside
  `make check` and CI) fails while an allow rule for `git diff`, `git log` or
  `git show` contains `*` and, since 2026-09-26 on the owner's ask after the
  review, while one of the three `--output` deny rules is missing.

Status: configured on 2026-09-25, the deny-rule check added on 2026-09-26; the
commands and their exit codes are in the
[worklog entry](worklog/2026-09-25-issue-18-git-allow-rules.md).

## Pre-feed decision round: the sector cut, two comparison edges and the golden-master re-pin (2026-09-30)

**Decision:** on 2026-09-30 the owner took one decision round on the four
engine decisions the 2026-09-27 assessment put before the first real bar
([findings 7, 8 and 10](reviews/2026-09-27-project-assessment.md#4-findings-ranked))
and, in the same round, on the two comparison edges left open on 2026-09-27.
Each case was re-measured by a scratch probe before it was put to the owner,
and every option taken was the recommended one. Triggers: a fixed decision
changes (the sector selection of the #3 section), and decisions the design
leaves open are taken (a membership at its `valid_to`, a full tie of two
revisions, the golden-master re-pin). No scope enters or leaves Deferred. No
code changed: each change below arrives with its own issue, and until that
issue lands the code and the tests follow the older sentence.

- **Sector cut (changes "Sector selection" of the #3 section).** A sector that
  passes by its own components keeps its position `p` in the order RS20
  descending, then sector id. An UNKNOWN sector can still qualify, because a
  known failing component makes it FAIL first. It can outrank a passing sector
  when its RS20 is unknown, greater, or equal with a smaller sector id. With
  `u` such sectors, the passing sector is selected when `p + u ≤ max_sectors`,
  UNKNOWN `sector_cut_unknown` when `p ≤ max_sectors < p + u`, and FAIL
  `sector_beyond_cap` when `p > max_sectors`, as before.
  - Reason: measured, a sector at rank 3 is PASS while a sector with RS20
    between the second and the third has an unknown breadth, and FAIL
    `sector_beyond_cap` once that breadth is known at 0.80. Design 03 says
    missing data cannot produce a passing result, and the leader cut of the
    same section already answers the same case with `leader_cut_unknown`.
  - Consequence: one new `ReasonCode` with its report sentence, a migration
    that replaces the `funnel_evaluation` reason CHECK, and new hand values
    for the sector-selection reference test in their own change. The fixture
    has one passing and one failing sector, so its document and the result
    hash `aafd5feb…eaca5` do not move.
- **The output contract stays `canonical-output-v1`.** The sector cut adds no
  field, as #13 added none. The version is a field of the canonical document,
  so a new version would move every result hash. Accepted: a run stored by the
  older code whose inputs reach the case would replay as `diverged`, not
  `incompatible`; only fixture runs are stored, and the fixture does not reach
  it.
- **A sector membership is valid on `[valid_from, valid_to)`.** At the instant
  `valid_to` the binding has ended, which is what `funnel._membership_at`
  computes and how the setup's validity range reads. Measured: a membership
  that ends at `T` and its successor that starts at `T` give exactly one
  sector at `T`. Under a closed range both would be valid there and the stock
  would be UNKNOWN `sector_membership_unknown`. No code changes; the test that
  pins the edge comes with the comparison-edge issue.
- **A full tie of two revisions is refused.** Two revisions of one logical key
  that are equal on `ready_at`, `received_at` and `content_hash` and differ in
  a field the database compares on a re-delivery are a contract violation:
  `series.select_bars` raises a `ContractError` that names the key. Among
  closed `ok` revisions with one content hash that field is `interval_end`,
  which the hash does not cover. The receipt metadata (`raw_object_hash`,
  `provider_available_at`) makes no conflict, as in the database, and an exact
  copy is not refused.
  - Reason: measured, with `interval_end` one minute apart the list order
    decides whether the 30-minute bar exists. The database already refuses
    such a pair (`StoredRecordConflict`); the bar-file loader and a replay
    from archived files do not.
  - Consequence: a run on such inputs stops, and a replay reports
    `non_reproducible` ("Replay outcomes" of the #4 section). `select_bars` is
    the one place, because every daily and minute selection passes through it.
- **Golden-master re-pin.** `BASELINE_RESULT_HASH` is a regression pin the
  engine produced, so the root rule on independent expected values does not
  cover it. A new literal is accepted only in its own change, apart from the
  code that moves it, and only after the owner has reviewed the
  `compare_documents` difference between the old and the new fixture
  document. Nothing decided in this round moves the literal.
- **Kept and deferred, recorded in the worklog entry.** The gap rule and the
  universe gate ("Gap rule" of the #3 section, "gap effect kept" of the #10
  section) stay as recorded and are reopened together with decision D6 of
  issue #16. The no-trade minute and the finality of an outcome reached before
  the completeness instant (the #4 and #13 sections) wait for the input issue
  #16 waits on.

Status: decided on 2026-09-30
([worklog entry](worklog/2026-09-30-pre-feed-decision-round.md)); not
implemented. The two issue texts are drafts outside the repository, and no
issue is filed.

## Stage-1 sector cut UNKNOWN (2026-09-30, issue #19)

**Decision:** issue #19 implements the "Sector cut" bullet of the section above. The three
open points the issue left to its own decision round, and the test seams, were put to the
owner on 2026-09-30 in one round (decisions 1–4 below) and taken as recorded here, each the
recommended option. Triggers: decisions the design leaves open are taken (the missing name,
the rank under an undecided cut, the replaced CHECK). No scope enters or leaves Deferred;
`canonical-output-v1` gains no field, and the fixture's result hash `aafd5feb…eaca5` is
unchanged, because the fixture has one passing and one failing sector and so `u = 0`.

- **The rule in code.** `evaluate_sectors` keeps the order of the sectors that pass by their
  own components (RS20 descending, then sector id; position `p`) and counts for each one the
  UNKNOWN sectors that could outrank it (`u`: RS20 unknown, or greater, or equal with a smaller
  sector id, compared as exact `Decimal` comparisons and never through a negation the caller's
  context could round). It is selected with `selection_rank = p` when `p + u ≤ max_sectors`,
  UNKNOWN `sector_cut_unknown` and not selected when `p ≤ max_sectors < p + u`, and FAIL
  `sector_beyond_cap` when `p > max_sectors`. An UNKNOWN sector keeps its own reason
  (`sector_breadth_unknown`, `sector_proxy_missing`, `benchmark_missing`) and is never
  selected; a sector with a known failing component is FAIL and counts for nothing. Measured
  before the code: every case of the issue at `ac8c04b` (S-C PASS rank 3 beside an UNKNOWN
  S-U that could outrank it), and that a `Decimal` comparison is exact under a three-digit
  context while the negation `-x` rounds there.
- **The missing name (decision 1).** A member of a sector whose cut is undecided is stage 1
  UNKNOWN `sector_cut_unknown` with `sector_selection` in `missing`
  (`funnel.MISSING_SECTOR_SELECTION`, beside `leader_status`), while both sector values are
  recorded; stage 5 inherits `prior_stage_unknown` and no setup is frozen.
- **The selection rank (decision 2).** `selection_rank` stays `p`, the position among the
  sectors passing at the cutoff; an UNKNOWN sector that could outrank a selected sector does
  not lower it. S-A 0.05/0.80 beside one sector of unknown RS20 is selected at rank 1, though
  its rank would be 2 if that sector passed.
- **The replaced CHECK (decision 3).** `0007_sector_cut_unknown.sql` drops and re-adds the
  `funnel_evaluation.reason_code` vocabulary CHECK under `funnel_evaluation_reason_code_check`,
  the name PostgreSQL gave the unnamed 0005 column constraint (measured on a throwaway database
  at 0006), with `sector_cut_unknown` added, validating the stored rows as 0006 did; the new
  list contains the old one, so the validation cannot fail. Its checksum is `31a0af3b…6b62e`.
  The database-free vocabulary pin reads 0005 as the superseded list and 0007 as the code
  vocabulary. The report sentence is "The sector qualifies, but a sector with unknown data could
  rank ahead of it, so the sector cut is undecided."
- **Test seams (decision 4).** `test_daily_funnel.py` (the sector-selection test's new hand
  values and the issue's cases A–F at `evaluate_sectors`), `test_daily_funnel_robustness.py`
  (case G through `evaluate_daily`: the fixture beside three sectors whose proxies have no
  bars), `test_results_persistence.py` (the vocabulary table without a database; the row
  refused at 0006 and stored after 0007 with one), `test_migrations.py` and `test_cli.py` (the
  0007 pin). Seven in-memory mutants of the new branches were each killed by a named case.
- **Replaced sentences.** The #3 "Sector selection" clause "An unknown component never
  qualifies and never consumes a slot" is replaced by the rule above, which is the "Sector cut"
  bullet of the section above, now the code. That section's Status clause "not implemented" no
  longer applies to the sector cut (the revision tie and the `valid_to` pin wait for #20), and
  its "no issue is filed" was superseded the same day by the filing of #19 and #20 (worklog
  entry of 2026-09-30). The #5 "Storage" bullet's vocabulary CHECKs are 0005's except the
  funnel reasons, which 0007 holds.
- **Changed expected values.** `test_sector_selection_caps_at_three_and_breaks_ties_by_sector_id`
  (S-A alone selected at rank 1; S-B and S-D UNKNOWN `sector_cut_unknown`; S-E FAIL
  `sector_beyond_cap` as before), in its own change before the code with this issue as the
  rationale; the vocabulary pin's 0005 list becomes the superseded one in the change that adds
  0007, which the pin names.

Status: implemented and verified on 2026-09-30
([worklog entry](worklog/2026-09-30-issue-19-sector-cut-unknown.md)); the fixture's canonical
document, `BASELINE_RESULT_HASH` and `canonical-output-v1` are unchanged. 0007 reaches the
owner's Compose database, at 0006 with 120 stored funnel rows, through the owner's
`make db-upgrade`; the worklog entry records why the agent did not run it.

## Revision tie refused and the membership `valid_to` pin (2026-09-30, issue #20)

**Decision:** issue #20 implements the "A full tie of two revisions is refused" and "A sector
membership is valid on `[valid_from, valid_to)`" bullets of the Pre-feed section above. Its two
open points and the test seams were put to the owner on 2026-09-30 in one round (decisions 1–4
below), each taken as the recommended option. Trigger: a decision the design leaves open is
taken (which tied pairs are refused). No scope enters or leaves Deferred; `canonical-output-v1`
gains no field and the fixture's result hash `aafd5feb…eaca5` is unchanged, because the fixture
holds no tied pair and no membership ending at its cutoff.

- **Every tied pair (decision 1).** `select_bars` refuses any two competing revisions of one
  logical key (same feed and timeframe, closed, `ok`, ready at or before the cutoff) that are
  equal on `ready_at`, `received_at` and `content_hash` and differ in `interval_end`, in any
  list order and whether or not a later revision inside the cutoff supersedes them: a
  `ContractError` names the key in its `bar_logical_key_text` form. Reason: the pair itself is
  the violation, as the database treats it on a re-delivery, and a refusal that depended on a
  third revision would make one archive fail at one cutoff and pass at a later one. Measured
  before the code, at `2135a5c`: the six orders of the pair beside a losing third revision
  selected `a` in three orders and `b` in the other three. In code, one dictionary per
  selection maps `(BarKey, order key)` to the first `interval_end` seen; the winner comparison
  is unchanged, so a copy differing only in `raw_object_hash` or `provider_available_at` is not
  refused and never replaces the revision already selected, which the reference test pins
  because no computed value reads either field. A run on a refused pair stops, and a replay
  reports `non_reproducible` ("Replay outcomes" of the #4 section).
- **Different receipt times stay accepted (decision 2, open point 2 not taken).** One content
  hash with two interval ends and different order keys is decided by the order keys, the greater
  order key winning, as before; the database's stricter re-delivery check stays at ingestion.
- **Test seams (decision 3).** `test_revision_selection.py` at `select_bars` and
  `select_daily_bars` with the hand key of the issue (R1–R7), `test_daily_funnel_boundaries.py`
  through `evaluate_daily` on S5-PIVOT (V1, V2). The two 2026-09-27 survivors, the `>` of the
  winner comparison and the `<` of `_membership_at`, are killed by R3 and by V1 and V2; the
  worklog entry lists every mutant.
- **Record (decision 4)** is this section. Open point 3 needs no decision: backfilled history
  with simulated times gives overlapping downloads equal order keys, so equal content passes as
  a copy and a different `interval_end` is refused; #16's sub-issue (a) inherits this.
- **Replaced sentences.** The Pre-feed section's Status "not implemented" no longer applies to
  its membership and tie bullets, and the #19 section's "the revision tie and the `valid_to`
  pin wait for #20" is superseded.

Status: implemented and verified on 2026-09-30
([worklog entry](worklog/2026-09-30-issue-20-revision-tie-and-valid-to.md)); the fixture's
canonical document, `BASELINE_RESULT_HASH` and `canonical-output-v1` are unchanged.

## Fuat's setup `leader_reclaim`: gates, zero-weight context and stop reference levels (2026-10-07)

**Decision:** Fuat answered the 2026-10-06 setup questionnaire on 2026-10-07
([record](meetings/2026-10-07-fuat-answer.md), clauses F1–F19). In the planning
session of the same day (several decision rounds), the owner made it the
project's main setup and took the decisions below. The rules and their numbers
are in [`design/07-leader-reclaim.md`](design/07-leader-reclaim.md). Triggers:
decisions the design leaves open are taken (a second setup id, a market gate,
code-computed context with zero weight, the EMA definition, a second output
version, displayed stop reference levels and a dated index membership); fixed
decisions change, for `leader_reclaim` only, in the stage-5 prerequisites, the
leader cut and the ranking, and for every run in the run-configuration field
set (two optional ids, present only when set); and a parameter of the
2026-09-14 work-order decision changes (the closed rows). No scope enters or
leaves Deferred. No code changed: each change arrives with its M3 issue, and
until that issue lands the code follows the older sentences.

- **Consent and visibility.** The owner records Fuat's closing sentence ("bizim
  detaylarımız bunlar, bunlara göre devam edelim") as the consent #16 asked
  for. The record, the rules and the issues enter git and GitHub only while the
  repository is private. It measured `PUBLIC` on 2026-10-07; on the owner's
  decision the agent switched it to private (`gh repo edit`, exit 0) and
  measured `PRIVATE` before anything with his rules was filed or pushed. No
  trade record was shared, and none enters the repository.
- **Main setup.** `leader_reclaim` is the project's main setup; its v1 file
  arrives with M3-09. #16 tests it once the owner has re-scoped #16.
  `base_reclaim_v1` stays byte-identical (`definition_hash` `ffaaf7a9…ca61`,
  file sha256 `1c08062f…9e81`) for the demo and the golden master.
  `canonical-output-v1`, `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and
  `fixtures/demo` do not move.
- **Gates and context.** Fuat asked that the rules be fifty percent firm and
  fifty percent personal preference (F7). So only his clear numeric rules gate:
  - raw close at least $5 (v1's inclusive edge kept, a 07 Assumption; Fuat's
    wording is strict);
  - Nasdaq-100 member;
  - top 3 per sector;
  - close above EMA50;
  - QQQ above its EMA50;
  - VIX below 17;
  - the 30-minute pivot reclaim.

  Design 07 labels E each engine number that a named gate cannot be computed
  without, and keeps four v1 engine checks as E gates: the common-stock type,
  250 sessions of history, the base-low invalidation and the split and
  next-session checks; its Gates table is the full list. Everything else is
  context:
  - computed in code where a definition exists, never by an LLM;
  - never filtering, never ranking, never frozen into a setup instance;
  - missing values shown as missing;
  - never called "money flow".

  The $20M liquidity floor becomes `0`. Brent (F11) stays context until a
  series is defined: the lead's choice, after the owner left it open (07
  "Clarifications").
- **EMA.** `EMAn` reads the last `5n` split-adjusted closes and is seeded with
  the SMA of the first `n`. Each step applies
  `E_t = (2·C_t + (n−1)·E_{t−1}) / (n+1)`, unquantised under one decimal-v1
  context, and the result is quantised once. A gap or a short window is
  UNKNOWN. No library default applies, and a different factor or form is a new
  definition.
- **Market gate.**
  - Evaluated once per run, on session `d`, at stage 5 after the prior-stage
    check, for every stock.
  - Reads only `d`'s bars that are ready at `as_of`.
  - A missing value makes every stock UNKNOWN, and a known failure wins.
  - No new `Stage` member is added.
  - The index and volatility ids are hashed run-configuration values, present
    only when set. The 406-byte v1 configuration document (`b8f4452e…c156`)
    and `run-record-v3` therefore stay as they are.
- **Universe.** A dated Nasdaq-100 membership gates the universe, using the
  sector-membership predicate. It is a new input kind, which gets its own dated
  section with M3-07. Design 05's "NASDAQ only" alternative is taken for
  `leader_reclaim` only; `base_reclaim_v1` keeps NYSE + NASDAQ.
- **Output contract.** `leader_reclaim` results are `canonical-output-v2`.
  `base_reclaim_v1` results stay `canonical-output-v1`, byte-identical. Replay
  and verify accept each version against its own setup.
- **Stop reference levels.** Two values are shown beside each `leader_reclaim`
  reclaim event: the lowest raw minute low through the triggering interval, and
  `d`'s low, frozen at stage 5. They are shown only: no entry, stop, exit or
  P&L is simulated. Design 03's "Exit and position rules are out of scope"
  stands, and #16's D1 stays open.
- **Blocked on Fuat.** The market-cap figure (F3) and "2 kez reclaim" (F16)
  went back to him, with no default. Design 07 lists the other open points.
  Only issues that can start now are filed.
- **Work order.** Milestone `M3 leader_reclaim`, with rows M3-01…M3-09
  (#34–#42) and native blocked-by links for code dependencies (M3-07 ← M3-06
  is a file sequence, so row order only; owner decision of 2026-10-08). Row
  order, set by the owner on 2026-10-08: M3-01 and M3-02 right after M2-12,
  then the remaining M2 cleanup (M2-13…M2-18), then M3-03…M3-09, because
  M3-03 to M3-07 build on the files that cleanup changes. To keep 06 within
  15,000 characters, the closed rows M1-01…M2-11 collapse into one line, in
  order and with their plan IDs.
- **Replaced sentences.**
  - #3 section, "Status precedence": "stage 5 requires stages 1–4 PASS" now
    holds for `base_reclaim_v1` only. For `leader_reclaim`, stage 5 requires
    stage 2 PASS and the market gate.
  - #3 section, "Leader cut": "`floor` is the other value the file may name".
    A file may instead name a fixed count, cut by the same three-way rule.
  - #3 section, "Ranking": the sentence now holds for `base_reclaim_v1` only.
    `leader_reclaim` ranks by relative return descending, then
    `instrument_id`, with `max_rows` 33.
  - #3 section, "Price bases": "split-adjusted for close, SMA, ATR, …" now
    reads "split-adjusted for close, SMA, EMA, ATR, …".
  - #4 section, "Run record", as the #7 and #13 sections amended it
    (`run-record-v3`, 406 bytes): the `record.RunConfiguration` field list
    gains the market instrument ids, present only when set.
  - Pre-feed section: "The version is a field of the canonical document, so a
    new version would move every result hash." A new version would move every
    result hash only if it were written for `base_reclaim_v1` runs.
    `canonical-output-v2` is written only for `leader_reclaim`, so it moves
    none of them.
  - Documentation refresh (2026-09-24): "#16 waits on the owner's input."
    Fuat has answered; #16 now waits on the owner's re-scope to
    `leader_reclaim`.
  - Work order (2026-09-14): "the issues closed before the scheme keep one
    line". The closed rows M1-01…M2-11 now keep one line too.

Status: recorded on 2026-10-07; audited, filed (#34–#42) and committed on
2026-10-08 ([worklog entry](worklog/2026-10-07-leader-reclaim-spec.md)); no
code changed.

## Current-decisions view (2026-10-09)

**Decision:** the decisions in force get one living view,
[`current-decisions.md`](current-decisions.md), and this file stays the dated
record. On 2026-10-08 the owner asked whether every Markdown file should be
rewritten from the code; the answer was a targeted change here instead. The
owner took four decisions on 2026-10-08 and two on 2026-10-09 (the working
tree and the line budget), each the recommended option. Triggers: a fixed decision changes (the
"ADR shape" bullet of "Post-MVP documentation refresh (2026-09-24)"), and
parameters of fixed decisions change (the per-area reading list, and the
reading and recording steps of the root `CLAUDE.md` and `/work-issue`). No
scope enters or leaves Deferred.

- **One view, by area.** `current-decisions.md` states every decision in
  force under the thirteen areas of the per-area table, with every later
  replacement applied, and each rule cites the dated section that holds its
  current wording. The six standing sections that opened this file (Fixed by
  the design, Tool choices left open by the design, Type boundary, Directory
  mapping, Local infrastructure and agent tooling, Deferred) moved there under
  the same headings, so every existing link still resolves. Five keep a
  one-line pointer here; Local infrastructure and agent tooling, shortened in
  the view, keeps its 2026-10-09 text here under the pointer, because the
  settings decisions it records (issue #9 among them) have no dated section.
  No dated section was edited.
- **Scope and precedence.** The view restates the decisions recorded here and
  nothing else: decisions recorded only in worklog entries (#15, #17 and
  #22–#26) stay there. Where the view and this file disagree, this file wins and the
  view is corrected.
- **Pending and Open (owner decision).** A decision taken but not yet in code
  (the 2026-10-07 `leader_reclaim` decisions) stands under its area as
  "Pending (M3-xx)", naming its work-order row; the code follows the line
  above it until that row closes. A decision left for later stands as "Open",
  with what it waits on.
- **One read (owner decision).** The view stays within 450 lines and 35,000
  characters. The owner set 400 lines on 2026-10-08 and raised the limit on
  2026-10-09, once an independent review had found rules in force that 400
  lines left out. Measurements, test counts, commits and review accounts stay
  here.
- **Maintenance.** A change that adds a dated section here updates the view in
  the same change (root `CLAUDE.md`, "Working protocol"; `/work-issue` step 6).
  The per-area table keeps its ADR column as each area's index of records; its
  head sends a reader to the area's section of the view instead, and its links
  to the moved sections point there.
- **Replaced sentences.** The 2026-09-24 "ADR shape" bullet ("No separate
  index: the ADR column of the per-area table … is the index of current
  decisions, and a later section's 'Replaced sentences' win") is replaced by
  this section; its rule that a note inside a dated section counts as editing
  the record stands. The head of this file points to the view instead of the
  per-area table.

Status: configured on 2026-10-09
([worklog entry](worklog/2026-10-09-current-decisions-view.md)).

## `closed_intervals` takes a `SessionWindow` only; test-only aggregation helpers removed (2026-10-09, issue #28)

**Decision:** issue #28, ticket 05 of the 2026-09-30 architecture review, narrows the stage-6
session interface to the engine's session type. Its two open points and the test seams were
put to the owner on 2026-10-09 in one round, each taken as the recommended option: decision 1
records the narrowing in this dated section rather than a one-line note (open point 1), and
decisions 2 and 3 are below. Trigger: a parameter of a fixed decision changes (the session
types of the #4 `closed_intervals` sentence). No scope enters or leaves Deferred; no computed
value changes, `canonical-output-v1` gains no field and `BASELINE_RESULT_HASH` stays
`aafd5feb…eaca5`.

- **`SessionWindow` only.** `sessions.closed_intervals` takes a `SessionWindow`, the type #7
  decision 1 keeps as the engine's; the `MarketSession` branch and its "lacks its open or
  close" raise, which no value built through `make_market_session` could reach, are gone. No
  production caller passed a `MarketSession`: `replay/original.py` builds every session list
  through `session_calendar.session_windows`, and `reclaim._evaluate_row` passes the window
  `session_closing_at` finds. The 13 / 7 / 0 rule stands with a holiday as the absent date:
  `session_windows` projects no window for one (measured for 2025-11-27, 2026-07-03 and
  2027-12-24), and a row whose expiry date is a holiday stays UNKNOWN `session_unknown` with no
  interval expected. The positive-length, span and whole-number checks and their error texts
  are unchanged.
- **The test-only producers removed (decision 2, open point 2).**
  `aggregation.derive_interval_bars`, `derive_session_bar` and `_selected_minutes` had no caller
  under `src/` and leave it. Their tests compose the public `select_bars`, `closed_intervals` and
  `interval_bars_from_minutes` as `reclaim.evaluate_reclaim` does for each row, at the test's
  cutoff where reclaim uses the row's own (the cutoff, capped at the session's close plus
  `RECLAIM_COMPLETION_WAIT`), and `aggregate_interval` for the session bar, with every expected
  value unchanged.
  `interval_bars_from_minutes` alone holds the rule that no bar exists for an interval not
  ended at the cutoff; the tests' session bar exists only once it yields the last interval, so
  the tests hold no copy of the rule (decision 3, the seams).
- **Unchanged.** #7 decision 1 (`market_session` returns the #1 `MarketSession` with both
  versions, `session_windows` projects the trading days), the #12 bullet "Session list
  validated, one selection per run" with `validate_sessions` in both engines, and the
  `MarketSession` contract with `make_market_session`.
- **Replaced sentences.** The #4 sentence "`sessions.closed_intervals` derives the closed
  30-minute intervals from a session's UTC bounds (`SessionWindow`, or the #1 `MarketSession`,
  whose holiday carries no bounds and yields none): 13 for a regular session, 7 for a 13:00
  early close, 0 for a holiday or an absent date; a span that is not a whole number of
  intervals is a contract error." now reads: it derives them from a `SessionWindow`'s UTC
  bounds, 13 for a regular session and 7 for a 13:00 early close; a holiday has no window, so
  it yields none, as any absent date does; a span that is not a whole number of intervals is a
  contract error. The #12 sentence "No derived bar exists for an interval whose end lies after
  the stage-6 cutoff (`aggregation.interval_bars_from_minutes`, also the rule of
  `derive_session_bar`), whatever a minute revision's `ready_at` claims" loses "also the rule
  of `derive_session_bar`".

Status: implemented and verified on 2026-10-09
([worklog entry](worklog/2026-10-09-issue-28-session-window-only.md)).

## Fuat's follow-up answers and #16 closed (2026-10-10)

**Decision:** on 2026-10-10 the owner relayed Fuat's answers to the two clauses asked back on
2026-10-07 ([record](meetings/2026-10-07-fuat-answer.md#follow-up-answers-2026-10-10), F20 and
F21) and, in a decision round on #16's D1–D6, closed #16 without taking any of them. Triggers:
decisions the design leaves open are taken (design 07's items L-CAP and L-ENTRY). No fixed
decision changes: design 03's "Exit and position rules are out of scope" stands. No scope enters
or leaves Deferred. No code changed.

- **Market cap (L-CAP).** F3's figure is a market capitalisation above USD 300 million (F20). It
  is not encoded as a gate and adds no input: the universe of `leader_reclaim` is the dated
  Nasdaq-100 membership (M3-07), whose members sit far above the figure (the agent's reading,
  not measured). A wider universe would need the gate and a dated market-cap input.
- **"2 kez" (L-ENTRY).** Not encoded (F21). Stage 6 stays design 03's state machine, one event at
  the first lose-and-retake of the pivot, and the trader judges what follows by hand. Measuring
  `leader_reclaim` therefore covers its mechanical half only, as design 07 already assumes.
- **Exits and stops stay manual.** Fuat left the profit and exit plan blank (F19), and the owner
  keeps exits and stops manual for now. The two stop reference levels (M3-05) stay displayed
  values only.
- **#16 closed as not planned.** Its aim was a trade simulation with exit rules on history. With
  exits manual, D1 is not taken and D2–D6 have nothing to serve; #16 also could not start before
  M3-09 ships `setups/leader_reclaim_v1.json`. The setup stays a `hypothesis`, and no work item
  tests whether it has an edge. A later setup-research issue is written against the code of its
  day; #16's body and comments on GitHub and the
  [2026-09-30 preparation](reviews/2026-09-30-issue-16-preparation.md) are its starting material,
  and the data-source facts gathered in the round are in the worklog entry.
- **Design 07's items 3–11** are not sent to Fuat for now (owner); its readings stand.
- **Replaced sentences.**
  - Documentation refresh (2026-09-24), "Work order", as the 2026-10-07 section replaced it:
    "#16 now waits on the owner's re-scope to `leader_reclaim`." #16 is closed.
  - Pre-feed round (2026-09-30), "Kept and deferred": the gap rule and the universe gate "are
    reopened together with decision D6 of issue #16" now read: are reopened together with the
    survivorship decision of a later setup-research issue. "The no-trade minute and the finality
    of an outcome reached before the completeness instant … wait for the input issue #16 waits
    on": that input arrived on 2026-10-07 and kept stage 6 (design 07; F15, F21), so both wait
    on the owner.
  - #20 section, "Record": "#16's sub-issue (a) inherits this" now reads: a later
    historical-data adapter inherits this.
  - 2026-10-07 section, "Main setup": "#16 tests it once the owner has re-scoped #16." No work
    item tests it.
  - 2026-10-07 section, "Stop reference levels": "and #16's D1 stays open" now reads: and exits
    and stops stay manual.
  - 2026-10-07 section, "Blocked on Fuat": the market-cap figure (F3) and "2 kez reclaim" (F16)
    are answered by this section.

Status: decided on 2026-10-10 ([worklog entry](worklog/2026-10-10-issue-16-closed.md)); no code
changed; #16 closed on GitHub as not planned.

## The context section and block (2026-10-13, issue #37)

**Decision:** in the decision round of #37 (M3-04) on 2026-10-13 the owner took the issue's three
proposals (one AskUserQuestion round, each the recommended option). Triggers: decisions the design
leaves open are taken (where design 07's context windows live, which session a tied largest jump
shows, the names and shape of the per-row context block). No fixed decision changes: the
zero-weight context of the 2026-10-07 section ("Gates and context") is implemented as decided. No
scope enters or leaves Deferred.

- **The windows (open point 1).** An optional `context` section of the hashed definition holds
  eight integer windows: `ema_fast`, `ema_slow`, `relative_volume_window`, `adr_window`,
  `atr_window`, `return_window`, `jump_window` and `up_volume_window` (design 07 reads them as 9,
  21, 50, 20, 20, 60, 60 and 20; the file's values arrive with M3-09). A changed window is a new
  `definition_hash`, so a recorded run still replays to its result, and the value names follow
  the windows, as `ema_<n>` does since #34. The section requires the `gates` key (the schema's
  `dependentRequired` and the builder, by name), since only `canonical-output-v2` rows carry the
  values, and `ema_fast` must be shorter than `ema_slow`. A definition with the gates key and no
  section keeps #36's rows without a block; `base_reclaim_v1`, its hash and `canonical-output-v1`
  do not move.
- **The tie (open point 2).** The largest one-session return is chosen on its eight-decimal
  contract value (decimal-v1), and a tie shows the later session: the jump a later pivot forms
  after.
- **The block (open point 3).** Each displayed row under the section carries `context`: one flat
  entry per value, `{"value", "unit", "missing"}`, the value eight-decimal text with unit `ratio`
  or null, `missing` empty beside a known value and the entry's own name beside a null, never 0.
  The names: `distance_to_ema_<n>` for both EMA windows, `relative_volume_<n>`, `adr_pct_<n>`,
  `atr_pct_<n>`, `relative_return_vs_market_<n>`, `largest_jump_<n>`, `largest_jump_<n>_date` (ISO
  text with unit `date`, the block's one non-numeric entry), `largest_jump_<n>_relative_volume_<m>`
  and `sector_proxy_up_volume_share_<n>`; none says "money flow" or names an institution.
- **Computation.** After the ranking, for the displayed rows only: the distances, RVOL, ADR%, ATR%
  and the jump day's RVOL from the row's split-adjusted bars; the return against the index and the
  jump from its total-return bars and the run's market index's; the up-volume share from its
  sector proxy's split-adjusted and raw bars (design 03's stage-4 formula). Each is quantized once,
  and null when a window is short or has a gap or a denominator is zero. Nothing reads a value
  back: no status, reason, stage value, rank, `beyond_limit` entry or frozen setup value. No
  migration: the values live in the stored canonical document.

Status: implemented on 2026-10-13 ([worklog entry](worklog/2026-10-13-issue-37-context-values.md)).

## The reference levels beside each v2 event (2026-10-13, issue #38)

**Decision:** in the decision round of #38 (M3-05) on 2026-10-13 the owner took the issue's proposal
for its one open point and chose this dated section over the issue's default of none (one
AskUserQuestion round, each the recommended option). Trigger: a decision the design leaves open is
taken (the names and placement of "the values beside each event" of design 07 "Output and data
contracts"). No fixed decision changes: the two stop reference levels of the 2026-10-07 section, as
the 2026-10-10 section amended its wording, and design 07's session VWAP are implemented as decided.
No scope enters or leaves Deferred.

- **The object (open point 1).** A `canonical-output-v2` event document carries one object,
  `reference_levels`, beside its fields: `session_low_to_signal`, the lowest raw minute low from the
  session open through the triggering interval; `previous_session_low`, `d`'s split-adjusted low
  frozen at stage 5; `session_vwap_to_signal`, `Σ((H+L+C)/3 × V) / Σ V` over the same minutes; each
  eight-decimal text, and `missing`, empty beside a known VWAP and `["session_vwap_to_signal"]`
  beside a null one, when no share traded, never 0. The object's name is the agent's; the issue
  named its three values only. The row's `missing` stays empty for a RECLAIMED PASS (migration
  0005). An event without a frozen low writes no such key, so `canonical-output-v1` and
  `BASELINE_RESULT_HASH` `aafd5feb…eaca5` do not move; the fixture event key `1aa36508…4a59` does
  not either, because the values stay outside the idempotency key.
- **Computation.** Under the gates key a stage-5 PASS freezes `d`'s split-adjusted low, quantized
  once, on the setup instance (`previous_session_low`); its presence switches the stage-6 values
  on, so `evaluate_reclaim` keeps its signature. At the trigger the walk reads the minutes its
  30-minute bars were built from, the row's one selection at the earlier of the cutoff and the
  completeness instant, so from that instant on a later cutoff cannot move them; the low and the
  VWAP are each quantized once, a zero `Σ V` leaves the VWAP null, and the values ride on the event
  (`SignalEvent.reference_levels`) outside its idempotency key. A row that ends without an event
  carries none, and nothing reads them back. No migration and no column: the values live in the
  stored canonical document.

Status: implemented on 2026-10-13 ([worklog entry](worklog/2026-10-13-issue-38-reference-levels.md)).

## The dated index membership and the universe gate (2026-10-14, issue #40)

**Decision:** issue #40 (M3-07) implements the "Universe" bullet of the 2026-10-07 section: a dated
index membership, read from a new input kind, gates the universe of a definition that names
indexes. The issue's five open points and the test seams were put to the owner on 2026-10-14 in one
AskUserQuestion round, each taken as the recommended option (decisions 1–4 below). Triggers:
decisions the design leaves open are taken (the check's place in the universe order, the names, the
storage key, how a revised binding is read), and a parameter of a fixed decision changes (the #14
section's six input kinds become seven). No scope enters or leaves Deferred: the `universe_snapshot`
table and the as-of read adapters stay deferred, and the engine reads no membership from the
database. `setups/base_reclaim_v1.json` (`definition_hash` `ffaaf7a9…ca61`), `canonical-output-v1`,
`BASELINE_RESULT_HASH` (`aafd5feb…eaca5`), `fixtures/demo` with its manifest hash `de0b542f…50b8`
and the 406-byte configuration document `b8f4452e…c156` do not move.

- **The seventh kind.** `InputKind.INDEX_MEMBERSHIP_FILE` (`index_membership_file`), spelled in the
  enum, the schema enum, `INPUT_KINDS` (loaded after the instruments its rows reference) and both
  exhaustive dispatches; the demo generator writes no such file and is unchanged. The static case
  `tests/typecheck/input_kind.py` names the kind beside the sector memberships and still omits
  `claim` alone: mypy reports nothing new when a second kind goes missing there (measured), so that
  rule is kept by hand. Measured before the code: the member renders as its value in `json.dumps`,
  an f-string and `str()`; with it added, mypy 1.20.2 reports `_loader_for` and
  `resolve_recorded_inputs` (`assert_never`, `[arg-type]`) and a `match` without a wildcard
  (`[exhaustive-match]`).
- **The contract and the file (decision 2).** `IndexMembership` (`instrument_id`, `index_id`,
  `valid_from`, `valid_to`, `known_at`, `source`) through `make_index_membership`: utc-v1 instants,
  `valid_to` None for an open binding and else after `valid_from`, and no mapping version, since the
  source names the list. `parse_index_membership_file` reads fixture-csv-v1 by header, so a missing,
  unknown or duplicate column, a header without rows, an offset-less instant and an empty validity
  window each reject the whole file.
- **The key (decision 2).** An optional `universe.index_ids`, a non-empty list of distinct ids
  kept in file order, a binding to any of which counts. It reports no threshold and records no value
  (open point 4): the index id is text the definition hash pins, and the reason code and the missing
  name carry the outcome. A definition without the key has no gate and keeps its canonical bytes.
- **The check (decision 1).** It comes right after the instrument type: the failing checks run
  type, membership, price, dollar volume, history, and the unknown ones membership before
  `bars_missing`. Under the key a stock PASSes with a binding to a named index whose
  `known_at ≤ as_of` and `valid_from ≤ as_of < valid_to`; it FAILs `universe_not_index_member`
  without one, an empty source included, since a binding not yet known counts as none; and in a run
  with no source at all (`DailyInputs.index_memberships` None) it is UNKNOWN
  `index_membership_unknown` naming `index_membership`, unless a known universe failure decides it.
  A stock failing the check is outside every sector population, as any universe failure is. The
  report sentences: "The stock holds no membership of the setup's index that is valid and known at
  the cutoff." and "The run has no index-membership source, so the universe cannot be decided."
- **A revised binding (decision 3).** A binding is one (`instrument_id`, `index_id`, `valid_from`,
  `source`); of its rows known at `as_of` only the one with the greatest `known_at` counts, so a
  later row closing an open binding ends it from the instant it is learned, and a run before that
  instant still reads the open row. Two rows of one binding to a named index, learned by the cutoff
  at the same instant with different ends, are refused, a `ContractError` naming the binding,
  whether or not a later row supersedes them, as #20 refuses a revision tie. Ceiling: a corrected
  `valid_from` is another binding and cannot supersede the old start's row. Several bindings to
  named indexes, from one source or several, are no ambiguity, unlike a sector, which needs a single
  binding.
- **Storage (decision 3).** `0011_index_membership.sql` adds `index_membership`, keyed on
  (`instrument_id`, `index_id`, `valid_from`, `source`, `known_at`) and comparing `valid_to`
  (`database.ENSURED`), so identical bytes add no row and a revision learned later is a second row;
  it replaces `funnel_evaluation_reason_code_check` under the same name with the two reasons added
  (checksum `03b2704b…71d9`). Ingestion records an attempt per file naming the kind.
- **Replay.** `resolve_recorded_inputs` parses the kind into the recorded inputs; a record without
  such an input resolves to no source (None), never to an empty tuple, so no stock FAILs
  `universe_not_index_member` and one without a known universe failure is UNKNOWN
  `index_membership_unknown`.
- **Test seams (decision 4).** The vocabulary literal of `test_manifest_contract.py` gained the kind
  first and was seen red before any code changed, a hunk of that file alone, kept for its own
  commit; `test_daily_funnel_boundaries.py` holds cases 1–5 and 10 and the cases of decisions 1–3 on
  its hand universe (base_reclaim_v1 plus the key naming `IDX-NDX`, built in code);
  `test_bar_csv_grammar.py` case 6; `test_fixture_ingestion.py` case 7, whose later file adds a
  closing row stored beside the open one; `test_replay.py` case 8; `test_setup_definition.py` the
  key; `test_migrations.py`, `test_results_persistence.py`, `test_core_storage.py` and `test_cli.py`
  the 0011 pins. Three pins followed beyond the issue's three: the 0010 case's second apply stops at
  0010, as the 0007–0009 cases do, the expected table set gains `index_membership`, and the
  `ENSURED` specification of `test_core_storage.py` gains the table's key and compared column.
- **Replaced sentences.** The #14 section's "the six dataset input kinds are the members of
  `types.InputKind`" is superseded, the kinds being seven, and so is its "The resolver parses
  `instrument_file`, `sector_membership_file` and `bar_file`", the resolver parsing
  `index_membership_file` as well; that section's text stays as written. The
  2026-10-07 section's "Universe" bullet ("a new input kind, which gets its own dated section with
  M3-07") is this section. The "Manifest file" bullet of the "Synthetic fixtures" section describes
  `fixtures/demo/manifest.json`, which keeps its six kinds, and stands.

Status: implemented on 2026-10-14 ([worklog entry](worklog/2026-10-14-issue-40-index-membership.md));
`setups/leader_reclaim_v1.json` names the key with M3-09 (#42).

## `report-v3` (2026-10-15, issue #41)

**Decision:** in the decision round of #41 (M3-08) on 2026-10-15 the owner took the issue's
proposals for its four open points and the agent's for the test seams, and in the review round of
the same day a corrected market sentence and a rule for the two new pins (two AskUserQuestion
rounds, each the recommended option). Triggers: decisions the design leaves open are taken (the report of a
`canonical-output-v2` run: its version, where its market section goes and what it shows as a
verdict, its labels). No fixed decision changes: the #7 section's `report-v2` stands for every run
recorded as `canonical-output-v1`, and the zero-weight context, the market gate and the stop
reference levels of the 2026-10-07 section are shown as decided. No scope enters or leaves
Deferred: `src/swing/api` and `web/` show no result yet.

- **The version (open point 1).** A run recorded as `canonical-output-v2` reports `report-v3`:
  report-v2's document with keys added, none renamed or removed, so a reader never meets v2 content
  under report-v2's name. The layout follows the run's recorded contract version, never the
  setup's id. A run recorded as v1 keeps `report-v2` and every byte: the demo fixture's original
  report, built from the golden-master result, is pinned by sha256 (`report.json` `6fd7ec83…64c0`,
  `report.html` `61608168…b336`), and a v2 snapshot's null row value under a v1 record is still
  refused (#36). The two pins follow the golden master's rule (review round): a new value of either
  comes only in its own change, after the owner has reviewed the byte difference; the renderer
  produced them on `8777def` before #41, so, like `BASELINE_RESULT_HASH` (the 2026-09-30 round's
  golden-master re-pin), the root rule on independent expected values does not cover them. The keys:
  `market`, and `missing` in each candidate's `ranking` (empty, or the names of a null
  `sector_relative_strength` or `base_width`); and, only where they apply, as the v2 result
  document writes its own: `context` on the stage cells of stages 1, 3 and 4, on their stage counts
  and on every sector row; `label` on stage 5's `pivot_distance` and on each v1 reference
  threshold; a candidate's `context` block (`label`, `values` of `name`, `value`, `unit`,
  `missing`); an event's `reference_levels` (#38's three values and `missing`, with `label` and
  `vwap_label`).
- **The market section (open points 2 and 4).** Its own section right after the banner, the
  top-level `market` of the JSON, null when a replay produced no result. Each leg shows what stage 5
  recorded once per run: `market_index_close` strictly above `market_index_ema_<n>`, and
  `volatility_close` strictly below `max_volatility_close`, a value it could not compute replaced by
  the name it put in `missing`; the edge words are fixed. #35 records no per-leg verdict, so the
  verdict is only a market reason a stage-5 evaluation recorded (`market_index_not_above_ema`,
  `market_volatility_not_below_max`, or `bars_missing` beside a missing market name) with its
  sentence. With none recorded the section says so and gives no verdict: a passing market records
  none, and a reason that takes precedence in stage 5 hides one, an earlier stage's
  (`prior_stage_failed`) or a later known failure's (a split's over a market `bars_missing`; the
  review round corrected the first wording, which named only the earlier stage). With no stage-5
  evaluation the section says the market values were not recorded and shows none. Reporting
  compares nothing.
- **The labels (open point 3)**, fixed texts in `templates.py`, each a sentence ending in "." that
  says neither "money flow" nor "institution": "Context, zero weight: not a filter and not a rank."
  on stages 1, 3 and 4, stage 5's pivot distance and the row's block; "v1 reference values:
  compared for context, never a gate." on their thresholds and on `max_pivot_distance` (in the page
  one header line above a column whose cells all carry it, else beside its cell); "Reference levels
  for the trader's stop; no trade is simulated." beside the event's two levels; "Approximate
  session VWAP, not a traded VWAP." beside its VWAP; "Up-volume share of the sector proxy: up-day
  dollar volume over all directional dollar volume." beside the proxy's value; the edges "strictly
  above" and "strictly below". Labels go only where the issue lists them: the row's sector relative
  strength, base width and median dollar volume stay unlabelled in `ranking`.
- **Missing values.** A null row value, a null block value and a null VWAP show their own names,
  never 0; the jump's session is ISO text, minted by `computed_text`, still the one door of a
  computed cell.

Status: implemented on 2026-10-15 ([worklog entry](worklog/2026-10-15-issue-41-report-v3.md)).

## The second golden master (2026-10-15, issue #42 follow-up C1)

**Decision:** on 2026-10-15, after the review of issue #42 (M3-09), the owner took #42's open
point 1 in its own change, as the issue proposed and the #42 round deferred: the end-to-end result
of the `leader_reclaim` dataset under `setups/leader_reclaim_v1.json` is pinned as
`LEADER_RECLAIM_RESULT_HASH` in `tests/reference/golden_master.py` beside `BASELINE_RESULT_HASH`,
after the owner reviewed the result document's shape against `fixtures/leader_reclaim/README.md`
(one AskUserQuestion round, the recommended option). Trigger: a decision the design leaves open is
taken (design 07 "Output and data contracts" names the dataset, not a pin). No fixed decision
changes: the golden-master re-pin rule of 2026-09-30 covers the new literal unchanged. No scope
enters or leaves Deferred.

- **The pin.** `7a16b6327307dde2fe35e22479675301835907749b041a875a63a727cfe40c3b`, the sha256 of
  the 26,497 canonical bytes of the `canonical-output-v2` document that `swing demo --setup
  setups/leader_reclaim_v1.json --manifest fixtures/leader_reclaim/manifest.json` writes at the
  README's cutoffs, measured by `sha256sum` of the #42 end-to-end case's `result.json` on the tree
  of #42's commit (126318b) and by the review's shared-database probe; the offline original run
  of `test_leader_reclaim_fixture.py` writes the same bytes. An engine-produced regression pin,
  never an independent derivation: the hand values stay in the README and in the tests that read it.
- **Where it is asserted.** `test_cli_demo.py`'s #42 case (the file's sha256, which `run.json`, the
  stored run and the verify line already had to equal) and `test_leader_reclaim_fixture.py` (the
  canonical bytes of the offline document).
- **Re-pin rule.** As for `BASELINE_RESULT_HASH`: a new literal only in its own change, apart from
  the code that moves it, after the owner has reviewed the `compare_documents` difference between
  the old and the new document. A changed hand value in the README moves the pin in that same change
  with the value's own rationale, since the document carries the hand values.

Status: implemented on 2026-10-15 ([worklog entry](worklog/2026-10-15-issue-42-result-hash-pinned.md)).
