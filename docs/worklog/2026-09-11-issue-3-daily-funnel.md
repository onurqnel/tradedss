# 2026-09-11: Issue #3, the daily funnel (stages 1–5) and `base_reclaim_v1`

## Work

- Ran `/work-issue 3` in plan mode first: root and directory `CLAUDE.md` files,
  issue #3 with its two comments, the ADR (Deferred, decimal-v1, utc-v1), design
  01, 02, 03 and 06, `setups/README.md`, issues #4, #5, #6 and #7 for what they
  expect from #3, the two latest worklog entries and the #2 fixture README. Four
  decisions the design leaves to #3 were put to the owner and taken before code
  (all the recommended option): engine and setup file only, no migration or
  adapters (the `calculation_run` producers are #5's); leader count
  `ceil(0.20 × n)` with a strict cut and the `instrument_id` tie-break; windows
  over the session list with a gap making the feature UNKNOWN (so `SYN-A8`
  leaves the universe as UNKNOWN and the `SYN-A` universe has nine members);
  a corporate-action contract, parser and code check for split resolution.
  All four and the further rules are in the ADR section of this date.
- Measured before writing code (CPython 3.14.7, uv 0.12.10 at
  `.tools/bootstrap/bin/uv`, `UV_CACHE_DIR=.cache/uv`): under decimal-v1
  `Decimal("0.20") × 9 = 1.80`, whose `to_integral_value(ROUND_CEILING)` is 2
  and `ROUND_FLOOR` 1 (n = 10 gives 2 either way, n = 4 gives 1 / 0, n = 1
  gives 1 / 0), so no `math.ceil` or float is needed; `0.1 × 1.70 = 0.170` →
  `0.17000000` and `0.1 × 2.05 = 0.205` → `0.20500000`; a tuple key of a
  negated Decimal and a string sorts descending by value then ascending by id;
  `1/3` under the policy context raises nothing and sets only `Inexact` and
  `Rounded`; `json.dumps` refuses a `Decimal` ("not JSON serializable"), so the
  canonical document carries text; `datetime(...).date()` of a `13:30Z`
  interval start is the session date and equals the parsed `open_at`. Hand
  values as Decimal arithmetic: RS20(SYN-A) `0.01813104`, RS20(SYN-B)
  `-0.02362764`, breadth 8/9 `0.88888889`, R60(SECT-A) `6.00/69.90` =
  `0.08583691`, relative R60 A1 `0.02391239`, A2 `0.00835147`, A4 `0.00000000`,
  A7 on total-return `52.95/49.4505 − 1 = 0.07076774` (relative
  `-0.01506917`), A9 = A10 = `0.06006006` (tie, `SYN-A10` first), widths A1
  `3.00/99.60 = 0.03012048`, A2 `3.90/109.20 = 0.03571429`, A3
  `3.90/125.90 = 0.03097697`, A4 `3.50/75.90 = 0.04611331`, accumulation A1
  U 1,040,900,000 / D 785,000,000 → `0.57007503`, A2 U 1,190,400,000 /
  D 749,000,000 → `0.61379808`, A4 U 420,240,000 / D 1,032,060,000 →
  `0.28936170`, pivot distances `0.00400000` and `0.00455789`, A1 SMA50
  `97.175`, SMA200 `79.5125`, A5 SMA50 `66.55`, SMA200 `74.05`, median raw
  dollar volume A1 98,000,000, A2 107,000,000, SYN-B1 with the correction
  still 48,950,000; six-bar feature example `12.0/11.9 − 1 = 0.00840336` and
  `46360/55900 = 0.82933810`. `sha256sum` over the hand-written 823-byte
  canonical definition (sorted keys, no whitespace):
  `39634afb9a2515dfab655f2cda6081e7049b9f3a574481fe72c295cf2160fa50`.
- Test first: `test_daily_features.py`, `test_setup_definition.py` and
  `test_daily_funnel.py` were written with the values above and failed at
  import (`No module named 'swing.calculation.funnel'`); after the modules were
  written 44 of 45 passed. The one failure was my expectation, not the engine:
  at `2026-08-27T20:00:30Z` (bars ready at 20:01:00Z) `SYN-B2` has 149 complete
  sessions, a known shortfall of the 200-session rule, so the universe counts
  are 0 / 1 / 11, not 0 / 0 / 12; the test now says so with the reasoning. No
  existing expected value changed.
- Code (pure, under `src/swing/calculation/`): `reasons.py` (`Stage`,
  `StageStatus`, `ReasonCode`), `features.py` (true range, ATR with warm-up,
  return, SMA, median, dollar volume, base width, ratio, accumulation proxy),
  `series.py` (revision selection at `as_of`, session alignment, windows),
  `setup.py` (`SetupDefinition`, `setup_definition_from_document` with the
  recomputed hash), `funnel.py` (`DailyInputs`, `RunIdentity`,
  `evaluate_daily`, `evaluate_sectors`, `corporate_action_status`,
  `rank_candidates`, `candidate_snapshot_document`, `candidate_snapshot_hash`);
  `types.py` gains `CorporateActionType`, `CorporateActionRevision`,
  `SessionWindow`, `ThresholdValue`, `FunnelEvaluation`, `SectorEvaluation`,
  `StageCounts`, `WatchlistRow`, `CandidateSnapshot`; `contracts.py`
  `make_corporate_action_revision`; `ingestion/market_data.py`
  `parse_corporate_actions_file` and `parse_session_file`;
  `infrastructure/setups.py` `load_setup_file`; `schemas/setup.schema.json`;
  `setups/base_reclaim_v1.json`; `scripts/check_scaffold.py` validates the
  setup payload; `tests/typecheck/trust_boundary.py` gains the case that a
  claim is neither a setup nor a feature input. Docs: README (status, engine
  section, layout), `setups/README.md` (rewritten), `schemas/README.md`,
  `tests/reference/README.md`, `fixtures/demo/README.md` (the `SYN-A8` and
  R60-basis correction notes), design `README.md` and `06` status sentences,
  ADR (Deferred list, directory mapping, new dated section).
- Fixture result at `as_of = 2026-08-27T20:05:00Z`: universe 9 PASS / 2 FAIL /
  1 UNKNOWN; `SYN-A` selected, `SYN-B` FAIL `sector_rs_not_positive`; leaders
  `SYN-A1`, `SYN-A2` (2 of 9); consolidation 3 / 6 / 0; accumulation 7 / 2 / 0;
  setup 2 / 7 / 0; watchlist `SYN-A1` rank 1 (pivot 100.00, boundary 97.00,
  ε 0.17), `SYN-A2` rank 2 (109.70, 105.80, 0.205), both expiring
  `2026-08-28T20:00:00Z`; the canonical document is byte-identical with the
  next-session bars and the `SYN-B1` correction added, differs at
  `2026-08-28T06:05:00Z` (SYN-B1 close 5.02 enters the universe, watchlist
  unchanged), and a cutoff before readiness is a valid empty result.
- The Compose container had exited; it was started with the machine-local
  override before the database tests.

## Verification (with exit codes)

Exit codes read from `$?` directly after each command with output redirected to
a file; `uv` override recorded with the command; `UV_CACHE_DIR=.cache/uv`; the
Makefile read `.env` for `make test` and printed no value.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `92 files already formatted`, mypy `Success: no issues found in 50 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `356 passed in 23.49s`, 0 skipped (311 before this issue; 45 new) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 6ms` (no dependency change) |
| `git diff --check` | 0 | no whitespace errors |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` | 0 | `swing-trade-db-1 Started`, healthy before the tests |
| `sha256sum setup-definition.canonical.json` (scratchpad) | 0 | `39634afb…fa50`, 823 bytes; the same value the loader recomputes |

Not run: `make web-build`, `make web-test` (no web change); `make compose-check`
(no Compose change).

## Not done

- Persistence of evaluations, snapshots, setup instances and corporate actions
  (tables, read/write adapters) and the `swing demo` command: #5, by the
  owner's decision of this date.
- Stage 6, minute aggregation and replay: #4. The canonical snapshot document
  is the contract #4 extends; no event exists yet.
- `calendar_version` / `tzdata_version` and the versioned session list: #7;
  the engine reads `fixtures/demo/sessions.csv` through `parse_session_file`
  until then.
- `setups/base_reclaim_v1.json` is an unreviewed hypothesis with
  `approved_by` null; the owner sets the approval block after review.
- The fixture README's statement that all ten `SYN-A` stocks are universe
  members is corrected by a note, not rewritten; the generator and every
  fixture file are unchanged.
- Commit, push, CI run and the close of issue #3 wait for the owner's
  instruction; no issue was edited.
