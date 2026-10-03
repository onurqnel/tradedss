# Core MVP scope and acceptance

*Formerly section 9 of the Turkish design document, plus the licence and budget
items of section 6 (git history `7f767f1:swingtrade-system-design.md`);
translated and condensed 2026-09-09. Target design, not implementation status —
see [architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md).*

Read this for: the deliverable, the fixed scope, the work order and the nine
acceptance criteria.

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
  package, `src/swing/calculation/`. Stages 1–5 are daily (built in #3), stage
  6 is the intraday 30-minute reclaim (#4).
- One original note and one prepared raw-claim example validated against
  `schemas/extraction.schema.json`; `extractor_type=fixture` is recorded in
  the extraction-run and manifest metadata, outside that strict payload, and
  is never presented as a real LLM run.
- PostgreSQL, a local raw file archive (`SWING_RAW_DIR`), a run manifest and
  HTML/JSON artifacts.

## Work order

Where an issue is more precise than the design, the English files adopt the
issue's precision and say so.

This table is the only copy of the order. A plan ID `M<milestone>-<seq>` is
never reused or renumbered; the row order is the order, and the next issue is
the first open row. GitHub milestones hold the phases and GitHub's blocked-by
links the edges
([ADR](../architecture-decisions.md#work-order-plan-ids-milestones-and-blocked-by-links-2026-09-14)).
With no open row, the owner names the next issue; #16 waits on the owner's
input ([ADR](../architecture-decisions.md#post-mvp-documentation-refresh-2026-09-24)).
The files to read per area are in the
[per-area table](README.md#which-files-to-read-per-area).

| ID | Issue | Status | Blocked by |
|---|---|---|---|
| M1-01 | [#6](https://github.com/onurqnel/swing-trade/issues/6) point-in-time replay and the offline acceptance suite | closed | – |
| M1-02 | [#7](https://github.com/onurqnel/swing-trade/issues/7) session calendar and time-zone data | closed | – |
| M1-03 | [#13](https://github.com/onurqnel/swing-trade/issues/13) stage-6 completeness from the calendar close | closed | #7 |
| M1-04 | [#8](https://github.com/onurqnel/swing-trade/issues/8) browser scenarios | closed | – |
| M2-01 | [#14](https://github.com/onurqnel/swing-trade/issues/14) one InputKind vocabulary | closed | – |
| M2-02 | [#15](https://github.com/onurqnel/swing-trade/issues/15) eight-decimal bound for thresholds and amounts | closed | – |
| M2-03 | [#18](https://github.com/onurqnel/swing-trade/issues/18) auto-allowed git rules: paths to `.env` and file writes | closed | – |
| M2-04 | [#17](https://github.com/onurqnel/swing-trade/issues/17) golden-master result hash in the database-free suite | closed | – |
| M2-05 | [#19](https://github.com/onurqnel/swing-trade/issues/19) stage-1 sector cut UNKNOWN when an UNKNOWN sector could outrank a passing one | closed | – |
| M2-06 | [#20](https://github.com/onurqnel/swing-trade/issues/20) a full tie of two bar revisions refused; a membership's `valid_to` edge pinned | closed | – |
| M2-07 | [#22](https://github.com/onurqnel/swing-trade/issues/22) funnel check orders and the per-stage value and missing order pinned | closed | – |
| M2-08 | [#23](https://github.com/onurqnel/swing-trade/issues/23) each setup rule reports its own thresholds | closed | – |
| M2-09 | [#24](https://github.com/onurqnel/swing-trade/issues/24) a bound funnel value recorder; both evaluation invariants in the builder | closed | #22, #23 |
| M2-10 | [#25](https://github.com/onurqnel/swing-trade/issues/25) a value-level leader rule sharing the three-way cut with `evaluate_sectors` | closed | #24 |
| M2-11 | [#26](https://github.com/onurqnel/swing-trade/issues/26) a value-level stage-5 verdict rule | closed | #22, #24 |
| M2-12 | [#27](https://github.com/onurqnel/swing-trade/issues/27) the stage-6 outcome triples declared once in `reclaim.py` | open | – |
| M2-13 | [#28](https://github.com/onurqnel/swing-trade/issues/28) `closed_intervals` narrowed to `SessionWindow`; the test-only `derive_*` producers deleted | open | – |
| M2-14 | [#29](https://github.com/onurqnel/swing-trade/issues/29) the loaded manifest passed into `ingest_dataset`; the note projection public | open | – |
| M2-15 | [#30](https://github.com/onurqnel/swing-trade/issues/30) the result attached to its run record before `persist_run` | open | – |
| M2-16 | [#31](https://github.com/onurqnel/swing-trade/issues/31) the run record started from its inputs in `replay/record.py` | open | #30 |
| M2-17 | [#32](https://github.com/onurqnel/swing-trade/issues/32) `RunContext` as a seam with a fixed test adapter | open | – |
| M2-18 | [#33](https://github.com/onurqnel/swing-trade/issues/33) schema-loader failures translated once in `load_schema_validator` | open | #29 |

`M1` is the milestone "M1 Core MVP", `M2` "M2 Post-MVP cleanup". Before plan
IDs, in order: #9, #1–#3, #10, #4, #11, #12, #5, all closed; the
[worklog](../worklog.md) is their history.

## Target layout

Every path the MVP layout named exists since 2026-09-16. The
responsibility-to-path map is the ADR
[Directory mapping](../architecture-decisions.md#directory-mapping); run
artifacts go under the ignored `artifacts/`.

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
them, although criteria 2 and 6 rely on both. Per the ADR, the policy functions
are wired at the input boundary:
[decimal-v1](../architecture-decisions.md#decimal-v1-decimal-context-and-quantize-policy-2026-09-08),
[utc-v1](../architecture-decisions.md#utc-v1-time-zone-policy-2026-09-08).

An acceptance run is judged on independent evidence together, as the root
[CLAUDE.md](../../CLAUDE.md) requires, and the reference cases are listed in
[tests/reference/README.md](../../tests/reference/README.md).

## CLI contract

The commands below are the MVP's `swing` contract.
[docs/development.md](../development.md) holds the walkthrough
(`make db-upgrade` and `make demo` run the first two lines; `make demo` adds
`--raw-dir`), the artifact contract and what `make test` runs.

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

Each phase's code seam, ADR sections, Deferred items and open decisions are in
the [post-MVP phases table](README.md#post-mvp-phases).

Deferred work is listed in the
[ADR Deferred section](../architecture-decisions.md#deferred). The design also
defers vector search ([05 Notes](05-technology-and-risks.md#notes), the
vector-database bullet), MCP enablement (the MCP rule in the root
[CLAUDE.md](../../CLAUDE.md) and the ADR
[tooling section](../architecture-decisions.md#local-infrastructure-and-agent-tooling)),
13F data ([03](03-funnel-and-reclaim.md#sector-proxies-and-13f)) and automatic
X/YouTube content processing ([04](04-source-ingestion.md), "Sources and
platform access"). Nothing in this file authorises automation beyond the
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

None of these decisions blocked the MVP work order: the MVP runs with no paid
service.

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
- `calendars/nyse-<version>.json` and `[project.scripts]` in the layout come
  from #7 and #1.
- Schedule estimates dropped; only the ordering of the work is kept.
- "Unverified" renders the Turkish marker per the glossary; "trust boundary"
  renders the check list's boundary term after `tests/typecheck/`.
