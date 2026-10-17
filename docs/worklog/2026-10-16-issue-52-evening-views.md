# 2026-10-16: Issue #52: the evening results in the web app, in Turkish

## Work

- **Trigger.** `/work-issue 52` in the worktree `swing-trade-issue-52` on `ae36e7f` (main at
  `3aed9bc`). Owner round, all recommended: reader in `swing.infrastructure`, names descending; no
  `d`, which report.json lacks; a Turkish label per code; database-free test sets.
- **Measured before writing code.** An offline set in 1.1 s that `read_side` accepts, which loads
  calculation modules and `ingestion.market_data`, no database module; its report-v3 `outcome`,
  `stage_6` and `market`; no httpx, an in-process ASGI call answers; MKT-IDX at 600 gives
  `valid_empty` (EMA50 622.57843137 by hand), a 20:15:59Z cutoff `insufficient_data`.
- **Built.** `swing.infrastructure.evenings`; `GET /api/evenings` and `/{id}` (404, 409, a report
  without its head refused alone); `scripts/make_evening_test_sets.py` on the demo's defaults and
  raw inputs; web: Zod schemas, `labels.ts`, three views on hash routes, the badge in Turkish.
- **Tests.** `test_evenings_api.py`, 31 items: reader, routes, malformed report red first; roots,
  guards, labels green at once and killed by mutants. Playwright 32; all 30 red on the scaffold.
- **Mutants.** M1–M15, W1–W12 killed, sources re-hashed; two survived first and changed the tests:
  a POST route (FastAPI 0.141's included router) and a hash a card clips (`screen.ts` widths).
- **Reviews.** Standards and spec agents; taken: the market leg as value, condition, reference (it
  read "600 kesinlikle üstünde 622.57843137"), context badges, a null stage-6 session, the stored
  event, whole-word digits, real subdirectories, the demo's defaults, shared state gates, no footer.
- **Records.** Decisions (500 lines, 42,998 characters), web and test READMEs, design index and 01.
- **Owner's review and check (2026-10-17).** Standards and spec agents; taken: the two Not done
  reasons, the measured report-v3 keys, the open HTTP result schema, the script's import comment.
  The owner opened the views on the real evening set and read its watched session as the day of
  the scan, which `d` would have named; then asked to close.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv and cache) | Exit | Result |
|---|---|---|
| `make check`; `make LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `145 files already formatted`, mypy 98 files; `1249 passed, 114 skipped` |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on the 10 new files | 0; 0; 1 | `Resolved 34 packages`; no output; no output |
| `make web-build`; `make web-test` | 0; 0 | `built`; `32 passed` |
| mutant runner: controls; M1–M15; W1–W12 | 0; 1 ×15; 1 ×12 | `31 passed`, `32 passed`; a test failed in each |
| review fixes: `make check`; `make LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `145 files already formatted`, mypy 98 files; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output |
| commits `130a5de` (code, tests) and `17df612` (records); `git push origin issue-52:main`; `gh run watch 39050781016`; the closing comment; `gh issue close 52` | 0; 0; 0; 0; 0 | `ae36e7f..17df612`; CI success (`145 files`, mypy 98, `1249 passed, 114 skipped`); issuecomment-6237233455; closed `completed`; 06: M5-02 row out, `M5-02 #52` in |

## Not done

- **`d` in the report**: a report-model issue if wanted; the owner's check showed the need. **`NOT_A_REPORT`**: not asked, kept so a
  hand-edited report.json cannot fail the listing. **`ponytail:`** in `evenings.py`: each listing
  re-reads every set (2.7 ms per 150 KB set). **Not taken**: CLI constants (`swing.cli` loads the
  database), a `generate` parameter for `mock.patch` (outside #52); #53 merges a 4th finality copy.
- **`SWING_REQUIRE_DATABASE=1 make test`, `compose-check`**: no database code, test or Compose file.
