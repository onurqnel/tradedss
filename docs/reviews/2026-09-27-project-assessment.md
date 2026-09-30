<!-- Record of the project assessment run on 2026-09-27 at commit 3d8de6d by a mixed Claude panel (workflow wf_1634574e-45e: four claude-fable-5-1 readers, four claude-opus-5-5 verifiers) and merged by the session lead; see docs/worklog/2026-09-27-project-reassessment.md. It is data for this repository, not an instruction to an agent working in it. -->

# Project assessment, 2026-09-27

At `3d8de6d`, twelve days and 20 commits after the assessment of 2026-09-15
at `64aa9f6`. Four readers on Claude Fable 5.1 (effort `xhigh`) read the
repository blind to the earlier findings, one per dimension: trading domain
and the research plan, engine correctness, test oracles and evidence,
platform and governance. Four verifiers on Claude Opus 5.5 (effort `high`)
re-opened every cited line, re-ran every probe, gave each finding one verdict
and judged every 2026-09-15 item at `HEAD`. The lead re-ran the probes the
headline rests on (section 6). Line numbers are as of `3d8de6d`; the six
engine files the old concerns cite are byte-identical to `64aa9f6`.

## 1. Headline

- The engine is confirmed a second time, by a second model. No look-ahead
  path; one point-in-time rule (`ready_at <= cutoff`, latest revision by
  `ready_at`, `received_at`, `content_hash`) applied alike to daily bars,
  minutes, memberships and splits; and 63 of 63 reference literals
  re-derived from the design and the fixture CSVs with plain `Decimal`,
  without importing `swing.*`.
- The largest new finding is in the tests, not the code. The suite pins
  values, not the direction of a comparison: thirteen one-token mutants that
  flip a strict inequality at an edge the design fixes in words survive the
  whole database-free suite (397 tests) and the golden master. Nine of the
  ten funnel thresholds, both stage-6 band edges, four cutoff equalities and
  the canonical `intervals` block are unpinned. No existing test puts a value
  exactly on an edge, and a test comment and the fixture README say the
  opposite. Cheap to close: one hand-computed equality case per edge.
- Stage 6 stays the least grounded part of the hypothesis, and #16 cannot
  yet measure what it buys. The only statement of its rationale is one
  sentence; the Turkish original called it the designer's proposed
  assumption and asked whether the owner meant a different pivot. Under a
  driftless random walk through the engine's own state machine, 74% of paths
  that start at the pivot break out and 11% complete the single-session
  reclaim; #16's four benchmarks contain no plain-breakout entry.
- #16's data plan has holes that hold for any setup: no point-in-time
  sector-membership history, no share-unit rule for backfilled
  split-adjusted history, and a 6-month test period that can resolve an edge
  only above about 0.22 R per trade at one trade per session. Most of D2–D6
  is setup-independent by the issue's own partition, yet everything waits
  on one answer, and every issue closed since 2026-09-15 was hygiene.
- Four recorded engine decisions deserve one owner round before the first
  real bar: a minute with no trade is a missing minute; the universe gate
  and the history count turn a data gap into FAIL and move other stocks'
  denominators; an outcome reached before the completeness instant is final
  although a correction ready before the instant still flips it; an UNKNOWN
  sector never takes a slot, so the third selected sector's PASS can be
  undecidable. Each is decision-class, each is reproduced by a probe, and
  each changes canonical bytes, so they belong before #16's sub-issue (a).

## 2. Versus 2026-09-15

