# Design index

The English design set for the swing-trade decision-support system. It was
translated and condensed on 2026-09-09 from the Turkish design document, which
stays in git history (`git show 7f767f1:swingtrade-system-design.md`). Each file
fits one agent read (at most 250 lines and 15,000 characters), opens with its
former section number and a "Read this for" line, and ends with the
clarifications the English edition added, so every addition can be reviewed.

Target flow: Python computes → PostgreSQL stores → FastAPI serves → React
displays. Implementation state is recorded in the
[architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md), never in these files; the order of issues is the
[work order](06-mvp-scope.md#work-order), and the phases after the MVP are in
06 [After the core MVP](06-mvp-scope.md#after-the-core-mvp).

Conventions: **Unverified**, **Decision needed** and **Assumption:** are kept
as markers; dates are ISO (`accessed 2026-09-07`); decimal points, not commas;
British spelling as in the ADR. Which source governs what (issue, design file,
ADR): root [CLAUDE.md](../../CLAUDE.md#read-first) "Read first".

## Files

| File | Contents |
|---|---|
| [01-architecture.md](01-architecture.md) | System proposal and scope assumptions, the two corrected strategy statements, data flow, component boundaries with their code homes, candidate snapshot and intraday hand-off, deterministic ranking, "why here" text, zero social weight and the LLM grade column, terminology |
| [02-data-model.md](02-data-model.md) | Store revisions and runs; the table vocabulary; bar logical key and the two hash families; the three kinds of time; run modes; point-in-time and price-basis rules; manifest fields |
| [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md) | Notation, initial universe, the six stages with thresholds, sector proxies and 13F, the frozen setup, the stage-6 reclaim state machine, sessions and bars, evaluation output, calibration and allowed metrics |
| [04-source-ingestion.md](04-source-ingestion.md) | Rights decision, the six-step text pipeline with what the code does per step, validity and intraday handling, untrusted text and prompt injection, retention and deletion, the deferred source catalogue and X/YouTube access limits |
| [05-technology-and-risks.md](05-technology-and-risks.md) | Technology choices with alternatives and switching conditions, provider and storage notes, the archive decision, the risk table with owners, post-MVP observability and recovery targets |
| [06-mvp-scope.md](06-mvp-scope.md) | Deliverable and fixed scope, the work order (plan IDs), target layout, the nine acceptance criteria, the CLI contract, the phases after the MVP, open decisions |

## Where the former sections went

| Turkish section (lines) | Now |
|---|---|
| Implementation status (1–23) | Dropped from 01 on 2026-09-13; per-decision state in the ADR |
| 1 System architecture (24–71) | 01 |
| 2 Data model (72–114) | 02 |
| 3 Funnel stages (115–157) | 03 |
| 4 Source ingestion (158–205) | 04 |
| 5 Technology choices (206–234) | 05 |
| 6 Cost estimate (235–263) | Dropped. The licence decision and the no-paid-service boundary are in 06, "Open decisions"; the price survey stays in git history |
| 7 Risks (264–293) | 05 |
| 8 Agent operations plan (294–437) | Dropped. Its durable agent rules and the independent-evidence rule are in the root [CLAUDE.md](../../CLAUDE.md), linked from 06; the six priority numeric checks (8.7) are in [tests/reference/README.md](../../tests/reference/README.md) |
| 9 Core MVP (438–545) | 06; the day-by-day table and week estimates are dropped, the ordering survives as the work order |

## Which files to read per area

Before changing code in an area, read its row, every column. The ADR column
lists the area's sections oldest to newest and a later section's "Replaced
sentences" win, so the column is the index of current decisions. Which
directory holds what: ADR [Directory mapping][dm]. Code paths without a
top-level directory are under `src/swing/`; tests are in `tests/reference/`.

| Area | Code | Design | ADR sections | Directory `CLAUDE.md` | README | Reference tests |
|---|---|---|---|---|---|---|
| Contracts, decimal-v1 and utc-v1 | `calculation/{types,contracts,numeric,timebase}.py`; `tests/typecheck/` | 02 "Bar identity and content hashes", "Three kinds of time"; 01 "Terminology" | [Type boundary][tb]; [decimal-v1][dec]; [utc-v1][utc]; [Core contracts][core]; [Stage-6/replay review (#12)][r12]; [InputKind (#14)][ik] | `calculation/CLAUDE.md` | `tests/reference/README.md` | test_decimal_v1_contract, test_utc_v1_contract, test_core_contracts, test_manifest_contract |
| Storage, settings and migrations | `infrastructure/{settings,database,migrations,schemas,archive}.py`; `migrations/`; `compose.yaml` | 02 "Decision", "Tables and record groups"; 05 "Technology choices" (Database, Historical files) | [Tool choices][tc]; [Local infrastructure][li]; [Core contracts][core]; [#2][fix]; [#1/#2 review (#11)][r11]; [#5][d5]; [#13][c13]; [Sector cut (#19)][s19] (0007) | none; root "Instruction files" | `migrations/README.md`; `docs/development.md` "Local database" | test_database_settings, test_migrations, test_core_storage, test_raw_archive |
| Market-data ingestion (file-only boundary) | `ingestion/{market_data,dataset}.py`; `schemas/dataset-manifest.schema.json` | 02 "Bar identity and content hashes", "Point-in-time rules", "Price bases"; 04 "Decision"; 05 "Technology choices" (Market-data provider) | [Synthetic fixtures][fix]; [#10][r10]; [#1/#2 review (#11)][r11]; [InputKind (#14)][ik] | `ingestion/CLAUDE.md` | `schemas/README.md`; `docs/development.md` "Loading the demo dataset" | test_bar_csv_grammar, test_fixture_ingestion, test_run_defaults |
| Untrusted text and claims | `ingestion/text.py`; `schemas/extraction.schema.json`; `fixtures/demo/text/` | 04 "Text pipeline (six steps)" to "Retention and deletion"; 02 "Tables and record groups" | [Type boundary][tb]; [LLM watchlist grade][llm]; [Synthetic fixtures][fix] | `ingestion/CLAUDE.md` | `schemas/README.md`; `fixtures/demo/README.md` "Files and price bases" | test_text_fixture |
| Synthetic demo dataset | `fixtures/demo/`; `scripts/generate_demo_fixtures.py` | 06 "Deliverable"; 03 "Initial universe" | [Synthetic fixtures][fix]; [#1/#2 review (#11)][r11] | none | `fixtures/demo/README.md` | test_demo_fixture_generator, test_demo_fixture_manifest, test_fixture_reference_examples |
| Daily funnel and versioned setups | `calculation/{features,funnel,reasons,series,setup}.py`; `infrastructure/setups.py`; `setups/`; `schemas/setup.schema.json` | 03 "Initial universe" to "The frozen setup", "Evaluation output and ranking"; 01 "Candidate snapshot and the intraday hand-off", "Deterministic ranking" | [decimal-v1][dec]; [Daily funnel][fun]; [Daily funnel review (#10)][r10]; [Demo CLI (#5)][d5] (setup version); [Pre-feed round][pf] (implemented by #19 and #20); [Sector cut (#19)][s19]; [Revision tie (#20)][t20] | `calculation/CLAUDE.md` | `setups/README.md` | test_daily_features, test_daily_funnel, test_daily_funnel_robustness, test_daily_funnel_boundaries, test_setup_definition, test_revision_selection |
| Stage 6, sessions and calendar | `calculation/{aggregation,reclaim,sessions,session_calendar}.py`; `infrastructure/calendars.py`; `calendars/`; `schemas/calendar.schema.json` | 03 "Stage 6: the 30-minute reclaim state machine", "Sessions and bars"; 02 "Tables and record groups" (`market_session`) | [utc-v1][utc]; [Aggregation (#4)][s4]; [Stage-6/replay review (#12)][r12]; [Acceptance (#6)][a6]; [Calendar (#7)][c7]; [Completeness (#13)][c13] | `calculation/CLAUDE.md` | `fixtures/demo/README.md` "Sessions", "Thirty-minute closes on 2026-08-28" | test_sessions, test_aggregation, test_reclaim, test_session_calendar_v1_contract |
| Replay and verify | `replay/{record,original,comparison}.py`; `calculation/result.py` | 02 "Run modes", "Point-in-time rules"; 06 "CLI contract" | [Aggregation (#4)][s4]; [Stage-6/replay review (#12)][r12]; [Demo CLI (#5)][d5]; [#6][a6]; [Calendar (#7)][c7]; [Completeness (#13)][c13]; [Pre-feed round][pf] (golden-master re-pin) | `replay/CLAUDE.md`; `calculation/CLAUDE.md` for `result.py` | `docs/development.md` "The demo, replay and verify" | test_replay |
| CLI, runs and result persistence | `cli.py`; `runs.py`; `infrastructure/{results,finality,provenance}.py` | 06 "Acceptance criteria", "CLI contract"; 02 "Tables and record groups" | [Core contracts][core]; [#2][fix]; [#11][r11]; [Demo CLI (#5)][d5]; [Acceptance (#6)][a6]; [Completeness (#13)][c13] | none; root `CLAUDE.md` | `docs/development.md` "The demo, replay and verify"; `migrations/README.md` | test_cli, test_cli_demo, test_results_persistence, test_provenance, test_mvp_acceptance |
| Reporting and artifacts | `reporting/` | 01 "why here" section; 03 "Evaluation output and ranking"; 04 "Untrusted text and prompt injection" | [Demo CLI (#5)][d5]; [Calendar (#7)][c7] (`report-v2`) | `reporting/CLAUDE.md` | `docs/development.md` "Artifact contract" | test_reporting, test_artifacts, test_preview |
| HTTP API | `api/{app,routes,schemas}.py` | 01 "Data flow", "Component boundaries" (API and UI) | [Fixed by the design][fd]; [Presentation skeleton][ps] | `api/CLAUDE.md` | `docs/development.md` "The API and the web app" | none; `web/tests/health.spec.ts` calls `/api/health` |
| Web app | `web/`; `web/playwright.config.ts` | 01 "Component boundaries" (API and UI), "Terminology" | [Presentation skeleton][ps]; [Browser scenarios (#8)][b8] | `web/CLAUDE.md` | `docs/development.md` "The API and the web app", "Browser tests" | none; `web/tests/health.spec.ts` |
| Agent tooling, docs, CI and checks | `CLAUDE.md`; `.claude/`; `scripts/check_scaffold.py`; `Makefile`; `.github/workflows/ci.yml`; `pyproject.toml` | this index (conventions) | [Local infrastructure][li]; [Deferred][def]; [Minimum CI][ci]; [Claude Code][cc]; [English design set][en]; [Plugin skills][pl]; [Context audit][ca]; [Work order][wo]; [Docs refresh][doc]; [Synced plugins][sp]; [Git (#18)][gr] | root `CLAUDE.md` | `docs/development.md` "Toolchain", "What each command runs", "Compose and tool overrides" | none; `make config-check` runs `scripts/check_scaffold.py` |

### Post-MVP phases

One row per phase of 06 "After the core MVP" (the second split in two). The
Deferred items come from the ADR [Deferred][def] list; licence and rights are
in 06 [Open decisions](06-mvp-scope.md#open-decisions), the code homes in 01
[Component boundaries](01-architecture.md#component-boundaries).

| Phase | Seam (area row) | Deferred items it would lift | Open decision |
|---|---|---|---|
| 1. Licensed data adapter and real data-quality checks | Market-data ingestion (`ingestion/market_data.py` is a file-only boundary); Storage; real checks extend [#6][a6] decision 4 | "Live feeds", "provider SDKs"; "Licensing and provider choices"; "Observability and cost guards" (data-quality counters); the as-of read adapters | Licence (06) and provider (05). **Decision needed**: the collector's module and process identity (01, Collector) |
| 2a. Stored results in the API and web | HTTP API; Web app; CLI, runs and result persistence (`infrastructure/results.py` is a write adapter only) | "real result APIs"; "The LLM watchlist grade column" | The read adapter goes in `swing.infrastructure` (`api/CLAUDE.md`); the HTTP result schema is open; the grade scale is **Decision needed** in 02; the [#8][b8] no-digit assertion changes with real results |
| 2b. Permitted text extraction | Untrusted text and claims (`ingestion/text.py` validates prepared claims) | "LLM calls", "social ingestion"; "the human-review queue"; extraction-quality measurement; the budget stop rule | Social-content rights (06) and the LLM provider (05). **Decision needed**: the extractor's module (01, Text extractor) |
| 3. Real-time observation without orders; closing defects | Stage 6, sessions and calendar; CLI, runs and result persistence | "Live feeds", "systemd/VPS deployment", "queue workers", "notifications"; live latency targets; "leased job locks"; off-host backup | **Decision needed**: the module that runs a live observer (01, Job scheduler); the worker and job table (05 "Job execution") have no Directory mapping row. Broker orders stay outside the product |
| 4. Team access after usage rights and cost | HTTP API; Web app | "multi-user access"; "Licensing and provider choices" | Licence and team budget (06). **Decision needed**: identity and authentication, which the design gives no home |

[tb]: ../architecture-decisions.md#type-boundary
[tc]: ../architecture-decisions.md#tool-choices-left-open-by-the-design
[dm]: ../architecture-decisions.md#directory-mapping
[li]: ../architecture-decisions.md#local-infrastructure-and-agent-tooling
[fd]: ../architecture-decisions.md#fixed-by-the-design
[def]: ../architecture-decisions.md#deferred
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
