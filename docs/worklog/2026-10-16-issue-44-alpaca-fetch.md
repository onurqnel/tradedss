# 2026-10-16: Issue #44: the owner-run Alpaca fetch writes the evening-scan dataset

## Work

- **Trigger.** `/work-issue 44` (M4-01) in the main checkout on `cf8a1c7`; #47 pushed `2d29db2`
  meanwhile, and on the owner's ask the work moved onto it (stash, ff-only, pop, both rows kept).
- **Owner decisions (two rounds, each recommended).** OP2 `split,dividend` as `total_return`, OP4
  half-even beyond eight decimals, OP8 feed `owner-evening-v1`, OP6 as proposed; OP1, OP3, OP5 the
  owner's steps; actions: announced = min(ex-date, fetch date), USD when absent; the seams.
- **Measured first** (3.14.8): a three-handler opener turns a 302 into `HTTPError` after one
  request, and urllib's redirect handler drops an unredirected header; an `http://` URL there is an
  `AttributeError`, so the host check runs first; `parse_float=Decimal` leaves NaN a float; NY
  midnight `04:00Z`/`05:00Z` maps to its nyse-v1 session; the deny rule works live.
- **Code.** `ingestion/alpaca.py` (opener, `get`, paging, conversions); `scripts/fetch_alpaca.py`
  (owner files checked first, `write_dataset`, then the archive); `Bash(*fetch_alpaca*)` denied.
- **Tests.** `test_alpaca_fetch.py`, 27 offline and 1 `postgres`, slices red first; 26 in-memory
  mutants all killed (M18 after its new test, M26 by the database test's red run).
- **Reviews.** Two agents found a dividend `1` written `1.000000`, the demo's `owner-notes` source
  conflicting in a shared database, an `end` too new for the free plan before 20:30 ET, and the
  archive written before the write-time check; each fixed red first.
- **Records.** `CLAUDE.md` (A2), current decisions, design 01-05 + README, READMEs, development.md.

## Verification (with exit codes)

| Command (`make UV=.tools/bootstrap/bin/uv`; `uv` is that binary, `UV_CACHE_DIR=.cache/uv`) | Exit | Result |
|---|---|---|
| `make … check`; `make … LOAD_ENV=: test` (on `2d29db2`) | 0; 0 | `All checks passed!`, `134 files already formatted`, mypy 95 files; `1204 passed, 114 skipped` |
| `SWING_REQUIRE_DATABASE=1 make … test` (Compose db started on the owner's yes; left up for #48's run) | 0 | `1318 passed`; no `swing_test_*` left |
| `uv … lock --check --offline`; `git diff --check`; new files `--no-index --check`; key-shape grep `'\b(PK\|AK)[A-Z0-9]{16,}\b'` (tracked; untracked) | 0; 0; 1; 1; 123 | `Resolved 34 packages`; no output; nothing printed; nothing; nothing |
| before the move, on `cf8a1c7`: `make check`; `LOAD_ENV=: test`; database suite | 0; 0; 0 | 132 files; `1190 passed, 114 skipped`; `1304 passed` |
| `wc -lm` on `2d29db2`: current decisions; 01; 02; 05; design README | — | 493/42,454; 14,841; 14,972; 14,450; 12,472 |
| commits `295efb9`, `a213025` (owner's yes); `git push origin main`; CI run 38939641702 (`gh run watch --exit-status`) | 0; 0; 0 | pushed `2d29db2..a213025`; `success` (1204 passed, 114 skipped) |

## Not done

- **The owner's steps**: the first fetch and `swing demo` on it (criterion 4), the SIP check
  (OP1), the dividend hand check (OP2), the note and claim (OP3), the licence reading (OP5).
- **Comment and close**: after the owner's own run (criterion 4), on the owner's ask.
- **Kept from the review**: VIX volume 0 (the issue's rule), session helpers outside `calculation/`.
- **Not run**: repeated-token mutant (loops forever), M26 by name (deny rule). No `ponytail:` added.
