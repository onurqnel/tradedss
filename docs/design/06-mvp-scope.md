# Work order and open decisions

## Work order

This table is the only copy of the order. A plan ID `M<milestone>-<seq>` is
never reused or renumbered (M4-03, moved to M7-02, stays retired); the row
order is the order, and the next issue is the first open row; with none open,
the owner names it. An issue that must be split stays open as the parent.
GitHub milestones hold the phases and GitHub's blocked-by links the
dependencies. Every closed row keeps one line in the list below the table.

| ID | Issue | Status | Blocked by |
|---|---|---|---|
| M7-04 | [#63](https://github.com/onurqnel/swing-trade/issues/63) the evening job's evidence upload well inside the function's 300 s | open | – |
| M7-05 | [#64](https://github.com/onurqnel/swing-trade/issues/64) the evening views on tradedss.com behind a login the browser remembers | open | – |
| M7-07 | [#71](https://github.com/onurqnel/swing-trade/issues/71) `#/evening` independent of the number of sets, faster set reads and a tab that finds a new evening | open | – |
| M7-06 | [#70](https://github.com/onurqnel/swing-trade/issues/70) an alarm when the evening job's fire fails or does not come | open | – |
| M7-08 | [#72](https://github.com/onurqnel/swing-trade/issues/72) the session-lock test's race between closing a connection and the lock's release | open | – |
| M8-01 | [#65](https://github.com/onurqnel/swing-trade/issues/65) the evening-set store, the Supabase Storage adapter and the evidence publish of #59 and #63 | open | – |
| M8-02 | [#66](https://github.com/onurqnel/swing-trade/issues/66) the Alpaca fetch and its ingestion module of #44 | open | – |
| M8-03 | [#67](https://github.com/onurqnel/swing-trade/issues/67) the gate funnel counts and the market gate in the snapshot: the engine and report halves of #54, #57 and #58 | open | – |
| M8-04 | [#68](https://github.com/onurqnel/swing-trade/issues/68) the stage-6 finality derivation of #53: derived_finality and its four callers | open | – |
| M8-05 | [#69](https://github.com/onurqnel/swing-trade/issues/69) the session window rule closed_not_final and its two callers of #62 | open | – |

Milestones: M1 Core MVP, M2 Post-MVP cleanup, M3 leader_reclaim, M4 Alpaca
market data, M5 Web UI, M6 Edge measurement, M7 Cloud: Vercel and Supabase, M8 Code review.

Closed rows, in order:
M1-01 #6, M1-02 #7, M1-03 #13, M1-04 #8, M2-01 #14, M2-02 #15,
M2-03 #18, M2-04 #17, M2-05 #19, M2-06 #20, M2-07 #22, M2-08 #23, M2-09 #24,
M2-10 #25, M2-11 #26, M2-12 #27, M3-01 #34, M3-02 #35, M2-13 #28, M2-14 #29,
M2-15 #30, M2-16 #31, M2-17 #32, M2-18 #33, M3-03 #36, M3-04 #37, M3-05 #38,
M3-06 #39, M3-07 #40, M3-08 #41, M3-09 #42, M2-19 #43, M5-01 #45, M4-02 #46,
M2-21 #47, M2-22 #48, M4-01 #44, M2-23 #49, M5-02 #52, M5-03 #54, M5-05 #55,
M5-06 #56, M5-07 #57, M7-01 #59, M6-01 #50, M7-03 #60, M2-24 #53, M4-04 #62, M5-09 #61, M7-02 #51, M5-08 #58.
Before plan IDs, in order: #9, #1–#3, #10, #4, #11, #12, #5.

## Open decisions

- **Decision needed** — market-data usage licence and team budget. An
  individual contract limits developing the application for other users and
  commercial use, and the standard display / non-display distinction requires
  this calculation use to be clarified in writing. Being able to buy an API
  plan does not prove the planned usage rights are held. Alpaca's
  [terms](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf)
  allow personal, non-commercial use without redistribution and do not address
  storage or calculation; Cboe's terms allow personal, non-commercial use, and
  storing their data needs Cboe's written consent, a risk the owner accepted
  on 2026-10-17 (#51). Default (the owner's
  reading, 2026-10-16, #44; moved to the cloud on 2026-10-18, #51): a
  single-user pilot that downloads, stores and calculates in the owner's own
  Vercel and Supabase projects, the one place real data lives, for personal,
  non-commercial use. It shares nothing but the
  results shown to Fuat for personal, non-commercial use, through his own
  account on tradedss.com since 2026-10-22 (#64), a risk the owner accepted on
  2026-10-16 (#52), and what the evening job's fail ping can carry to the
  owner's Healthchecks.io check: a data URL with symbols, a provider's error
  text or one malformed record, a risk the owner accepted on 2026-10-31 (#70);
  no team rollout, redistribution or other
  display before written terms covering non-display calculation, archive and
  sharing rights. Vercel's Hobby plan is for personal, non-commercial use
  while the public site shows a Pro plan, a risk the owner accepted for now on
  2026-10-20 (#60).
- **Decision needed** — social-content processing and retention rights.
  Default: original notes and directly permitted material; link/metadata-only
  use where permission is unclear. X text is not sent to a model until the
  developer-agreement scope is verified; YouTube automatic extraction is
  **Unverified**.
- **Decision needed** — real data-quality checks: what sets a bar revision
  `suspect` or `rejected`, and where those checks run.
- Historical evidence level. Default: accumulate real receipt/revision history
  from now on and label older data as scoped historical research; a full
  historical replay needs its own data contract and budget.
