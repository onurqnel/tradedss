# 2026-10-18: Stocks table: every row slides in again on each page and size, staggered over the whole page

## Work

- The owner's report in chat: past ten stocks, the 20, 50 and 100 row sizes
  animate wrong.
- Measured before the test, with a scratch Playwright probe (deleted) on fifteen
  copies of each instrument: 10 to 20 kept rows 1 to 10 as the same elements, their
  animations finished (`currentTime` 400 to 850 ms), and rows 11 to 20 started
  together at a 500 ms delay; at 50 and 100, rows 11 onward again shared 500 ms.
  The rows are keyed by `instrument_id` and the delay was `min(index, 10) * 50` ms.
- `web/src/views.tsx`: the `tbody` is keyed by `${page}/${size}`, so a new page or
  size mounts every row and replays its slide-in. A search on the same page still
  keeps the rows it shares. The delay is `index * 500 / size` ms: 50, 25, 10 and
  5 ms steps at 10, 20, 50 and 100 rows, the 10-row page unchanged.
- `web/tests/evenings.spec.ts`: on the paging test's twelve stocks, ten rows read
  0 to 0.45 s by hand. After choosing 20 and then 100, no row marked before the
  switch is left, and the delays read 0 to 0.275 s in 25 ms steps and 0 to 0.055 s
  in 5 ms steps.
- `docs/development.md`: the table's rows slide in again on every page and size,
  staggered over 500 ms.

## Verification (with exit codes)

| Command | Exit | Result |
| --- | --- | --- |
| `playwright test tests/evenings.spec.ts -g "every page size"` in `web/`, before the fix | 1 | red: 2 failed (desktop, mobile), 10 rows still marked after 10 to 20 |
| the same, the key kept and the old delay put back, then restored (`cmp` clean) | 1 | red: 2 failed, the delays ending 0.45 s, 0.5 s, 0.5 s |
| the same, with the fix | 0 | 2 passed |
| `make UV=.tools/bootstrap/bin/uv web-test` | 0 | 50 passed |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | rerun after the docs edits: ruff, ruff format (174 files), mypy, the config check, tsc, oxlint and Prettier clean |
| `make UV=.tools/bootstrap/bin/uv web-build` | 0 | built |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | 1267 passed, 114 skipped |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | clean |
| `git diff --check` | 0 | clean |
| `git rebase origin/main` onto `72ff2b8` (#57 and #58), by session swing-trade-92 | 1, then 0 | conflict: `docs/worklog.md`, append against append, the rows kept in order |
| `make UV=.tools/bootstrap/bin/uv check`, rebased | 0 | `176 files already formatted`; ruff, mypy, the config check, tsc, oxlint and Prettier clean |
| `make UV=.tools/bootstrap/bin/uv web-test`, rebased | 0 | 52 passed |
| `make UV=.tools/bootstrap/bin/uv web-build`, rebased | 0 | built |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test`, rebased | 0 | 1268 passed, 114 skipped |
| `git diff --check 72ff2b8 HEAD`; `uv lock --check --offline`, rebased | 0; 0 | clean |

## Not done

- Not seen in a browser by the agent: the browser connection was closed. The
  test reads the elements and delays, not what the motion looks like.
- `SWING_REQUIRE_DATABASE=1 make test` was not run: a web-only change.
- Committed on the owner's ask of 2026-10-18, when session swing-trade-92 brought the main
  checkout onto #57 and #58 (`72ff2b8`) and dropped #58's filing records from the tree, equal to
  `268c355`'s; the push's CI run is recorded with #58's close-out.
