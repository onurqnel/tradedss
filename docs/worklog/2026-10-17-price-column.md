# 2026-10-17: The Stocks table's price column, the setup stage as Kurulum, and the daily performance issue drafted

## Work

- **Trigger.** The owner pasted 21st.dev's financial markets table and asked for its "2-day
  chart", "Price" and "Daily performance" columns. The component itself was not taken: it needs
  framer-motion and next-themes, has no registry URL, and its demo moves prices at random.
- **What the report serves.** Price yes: every row's universe stage records `raw_close`, the
  cutoff session's raw close (`funnel.py` `_evaluate_universe`). There is no previous close, no
  change and no close series, and the dataset holds daily bars only. The owner chose Price now,
  a daily-close sparkline in place of a 2-day intraday chart, and the split-adjusted basis for
  the daily performance.
- **Measured before writing code.** `scripts/make_evening_test_sets.py` into the scratchpad.
  The served `raw_close` values match the fixture README's hand closes at `d`: BENCH and
  PROXY-T 100.00000000, LR-1 130.00000000, LR-2 317.90000000, LR-3 105.00000000, LR-4
  104.00000000, LR-5 102.00000000, LR-X 150.00000000, MKT-IDX 649.00000000 (600.00000000 in the
  market-closed set), MKT-VOL 15.50000000. In the data-shortage set MKT-VOL lists `raw_close`
  under `missing` and has no value.
- **Test first.** The newest-evening scenario expects the "Fiyat" header after "Stock" and the
  hand closes in the rows, and its colour probes move one column. The gate scenario expects
  LR-1's and LR-3's closes. The data-shortage scenario expects MKT-IDX's close and "MKT-VOL
  eksik". Red on both projects at lines 98 and 411, then green.
- **`web/src/views.tsx`.** `rawClose` reads the universe cell's `raw_close` text. The column
  shows it (`tabular-nums`), or a muted "eksik" when it is missing.
- **No zeros past the cents, on the owner's next ask** (".00 den sonrasını kaldır").
  - The column drops a close's zeros past its cents and never a non-zero digit:
    `130.00000000` reads `130.00`, `130.12340000` reads `130.1234`. It is lossless, so the page
    never rounds or cuts.
  - Measured first in Python and Node: `(\.\d\d\d*?)0+$` → `$1` on ten texts (`1.5` and `100`
    unchanged).
  - `screen.ts` counts a served word in that form as served.
  - Test first: the hand closes as `130.00`, and a new scenario routes LR-1's close as
    `130.12340000` and expects `130.1234`. Red on both projects at lines 122, 248, 407 and 437.
    The data-shortage line first passed red (`649.00` is a substring of `649.00000000`) and now
    asserts "MKT-IDX 649.00 Kaldı".
  - Mutants: the page cutting to the cents (`(\.\d\d)\d*$`) fails the new scenario at line 248.
    The check without the trimmed words fails at `screen.ts:97` on "130.00". Both were restored
    byte for byte (`cmp`).
- **"Kurulum & Piyasa" is "Kurulum", on the owner's next ask.** It is `stageLabels.setup` in
  `web/src/labels.ts`, matching #54's funnel step in its worktree. Test first: the six
  expectations, the list item as `/^Kurulum(?! &)/`. Red on both projects at lines 74, 271, 396
  and 430, then green.
- **Records.** `docs/current-decisions.md`: the table's line names the column, its form and
  the two decisions waiting for their own issue; the digit clause gains the trimmed form; the
  setup label's clause is replaced. `web/CLAUDE.md`'s digit rule names the price column. The
  issue draft is in `~/.claude/plans/daily-performance/issue-draft.md` (M5-04, after #54), not
  filed.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npx playwright test -g "newest evening shows\|data shortage is\|market-closed"` (from `web/`) before the column | 1 | 4 failed: lines 98 (headers) and 411 (data shortage), both projects |
| `make UV=.tools/bootstrap/bin/uv web-check` with the column | 2 | TS2379 at `evenings.spec.ts:384` (the loop's pairs not `as const`) |
| `make web-test` with the column, before the `as const` fix | 0 | 26 passed |
| With the column: `make check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check`; `make web-test` | 0; 0; 0; 0; 0 | `153 files already formatted`, mypy 98 files; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output; 26 passed |
| `npx playwright test -g "newest evening shows\|data shortage is\|past evenings list\|drops only the zeros"` before the trim | 1 | 8 failed, at lines 122, 248, 407 and 437 |
| The same with the trim | 0 | 8 passed |
| `-g "drops only the zeros"` with the page cutting to the cents | 1 | 2 failed at line 248 |
| `-g "newest evening shows"` with the check's trimmed words removed | 1 | failed at `screen.ts:97` ("130.00") |
| `-g "newest evening shows\|data shortage is\|past evenings list\|candidate's detail"` before the rename | 1 | 8 failed, at lines 74, 271, 396 and 430 |
| With the trim and the rename: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 28 passed |
| With the trim and the rename: `make check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, mypy 98 files; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output |

## Not done

- **Daily performance and the sparkline**: they need computed values the report does not
  serve. The issue is drafted, with open points (N, where the values live, the change's text,
  order after #54, unknowns). Filing waits for the owner's ask.
- **Commit and push**: on the owner's ask. `views.tsx`, `labels.ts`, `evenings.spec.ts`,
  `screen.ts`, `web/CLAUDE.md` and `current-decisions.md` also hold the other uncommitted entries
  of 2026-10-17.
- **The owner's real sets in a browser**: not opened from this session.
- **Right-aligned prices**: the column is left-aligned like the others, with tabular digits.
- **The row page's values**: they keep their eight decimals; only the table's price is trimmed.
- `make compose-check`: no Compose file.
