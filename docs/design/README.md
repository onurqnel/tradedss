# Design index

The English design set for the swing-trade decision-support system. Files
01–06 were translated and condensed on 2026-09-09 from the Turkish design
document (`git show 7f767f1:swingtrade-system-design.md`); 07 is new. Each
file fits one agent read (at most 250 lines and 15,000 characters), opens with
its source and a "Read this for" line, and ends with the clarifications it
added, so every addition can be reviewed.

Target flow: Python computes → PostgreSQL stores → FastAPI serves → React
displays. Implementation state is in the
[current decisions](../current-decisions.md) and the [worklog](../worklog.md),
never in these files; the order of issues is the
[work order](06-mvp-scope.md#work-order), and the phases after the MVP are in
06 [After the core MVP](06-mvp-scope.md#after-the-core-mvp).

Conventions: **Unverified**, **Decision needed** and **Assumption:** are kept
as markers; dates are ISO; decimal points, not commas; British spelling as in
the ADR. Which source governs what (issue, design file, ADR): root
[CLAUDE.md](../../CLAUDE.md#read-first) "Read first".

## Files

| File | Contents |
|---|---|
| [01-architecture.md](01-architecture.md) | Scope, strategy statements, data flow, component boundaries, candidate snapshot, ranking, "why here" text, social weight and the LLM grade, terminology |
| [02-data-model.md](02-data-model.md) | Revisions and runs, tables, bar keys and the two hash families, the three kinds of time, run modes, point-in-time and price-basis rules, manifest fields |
| [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md) | Notation, universe, the six stages with thresholds, sector proxies, the frozen setup, the stage-6 state machine, sessions and bars, output, calibration |
| [04-source-ingestion.md](04-source-ingestion.md) | Rights, the six-step text pipeline, untrusted text and prompt injection, retention and deletion, the deferred source catalogue |
| [05-technology-and-risks.md](05-technology-and-risks.md) | Technology choices and switching conditions, provider and storage notes, risks with owners, post-MVP observability and recovery |
| [06-mvp-scope.md](06-mvp-scope.md) | Deliverable and scope, the work order, target layout, acceptance criteria, CLI contract, post-MVP phases, open decisions |
| [07-leader-reclaim.md](07-leader-reclaim.md) | The main setup `leader_reclaim`: gates and number sources, zero-weight context, stop reference levels, open points for Fuat |

## Where the former sections went

Turkish sections 1–5 and 7 are 01–05 (Risks in 05), and section 9 is 06.
Dropped: the implementation status (per-decision state is in the ADR), 6 Cost
estimate (licence and budget in 06 "Open decisions") and 8 Agent operations
plan (agent rules in the root [CLAUDE.md](../../CLAUDE.md), the priority
numeric checks of 8.7 in
[tests/reference/README.md](../../tests/reference/README.md)).

## Which files to read per area

Before changing code in an area, read its row, every column, with the area's
section in the [current decisions](../current-decisions.md) in place of the ADR
column, which indexes the dated records, oldest first, to open where the section
cites one. Which directory holds what: [Directory mapping][dm]. Code paths
without a top-level directory are under `src/swing/`; tests are in
`tests/reference/`.

| Area | Code | Design | ADR sections | Directory `CLAUDE.md` | README | Reference tests |
|---|---|---|---|---|---|---|
| Contracts, decimal-v1 and utc-v1 | `calculation/{types,contracts,numeric,timebase}.py`; `tests/typecheck/` | 02 "Bar identity and content hashes", "Three kinds of time"; 01 "Terminology" | [Type boundary][tb]; [decimal-v1][dec]; [utc-v1][utc]; [Core contracts][core]; [Stage-6/replay review (#12)][r12]; [InputKind (#14)][ik]; [Index membership (#40)][im] | `calculation/CLAUDE.md` | `tests/reference/README.md` | test_decimal_v1_contract, test_utc_v1_contract, test_core_contracts, test_manifest_contract |
| Storage, settings and migrations | `infrastructure/{settings,database,migrations,schemas,archive}.py`; `migrations/`; `compose.yaml` | 02 "Decision", "Tables and record groups"; 05 "Technology choices" (Database, Historical files) | [Tool choices][tc]; [Local infrastructure][li]; [Core contracts][core]; [#2][fix]; [#1/#2 review (#11)][r11]; [#5][d5]; [#13][c13]; [Sector cut (#19)][s19] (0007); [Index membership (#40)][im] (0011) | none; root "Instruction files" | `migrations/README.md`; `docs/development.md` "Local database" | test_database_settings, test_migrations, test_core_storage, test_raw_archive, test_schema_loader |
| Market-data ingestion (file-only boundary) | `ingestion/{market_data,dataset}.py`; `schemas/dataset-manifest.schema.json` | 02 "Bar identity and content hashes", "Point-in-time rules", "Price bases"; 04 "Decision"; 05 "Technology choices" (Market-data provider); 07 "Market gate" (the fixture's market ids), "Universe" (the index membership) | [Synthetic fixtures][fix]; [#10][r10]; [#1/#2 review (#11)][r11]; [InputKind (#14)][ik]; [leader_reclaim][lr]; [Index membership (#40)][im] | `ingestion/CLAUDE.md` | `schemas/README.md`; `docs/development.md` "Loading the demo dataset" | test_bar_csv_grammar, test_fixture_ingestion, test_run_defaults |
| Untrusted text and claims | `ingestion/text.py`; `schemas/extraction.schema.json`; `fixtures/demo/text/` | 04 "Text pipeline (six steps)" to "Retention and deletion"; 02 "Tables and record groups" | [Type boundary][tb]; [LLM watchlist grade][llm]; [Synthetic fixtures][fix] | `ingestion/CLAUDE.md` | `schemas/README.md`; `fixtures/demo/README.md` "Files and price bases" | test_text_fixture |
| Synthetic demo dataset | `fixtures/{demo,leader_reclaim}/`; `scripts/generate_{demo,leader_reclaim}_fixtures.py` | 06 "Deliverable"; 03 "Initial universe"; 07 "Output and data contracts" | [Synthetic fixtures][fix]; [#1/#2 review (#11)][r11]; [leader_reclaim][lr] | none | `fixtures/{demo,leader_reclaim}/README.md` | test_demo_fixture_generator, test_demo_fixture_manifest, test_fixture_reference_examples, test_leader_reclaim_fixture |
| Daily funnel and versioned setups | `calculation/{features,funnel,reasons,series,setup}.py`; `infrastructure/setups.py`; `setups/`; `schemas/setup.schema.json` | 03 "Initial universe" to "The frozen setup", "Evaluation output and ranking"; 01 "Candidate snapshot and the intraday hand-off", "Deterministic ranking"; 07 (`leader_reclaim`) | [decimal-v1][dec]; [Daily funnel][fun]; [Daily funnel review (#10)][r10]; [Demo CLI (#5)][d5] (setup version); [Pre-feed round][pf] (implemented by #19 and #20); [Sector cut (#19)][s19]; [Revision tie (#20)][t20]; [leader_reclaim][lr]; [Context section (#37)][cx]; [Reference levels (#38)][rl]; [Index membership (#40)][im] | `calculation/CLAUDE.md` | `setups/README.md` | test_daily_features, test_daily_funnel, test_daily_funnel_robustness, test_daily_funnel_boundaries, test_setup_definition, test_revision_selection, test_reclaim (the stage-5 low, #38) |
| Stage 6, sessions and calendar | `calculation/{aggregation,reclaim,sessions,session_calendar}.py`; `infrastructure/calendars.py`; `calendars/`; `schemas/calendar.schema.json` | 03 "Stage 6: the 30-minute reclaim state machine", "Sessions and bars"; 02 "Tables and record groups" (`market_session`); 07 "Stop reference levels" | [utc-v1][utc]; [Aggregation (#4)][s4]; [Stage-6/replay review (#12)][r12]; [Acceptance (#6)][a6]; [Calendar (#7)][c7]; [Completeness (#13)][c13]; [leader_reclaim][lr]; [`SessionWindow` only (#28)][w28]; [Reference levels (#38)][rl] | `calculation/CLAUDE.md` | `fixtures/demo/README.md` "Sessions", "Thirty-minute closes on 2026-08-28" | test_sessions, test_aggregation, test_reclaim, test_session_calendar_v1_contract, test_results_persistence |
| Replay and verify | `replay/{record,original,comparison}.py`; `calculation/result.py` | 02 "Run modes", "Point-in-time rules"; 06 "CLI contract" | [Aggregation (#4)][s4]; [Stage-6/replay review (#12)][r12]; [Demo CLI (#5)][d5]; [#6][a6]; [Calendar (#7)][c7]; [Completeness (#13)][c13]; [Pre-feed round][pf] (golden-master re-pin); [leader_reclaim][lr]; [Reference levels (#38)][rl]; [Index membership (#40)][im] | `replay/CLAUDE.md`; `calculation/CLAUDE.md` for `result.py` | `docs/development.md` "The demo, replay and verify" | test_replay, test_results_persistence |
| CLI, runs and result persistence | `cli.py`; `runs.py`; `infrastructure/{results,finality,provenance}.py` | 06 "Acceptance criteria", "CLI contract"; 02 "Tables and record groups" | [Core contracts][core]; [#2][fix]; [#11][r11]; [Demo CLI (#5)][d5]; [Acceptance (#6)][a6]; [Completeness (#13)][c13]; [leader_reclaim][lr] | none; root `CLAUDE.md` | `docs/development.md` "The demo, replay and verify"; `migrations/README.md` | test_cli, test_cli_demo, test_results_persistence, test_provenance, test_mvp_acceptance, test_run_defaults, test_replay |
| Reporting and artifacts | `reporting/` | 01 "why here" section; 03 "Evaluation output and ranking"; 04 "Untrusted text and prompt injection"; 07 "Market gate", "Context (zero weight)", "Stop reference levels" | [Demo CLI (#5)][d5]; [Calendar (#7)][c7] (`report-v2`); [leader_reclaim][lr]; [report-v3 (#41)][rv] | `reporting/CLAUDE.md` | `docs/development.md` "Artifact contract" | test_reporting, test_artifacts, test_preview |
| HTTP API | `api/{app,routes,schemas}.py` | 01 "Data flow", "Component boundaries" (API and UI) | [Fixed by the design][fd]; [Presentation skeleton][ps] | `api/CLAUDE.md` | `docs/development.md` "The API and the web app" | none; `web/tests/health.spec.ts` calls `/api/health` |
| Web app | `web/`; `web/playwright.config.ts` | 01 "Component boundaries" (API and UI), "Terminology" | [Presentation skeleton][ps]; [Browser scenarios (#8)][b8] | `web/CLAUDE.md` | `docs/development.md` "The API and the web app", "Browser tests" | none; `web/tests/health.spec.ts` |
| Agent tooling, docs, CI and checks | `CLAUDE.md`; `.claude/`; `scripts/check_scaffold.py`; `Makefile`; `.github/workflows/ci.yml`; `pyproject.toml` | this index (conventions) | [Local infrastructure][li]; [Deferred][def]; [Minimum CI][ci]; [Claude Code][cc]; [English design set][en]; [Plugin skills][pl]; [Context audit][ca]; [Work order][wo]; [Docs refresh][doc]; [Synced plugins][sp]; [Git (#18)][gr]; [leader_reclaim][lr] | root `CLAUDE.md` | `docs/development.md` "Toolchain", "What each command runs", "Compose and tool overrides" | none; `make config-check` runs `scripts/check_scaffold.py` |

### Post-MVP phases

One row per phase of 06 "After the core MVP". The
Deferred items come from the [Deferred][def] list; licence and rights are
in 06 [Open decisions](06-mvp-scope.md#open-decisions), the code homes in 01
[Component boundaries](01-architecture.md#component-boundaries).

| Phase | Seam (area row) | Deferred items it would lift | Open decision |
|---|---|---|---|
| 1. Licensed data adapter and real data-quality checks | Market-data ingestion (`ingestion/market_data.py` is a file-only boundary); Storage; real checks extend [#6][a6] decision 4 | "Live feeds", "provider SDKs"; "Licensing and provider choices"; "Observability and cost guards" (data-quality counters); the as-of read adapters | Licence (06) and provider (05). **Decision needed**: the collector's module and process identity (01, Collector) |
| 2a. Stored results in the API and web | HTTP API; Web app; CLI, runs and result persistence (`infrastructure/results.py` is a write adapter only) | "real result APIs"; "The LLM watchlist grade column" | The read adapter goes in `swing.infrastructure` (`api/CLAUDE.md`); the HTTP result schema is open; the grade scale is **Decision needed** in 02; the [#8][b8] no-digit assertion changes with real results |
| 2b. Permitted text extraction | Untrusted text and claims (`ingestion/text.py` validates prepared claims) | "LLM calls", "social ingestion"; "the human-review queue"; extraction-quality measurement; the budget stop rule | Social-content rights (06) and the LLM provider (05). **Decision needed**: the extractor's module (01, Text extractor) |
| 3. Real-time observation without orders; closing defects | Stage 6, sessions and calendar; CLI, runs and result persistence | "Live feeds", "systemd/VPS deployment", "queue workers", "notifications"; live latency targets; "leased job locks"; off-host backup | **Decision needed**: the module that runs a live observer (01, Job scheduler); the worker and job table (05 "Job execution") have no Directory mapping row |
| 4. Team access after usage rights and cost | HTTP API; Web app | "multi-user access"; "Licensing and provider choices" | Licence and team budget (06). **Decision needed**: identity and authentication, which the design gives no home |

[tb]: ../current-decisions.md#type-boundary
[tc]: ../current-decisions.md#tool-choices-left-open-by-the-design
[dm]: ../current-decisions.md#directory-mapping
[li]: ../current-decisions.md#local-infrastructure-and-agent-tooling
[fd]: ../current-decisions.md#fixed-by-the-design
[def]: ../current-decisions.md#deferred
[ps]: ../architecture-decisions.md#presentation-skeleton-2026-09-07
[dec]: ../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08
[utc]: ../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08
[ci]: ../architecture-decisions.md#minimum-ci-2026-09-08
[cc]: ../architecture-decisions.md#claude-code-replaces-codex-2026-09-09
[en]: ../architecture-decisions.md#english-design-set-2026-09-09
[llm]: ../architecture-decisions.md#llm-watchlist-grade-2026-09-09
[core]: ../architecture-decisions.md#core-contracts-schema-migration-runner-and-the-swing-cli-2026-09-10
[fix]: ../architecture-decisions.md#synthetic-fixtures-and-file-only-ingestion-2026-09-10
[fun]: ../architecture-decisions.md#daily-funnel-and-base_reclaim_v1-2026-09-11
[r10]: ../architecture-decisions.md#daily-funnel-review-follow-up-2026-09-11-issue-10
[s4]: ../architecture-decisions.md#closed-bar-aggregation-the-reclaim-state-machine-and-original-replay-2026-09-13-issue-4
[r11]: ../architecture-decisions.md#review-follow-up-of-1-and-2-2026-09-13-issue-11
[r12]: ../architecture-decisions.md#stage-6-and-replay-review-follow-up-2026-09-13-issue-12
[d5]: ../architecture-decisions.md#demo-cli-run-persistence-and-reports-2026-09-13-issue-5
[pl]: ../architecture-decisions.md#plugin-skills-planning-with-files-ponytail-and-mattpocock-skills-2026-09-14
[ca]: ../architecture-decisions.md#context-audit-plugin-guard-hosted-runner-scope-and-six-plugins-disabled-2026-09-14
[wo]: ../architecture-decisions.md#work-order-plan-ids-milestones-and-blocked-by-links-2026-09-14
[a6]: ../architecture-decisions.md#offline-acceptance-suite-the-stage-6-session-guard-and-the-demo-timing-2026-09-14-issue-6
[c7]: ../architecture-decisions.md#session-calendar-nyse-v1-and-packaged-tzdata-2026-09-15-issue-7
[c13]: ../architecture-decisions.md#stage-6-completeness-instant-2026-09-15-issue-13
[b8]: ../architecture-decisions.md#browser-scenarios-2026-09-16-issue-8
[ik]: ../architecture-decisions.md#one-inputkind-vocabulary-2026-09-22-issue-14
[doc]: ../architecture-decisions.md#post-mvp-documentation-refresh-2026-09-24
[sp]: ../architecture-decisions.md#synced-plugins-disabled-2026-09-25
[gr]: ../architecture-decisions.md#git-allow-rules-2026-09-25-issue-18
[pf]: ../architecture-decisions.md#pre-feed-decision-round-the-sector-cut-two-comparison-edges-and-the-golden-master-re-pin-2026-09-30
[s19]: ../architecture-decisions.md#stage-1-sector-cut-unknown-2026-09-30-issue-19
[t20]: ../architecture-decisions.md#revision-tie-refused-and-the-membership-valid_to-pin-2026-09-30-issue-20
[lr]: ../architecture-decisions.md#fuats-setup-leader_reclaim-gates-zero-weight-context-and-stop-reference-levels-2026-10-07
[w28]: ../architecture-decisions.md#closed_intervals-takes-a-sessionwindow-only-test-only-aggregation-helpers-removed-2026-10-09-issue-28
[cx]: ../architecture-decisions.md#the-context-section-and-block-2026-10-13-issue-37
[rl]: ../architecture-decisions.md#the-reference-levels-beside-each-v2-event-2026-10-13-issue-38
[im]: ../architecture-decisions.md#the-dated-index-membership-and-the-universe-gate-2026-10-14-issue-40
[rv]: ../architecture-decisions.md#report-v3-2026-10-15-issue-41
