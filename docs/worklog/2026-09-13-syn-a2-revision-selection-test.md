# 2026-09-13: Reference test for point-in-time revision selection on the SYN-A2 19:59 pair

## Work

- Trigger: the #1/#2 review note (issue #11, item 15): `swing ingest` loads
  inputs in manifest order, so for `SYN-A2` 1m 2026-08-28T19:59:00Z the closed
  bar has `bar_revision_id` 12567 and the open snapshot 12568; "newest by id"
  returns the snapshot. Checked `src/swing/calculation/{series,aggregation,
  reclaim,result,sessions}.py` and `src/swing/replay/*.py` for any selection
  or ordering by id, insertion or list position: none. `BarRevision` carries
  no id. The single selection point is `series.select_bars` (lines 45–67): it
  drops other feeds and timeframes, open bars, non-`ok` quality and
  `ready_at > cutoff`, then keeps per logical key the maximum of
  `_revision_order = (ready_at, received_at, content_hash)` (lines 98–99),
  first-seen on a full tie (identical content); `aggregate_interval` consumes
  that mapping by minute start; the replay concatenates files in manifest
  order, which the selection ignores (the point-in-time finder of the #4
  review had shown order independence). The remaining `sorted`/index uses are
  rank order, canonical key order and interval bounds. The existing
  `test_the_open_snapshot_cannot_complete_the_last_interval` lists the
  snapshot after the closed file (the "higher id" position) but not the
  reverse order and not a cutoff between the snapshot's readiness and the
  closed bar's.
- Measured before writing the test: the closed 19:59 row of
  `bars/minute/SYN-A2.2026-08-28.csv`
  (`110.70,110.70,110.70,110.70,2000,true,,2026-08-28T20:00:05Z,2026-08-28T20:01:00Z`)
  and the snapshot row of `…open-snapshot.csv`
  (`…,900,false,,2026-08-28T19:59:30Z,2026-08-28T19:59:30Z`); `sha256sum`
  over the hand-written 98-byte document
  `{"close":"110.70","high":"110.70","is_closed":true,"low":"110.70","open":"110.70","volume":"2000"}`
  → `00ce26f8c8532bea40fb12573bd0a8478e45fc2a90a125f9f19c12f46a749819` and
  over the snapshot's (`false`, `"900"`) →
  `5ae3bced16ef1598f1d5d9087b9da8a7fd65a6101dfbad5d4ceb35a5e968ff03`; the 30
  closed rows of 19:30–19:59 by `awk`: open 110.55, high 110.75, low 110.50,
  close 110.70, volume 60000, latest received 20:00:05Z, latest ready
  20:01:00Z (the generator's last half hour of `SYN-A2`).
- Test first: new file `tests/reference/test_revision_selection.py` (one
  test, a module fixture for the daily snapshot) asserts, for both list orders
  of the pair, the closed revision at cutoffs 20:01:00Z and 20:05Z and no
  revision at 19:59:45Z and 20:00:59Z; the derived last half hour (the hand
  OHLCV, 60000, 30 minutes, closing revision hash `00ce26f8…`, never
  `5ae3bced…`, received 20:00:05Z, ready 20:01:00Z) present at 20:05Z and
  absent at 19:59:45Z in both orders; stage 6 for `SYN-A2` UNKNOWN
  `interval_pending` in state ABOVE naming `2026-08-28T19:30:00.000000Z` with
  12 of 13 intervals and no event at 19:59:45Z, and EXPIRED `session_ended`
  with 13 consumed bars, the last close 110.70 and no event at 20:05Z. Red:
  the helper already implements the rule, so the test cannot fail on the tree;
  red was observed against a scratch pytest plugin
  (`scratchpad/syn-a2/mutant_newest_by_position.py`, loaded with `-p`, never
  under `tests/`) that replaces `select_bars` with the note's failure mode
  (the last-listed revision wins, no `is_closed` and no `ready_at` filter):
  the first selection assertion failed with the snapshot chosen (content hash
  `5ae3bced…`) instead of the closed bar (`00ce26f8…`). Green on the tree
  without the plugin. `ruff check --fix` (the import order) and `ruff format`
  were run on the new file only; the second lint item reported before
  formatting was no longer reported after it (most likely the over-long
  assertion line the formatter wrapped; the rule code was not kept). No
  existing expected value changed; the file is new, so it can be committed
  apart from the uncommitted #4 tree.

## Verification (with exit codes)

Exit codes read from `$?` after each command with output redirected to a file
in the scratchpad; `uv` is not on `PATH`, so every make call used
`UV=.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=.cache/uv`; the Compose
database was up; the Makefile read `.env` for `make test` and printed no value;
the test output was searched for the word "password" (0 occurrences).

| Command | Exit | Result |
|---|---|---|
| `sha256sum` over the two hand-written 98-byte documents (scratchpad `syn-a2/`) | 0 | `00ce26f8…9819` (closed), `5ae3bced…ff03` (snapshot) |
| `awk` over the 30 closed rows 19:30–19:59 of `SYN-A2.2026-08-28.csv` | 0 | `30 110.55 110.75 110.50 110.70 60000 2026-08-28T20:00:05Z 2026-08-28T20:01:00Z` |
| `PYTHONPATH=<scratchpad>/syn-a2 uv run --frozen --offline pytest -p mutant_newest_by_position tests/reference/test_revision_selection.py --tb=short -q` (red) | 1 | `1 failed in 0.62s`: `assert chosen == {KEY: {MINUTE_START: closed}}`, chosen `content_hash='5ae3bced…'`, expected `'00ce26f8…'` |
| `uv run --frozen --offline pytest tests/reference/test_revision_selection.py --tb=short -q` (green) | 0 | `1 passed in 0.63s` |
| `uv run --frozen --offline ruff check --fix` and `ruff format` on the new file | 0 | `Found 2 errors (1 fixed, 1 remaining)`, then `1 file reformatted`; afterwards `ruff check` `All checks passed!` and `ruff format --check` `1 file already formatted` |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `113 files already formatted`, mypy `Success: no issues found in 64 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `447 passed in 27.63s` (446 before; the one new test) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 5ms` |
| `git diff --check` (after the test and this entry) | 0 | no whitespace errors |

Not run: `make web-build`, `make web-test`, `make compose-check` (no web or
Compose change).

## Not done

- No source file changed: the selection rule was already implemented in
  `series.select_bars`; this change adds evidence only.
- The database-side ordering the note describes (`bar_revision_id` as a
  recency proxy in `swing ingest` or a future loader) is outside the
  calculation and replay packages; #5's loader must select through
  `select_bars` or an equivalent `ready_at`/`received_at`/`is_closed` query,
  never by id. Not filed; issue #11 item 15 already records the ingestion
  side.
- The red run used a scratch mutant, not a missing feature; the worktree at
  `59a6811` (no `select_bars`) would only give a collection error and was not
  used.
- Nothing committed; no issue edited.
