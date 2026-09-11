# 2026-09-11: Issue #10, the daily funnel review follow-up

## Work

- A high-effort `/code-review` over `d145d33..b234440` (eight finder agents, each
  candidate deduplicated and reproduced against the committed engine by the
  session) found defects the fixture cannot show. Issue #10 was opened on the
  owner's instruction with the confirmed findings as acceptance criteria and
  placed before #4 in the work order. Three questions the review raised were put
  to the owner and answered (all the recommended option): keep the exclusion of
  an UNKNOWN universe member from the sector population; round derived values
  once from the unquantized ATR; move the positive-RS20 rule and the
  instrument-type filter into the hashed setup file. Recorded in the ADR section
  "Daily funnel review follow-up (2026-09-11, issue #10)".
- Measured before writing code (CPython 3.14.7, uv 0.12.10 at
  `.tools/bootstrap/bin/uv`, `UV_CACHE_DIR=.cache/uv`): the quantum of a close
  from `as_tuple().exponent` (`37.46` → 0.01, `66.66666667` → 1E-8, `100` → 1);
  the integer cross-multiplication `|raw × Π old − adjusted × Π new| ≤
  quantum(adjusted) × Π new` accepts a 3:2 split with `66.66666667` and a
  cents-rounded 2:1 (`74.91` / `37.46`), rejects `74.91` / `37.60` and an
  unadjusted `10` / `10` under 2:1, and accepts `40` / `10` under two 2:1
  splits; epsilon from `1.234567895` rounds the same once or twice
  (`0.12345679`), but the ratio `0.123456785 / 0.2` gives `0.61728392` once and
  `0.61728390` from quantized inputs; on the 21-bar synthetic series (true range
  0.2 for fifteen ranges, then `0.123456785` five times) ATR5 → `0.12345678`,
  ATR20 `0.18086419625` → `0.18086420`, ratio once `0.68259383` versus twice
  `0.68259379`, epsilon `0.01808642`; canonical JSON of a list value is
  `["common_stock"]`. `sha256sum` of the hand-written canonical definition with
  the two new fields: 887 bytes,
  `ffaaf7a90ca06aeadef5a5419fd35a0473fd1f38bf5a129aec0123925908ca61`.
- Test first: `tests/reference/test_daily_funnel_robustness.py` (18 cases: a
  missing benchmark, one missing historical bar, two consistent splits, a 3:2
  split, a cents-rounded and a wrong adjusted close, a split before the session
  list, the fixture's split counts, the feed filter at unit and engine level,
  equal and inverted windows for the three pairs, a holiday row with bounds, a
  holiday row without bounds, an `open_at` off its date, a sector without proxy,
  the once-rounded ATR ratio and epsilon at feature and engine level) failed 16
  of 18 before the fix (the two holiday/skip cases passed already) and all pass
  after. No existing hand-computed value changed for the defect fixes; the
  fixture watchlist and canonical document are unchanged by them.
- Corrected expectation, recorded separately as #10 asked: the 2026-09-11 #3
  entry adopted the universe counts `(0, 1, 11)` and SYN-B2 history `149` at
  the `20:00:30Z` cutoff after the engine disagreed with the hand-written
  `(0, 0, 12)`. Independent derivation: SYN-B2 has 150 rows (fixture README),
  the cutoff session's bar is ready at 20:01:00Z, so 149 complete sessions are
  known at 20:00:30Z and can never reach 200; the failure is known data, not
  missing data, and FAIL precedes UNKNOWN by the recorded precedence rule.
- Commits (local, not pushed): `9035145` documentation corrections and the
  work-order placement of #10; `d8528f8` the defect fixes with the robustness
  tests, the shared schema loader (`swing.infrastructure.schemas`), public
  `require_text`/`optional_text`, `parse_calendar_date`, one decimal context
  per window, `_append`/`_last_close`/`_sma`, the rebuilt `evaluate_sectors`
  and setup builder; `c44644a` the setup-definition change
  (`universe.instrument_types`, `sector.min_relative_strength`, new hash) with
  the only moved fixture value, the universe stage counts 9 / 2 / 1 → 9 / 5 / 1
  (the three ETFs are now evaluated and fail the type rule), whose rationale is
  that definition change.

## Verification (with exit codes)

Exit codes read from `$?` after each command with output redirected to a file;
`uv` override recorded with the command; `UV_CACHE_DIR=.cache/uv`; the Compose
database was up (`swing-trade-db-1 healthy`); the Makefile read `.env` for
`make test` and printed no value.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` (after `d8528f8`) | 0 | `All checks passed!`, `96 files already formatted`, mypy `Success: no issues found in 52 source files`, `Validated … 3 JSON schema(s), and 3 payload(s).`, Prettier clean |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (after `d8528f8`) | 0 | `374 passed in 41.84s` (356 before; 18 new) |
| `make UV=.tools/bootstrap/bin/uv check` (after `c44644a`) | 0 | same five lines |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (after `c44644a`) | 0 | `376 passed in 41.76s` (two new rejection cases) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 6ms` |
| `git diff --check` (before each commit) | 0 | no whitespace errors |
| `sha256sum setup-definition-v1b.canonical.json` (scratchpad) | 0 | `ffaaf7a9…ca61`, 887 bytes; the value the loader recomputes |
| `gh issue create` (#10) | 0 | https://github.com/onurqnel/swing-trade/issues/10 |

Not run: `make web-build`, `make web-test` (no web change); `make compose-check`
(no Compose change).

## Not done

- Push, CI run, and the comment and close of issue #10 wait for the owner's
  instruction; the three commits are local.
- The efficiency items the review marked as scale-only (a per-stock feature
  memo across stages, caching the compiled schema validator) are not done; the
  context-per-window and grouped-membership changes are.
- `SessionWindow` stays the engine's session type until #7 decides whether
  `MarketSession` replaces it; `calendar_version`/`tzdata_version` are still
  absent from the snapshot.
- `approved_by` in `setups/base_reclaim_v1.json` stays null; the owner reviews
  the hypothesis.
