# 2026-10-18: Stocks table: the unknowns as amber badges, the etf rows left out

## Work

- On the owner's asks in chat: the table's unknowns as badges like Olumlu and
  Olumsuz, in yellow; then, the "—" cells still plain, those too; then, XLB to
  XLY showing a row of Bilinmiyor each, the owner's choice of leaving the sector
  funds and the benchmark out of the table.
- Measured before the tests: the served synthetic reports under
  `artifacts/web-test/owner-evening/`: BENCH, PROXY-T, MKT-IDX and MKT-VOL fail
  the universe on `universe_instrument_type_excluded`, LR-X on
  `universe_not_index_member`; in `2-data-shortage` LR-1's and LR-3's `setup`
  is `unknown` (`bars_missing`) and MKT-VOL's universe `missing` is `raw_close`,
  `median_dollar_volume_20`. `_status` puts a fail before an unknown, and the
  type check sets the first fail, so a type-excluded row always serves that reason.
- `web/src/views.tsx`: Bilinmiyor amber (`bg-amber-500/15`, the rules panel's
  `text-amber-700` / `dark:text-amber-400`), a context stage's with a faint
  amber edge like Olumlu's and Olumsuz's; a stage the row never reached reads an
  amber Bilinmiyor where "—" stood.
- `isStock` leaves out of the Stocks table a row whose universe cell names
  `universe_instrument_type_excluded` (both setups admit only `common_stock`).
  The row page still finds it by its address, and the funnel's served counts
  still hold it.
- `web/tests/evenings.spec.ts`: the newest evening lists six stocks, with LR-X's
  never-reached cells reading Bilinmiyor in a fill that is neither grey, Geçti's nor
  Kaldı's. The paging and search ranges were redone by hand from the report order
  (LR-1 to LR-X, then the "-B" copies): 13 and 11 rows, "LR-1 – LR-X-B",
  "LR-1 – LR-4-B", "LR-5-B – LR-X-B". "mkt" finds nothing. The data shortage reads
  both leaders' Kurulum Bilinmiyor, in LR-X's fill.
- The price scenario gains "LR-X eksik Kaldı", LR-X's raw close and median
  moved to `missing` as the data-shortage set serves MKT-VOL's, the row that
  carried "eksik" before and is now left out. `copyInstruments` replaces the two
  copied routes and gives the menu scenario a page long enough to scroll Stocks
  to the top (six rows stopped it at 290 px).
- Decisions: the Web app section's colour clause and a sentence on the left-out
  rows; `docs/development.md`: the table and the scenarios it changes.

## Verification (with exit codes)

| Command | Exit | Result |
| --- | --- | --- |
| `playwright test tests/evenings.spec.ts` in `web/`, HEAD's `views.tsx` swapped in, then restored (`cmp` clean) | 1 | red: 8 failed, 26 passed; each failure the etf rows still shown (21 rows for 13, 11 for 7, BENCH-B first, MKT-VOL's link) |
| the same, `-g "newest evening shows\|data shortage shows"`, the filter kept and "—" for the badge | 1 | red: 4 failed; LR-X's Bilinmiyor line missing, and LR-X's last badge Kaldı red against LR-1's amber |
| `make web-test`, first green run | 2 | 36 passed, 6 failed: the four below and the menu scenario on both projects, Stocks stuck at 290 px on the shorter page |
| `make web-test` | 2 | 38 passed; 4 failed, both `rules.spec.ts` scenarios on both projects, on the card and summary texts of the owner's live `rules.tsx` edits |
| `tsc --noEmit` in `web/` | 0 | clean |
| `oxlint --deny-warnings` in `web/` | 0 | clean |
| `prettier --check src/views.tsx tests/evenings.spec.ts` in `web/` | 0 | clean |
| `make check` | 2 | ruff, ruff format (168 files), mypy and the config check pass; `web-check`'s tsc and oxlint pass, Prettier warns on `src/rules.tsx` only |
| `make LOAD_ENV=: test` | 0 | 1264 passed, 114 skipped |
| `make web-build` | 0 | built |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | clean |
| `git diff --check` | 0 | clean |

## Not done

- The owner's real sets under `.local/alpaca/` were not read (agents work on
  fixtures): a fund the owner's `instruments.csv` types `common_stock` would fail
  `universe_not_index_member` instead and stay in the table. The page shows it.
- The funnel's Evren count still includes the etf rows: those are served counts,
  and changing them is a report change for its own issue.
- A never-reached cell shares Bilinmiyor with the engine's `unknown`, which the
  funnel counts; a label of its own ("Değerlendirilmedi") is the owner's call.
- The four `rules.spec.ts` failures and Prettier on `src/rules.tsx` belong to
  the owner's live edits and were not touched.
- `SWING_REQUIRE_DATABASE=1 make test` was not run: a web-only change.
- Not seen in a browser by the agent: the app on 5173 is the peer's
  `swing-trade-issue-55` worktree, without this change.
- No commit: not asked.
