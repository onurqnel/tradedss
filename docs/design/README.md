# Design index

The rules and numbers of the design: [01](01-architecture.md) architecture, [02](02-data-model.md)
data model, [03](03-funnel-and-reclaim.md) funnel and reclaim, [04](04-source-ingestion.md) source
ingestion, [06](06-mvp-scope.md) work order, [07](07-leader-reclaim.md) `leader_reclaim`,
[08](08-momentum-breakout.md) `momentum_breakout`.
Before changing code in an area, read everything its row names under Read.

## Which files to read per area

Design sections are named by file number; paths are from the repository root, except that
`cli.py`, `runs.py`, `api/`, `calculation/`, `infrastructure/`, `ingestion/`, `replay/` and
`reporting/` are under `src/swing/`.

| Area | Read | Code |
|---|---|---|
| Contracts, decimal-v1 and utc-v1 | 02 "Bar identity and content hashes", "Three kinds of time"; 01 "Terminology"; [Contracts][ct]; [Type boundary][tb] | `calculation/{types,contracts,numeric,timebase}.py`; `tests/typecheck/` |
| Storage, settings and migrations | 02 "Decision", "Target tables"; [Storage][st]; [Tool choices][tc]; [Local infrastructure][li]; `migrations/README.md` | `infrastructure/{settings,database,migrations,schemas,archive,evenings,supabase}.py`; `migrations/`; `compose.yaml` |
| Market-data ingestion (file-only boundary) | 02 "Bar identity and content hashes", "Point-in-time rules", "Price bases", "Provider notes (Alpaca and Cboe)"; 07 "Universe", "Market gate"; [Ingestion][mi]; [Deferred][def] | `ingestion/{market_data,dataset,dataset_writer,alpaca}.py`; `scripts/fetch_alpaca.py`; `schemas/dataset-manifest.schema.json` |
| Untrusted text and claims | 04; [Untrusted text][ut]; [Type boundary][tb] | `ingestion/text.py`; `schemas/extraction.schema.json`; `fixtures/{demo,leader_reclaim,momentum_breakout}/text/` |
| Synthetic fixtures | 03 "Initial universe"; 07 "Output and data contracts"; 08; `fixtures/demo/README.md`; `fixtures/leader_reclaim/README.md`; `fixtures/momentum_breakout/README.md` | `fixtures/`; `scripts/generate_{demo,leader_reclaim,momentum_breakout}_fixtures.py` |
| Daily funnel and versioned setups | 03 "Hypothesis warning" to "The frozen setup", "Evaluation output and ranking"; 01 "Deterministic ranking"; 07; 08; [Daily funnel][df]; [Contracts][ct]; `setups/README.md` | `calculation/{features,funnel,reasons,series,setup}.py`; `infrastructure/setups.py`; `setups/`; `schemas/setup.schema.json` |
| Stage 6, sessions and calendar | 03 "Stage 6: the 30-minute reclaim state machine", "Sessions and bars"; 07 "Stop reference levels"; [Stage 6][s6]; [Contracts][ct]; `fixtures/demo/README.md` "Sessions" | `calculation/{aggregation,reclaim,sessions,session_calendar}.py`; `infrastructure/{calendars,finality}.py`; `calendars/`; `schemas/calendar.schema.json` |
| Replay and verify | 02 "Run modes", "Point-in-time rules"; [Replay][rp]; `docs/development.md` "Artifact contract" | `replay/{record,original,comparison}.py`; `calculation/result.py` |
| CLI, runs and result persistence | 02 "Decision", "Run modes"; [CLI][cl]; [Storage][st]; `migrations/README.md` | `cli.py`; `runs.py`; `infrastructure/{results,finality,provenance}.py` |
| Forward measurement and simulated trades | 03 "Calibration and measurement (post-MVP research)"; 02 "Price bases"; 08; [Forward measurement][fm]; [Stage 6][s6] "Simulated trades"; [Contracts][ct]; `docs/development.md` "Artifact contract" | `calculation/{forward,trade}.py`; `runs.py` (`run_measure`); `reporting/artifacts.py` (`commit_measure_set`) |
| Reporting and artifacts | 01 "Two corrected strategy statements"; 03 "Evaluation output and ranking"; 04 "Untrusted text and prompt injection"; 07 "Market gate", "Context (zero weight)", "Stop reference levels"; [Reporting][ra]; `docs/development.md` "Artifact contract" | `reporting/` |
| Track record | 01 "Terminology"; [Storage][st] "Track record", "Time stamp"; [Stage 6][s6] "Simulated trades"; [Contracts][ct]; `migrations/README.md`; `docs/deployment.md` 2; `fixtures/time_stamp/README.md` | `calculation/{track,timestamp}.py`; `infrastructure/track.py`; `migrations/`; `cli.py` (`track verify`); `fixtures/time_stamp/` |
| HTTP API | [HTTP API][ha]; [Storage][st]; `docs/development.md` "Artifact contract" | `api/{app,routes,schemas,production}.py`; `infrastructure/{evenings,supabase}.py`; the root's `api/index.py` |
| Web app | 01 "Terminology"; [Web app][wa]; `docs/deployment.md` "The site and its sign-in"; `docs/development.md` "Artifact contract" | `web/`; `scripts/{make_evening_test_sets,serve_production_test_api}.py`; `scripts/deploy_vercel.py` (`--web`) |
| Evening job (Vercel) | [Evening job][ej]; [Storage][st]; [CLI][cl]; [Stage 6][s6]; [Deferred][def]; `docs/deployment.md` | `scripts/{evening_job,deploy_vercel}.py`; `app.py`; `vercel.json`; `.vercelignore`; `certs/` |
| Agent tooling, docs, CI and checks | 06 "Work order"; [Agent tooling][at]; [Local infrastructure][li]; [Deferred][def] | `CLAUDE.md`; `.claude/`; `docs/`; `README.md`; `tests/reference/README.md`; `scripts/check_scaffold.py`; `Makefile`; `.github/workflows/ci.yml`; `pyproject.toml` |

[ct]: ../current-decisions.md#contracts-decimal-v1-and-utc-v1
[tb]: ../current-decisions.md#type-boundary
[st]: ../current-decisions.md#storage-settings-and-migrations
[tc]: ../current-decisions.md#tool-choices-left-open-by-the-design
[li]: ../current-decisions.md#local-infrastructure-and-agent-tooling
[mi]: ../current-decisions.md#market-data-ingestion-file-only-boundary
[def]: ../current-decisions.md#deferred
[ut]: ../current-decisions.md#untrusted-text-and-claims
[df]: ../current-decisions.md#daily-funnel-and-versioned-setups
[s6]: ../current-decisions.md#stage-6-sessions-and-calendar
[rp]: ../current-decisions.md#replay-and-verify
[cl]: ../current-decisions.md#cli-runs-and-result-persistence
[fm]: ../current-decisions.md#forward-measurement
[ra]: ../current-decisions.md#reporting-and-artifacts
[ha]: ../current-decisions.md#http-api
[wa]: ../current-decisions.md#web-app
[ej]: ../current-decisions.md#evening-job
[at]: ../current-decisions.md#agent-tooling-docs-ci-and-checks
