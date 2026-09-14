# Core MVP scope and acceptance

*Formerly section 9 of the Turkish design document, plus the licence and budget
items of section 6 (git history `7f767f1:swingtrade-system-design.md`);
translated and condensed 2026-09-09. Target design, not implementation status —
see [architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md).*

Read this for: the deliverable, the fixed scope, the work order and the nine
acceptance criteria that issues #1–#6 implement; #7, #8 and #9 read it for
their place in the work order. Agent rules are in [CLAUDE.md](../../CLAUDE.md).

## Deliverable

A Python CLI that loads synthetic data into PostgreSQL, runs the six funnel
stages with the single `base_reclaim_v1` setup, replays a 30-minute reclaim
event and emits an annotated static HTML and JSON report, with no external API
key and no paid service. The delivery proves data provenance, numeric
behaviour, time boundaries and reproducibility; it does not prove market
success or provider integration. Presentation checks (health endpoint, static
checks, web build) prove nothing about the engine and complete no numeric or
database criterion below.

Fixed scope:

- 12 synthetic stocks, two sector proxies and one benchmark.
- 260 daily sessions, sized so that 200-session indicators have enough
  history; the daily fixtures must also satisfy the initial-universe
  thresholds in [03](03-funnel-and-reclaim.md).
- Small minute fixtures for one regular session and one 13:00 early-close
  session only; no full-universe minute history.
- Exactly one `base_reclaim_v1`; all six funnel stages in the same Python
  package, `src/swing/calculation/`. #3 owns stages 1–5 (daily), #4 owns stage
  6 (the intraday 30-minute reclaim).
- One original note and one prepared raw-claim example validated against
  `schemas/extraction.schema.json`; `extractor_type=fixture` is recorded in
  the extraction-run and manifest metadata, outside that strict payload, and
  is never presented as a real LLM run.
- PostgreSQL, a local raw file archive (`SWING_RAW_DIR`), a run manifest and
  HTML/JSON artifacts.

## Work order

The issues are the source for procedure and definition of done; the design
files are the source for numbers and rules. Where an issue is more precise than
the design, the English files adopt the issue's precision and say so. File
numbers below are [01](01-architecture.md), [02](02-data-model.md),
[03](03-funnel-and-reclaim.md), [04](04-source-ingestion.md),
[05](05-technology-and-risks.md) and this file, 06.