- The old headline, "reproducibility and process before the edge question",
  is half answered. The edge question now has a plan (#16, filed the same
  day), and the two concrete fixes the old run proposed are done: the
  golden-master hash is asserted without a database (#17, `a147e68`) and
  the `Bash(git diff *)` allow rule is gone (#18, `275268f`). The inversion
  persists in practice: #16 has 0 comments, takes no decision until an
  external answer arrives, and the five closes since then (#8, #14, #15,
  #18, #17) are hygiene.
- The old strengths all hold; S6 is stronger (`scripts/check_scaffold.py`
  now fails `make check` on a wildcard git allow rule). Of the old concerns,
  four are resolved (C3.3, C5.1, C5.2, C5.5), nine changed and the rest are
  still true at fresh lines (section 3).
- The blind readers re-found seven old items on their own (C1.3, C2a, C2c,
  C2d, C2g, C2h, C5.3, C5.6), which is stronger evidence than the first run
  gave, and found the boundary-test gap the first run did not.
- One of the seven claims the first verifiers corrected was mislabelled. The
  count 60 of 103 was right, but those commits *touch* `docs/*.md`; only 26
  of 103 change only `docs/*.md` (36 of 123 at `HEAD`). The correction list
  in the second-opinion prompt is restated accordingly.
- The first assessment used one model for author, readers and verifiers.
  This one used two, and the two agreed on every strength and every
  decision-not-defect verdict; section 9 says what that does and does not
  buy.

## 3. Status of the 2026-09-15 items at `3d8de6d`

Statuses are the verifiers' (dimension in the last column); `resolved`
names the commit or issue, `still true` gives a fresh `file:line`, `changed`
says how, `wrong` says why. The items themselves are in
[`2026-09-15-second-opinion-prompt.md`](2026-09-15-second-opinion-prompt.md).

| Item | Status | Evidence at `HEAD` | Verifier |
|---|---|---|---|
| S1 point-in-time in one place | still true | `series.py:59-66,96-97`, `funnel.py:836,1138`, `reclaim.py:198-199,394`, `sessions.py:62-65`; the `contracts.py` check moved to `:300-301` (`c0327f2`) | engine |
| S2 hand-computed expected values | still true | `test_daily_features.py:85,130,154` unchanged; 63 further literals re-derived (finding 1) | tests |
| S3 one code path for run and replay | still true | `runs.py:343-350` → `replay/original.py:263-287`; determinism, not correctness | engine |
| S4 evidence culture | still true | `docs/worklog/2026-09-26-issue-17-golden-master.md:15-46,87-95` (measured before code, control mutant, red then green) | tests |
| S5 hypothesis worded honestly | still true | `setups/base_reclaim_v1.json:5,8`; the wording moved to design `03:62-68` and `01:45-59`; `definition_hash` unchanged after `c0327f2` | domain |
| S6 secret handling proportionate | still true, stronger | `check_scaffold.py:37-51` guards the git rules (#18); `settings.json:56` `disableClaudeAiConnectors` (`bd803bb`) | platform |
| C1 edge question absent | changed | #16 exists (`c192ac6`) with benchmarks and verdicts, takes no decision; every close since is hygiene | domain |
| C1.1 no backtest work, no issue | changed | #16 is the open issue; still no backtest, expectancy or cost code; design `03:200-223` still post-MVP | domain |
| C1.2 no kill criterion | changed | #16 D5 proposes retire / keep / inconclusive; a proposal only, no ADR section, design 03 unchanged | domain |
| C1.3 stage 6 has no rationale | still true | design `03:110-112`, `04:115-122`; finding 2 | domain |
| C1.4 stage 6 untestable on history | changed | still no collector (`market_data.py:1-6`); #16 D2 names bought minute history as the route, so "cannot" was too absolute; a daily proxy cannot judge v1 (#16 D4, D5) | domain |
| C1.5 sample size never discussed | changed | #16 D5 requires a power calculation and a sizing rule; neither written; finding 4 quantifies it | domain |
| C1.6 rule file unapproved | still true | `setups/base_reclaim_v1.json:8-9`; #16 D6 conditions approval on survivorship data | domain |
| C2 fragile on a real feed | still true | no engine file that bears on a feed changed since `64aa9f6` | engine |
| C2a one missing minute, no bar | still true | `aggregation.py:50-55`, `reclaim.py:287-297`; ADR `:886-892`, `:1660-1668` | engine |
| C2b adjusted pivot vs raw minutes | still true | `funnel.py:903-920` vs `reclaim.py:70`; no raw == adjusted assertion; the "split after the next session is skipped" half is correct behaviour, not a gap | engine |
| C2c history needs all three bases | still true | `funnel.py:390-397`; ADR gap rule `:699-700`; design `02:108-115` | engine |
| C2d leader-cut denominator | still true | `funnel.py:249-254,600-601`; the ADR bullet "gap effect kept" (`:808-813`) states the general consequence, so decision-class | engine |
| C2e next session from coverage | still true | `replay/original.py:220-222`, `funnel.py:225,965-967`; ADR "Range" `:1599-1602` | engine |
| C2f stage-5 and stage-6 split rules | still true | `reclaim.py:391-399` vs `funnel.py:840-846`; ADR `:893-898` frames it as a division of responsibility | engine |
| C2g non-ok revision dropped first | still true | `series.py:61`; `market_data.py:301` still hard-codes OK; design `02:44` documents it with "Decision needed" | engine |
| C2h unary minus in sort keys | still true | `funnel.py:507,598,1022-1025`; reproduced (finding 15) | engine |
| C3 CI gap | changed | the hash half resolved by #17; CI still has no service (`ci.yml:9-31`) | tests |
| C3.1 hash only in postgres tests | changed | `test_replay.py:382-385` runs in CI; 103 of 829 tests are postgres-marked and 102 skip | tests |
| C3.2 Minimum CI is a recorded decision | still true | ADR `:327-342`, reaffirmed `:511-516` and in the #8 section | tests |
| C3.3 cheap fix: a DB-free hash test | resolved | #17, `a147e68`, `tests/reference/golden_master.py` | tests |
| C3.4 no coverage, no property tests | still true | `pyproject.toml:23-30` dev group has neither | tests |
| C4.1 review follow-up chain | changed | the chain ended: #14, #15 closed; #17 and #18 came from the assessment itself; only #16 open | platform |
| C4.2 one model family, no owner check | still true | no worklog since 2026-09-16 records an owner-computed check or another model family | platform |
| C4.3 rules mostly prose | still true | 26 of 38 root rules have no mechanism (finding 14); the `git apply --cached` re-split did not recur | platform |
| C4.4 docs-only commits, ADR without index | changed | 76 of 123 commits touch `docs/*.md`, 57 are `.md`-only; ADR 1,995 lines, 26 dated sections; no in-file index by owner decision (ADR "ADR shape", 2026-09-24) | platform |
| C4.5 evidence outside the repository | still true | six post-baseline worklogs cite `~/.claude/plans` (for example `2026-09-24-post-mvp-docs-refresh.md:5,7`) | platform |
| C4.6 coupled tests, stale README | changed | `test_mvp_acceptance.py:33-41` still imports `test_cli_demo` helpers; the README was rewritten (`59213f4`, `a147e68`) and is current | tests |
| C5.1 `Bash(git diff *)` | resolved | #18, `275268f`; residuals recorded in ADR "Git allow rules" | platform |
| C5.2 password in a traceback | resolved | fixed by #11 before the baseline; `pyproject.toml:49-51`, `database.py:56`, `test_database_settings.py:71` | platform |
| C5.3 write-only PostgreSQL, SQL CHECK duplication | still true | `market_session` and `feature_value` unwritten; `0005:31-116`, `0006:8-20`; the sync test still DB-only (finding 9) | platform |
| C5.4 #8 tests a page without data | changed | #8 landed (`8dd483c`) and its review found a defect; the page still shows no data (finding 13) | platform |
| C5.5 README claims a notification feature | resolved | `59213f4`, `README.md:6-8` | platform |
| C5.6 no entry, stop or target | still true | `reclaim.py:362`; design `03:220-223`; #16 D3 and D4 propose them, nothing decided | domain |
| X1 "owner always accepts" wrong | still holds | `2026-09-10-issue-9-settings-hygiene.md:5-7`; in #18 the owner also dropped its own first-round choice | platform |
| X2 `_quantum_of` outside the context | still holds | called at `funnel.py:876` inside `with numeric_localcontext()` at `:875` | engine |
| X3 six timestamp parsers | still holds | seven wrappers, all return `timebase.parse_instant_text` | engine |
| X4 "whole #6 suite skipped" overstated | still holds | `test_cli_demo.py` 19 of 26 postgres, `test_mvp_acceptance.py` 4 of 4; `test_replay` now carries the hash | tests |
| X5 "CI decision never revisited" wrong | still holds | ADR `:511-516` and the #8 section | tests |
| X6 "remove the web scaffold" mistimed | changed | #8 closed on 2026-09-17, so timing no longer settles it; an open owner question (finding 13) | platform |
| X7 60 of 103 commits change only `docs/*.md` | wrong label | 60 of 103 *touch* `docs/*.md`; 26 change only `docs/*.md`, 43 only `.md`; at `HEAD` 76, 36 and 57 of 123 (recounted by the verifier and by the lead) | platform |

## 4. Findings, ranked

Each finding carries the verifier's verdict, whether it is new, known (an
old item) or both, and how it was shown: a probe (a scratch script whose
output is quoted) or reading. Reader ids `D<dim>-<n>` are kept for the
journal.

1. **The direction of a comparison is unpinned at every edge the design
   fixes in words** (D3-2, D3-3, D3-4, D3-5 and the tests verifier's own
   extension; confirmed; new; importance 4). Flipping strict to inclusive,
   or back, survives the 397-test database-free suite (`-m "not postgres"`
   over 17 files) and the golden master for: RS20 > 0 (`funnel.py:476`),
   breadth ≥ 0.55 (`:478`), raw close ≥ 5 (`:374`), median dollar volume
   ≥ 20m (`:387`), width ≤ 0.12 (`:710`), ATR5/ATR20 ≤ 0.75 (`:725`),
   volume ratio ≤ 0.8 (`:744`), accumulation ≥ 0.55 (`:787`), pivot
   distance ≤ 0.03 (`:937`); ABOVE → LOST at exactly `P − ε` and LOST →
   RECLAIMED at exactly `P + ε` (`reclaim.py:364-369`, design
   `03:137-139` "strict inequalities"); `interval.end <= cutoff`
   (`sessions.py:62-65`), `close_at <= cutoff` (`series.py:35-42`), the
   stage-6 split window (`reclaim.py:396`) and `m.known_at <= as_of`
   (`funnel.py:1138`); and swapping `expected` and `available` in the
   canonical `intervals` block (`result.py:92-95`), because every document
   the suite renders has 13 of 13. Only `history_sessions` dies, and only
   to an unrelated rounding test. The three edges with a dedicated hand
   test (the leader cut, `WAIT_ABOVE` at `P + ε`, the invalidation
   boundary) kill their control mutants within seconds, which shows the
   method works where it is applied. The fixture's "exactly `P + ε`" and
   "exactly `P − ε`" bars (`fixtures/demo/README.md:176-177`) decide
   nothing: 100.17 arrives while already ABOVE and 99.83 while already
   LOST, and the comment at `tests/reference/test_reclaim.py:207`
   ("equality at P +- epsilon changes nothing") claims more than the test
   checks. Probe: `probes/d3/mutants_funnel.py`, `probes/d3v/wide.py`,
   re-run by the lead (section 6).
2. **Stage 6 has no rationale, and the null rate of its trigger is high**
   (D1-2, D1-3; confirmed and overstated; both: C1.3 plus new evidence;
   importance 4). The only statement is design `03:110-112`; the Turkish
   original (`git show 7f767f1:swingtrade-system-design.md`, lines 136 and
   148) calls it the designer's proposed assumption and asks whether the
   owner meant a 30-minute swing high; the source catalogue marks the
   30-minute reclaim "not confirmed" (`04:115-122`). The rule needs the
   whole above → lost → reclaim inside one session's 13 bars, so it
   discards the breakout that holds and any multi-day shakeout. Through
   `reclaim._transition` under a driftless random walk (200,000 paths, 13
   bars, `ε = 0.1 × ATR20 ≈ 0.58` bar-sigma): starting at the pivot, 74.4%
   of paths break out and 10.7% complete the reclaim; 1.5% below the pivot,
   36.0% and 3.0%; 3% below, 12.9% and 0.6%. The verifier's caveat holds:
   an order of magnitude, not a base rate (no drift, uniform intraday
   volatility, no overnight gap; the ATR-contraction gate puts `ε` nearer
   0.77 bar-sigma). Design `03:219` lists "examine the neutral band and
   false triggers" as a calibration item, and #16 pre-registers exit
   variants only, so nothing in the plan tests the band. Probe:
   `probes/dim1/reclaim_null_rate.py`, re-run by the lead.
3. **#16 cannot answer what the reclaim buys over a plain breakout** (D1-5;
   confirmed; new; importance 4). Benchmarks (i)–(iv) are random,
   momentum-only, whole-stage ablation at a fixed time, and index. None
   enters on the first close above `P + ε`, which the engine observes
   (`reclaim.py:364-365`) and design `03:140-141` makes a non-event. Under
   the null the breakout population is 7–21 times the reclaim population,
   so the incremental value of the reclaim is exactly the untested
   comparison. A fifth pre-registered benchmark, first breakout close with
   the same exits and costs, reuses the frozen setup and D4's entry rule.
   Checked by reading (#16 D5 lines 129–133).
4. **#16's data plan omits what stages 1–2 need at every historical
   cutoff** (D1-6 and the domain verifier's share-unit item; confirmed;
   new, C2b in part; importance 4). (a) Point-in-time sector membership:
   `funnel.py:1133-1142` resolves a sector by `known_at`, `valid_from` and
   `valid_to` at the cutoff, design `03:55,63-64` calls ranking the past
   with today's membership survivorship bias, and #16 says "sector" only
   for the proxies and benchmark (iv), never "membership" (verified by
   `grep` over the issue body). The contract and the file parser exist
   (`market_data.py:162`); the historical data does not. (b) A share-unit
   rule: the engine expects the split-adjusted series "in the cutoff day's
   share unit" (`funnel.py:809`, design `02:110`) and checks only splits
   with `known_at <= cutoff` (`:836`), so a vendor history adjusted to
   today's unit passes stage 5 silently for any stock that split after a
   historical cutoff, and stage 6 then compares a pivot in the later unit
   against raw minutes (`reclaim.py:70`). Stages 1–4 are ratio-based and
   unaffected; the error is confined to the absolute levels the research
   needs, and D4's "levels adjusted, fills raw" stops inherit it. #16 D2
   asks only for "all three price bases". Checked by reading.
5. **A 6-month test period will not hold the trade count a modest edge
   needs** (D1-7; confirmed; both: C1.5 plus new evidence; importance 4).
   One-sided α 0.05, power 0.80: a mean of +0.10 R at σ 1 R needs 618
   trades, +0.20 R needs 155; 126 test sessions at one trade per session
   resolve only δ ≥ 0.22 R, and clustered entries (design effect 2.2 at
   five trades per session, ρ 0.3) push the need higher. #16 D5 already
   demands a sizing rule with a pre-written upper bound; the point is that
   the bound will bind, so the acceptable maximum test length, and with it
   the data span to buy, is a decision that precedes D2. Probe:
   `probes/dim1/power.py`, re-run and hand-checked by the lead.
6. **#16 freezes decisions it declares setup-independent** (domain
   verifier; new; importance 4). Line 23 takes no decision until the
   pending input arrives; line 25 says the binding rules, D2–D6, the
   simulation, the report and the protocol apply to any setup version. The
   data, protocol and survivorship decisions (D2 source, licence and span;
   D5's power rule and split; D6) could therefore proceed. Twelve days on
   the issue has 0 comments and no fallback date, and the five closes since
   (`8dd483c`, `076e025`, `c0327f2`, `275268f`, `a147e68`) are hygiene.
   Checked by reading.
7. **A stage-6 outcome reached before the completeness instant is final
   yet a correction ready before the instant still flips it** (D2-7 and the
   engine verifier's extension; decision-not-defect; new; importance 3).
   `reclaim.py:198-199` reads inputs at `min(cutoff, complete_at)`, `:254`
   gates only the hole rule on completeness, `:334-355` end the walk in
   RECLAIMED or EXPIRED whether complete or not, and `finality.py:24-29`
   marks both final unconditionally. With a correction ready 15 s before
   the instant, EXPIRED at 16:00:30Z becomes RECLAIMED at 16:00:50Z and the
   reverse, both `final=True`. The ADR (`:1704-1708`) records the case but
   says the fixture "cannot produce" it because its bars are ready 60 s
   after their end; the verifier's probe shows that with exactly that
   timing an intraday RECLAIMED at 15:10Z is final and a correction of an
   earlier interval turns it into `above/unknown/interval_pending` at
   15:20Z, while the stored `reclaim_observed` event (keyed without the
   run) survives. The caveat is too narrow; only the fixture's run cutoff
   (20:05Z, past the instant) avoids it. Probes:
   `probes/D2/pre_instant_final_flips.py`,
   `probes/D2/verify_intraday_reclaimed_flips.py`, re-run by the lead.
8. **An UNKNOWN sector never consumes a slot, so the third selected
   sector's PASS can be undecidable** (D2-5; decision-not-defect; new;
   importance 3). `funnel.py:505-527` ranks PASS sectors only and caps at
   three; the leader cut in the same file (`:596-648`) treats the analogous
   case as `leader_cut_unknown`. ADR "Sector selection" (`:725-730`)
   records "an unknown component never qualifies and never consumes a
   slot", and `test_daily_funnel.py:637` pins it. The fixture has two
   proxies, so the cap is never reached; with eleven real sectors it is
   reached whenever one proxy bar or one member's SMA50 window is missing.
   Probe: `probes/D2/sector_cap_unknown.py` (S-C is PASS rank 3 while S-U
   is UNKNOWN; FAIL `sector_beyond_cap` once S-U is known at 0.80), re-run
   by the lead.
9. **The SQL vocabularies that mirror the engine are guarded only under a
   database** (D4-2; confirmed; both: C5.3 sharpened; importance 3).
   Seventeen hand-listed CHECK vocabularies (`0001_core.sql`, `0002`,
   `0005_run_results.sql:31-116`, `0006:8-20`) mirror the code enums and
   `finality.py`; all are equal today (35 `ReasonCode` members, 6 final
   pairs). The only guard,
   `test_results_persistence.py:285-310`, is `@pytest.mark.postgres` and
   skips without `POSTGRES_*`, so a `ReasonCode` added without a migration
   passes `make check` and CI and fails at the first `persist_run` that
   emits it. 87 of 504 test functions are gated. Probe:
   `probes/d4/sql_vocab_vs_enum.py` and the node id (`1 skipped`), re-run
   by the lead.
10. **Three data-gap decisions turn missing data into FAIL and move other
    stocks' numbers** (D2-6, D1-9 and the engine verifier's extension;
    decision-not-defect; known: C2a, C2c, C2d; importance 3). Only
    universe-PASS stocks are members (`funnel.py:249-254`); the history
    count needs a bar on all three bases (`:390-397`), so a gap below
    `min_history_sessions` is FAIL `universe_history_short`; a minute with
    no trade is a missing minute (`aggregation.py:50-55`), INVALID
    `interval_missing` from the instant (`reclaim.py:287-297`). New
    sharpening: the tolerance is set by the dataset's length, not by a
    rule. On the fixture, 60 removed sessions of 260 keep universe PASS and
    61 give FAIL (breadth 8/9 → 7/8); a provider window of exactly 200
    sessions turns one missing bar on any basis into FAIL. All recorded
    (ADR gap rule `:694-700`, "gap effect kept" `:808-813`, aggregation
    `:866-872`, #13 `:1661-1669`); design `03:192-195` says a data
    shortage must not look like a rule failure. Probe:
    `probes/D2/history_gap_becomes_fail.py`, re-run by the lead.
11. **The golden master has no re-pin protocol** (D3-6; confirmed;
    neutral; new; importance 3). `golden_master.py` and `test_replay.py`
    say honestly that the hash is a regression pin; the literal has never
    changed since `224eeb3`. When `canonical-output-v1` legitimately
    changes, the only source of the new literal is the engine, and no
    document says the owner reviews a `compare_documents` diff before
    accepting it. `CLAUDE.md:86` covers independent values only.
12. **No costed cheaper path to a stage-6 test** (D1-8; overstated in its
    size, the gap holds; new; importance 3). The engine builds 30-minute
    bars from complete minute runs only (`aggregation.py:47-57`) and pins
    the timeframe and RAW basis (`reclaim.py:68-71`); provider 30-minute
    bars cannot feed it without a D2-recorded exception. The reader's
    "full-universe 4.8-year minute backfill" is too large: one v1 test
    needs minutes only for the next session of each frozen watchlist row
    (at most 20 per session, the same rows for every exit variant); the
    warm-up needs daily bars only. That a daily-only budget yields no
    verdict on v1 is #16's own statement (D4, D5), not a gap.
13. **Platform: a write-only ledger, a second toolchain for a placeholder,
    an ADR navigable through another file, and a record growing faster
    than the code** (D4-4, D4-5, D4-7, D4-8; decision-not-defect or
    overstated; known: C4.4, C5.3, C5.4, X6; importance 2–3). 22 tables,
    two never written, ten `SELECT`s in `src/` that all serve idempotency
    or identity, no reader in reporting, replay or the API (recorded:
    Deferred, decision 8 of #5). 2,630 lines of reporting against a
    48-line API and a web app rendering eight "no data" strings, with 76
    npm packages and Node in every CI run (recorded: presentation
    skeleton, #8; `health.spec.ts` also tests timing and retry, and its
    review found a defect). ADR 1,995 lines, 32 sections, no in-file index
    by decision (2026-09-24); nine sections are about the harness. Since
    2026-09-15: 6 of 20 commits touch code, docs +3,257 lines against src
    +126, tests +367, web +139; the ratio is 5× on all code and 26× on
    `src/` alone, and most of it is one docs-only refresh. Probes:
    `probes/d4/adr_shape.py`, `probes/d4/commit_mix.py` (verifier
    re-run). Small defects in the same area: `web/index.html:2`
    `lang="tr"`; `docs/development.md:247` (Swagger CDN) against
    `web/CLAUDE.md:15`, a weak conflict since Swagger is FastAPI's.
14. **26 of the 38 root `CLAUDE.md` rules have no enforcing mechanism**
    (D4-9; overstated as a count, fair as a picture; known: C4.3;
    importance 3). Mechanised: the type boundary (strict mypy on
    `tests/typecheck/`), DTZ and the time contracts, secrets and settings
    (permission denies, `--tb=short`, `test_database_settings.py`), the
    setup schema (`check_scaffold.py`), `.planning` ignored. Prose only:
    the working protocol, scope and evidence rules. One recorded slip:
    `0c0a7ad` changed a `test_cli.py` pin together with migration 0006.
    The reader's import-purity mechanism for layer separation is
    overstated: only `test_reporting.py:977-982` checks swing-internal
    imports; the others check network and process modules.
15. **Two contract gaps, both known and reproduced** (D2-8, D2-9;
    confirmed; known: C2h, C2g; importance 2). Three sort keys negate
    Decimals under the caller's context (`funnel.py:507,598,1022-1025`);
    at global precision 3 the ranking and the sector selection change
    (`copy_negate()` or a wrapped sort fixes it). `series.py:61` drops a
    rejected newest revision and evaluates the older ok one instead of
    UNKNOWN; unreachable while `market_data.py:301` writes OK, documented
    at design `02:44` with "Decision needed". Probes:
    `probes/D2/unary_minus_context.py`,
    `probes/D2/latest_rejected_reverts.py` (verifier re-run).
16. **Harness and hygiene items** (platform verifier; new; importance
    2–3). The `.env` block on git path arguments rests on undocumented
    Claude Code 2.1.266 behaviour (ADR "Git allow rules", accepted (a));
    the only re-check is a manual `claude -p` probe. No dependency-advisory
    signal at all: `npm ci --no-audit`, no `pip-audit`, Dependabot
    deferred; `uv.lock` last changed 2026-09-15. CI runs after the push,
    not as a gate: 123 commits on `main`, 0 merges, no recorded branch
    protection.
17. **Smaller items** (new unless marked). `README.md:37` omits the
    positive-RS20 gate that `setups/base_reclaim_v1.json:28` and design
    `03:55` impose (D1-1). The pivot-distance denominator `(P − C) / P`
    (`funnel.py:933`) is named nowhere in the ADR or the design; the test
    literal 0.00400000 and the engine share the natural reading (D3-8).
    Benchmark (ii) and D4's entry rule are v1-shaped although #16 lists
    D2–D6 as setup-independent (D1-10). The stage-6 session guard scans
    each instrument's minutes over the whole dataset, unmeasured at a year
    of minutes (D2-10, corrected). `splits_checked` counts every in-window
    split, the unresolved ones included, against the ADR's "verified ones"
    (D2-11, overstated: no numeric consequence).

Strengths the panel confirmed, beyond the six old ones: the 63-literal
re-derivation (D3-1, importance 5); UNKNOWN cannot be dropped by
construction (`funnel.py:1198-1201`, `reclaim.py:458-459`, D2-4);
`decimal-v1` and `utc-v1` enforced at the boundary, no `float(`, no
context mutation, no naive time in `src/` (D2-2); one construction site
for `ComputedNumericResult` and `raw_value_text` never parsed (D2-3);
provenance enforced by construction, one idempotency policy per addressing
scheme (D4-1, corrected from "per table"); flakiness low by construction
(D3-9); the fixture's closed-form series and two-sided leakage checks
(D3-10); #16's protocol disciplined and setup-independent (D1-11); stages
1–5 coherent with every number agreeing across the setup file, design 03,
the README and the code (D1-1).

## 5. Refuted and corrected claims of this run

- "The session guard is O(minutes × rows)" (D2-10): wrong. `_evaluate_row`
  selects the row's own instrument minutes (`reclaim.py:201-203`), so it is
  O(total minutes) plus O(rows × sessions).
- "The tight stop is hidden" (D1-4): overstated. `interval_bars_from_minutes`
  yields `DerivedBar` with `low`, so "lowest low known at entry" is a
  derivation, not a data loss. The wide frozen boundary itself is old C5.6.
- "A full-universe 4.8-year minute backfill" (D1-8): overstated, see
  finding 12.
- "Every table has one policy that refuses a differing re-delivery" (D4-1):
  overstated. `ingestion_attempt` is append-only; `claim` and
  `dataset_manifest` are content-addressed `ON CONFLICT DO NOTHING`; the
  ADR says one policy per addressing scheme.
- "The browser tests' main assertion is that no digit appears" (D4-5):
  overstated; they also test status transitions, the 5 s timeout window and
  retry recovery.
- "Four CI additions of one line each" (D4-6): `git diff --check` is
  vacuous on a clean checkout and needs a range; `compose-check` brings
  Docker into CI; `python-install` is `uv sync --frozen` without
  `--offline`.
- "Record grows ten times faster than product" (D4-8): 5× to 26× depending
  on the denominator, concentrated in one refresh.
- "103 tests skip in CI" (D3-7): 102; one postgres-marked test in
  `test_core_storage.py` passes without a database. The skip condition is
  missing `POSTGRES_*`; `SWING_REQUIRE_DATABASE=1` turns the skip into a
  failure.
- "`ε` is narrower than one bar's noise for any stock" (D1-3): overstated,
  see finding 2.
- Citation slips: `database.py:578` is `:571`; the #17 worklog line for
  the CI count is `:80-81`, not `:336`; `funnel.py:880` is `:879`; the
  "80 tests" of D3-3 span four files, `test_reclaim.py` alone has 52. The
  `sql_vocab_vs_enum.py` line "guard takes a database fixture: False" is a
  probe bug (a multi-line signature); the claim it serves is right.

## 6. The lead's own checks

Every probe below was re-run by the lead from the repository root with
`timeout … uv run --frozen --offline python <script>` and reproduced the
panel's output; the exit codes are in the worklog entry.

| Finding | How checked | Result |
|---|---|---|
| 1 boundary mutants | probe: `mutants_funnel.py` (control + F1–F7, S1); `wide.py F1 R1 R3 X1 D1` over 397 tests | control KILLED by 9 tests including the golden master; F1–F7, S1 SURVIVED (42 and 94 tests); F1, R1, R3, X1, D1 SURVIVED `397 passed, 23 deselected` |
| 2 stage-6 null rate | probe: `reclaim_null_rate.py` | 0.744 / 0.107 / 0.143 at the pivot; 0.360 / 0.030 at 1.5%; 0.129 / 0.006 at 3% |
| 3 no breakout benchmark | reading: #16 D5 (i)–(iv), `reclaim.py:364-365`, design `03:140-141` | no entry on `WAIT_ABOVE → ABOVE` |
| 4 membership and share unit | reading: `funnel.py:807-843,1133-1142`, design `02:110`, `reclaim.py:70`; `grep -i 'membership\|sector'` over the #16 body | "sector" at lines 73 and 117 only, "membership" absent |
| 5 power | probe: `power.py`; hand check with `statistics.NormalDist` | z 2.486; n 618 (0.10 R), 155 (0.20 R); δ at n = 126 is 0.222 R |
| 6 the freeze | reading: #16 lines 17–27; `gh issue view 16` comments 0; `git log 64aa9f6..HEAD` | as stated |
| 7 finality flip | probes: `pre_instant_final_flips.py`, `verify_intraday_reclaimed_flips.py` | A and B flip with `final=True`; 15:10Z RECLAIMED `final=True` → 15:20Z `above/unknown/interval_pending final=False` |
| 8 sector cap | probe: `sector_cap_unknown.py` | S-C PASS rank 3 with S-U UNKNOWN; FAIL `sector_beyond_cap` at S-U 0.80 |
| 9 SQL vocabulary guard | probe: `sql_vocab_vs_enum.py`; the node id without `POSTGRES_*` | 35 = 35, 17 vocabularies, 6 pairs; `1 skipped` |
| 10 history gap | probe: `history_gap_becomes_fail.py` | 60 removed: PASS, breadth 8/9; 61 removed: FAIL `universe_history_short`, breadth 7/8 |
| X7 recount | own script over `git log --name-only` | 60 / 43 / 26 of 103; 76 / 57 / 36 of 123 |

Not re-run by the lead, verifier re-run only: findings 11–17 (`adr_shape`,
`commit_mix`, `unary_minus_context`, `latest_rejected_reverts`,
`rederive_expected`, `golden_master_facts`). Reading only: the six old
strengths and the corrected claims X1–X6.

## 7. Issue #16 while its input is pending

Can proceed without a D1–D6 decision, because #16 itself calls these parts
setup-independent (lines 24–27) and an agent can prepare them as text for
the owner without editing the issue:

- A data-requirements sheet for D2 that any setup needs: three price bases
  with an explicit share-unit rule for backfilled adjusted history (finding
  4b); dated sector-membership and identifier history (4a); the calendar
  span; which minute rows one stage-6 test needs (finding 12); the
  simulated readiness rule.
- The written power calculation D5 requires, with the sizing bound and the
  span it implies (finding 5), and the fifth benchmark (finding 3) as a
  proposal.
- The survivorship inventory for D6: what the engine lacks today
  (`types.py:93-99` has no listing or delisting dates; `universe_snapshot`
  deferred).
- The owner round on the four engine decisions (findings 7, 8, 10), which
  precede sub-issue (a) whatever the setup.

Needs the owner: D1 (reversing "exit rules out of scope"), D3 (variants are
setup-specific), D4 (entry and fills are trigger-shaped), D6 (limitation or
requirement), the data purchase and licence, and the question finding 2
raises, whether the single-session reclaim is the entry the owner means at
all. That question is worth settling before minute data is bought for it.

## 8. Three next work items

1. **Pin the edges: one hand-computed equality case per threshold and
   cutoff, and the SQL-vocabulary pin without a database** (findings 1, 9;
   tests only; no ADR trigger). For: the largest new finding, the design
   fixes every direction in words, the suite already owns the pattern and
   the harness kills a control in four seconds; about fifteen tests plus a
   thirty-line CHECK-list parser; it also corrects the test comment and the
   fixture README that overclaim. Against: it pins documented behaviour,
   there is no known wrong result, and it moves nothing on the edge
   question; a test-only issue after a docs-only fortnight.
2. **Take the setup-independent #16 preparation to the owner** (findings
   3–6, 12; text for the owner, no issue edit, no code). For: the critical
   path is the data and protocol decisions, most of which the issue itself
   declares independent of the setup; the sheet, the power text and the
   benchmark proposal cost an agent session and let the owner decide D2,
   D5 and D6 the day the answer arrives, or before. Against: the freeze was
   the owner's deliberate choice; a new setup may change the data need
   (minutes or not) and the entry rule; an agent cannot buy data, so the
   output is a document the owner may not need yet.
3. **One owner round on the four pre-feed engine decisions** (findings 7,
   8, 10; an ADR section on the "fixed decision changes" trigger; code
   under its own issue). For: each is recorded, confirmed by two models and
   reproduced by a probe; each hits at the first real bar, changes
   canonical bytes or the finality table, and is cheaper to change before
   sub-issue (a) than after a result hash exists. Against: no real feed
   exists to exercise them, the fixture cannot reach them, each was taken
   with a stated reason, and a change means a new output contract version
   and a new golden master, which finding 11 says has no re-pin protocol
   yet.

The lead's order is 1, 2, 3: 1 is cheap and independent; 2 shortens the
wait; 3 needs the owner's time and is best taken together with D2.

## 9. What a Claude-only panel cannot vouch for

- Whether the funnel, and stage 6 in particular, is a setup any trader
  trades. No human trader has reviewed the rules; the only planned review
  is the input #16 waits on. Both models judged coherence, not validity.
- The Monte Carlo null is a model (no drift, uniform intraday volatility,
  no overnight gap, Gaussian returns), and the "no-trade minute" and
  "vendor share unit" claims are unmeasured against any real feed.
- The design's own readings of its sources (design 04) were not checked
  against the sources.
- Author, readers and verifiers share one model family and its training.
  Fable 5.1 co-wrote most of `funnel.py` and `reclaim.py` and then read
  them; Opus 5.5 verified. The two models agreed on every strength and on
  every decision-not-defect verdict, which rules out one model agreeing
  with itself, not a shared blind spot. The mutation method the tests
  reader used is the same in-memory harness the author uses, so it cannot
  find what that method cannot find.
- Nothing here ran the database suite, Docker or a browser; a green CI run
  proves the 727 database-free tests and nothing about persistence
  (finding 9, D3-7).

## 10. Candidate issues, none filed

- **Boundary reference tests**: one equality case per edge of finding 1,
  plus the `intervals` block with `expected ≠ available` through a rendered
  document; fix `test_reclaim.py:207` and `fixtures/demo/README.md:176-177`.
- **Database-free pin of the SQL vocabularies**: parse the CHECK lists of
  `0001`, `0002`, `0005`, `0006` and compare with the enums and
  `finality.py` (finding 9).
- **Golden-master re-pin protocol**: a sentence in `tests/reference/README.md`
  and `docs/development.md` that a new literal is accepted only after an
  owner-reviewed `compare_documents` diff (finding 11).
- **Pre-feed engine decisions**: one ADR round on findings 7, 8 and 10, then
  the code and the new output contract version.
- **#16 preparation**: the data-requirements sheet, the power text and
  benchmark (v), delivered to the owner, not to the issue.
- **Small fixes**: `README.md:37` RS20 gate; the pivot-distance denominator
  named in the ADR; `web/index.html:2` `lang`; `copy_negate()` in the three
  sort keys; the `splits_checked` name.

## 11. Method and limits

- Probe workflow `wf_f47fb1e8-5f1`: two agents, one per model, 0 errors;
  transcripts show `claude-fable-5-1 × 1` and `claude-opus-5-5 × 1`.
- Assessment workflow `wf_1634574e-45e`: 8 agents, 0 errors, 0 skipped, 0
  empty results, 1,417,647 subagent tokens, 344 tool calls, 27 min 51 s.
  Per-agent `"model"` fields: readers `claude-fable-5-1` only (61, 106,
  97, 88), verifiers `claude-opus-5-5` only (41, 47, 80, 87).
- Readers did not open `docs/reviews/` or the 2026-09-15 assessment
  worklog; verifiers received the old items of their dimension inline and
  the 20-commit list since `64aa9f6`.
- 41 probe files were written under the session scratchpad, none in the
  repository; no agent ran `make`, Docker, a database or the network, and
  none reported a permission refusal. Three findings carry no probe by the
  reader's choice (D1-6, D2-11, D3-9); the lead checked D1-6 by reading.
- The scratchpad is wiped between sessions; the probe outputs quoted here
  are the record, as in the 2026-09-15 entry.
