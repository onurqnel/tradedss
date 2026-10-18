# Design index

The English design set for the swing-trade decision-support system. Files
01–06 were translated and condensed on 2026-09-09 from the Turkish design
document (`git show 7f767f1:swingtrade-system-design.md`); 07 is new. Each
file is short enough for one agent read, opens with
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
the current decisions. Which source governs what (issue, design file, current
decisions): root [CLAUDE.md](../../CLAUDE.md#read-first) "Read first".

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
Dropped: the implementation status (per-decision state is in the current
decisions), 6 Cost estimate (licence and budget in 06 "Open decisions") and 8
Agent operations plan (agent rules in the root [CLAUDE.md](../../CLAUDE.md),
the priority numeric checks of 8.7 in
[tests/reference/README.md](../../tests/reference/README.md)).

## Which files to read per area

Before changing code in an area, read its row, every column; the Decisions
column names the sections of the [current decisions](../current-decisions.md)
that rule the area, its own first. Which directory holds what: [Directory
mapping][dm]. Code paths without a top-level directory are under `src/swing/`;
tests are in `tests/reference/`.

| Area | Code | Design | Decisions | Directory `CLAUDE.md` | README | Reference tests |
|---|---|---|---|---|---|---|
| Contracts, decimal-v1 and utc-v1 | `calculation/{types,contracts,numeric,timebase}.py`; `tests/typecheck/` | 02 "Bar identity and content hashes", "Three kinds of time"; 01 "Terminology" | [Contracts][ct]; [Type boundary][tb] | `calculation/CLAUDE.md` | `tests/reference/README.md` | test_decimal_v1_contract, test_utc_v1_contract, test_core_contracts, test_manifest_contract |
| Storage, settings and migrations | `infrastructure/{settings,database,migrations,schemas,archive}.py`; `infrastructure/{evenings,supabase}.py` (the evening-set store and Supabase Storage, #59); `migrations/`; `compose.yaml` | 02 "Decision", "Tables and record groups"; 05 "Technology choices" (Database, Historical files) | [Storage][st]; [Tool choices][tc]; [Local infrastructure][li] | none; root "Instruction files" | `migrations/README.md`; `docs/development.md` "Local database", "The evening-set store and Supabase Storage" | test_database_settings, test_migrations, test_core_storage, test_raw_archive, test_schema_loader, test_evening_store |
| Market-data ingestion (file-only boundary) | `ingestion/{market_data,dataset,dataset_writer,alpaca}.py`; `scripts/fetch_alpaca.py`; `schemas/dataset-manifest.schema.json` | 02 "Bar identity and content hashes", "Point-in-time rules", "Price bases", "Provider notes"; 04 "Decision"; 05 "Technology choices" (Market-data provider); 07 "Market gate" (the fixture's market ids), "Universe" (the index membership) | [Ingestion][mi]; [Deferred][def] | `ingestion/CLAUDE.md` | `schemas/README.md`; `docs/development.md` "Loading the demo dataset", "Fetching real data" | test_bar_csv_grammar, test_dataset_writer, test_fixture_ingestion, test_run_defaults, test_alpaca_fetch |
| Untrusted text and claims | `ingestion/text.py`; `schemas/extraction.schema.json`; `fixtures/{demo,leader_reclaim}/text/` | 04 "Text pipeline (six steps)" to "Retention and deletion"; 02 "Tables and record groups" | [Untrusted text][ut]; [Type boundary][tb] | `ingestion/CLAUDE.md` | `schemas/README.md`; `fixtures/demo/README.md` "Files and price bases" | test_text_fixture |
| Synthetic demo dataset | `fixtures/{demo,leader_reclaim}/`; `scripts/generate_{demo,leader_reclaim}_fixtures.py` through `ingestion/dataset_writer.py` | 06 "Deliverable"; 03 "Initial universe"; 07 "Output and data contracts" | [Demo dataset][sd] | none | `fixtures/{demo,leader_reclaim}/README.md` | test_demo_fixture_generator, test_demo_fixture_manifest, test_fixture_reference_examples, test_leader_reclaim_fixture |
| Daily funnel and versioned setups | `calculation/{features,funnel,reasons,series,setup}.py`; `infrastructure/setups.py`; `setups/`; `schemas/setup.schema.json` | 03 "Initial universe" to "The frozen setup", "Evaluation output and ranking"; 01 "Candidate snapshot and the intraday hand-off", "Deterministic ranking"; 07 (`leader_reclaim`) | [Daily funnel][df]; [Contracts][ct] | `calculation/CLAUDE.md` | `setups/README.md` | test_daily_features, test_daily_funnel, test_daily_funnel_robustness, test_daily_funnel_boundaries, test_setup_definition, test_revision_selection, test_reclaim (the stage-5 low, #38), test_gate_funnel (#54) |
| Stage 6, sessions and calendar | `calculation/{aggregation,reclaim,sessions,session_calendar}.py`; `infrastructure/calendars.py`; `calendars/`; `schemas/calendar.schema.json` | 03 "Stage 6: the 30-minute reclaim state machine", "Sessions and bars"; 02 "Tables and record groups" (`market_session`); 07 "Stop reference levels" | [Stage 6][s6]; [Contracts][ct] | `calculation/CLAUDE.md` | `fixtures/demo/README.md` "Sessions", "Thirty-minute closes on 2026-08-28" | test_sessions, test_aggregation, test_reclaim, test_session_calendar_v1_contract, test_results_persistence |
| Replay and verify | `replay/{record,original,comparison}.py`; `calculation/result.py` | 02 "Run modes", "Point-in-time rules"; 06 "CLI contract" | [Replay][rp] | `replay/CLAUDE.md`; `calculation/CLAUDE.md` for `result.py` | `docs/development.md` "The demo, replay and verify" | test_replay, test_results_persistence |
| CLI, runs and result persistence | `cli.py`; `runs.py` and its `record_original_run` in `replay/original.py` (row above); `infrastructure/{results,finality,provenance}.py` | 06 "Acceptance criteria", "CLI contract"; 02 "Tables and record groups" | [CLI][cl]; [Storage][st] | none; root `CLAUDE.md` | `docs/development.md` "The demo, replay and verify"; `migrations/README.md` | test_cli, test_cli_demo, test_results_persistence, test_provenance, test_mvp_acceptance, test_run_defaults, test_replay |
| Reporting and artifacts | `reporting/` | 01 "why here" section; 03 "Evaluation output and ranking"; 04 "Untrusted text and prompt injection"; 07 "Market gate", "Context (zero weight)", "Stop reference levels" | [Reporting][ra] | `reporting/CLAUDE.md` | `docs/development.md` "Artifact contract" | test_reporting, test_artifacts, test_preview |
| HTTP API | `api/{app,routes,schemas}.py`; `infrastructure/evenings.py` (#52; the evening-set store since #59) | 01 "Data flow", "Component boundaries" (API and UI) | [HTTP API][ha]; [Fixed by the design][fd] | `api/CLAUDE.md` | `docs/development.md` "The API and the web app" | test_evenings_api, test_evening_store; `web/tests/*.spec.ts` call the routes |
| Web app | `web/`; `web/playwright.config.ts`; `scripts/make_evening_test_sets.py` | 01 "Component boundaries" (API and UI), "Terminology" | [Web app][wa] | `web/CLAUDE.md` | `docs/development.md` "The API and the web app", "Browser tests" | test_evenings_api (the labels); `web/tests/evenings.spec.ts`, `web/tests/rules.spec.ts`, `web/tests/landing.spec.ts` |
| Agent tooling, docs, CI and checks | `CLAUDE.md`; `.claude/`; `scripts/check_scaffold.py`; `Makefile`; `.github/workflows/ci.yml`; `pyproject.toml` | this index (conventions) | [Agent tooling][at]; [Local infrastructure][li]; [Deferred][def] | root `CLAUDE.md` | `docs/development.md` "Toolchain", "What each command runs", "Compose and tool overrides" | test_evenings_api for `make evening` and `make evenings` (#56); `make config-check` runs `scripts/check_scaffold.py` |

### Post-MVP phases

One row per phase of 06 "After the core MVP". The
Deferred items come from the [Deferred][def] list; licence and rights are
in 06 [Open decisions](06-mvp-scope.md#open-decisions), the code homes in 01
[Component boundaries](01-architecture.md#component-boundaries).

| Phase | Seam (area row) | Deferred items it would lift | Open decision |
|---|---|---|---|
| 1. Licensed data adapter and real data-quality checks | Market-data ingestion (`swing ingest` is a file-only boundary; the owner-run `ingestion/alpaca.py` writes datasets since #44); Storage; real checks extend [Data-quality failures][s6] | "Live feeds", "provider SDKs"; "Licensing and provider choices" (the licence); "Observability and cost guards" (corrected bars, latency, cost); the as-of read adapters | Licence (06): the owner's reading of Alpaca's and Cboe's terms. The provider (05) and the collector's module and process identity (01, Collector) were decided with #44 |
| 2a. Stored results in the API and web | HTTP API; Web app; CLI, runs and result persistence (`infrastructure/results.py` is a write adapter only) | "real result APIs" (#52 lifted the read-only evening routes over the artifact sets); "The LLM watchlist grade column" | A database read adapter goes in `swing.infrastructure` (`api/CLAUDE.md`); its HTTP result schema is open; the grade scale is **Decision needed** in 02 |
| 2b. Permitted text extraction | Untrusted text and claims (`ingestion/text.py` validates prepared claims) | "LLM calls", "social ingestion"; "the human-review queue"; extraction-quality measurement; the budget stop rule | Social-content rights (06) and the LLM provider (05). **Decision needed**: the extractor's module (01, Text extractor) |
| 3. Real-time observation without orders; closing defects | Stage 6, sessions and calendar; CLI, runs and result persistence | "Live feeds", "systemd/VPS deployment", "queue workers", "notifications"; live latency targets; "leased job locks"; off-host backup | **Decision needed**: the module that runs a live observer (01, Job scheduler); the worker and job table (05 "Job execution") have no Directory mapping row |
| 4. Team access after usage rights and cost | HTTP API; Web app | "multi-user access"; "Licensing and provider choices" | Licence and team budget (06). **Decision needed**: identity and authentication, which the design gives no home |

[tb]: ../current-decisions.md#type-boundary
[tc]: ../current-decisions.md#tool-choices-left-open-by-the-design
[dm]: ../current-decisions.md#directory-mapping
[li]: ../current-decisions.md#local-infrastructure-and-agent-tooling
[fd]: ../current-decisions.md#fixed-by-the-design
[def]: ../current-decisions.md#deferred
[ct]: ../current-decisions.md#contracts-decimal-v1-and-utc-v1
[st]: ../current-decisions.md#storage-settings-and-migrations
[mi]: ../current-decisions.md#market-data-ingestion-file-only-boundary
[ut]: ../current-decisions.md#untrusted-text-and-claims
[sd]: ../current-decisions.md#synthetic-demo-dataset
[df]: ../current-decisions.md#daily-funnel-and-versioned-setups
[s6]: ../current-decisions.md#stage-6-sessions-and-calendar
[rp]: ../current-decisions.md#replay-and-verify
[cl]: ../current-decisions.md#cli-runs-and-result-persistence
[ra]: ../current-decisions.md#reporting-and-artifacts
[ha]: ../current-decisions.md#http-api
[wa]: ../current-decisions.md#web-app
[at]: ../current-decisions.md#agent-tooling-docs-ci-and-checks