| Issue | Title | Prerequisite | Read first |
|---|---|---|---|
| [#9](https://github.com/onurqnel/swing-trade/issues/9) | [MVP P0] Claude Code setup readiness before development (audit 2026-09-09) | none; closed before #1 starts, changes no source file | root `CLAUDE.md`, `.claude/settings.json`, `.claude/skills/work-issue/SKILL.md`; ADR "Local infrastructure and agent tooling" and "Claude Code replaces Codex" |
| [#1](https://github.com/onurqnel/swing-trade/issues/1) | [MVP P0] Define data/time contracts and the core PostgreSQL schema | the scaffold on `main` | 02, 05, 06; ADR decimal-v1 and utc-v1 |
| [#2](https://github.com/onurqnel/swing-trade/issues/2) | [MVP P0] Add synthetic fixtures and idempotent local ingestion | #1 | 02, 04, 06; 03 for the initial-universe thresholds |
| [#3](https://github.com/onurqnel/swing-trade/issues/3) | [MVP P0] Implement the daily Python funnel (stages 1–5 of the six-stage funnel) and versioned setup | #1–#2 | 01, 02, 03, 06 |
| [#10](https://github.com/onurqnel/swing-trade/issues/10) | [MVP P0] Fix the daily funnel review findings before #4 (follow-up to #3) | #3 | ADR "Daily funnel and `base_reclaim_v1`", README "Daily funnel engine (#3)" |
| [#4](https://github.com/onurqnel/swing-trade/issues/4) | [MVP P0] Implement closed-bar aggregation and reclaim replay | #1–#3, #10 and #7 (the #7 edge is stated in #7's Dependencies) | 02, 03, 06 |
| [#11](https://github.com/onurqnel/swing-trade/issues/11) | [MVP P0] Fix the #1/#2 review findings: migration runner, contracts, schema, ingestion identity and the secret path (follow-up to #1 and #2) | #1, #2, #10 | 02, 04; ADR "Review follow-up of #1 and #2 (2026-09-13, issue #11)", `migrations/README.md`, `fixtures/demo/README.md` |
| [#12](https://github.com/onurqnel/swing-trade/issues/12) | [MVP P0] Fix the stage-6 and replay review findings before #5 (follow-up to #4) | #4 | ADR "Closed-bar aggregation, the reclaim state machine and original replay (2026-09-13, issue #4)" and ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)", README "Stage 6, events and replay (#4)" |
| [#5](https://github.com/onurqnel/swing-trade/issues/5) | [MVP P1] Wire the offline demo CLI and provenance-linked reports | #1–#4, #11 and #12 | 01, 02, 06 |
| [#6](https://github.com/onurqnel/swing-trade/issues/6) | [MVP P1] Verify point-in-time replay and the offline acceptance suite | #1–#5 | 06, 03, 02, [tests/reference/README.md](../../tests/reference/README.md) |
| [#7](https://github.com/onurqnel/swing-trade/issues/7) | [MVP P0] Version the session calendar and time-zone data for America/New_York sessions | #1, or coordinated field names | 03 sessions paragraph; ADR utc-v1 |
| [#13](https://github.com/onurqnel/swing-trade/issues/13) | [MVP P1] Declare a session's stage-6 data complete from the calendar close and the completion wait (follow-up to #12) | #7 and #12; the three owner decisions stated in the issue come before code | 03 "Sessions and bars"; ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)", README "Stage 6, events and replay (#4)" |
| [#8](https://github.com/onurqnel/swing-trade/issues/8) | [MVP P1] Restore Playwright browser scenarios under web/tests/ | none of #1–#6; the presentation skeleton | ADR presentation skeleton, `web/CLAUDE.md`, `web/playwright.config.ts` |
| [#14](https://github.com/onurqnel/swing-trade/issues/14) | [MVP P2] One InputKind vocabulary across the manifest schema, ingestion and the contracts (follow-up to #12) | #12 | 02, 04; `schemas/dataset-manifest.schema.json`, ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)" |
| [#15](https://github.com/onurqnel/swing-trade/issues/15) | [MVP P2] Apply the eight-decimal contract bound to setup thresholds and dividend amounts (follow-up to #12) | #12 | 02, 03; ADR decimal-v1 and ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)" |

## Target layout

Existing in the working tree on 2026-09-09: `pyproject.toml`, `uv.lock`,
`compose.yaml`, `Makefile`, `.github/workflows/ci.yml`,
`scripts/check_scaffold.py`,
`src/swing/{ingestion,calculation,replay,reporting,infrastructure,api}/`,
`web/` with `web/package-lock.json`, `schemas/extraction.schema.json`,
`tests/reference/`, `tests/typecheck/`, `docs/design/`,
`docs/architecture-decisions.md`, `docs/worklog.md` (index) with
`docs/worklog/<date>-<slug>.md` entries, and the `CLAUDE.md` rule files.

To be created: `migrations/000N_*.sql` and the psycopg migration runner (#1);
the `swing` entry point under `[project.scripts]` in `pyproject.toml` with a
small CLI module (#1); `fixtures/demo/manifest.json` and the dataset (#2);
`setups/base_reclaim_v1.json` (#3, see
[setups/README.md](../../setups/README.md)); `calendars/nyse-<version>.json`,
#7's proposed calendar contract; `web/tests/` (#8); behaviour tests under
`tests/reference/` (#1–#6); run artifacts under the ignored `artifacts/`.

As of 2026-09-09 none of the to-be-created paths existed (on 2026-09-10 #1
added `migrations/0001_core.sql`, the runner, `src/swing/cli.py` and the
`[project.scripts]` entry; later that day #2 added `fixtures/demo/manifest.json`
with the dataset, `migrations/0002_ingestion_text.sql`, `swing ingest` and the
first hand-documented expected examples; on 2026-09-11 #3 added
`setups/base_reclaim_v1.json` with `schemas/setup.schema.json` and the daily
funnel modules under `src/swing/calculation/`; on 2026-09-13 #4 added the
stage-6 modules `sessions.py`, `aggregation.py`, `reclaim.py` and `result.py`
and the `src/swing/replay/` modules `record.py`, `original.py` and
`comparison.py`; later that day #11 added `migrations/0003_constraint_shapes.sql`
and `0004_closed_bar_readiness.sql`, and #12 corrected the stage-6 gap rule,
the cutoff guard and the replay resolver, and #5 added `0005_run_results.sql`,
`src/swing/runs.py`, the `src/swing/reporting/` modules and the `demo`, `replay`
and `verify` commands): `tests/reference/` holds the policy,
contract, settings, migration, storage, archive, fixture, ingestion,
setup-definition, daily-funnel, session, aggregation, reclaim,
revision-selection, replay, run-default, provenance, persistence, report,
artifact, preview and CLI tests;
`web/tests/` is configured in `web/playwright.config.ts` but absent — on
2026-09-08 `make web-test` started the API server, then reported
`Error: No tests found` and exited nonzero (#8).

## Acceptance criteria

1. **Idempotent ingestion (#2, #6).** A second ingestion of the same input
   creates no new logical bar and no second signal event. Precision from #2:
   two loads of identical bytes create no duplicate logical bar or revision;
   changed bytes create a new revision and keep the earlier observation
   reachable. From #4: reprocessing cannot duplicate an event even when
   execution IDs differ.
2. **Hand-prepared values (#3, #6).** The hand-prepared expected values and the
   expected candidate ordering are met; expected values are never generated by
   the implementation under test.
3. **First breakout is not a reclaim (#4, #6).** The first breakout alone emits
   no signal; an above -> lost -> reclaimed sequence emits exactly one reclaim
   event.
4. **No false trigger (#3, #4, #6).** An open bar, a data gap and an unresolved
   split must not produce a false trigger.
5. **Session intervals (#7, #4).** A regular session yields 13 closed
   30-minute intervals and a 13:00 early close yields 7; a holiday yields no
   interval and no signal. The counts come from the versioned calendar
   contract, not from a hard-coded loop length.
6. **Point-in-time stability (#6; revisions from #1–#2).** Future data and a
   later correction do not change the result when replayed with the old
   manifest. The manifest carries `calendar_version` and `tzdata_version`
   next to `time_policy_version` (#7); unavailable original evidence is an
   explicit reproducibility failure, never a switch to the latest data.
7. **Provenance per row (#5, #1).** Every report row links to data versions,
   the setup, the code version and the run; from a row both the calculation
   and the raw record identifiers are reachable.
8. **Untrusted text (#2).** Out-of-schema extraction is rejected, and source
   command text can never execute a tool.
9. **Demo time (#6).** Excluding install downloads, the demo completes within
   10 seconds on the target 2 vCPU / 4 GB environment; the real elapsed time
   is reported with the timed command and its exclusions. If that environment
   is unavailable, the target is reported as unverified, not as a pass and not
   silently changed.

These nine criteria predate decimal-v1 and utc-v1 and contain no criterion for
them, although criteria 2 and 6 rely on both. Per the ADR, wiring the policy
functions at the input boundary is #1's acceptance:
[decimal-v1](../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08),
[utc-v1](../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08).

An acceptance run is judged on independent evidence together, as the root
[CLAUDE.md](../../CLAUDE.md) requires, and the #3, #4 and #6 reference cases
are listed in [tests/reference/README.md](../../tests/reference/README.md).

## CLI contract

The `swing` entry point exists since #1 (2026-09-10) with `db upgrade`, and
since #2 (same day) with `ingest --manifest fixtures/demo/manifest.json`;
since #5 (2026-09-13) `demo`, `replay` and `verify` work as below, with the
artifact contract in [docs/development.md](../development.md) and `make demo`
as the recorded form of the first line. `make test` runs the policy, contract,
settings, migration, storage, archive, fixture, ingestion, setup-definition,
daily-funnel, session, aggregation, reclaim, revision-selection, replay,
run-default, provenance, persistence, report, artifact, preview and CLI tests.

```bash
uv run --frozen --offline swing db upgrade
uv run --frozen --offline swing demo --manifest fixtures/demo/manifest.json --output artifacts/demo
uv run --frozen --offline swing replay --run-manifest artifacts/demo/run.json --output artifacts/replay
uv run --frozen --offline swing verify --left artifacts/demo --right artifacts/replay
make test   # uv run --frozen --offline pytest
```

`swing --help` works without opening a database connection (#1). `verify`
exits 0 for semantic equality and nonzero with a useful difference (#5). The
compared hash covers the canonical candidates, values and events, never the
new run's clock time or UUID. Replay output is never wired to a live
notification channel.

## After the core MVP

Unnumbered phases in order; the Turkish document attached duration estimates
to them, which were development estimates and are not carried:

- A licensed data adapter and real data-quality checks.
- Wiring stored results into the existing React/FastAPI presentation skeleton,
  and permitted text extraction.
- Observing real-time conditions without sending orders, and closing defects.
- Team access only after usage rights and cost are clear.

Deferred work is listed in the
[ADR Deferred section](../architecture-decisions.md#deferred). The design also
defers vector search, MCP enablement, 13F data and automatic X/YouTube content
processing. Nothing in this file authorises automation beyond the
[minimum CI](../architecture-decisions.md#minimum-ci-2026-09-08).

## Open decisions

- **Decision needed** — market-data usage licence and team budget. An
  individual contract limits developing the application for other users and
  commercial use, and the standard display / non-display distinction requires
  this calculation use to be clarified in writing. Being able to buy an API
  plan does not prove the planned usage rights are held.
  [Market-data terms](https://massive.com/terms/market_data_terms.pdf),
  accessed 2026-09-07. Default: a single-user pilot; no team rollout before
  written terms covering non-display calculation, archive and sharing rights.
- **Decision needed** — social-content processing and retention rights.
  Default: original notes and directly permitted material; link/metadata-only
  use where permission is unclear. X text is not sent to a model until the
  developer-agreement scope is verified; YouTube automatic extraction is
  **Unverified** (see [04](04-source-ingestion.md)).
- Historical evidence level. Default: accumulate real receipt/revision history
  from now on and label older data as scoped historical research; a full
  historical replay needs its own data contract and budget.

None of these decisions blocks #1–#8: the MVP runs with no paid service.

## Clarifications added in the English edition

- "HTML and JSON report" in the deliverable: the Turkish headline said only an
  HTML list; design line 458 and #5 require JSON artifacts as well.
- Criterion 1: identical-bytes / changed-bytes precision from #2 and the
  execution-ID clause from #4.
- Criterion 5: the 13:00 early-close time and calendar-derived counts from #7
  and #4; #7 attached as owner (the Turkish names no owner).
- Criterion 6: `calendar_version` / `tzdata_version` from #7 and the explicit
  reproducibility-failure clause from #4 and #6.
- Criterion 7: "reaches the calculation and the raw record identifiers" merged
  from the Turkish section's planning table, which is not carried.
- Criterion 9: the "unverified" clause from #6.
- decimal-v1/utc-v1 wiring named as #1's acceptance (ADR); absent from the
  Turkish list.
- The independent-evidence rule comes from section 8.7 (design line 423),
  not from section 9; its check list lives in the root `CLAUDE.md`.
- CLI lines carry `--frozen --offline` per #1 and the Makefile; the pytest
  line is `make test` without `-q`.
- `extractor_type=fixture` placed outside the strict payload, per #2.
- The 260-session fixtures must satisfy the initial-universe thresholds
  (derived from #3's acceptance criteria); minute coverage limited to the two
  fixture sessions (#2, #4).
- Stage count: design line 456 says six stages; #3 is titled "the daily
  five-stage funnel" yet its In-scope list enumerates six daily rules. This
  file numbers 1–5 daily / 6 intraday, settled on 2026-09-09 (ADR, "Stage
  count"): #3's title is corrected to stages 1–5 of the six-stage funnel.
- The #4 -> #7 prerequisite is taken from #7's Dependencies; #4 lists #1–#3.
- `calendars/nyse-<version>.json` and `[project.scripts]` in the layout come
  from #7 and #1; the measured `No tests found` evidence from #8.
- Schedule estimates dropped; only the ordering of the work is kept.
- "Unverified" renders the Turkish marker per the glossary; "trust boundary"
  renders the check list's boundary term after `tests/typecheck/`.
