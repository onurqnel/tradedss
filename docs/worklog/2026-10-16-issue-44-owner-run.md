# 2026-10-16: Issue #44: the owner's fetch and run; the issue closes

## Work

- **Trigger.** Criterion 4 and open points 1, 2, 3, 5; the owner ran every command touching keys
  or real data and pasted the output. Only counts and summaries enter this record.
- **Input** (`.local/alpaca-input/`, gitignored): the owner's nasdaq.com list of 101 stocks (one
  missed company added on the owner's word), GICS sectors to match the 11 Select Sector SPDR
  funds, SPY, QQQ, VIX (the owner's rules sheet); one note and its claim (open point 3), checked.
- **Fetch 1** stopped on a fractional split rate after the SIP bars arrived (open point 1: a
  paper-only key receives SIP history); fixed by `cd8a7e1`, `6cb8d7e`, `32d1c31` (CI 38955102504).
- **Fetch 2**: `d` 2026-10-15, 294 sessions; two new listings lack 207 and 208 of them (rule 1d
  drops both); no instrument absent.
- **Run**: the owner started the database; `db upgrade` applied 0009–0011 to it; `swing demo`
  stored a run with 0 candidates: 99 stocks in the universe, 22 leaders, all 22 stopped by the
  market gate (QQQ not above its EMA50 on `d`), a valid empty list.
- **Open point 2**: the factor `1 − D/C` against the `split,dividend` series for 332 dividends (15
  skipped: before the coverage or no bar): largest difference 0.00023, 15 above 0.0001 (low-priced
  instruments, rounding size), recent ones exact. The owner: the `total_return` label holds.
- **Open point 5 and records**: the owner's reading is 06's single-user default (Cboe's terms
  unread); 02, 05, 06 (row closed), 07 item 6, current decisions and the script's comment follow.
- **Data note**: actions are fetched by today's symbol, so a reused ticker can bring an earlier
  security's dividends (seen once, two before a listing); harmless here, dividends never gate.

## Verification (with exit codes)

| Command (`make UV=.tools/bootstrap/bin/uv`; `uv` is that binary) | Exit | Result |
|---|---|---|
| owner: the fetch; after the fix, the fetch again | 1; 0 | stopped on the rate; dataset written |
| owner: `docker compose … up -d --wait … db`; `make … db-upgrade` | —; — | `Healthy`; 0009–0011 applied |
| owner: `swing demo --setup setups/leader_reclaim_v1.json --manifest …` | 0 | `candidates=0`, events 0 |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `137 files already formatted`, mypy 95 files; `1207 passed, 114 skipped` |
| `uv … lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; nothing printed |

## Not done

- **Stage 6 on real data**: no minute data (A1); a later, live issue.
- **Cboe's terms**: unread; the default stands until they are read.
- **#50's filing records** (its M6-01 row): a separate change.
- **The database**: left running for the owner.
