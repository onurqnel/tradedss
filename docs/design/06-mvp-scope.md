# Core MVP scope and acceptance

*Formerly section 9 of the Turkish design document, plus the licence and budget
items of section 6 (git history `7f767f1:swingtrade-system-design.md`);
translated and condensed 2026-09-09. Target design, not implementation status —
see [current decisions](../current-decisions.md) and the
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
- Exactly one `base_reclaim_v1` in the core MVP (the main setup
  `leader_reclaim` arrives with M3, [07](07-leader-reclaim.md)); all six funnel
  stages in the same Python package, `src/swing/calculation/`. Stages 1–5 are
  daily (built in #3), stage 6 is the intraday 30-minute reclaim (#4).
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
never reused or renumbered (one move: M4-03 became M7-02 on 2026-10-18, and
M4-03 stays retired); the row order is the order, and the next issue is
the first open row. GitHub milestones hold the phases and GitHub's blocked-by
links the edges
([current decisions](../current-decisions.md#agent-tooling-docs-ci-and-checks)).
With no open row, the owner names the next issue
([current decisions](../current-decisions.md#agent-tooling-docs-ci-and-checks)),
and #16 was closed on 2026-10-10 without a D1–D6 decision
([record](https://github.com/onurqnel/swing-trade/blob/docs-archive-2026-10/docs/worklog/2026-10-10-issue-16-closed.md)).
The files to read per area are in the
[per-area table](README.md#which-files-to-read-per-area).

| ID | Issue | Status | Blocked by |
|---|---|---|---|
| M7-02 | [#51](https://github.com/onurqnel/swing-trade/issues/51) the evening scan unattended on Vercel | open | #59 |
| M7-03 | [#60](https://github.com/onurqnel/swing-trade/issues/60) the owner's and Fuat's login to the evening views on Vercel | open | #59, #51 |
| M6-01 | [#50](https://github.com/onurqnel/swing-trade/issues/50) forward returns of the evening watchlist | open | – |
| M2-24 | [#53](https://github.com/onurqnel/swing-trade/issues/53) the stage-6 finality derived from a snapshot in one place | open | – |
| M5-08 | [#58](https://github.com/onurqnel/swing-trade/issues/58) the funnel's Evren count without the type-excluded rows, and a never-reached cell's own word | open | – |

`M1` is the milestone "M1 Core MVP", `M2` "M2 Post-MVP cleanup", `M3`
"M3 leader_reclaim", `M4` "M4 Alpaca market data", `M5` "M5 Web UI", `M6`
"M6 Edge measurement", `M7` "M7 Cloud: Vercel and Supabase". The owner set the
row order on 2026-10-08: M3-01 and
M3-02 before the remaining M2 cleanup, which M3-03 to M3-07 build on; on
2026-10-15 the owner placed M2-19, M4-01 and M5-01, then M4-02 before M4-01 and
M2-21 to M2-23 last (M2-20 stays with the follow-up the #43 entry names); on
2026-10-16 the owner had M5-01 worked beside M4-02, so it closed first, M2-21
worked ahead of M4-01 while M4-01 waited on M4-02, and M2-22 worked beside
M4-01 in its own worktree, landing after it; the owner then placed M6-01 before
M2-23, so the edge measurement comes before the last refactor, and later that
day M5-02 and M4-03 before M6-01: the views first, then the unattended evening
scan whose runs the measurement needs. M2-23 was nevertheless worked first, in
its own worktree beside M4-01's close, on the owner's choice while M6-01's open
points waited, and closed on 2026-10-16, filing M2-24 (#48's deferred finality
helper) last; M5-02 closed on 2026-10-17, and the owner filed M5-03 (the funnel
chart) that day and placed it before M4-03; M5-03 closed the same day, and the
owner filed M5-05 (the market gate's per-leg verdicts) and placed it next, before
M4-03; M5-04 went to the daily-performance draft, which the owner cancelled
unfiled the same day, so it is never used; the owner then filed M5-06 (every
evening scan kept in History) and placed it next, before M5-05. M5-05 was
nevertheless worked in its own worktree beside M5-06, which the owner's other
session worked in the main checkout, and on the owner's choice of 2026-10-18
closed first, from the commit M5-06 was to land on; M5-06 landed on top of it
and closed the same day, so the unattended evening scan (M4-03) is the next
open row;
M5-05's review filed M5-07 (the market card on an evening with no universe
member) the same day and placed it last, for the owner to move; the owner then
filed M5-08 (the funnel's Evren count without the rows the universe excludes on
type, and a never-reached cell's own word) from the Stocks table change and it
was placed last as well. On the owner's `/work-issue 57` of the same day M5-07
was worked in its own worktree while other sessions worked in the main checkout
and on M5-08, and closed first, ahead of M4-03; M5-08 landed on top of it.
Later on 2026-10-18 the owner re-scoped M4-03 (#51) from a rented server to
Vercel and Supabase and moved it into the new milestone M7 as M7-02, in M4-03's
place. The two issues its architecture review filed sit beside it: M7-01 (#59,
the evening-set store) before it, M7-03 (#60, the owner's and Fuat's login)
after it. A throwaway spike comes first, and all three wait for the owner's
frontend work
([#51 decisions](https://github.com/onurqnel/swing-trade/issues/51#issuecomment-6253052510)).
On the owner's `/work-issue 59` of the same day M7-01 was nevertheless worked
first, ahead of the spike on the owner's choice in its round, in the main
checkout while another session worked the landing page there, and closed the
same day; the spike confirms the Storage behaviour it read from the server's
code.
Closed rows
keep one line, in order:
M1-01 #6, M1-02 #7, M1-03 #13, M1-04 #8, M2-01 #14, M2-02 #15,
M2-03 #18, M2-04 #17, M2-05 #19, M2-06 #20, M2-07 #22, M2-08 #23, M2-09 #24,
M2-10 #25, M2-11 #26, M2-12 #27, M3-01 #34, M3-02 #35, M2-13 #28, M2-14 #29,
M2-15 #30, M2-16 #31, M2-17 #32, M2-18 #33, M3-03 #36, M3-04 #37, M3-05 #38,
M3-06 #39, M3-07 #40, M3-08 #41, M3-09 #42, M2-19 #43, M5-01 #45, M4-02 #46,
M2-21 #47, M2-22 #48, M4-01 #44, M2-23 #49, M5-02 #52, M5-03 #54, M5-05 #55,
M5-06 #56, M5-07 #57, M7-01 #59 ([current decisions](../current-decisions.md#agent-tooling-docs-ci-and-checks)).
Before plan IDs, in order: #9, #1–#3, #10, #4, #11, #12, #5, all closed; the
[worklog](../worklog.md) is their history.

## Target layout

Every path the MVP layout named exists since 2026-09-16. The
responsibility-to-path map is the ADR
[Directory mapping](../current-decisions.md#directory-mapping); run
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
them, although criteria 2 and 6 rely on both. Per the current decisions, the
policy functions are wired at the input boundary:
[decimal-v1](../current-decisions.md#contracts-decimal-v1-and-utc-v1),
[utc-v1](../current-decisions.md#contracts-decimal-v1-and-utc-v1).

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
[ADR Deferred section](../current-decisions.md#deferred). The design also
defers vector search ([05 Notes](05-technology-and-risks.md#notes), the
vector-database bullet), MCP enablement (the MCP rule in the root
[CLAUDE.md](../../CLAUDE.md) and the ADR
[tooling section](../current-decisions.md#local-infrastructure-and-agent-tooling)),
13F data ([03](03-funnel-and-reclaim.md#sector-proxies-and-13f)) and automatic
X/YouTube content processing ([04](04-source-ingestion.md), "Sources and
platform access"). Nothing in this file authorises automation beyond the
[minimum CI](../current-decisions.md#agent-tooling-docs-ci-and-checks).

## Open decisions

- **Decision needed** — market-data usage licence and team budget. An
  individual contract limits developing the application for other users and
  commercial use, and the standard display / non-display distinction requires
  this calculation use to be clarified in writing. Being able to buy an API
  plan does not prove the planned usage rights are held. Alpaca's
  [terms](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf)
  allow personal, non-commercial use without redistribution and do not address
  storage or calculation; Cboe's terms are unread. Default (the owner's reading,
  2026-10-16, #44): a single-user pilot that downloads, stores and calculates on
  one machine for personal, non-commercial use. It shares nothing but the
  results shown to Fuat for personal, non-commercial use, a risk the owner
  accepted on 2026-10-16 (#52); no team rollout, redistribution or other
  display before written terms covering non-display calculation, archive and
  sharing rights.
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
