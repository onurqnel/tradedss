# Work order and open decisions

## Work order

This table is the only copy of the order. A plan ID `M<milestone>-<seq>` is
never reused or renumbered (M4-03, moved to M7-02, stays retired); the row
order is the order, and the next issue is the first open row; with none open,
the owner names it. An issue that must be split stays open as the parent.
GitHub milestones hold the phases; blocked-by links hold only real
dependencies. A closed row leaves the table; its `ID #N` goes last in
"Closed rows" below.

| ID | Issue | Status |
|---|---|---|
| M7-09 | [#77](https://github.com/onurqnel/tradedss/issues/77) a Storage request answered HTTP 5xx sent again, as a throttled one is | open |
| M9-01 | [#78](https://github.com/onurqnel/tradedss/issues/78) the prior move, a rising average, higher lows and the gain rank as pure features | open |
| M9-02 | [#79](https://github.com/onurqnel/tradedss/issues/79) a breakout candidate at stage 5 under a new gates form | open |
| M9-03 | [#80](https://github.com/onurqnel/tradedss/issues/80) the entry session of a breakout signal | open |
| M9-04 | [#81](https://github.com/onurqnel/tradedss/issues/81) the exits of a breakout signal and its outcome in multiples of the risk | open |
| M9-05 | [#82](https://github.com/onurqnel/tradedss/issues/82) the report of a momentum_breakout run at fact level | open |
| M9-06 | [#83](https://github.com/onurqnel/tradedss/issues/83) setups/momentum_breakout_v1.json, its dataset and the end-to-end run | open |
| M10-01 | [#84](https://github.com/onurqnel/tradedss/issues/84) the private, append-only track record and its verify command | open |
| M10-02 | [#85](https://github.com/onurqnel/tradedss/issues/85) an RFC 3161 time stamp of every track record entry | open |
| M9-07 | [#86](https://github.com/onurqnel/tradedss/issues/86) the evening job runs momentum_breakout and writes its track record | open |

Milestones: M1 Core MVP, M2 Post-MVP cleanup, M3 leader_reclaim, M4 Alpaca
market data, M5 Web UI, M6 Edge measurement, M7 Cloud: Vercel and Supabase, M8 Code review,
M9 momentum_breakout, M10 Track record.

Closed rows, in order:
M1-01 #6, M1-02 #7, M1-03 #13, M1-04 #8, M2-01 #14, M2-02 #15,
M2-03 #18, M2-04 #17, M2-05 #19, M2-06 #20, M2-07 #22, M2-08 #23, M2-09 #24,
M2-10 #25, M2-11 #26, M2-12 #27, M3-01 #34, M3-02 #35, M2-13 #28, M2-14 #29,
M2-15 #30, M2-16 #31, M2-17 #32, M2-18 #33, M3-03 #36, M3-04 #37, M3-05 #38,
M3-06 #39, M3-07 #40, M3-08 #41, M3-09 #42, M2-19 #43, M5-01 #45, M4-02 #46,
M2-21 #47, M2-22 #48, M4-01 #44, M2-23 #49, M5-02 #52, M5-03 #54, M5-05 #55,
M5-06 #56, M5-07 #57, M7-01 #59, M6-01 #50, M7-03 #60, M2-24 #53, M4-04 #62,
M5-09 #61, M7-02 #51, M5-08 #58, M7-04 #63, M7-08 #72, M7-06 #70, M7-05 #64,
M7-07 #71, M8-02 #66, M8-03 #67, M8-06 #74, M8-07 #75, M8-01 #65, M8-04 #68,
M8-05 #69, M8-08 #76.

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
  Vercel and Supabase projects for personal, non-commercial use; the owner's
  machine also keeps the fetches and the raw archive (2026-11-15: replay and
  the forward measure run on them). It shares nothing but the
  results shown to Fuat for personal, non-commercial use, through his own
  account on tradedss.com since 2026-10-22 (#64), a risk the owner accepted on
  2026-10-16 (#52), and what the evening job's fail ping can carry to the
  owner's Healthchecks.io check: a data URL with symbols, a provider's error
  text or one malformed record, a risk the owner accepted on 2026-10-31 (#70),
  and the pooler host or the database user, accepted on 2026-11-15;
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
