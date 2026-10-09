# 2026-10-09: Issue #28: `closed_intervals` takes a `SessionWindow` only; the test-only `derive_*` producers removed

## Work

- **Trigger.** M2-13 (#28), the first open work-order row once #35 closed; worked as
  `/work-issue 28`. Read first: the root `CLAUDE.md` and `src/swing/calculation/CLAUDE.md` (the
  only directory file the change touches), the issue (no comments), `docs/current-decisions.md`
  (Deferred and the Stage 6 area), the ADR `decimal-v1` and `utc-v1` sections, the #4, #7 and #12
  sections the issue quotes, the "Stage 6, sessions and calendar" row of the per-area table, the
  last two entries (#34, #35). No plan file: the issue fit one session. The issue's ADR line
  references, written at `dad6c8b`, have drifted by about 94 lines since the standing sections
  moved to the view on 2026-10-09: the #4 sentence is now `docs/architecture-decisions.md:756-759`,
  the #12 sentence `:988-991`, the #12 "Session list validated" bullet `:1037-1039`, #7 decision 1
  `:1489-1493`, the 2026-09-24 "ADR shape" bullet `:1788-1792`. That bullet, which the issue cites
  for linking the new section in the per-area table, was replaced by the 2026-10-09
  "Current-decisions view" section; the replacement keeps the table's ADR column as each area's
  index of records and adds that a change adding a dated section updates
  `docs/current-decisions.md` in the same change, so the row link stays and the view's Stage-6
  line comes with it. No conflict between the issue and the design was found. Issue #38 (M3-05)
  was read too, to see whether a planned issue needs `derive_*`: its direction computes the stop
  levels and the VWAP in `_walk` from the selected minutes.
- **Owner decisions (2026-10-09, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option).** (1) Open point 1: a dated ADR section under trigger 2 (the #4 union is a
  parameter of a fixed decision), not the one-line note. (2) Open point 2:
  `derive_interval_bars`, `derive_session_bar` and `_selected_minutes` leave `src/`. (3) The
  seams as the issue directs: `test_sessions.py` at `closed_intervals` over the fixture windows,
  `test_session_calendar_v1_contract.py` at `session_windows(calendar, day, day)`,
  `test_aggregation.py` and `test_revision_selection.py` through test-local compositions of
  `select_bars`, `closed_intervals`, `interval_bars_from_minutes` and `aggregate_interval`; the
  test-local session bar leaves the "last interval ended at `as_of`" rule to
  `interval_bars_from_minutes` over the last interval and holds no copy of it.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe28.py`, exit
  0, at `cb946c4` with the unchanged `src/`): `session_windows` over the packaged `nyse-v1`
  calendar projects no window for 2025-11-27, 2026-07-03 and 2027-12-24 (`market_session` gives
  `HOLIDAY` for each) and one window `2026-08-28T13:30:00+00:00`–`20:00:00+00:00` for 2026-08-28;
  the other rows of the acceptance criteria give 2026-01-15, 2025-11-03, 2026-03-06 and 2027-12-31
  at 14:30Z–21:00Z and 2025-10-31 and 2026-03-09 at 13:30Z–20:00Z (13 intervals each), 2025-11-28
  at 14:30Z–18:00Z and 2028-07-03 at 13:30Z–17:00Z (7 each). The SYN-A1 minutes shifted to be
  ready 30 s after their start, at 19:59:59Z: `select_bars` keeps all 390, `aggregate_interval`
  over the whole session returns a 390-minute bar, and `interval_bars_from_minutes` over the last
  interval returns `(None,)`, so only the cutoff rule leaves out the session bar. The compositions
  the rewrites use equal `derive_interval_bars` and `derive_session_bar` on twelve of the sixteen
  distinct inputs the tests pass (the four fixture sessions after their close; the cutoffs
  14:00:30Z, 14:01Z, 14:59:45Z and 19:59:59Z; the SYN-A2 pair in both list orders at 19:59:45Z
  and 20:05Z); Review 2 measured the other four.
- **The change.**
  - `src/swing/calculation/sessions.py`: `closed_intervals(session: SessionWindow, *, length)`
    reads the two bounds through `to_utc_instant` itself; `_bounds`, its `MarketSession` branch
    and the "lacks its open or close" raise are deleted, with the `MarketSession` and
    `SessionKind` imports. The positive-length, span and whole-number checks, their order and
    their error texts are unchanged. The module and function docstrings say where a
    `SessionWindow` comes from (`session_calendar.session_windows` in a run, the fixture list in
    the engine tests) and that a holiday yields no intervals because it has no window.
  - `src/swing/calculation/aggregation.py`: `derive_interval_bars`, `derive_session_bar` and
    `_selected_minutes` deleted, with the imports only they used (`Iterable`, `select_bars`,
    `closed_intervals`, `MarketSession`, `PriceBasis`, `SessionWindow`); the module no longer
    imports `series`. The module docstring says "minute-to-30-minute" and names
    `interval_bars_from_minutes` as the holder of the cutoff rule.
  - Tests, every one a **characterisation rewrite** (green against the unchanged `src/` before
    the deletion; no expected value changed):
    - `test_sessions.py`: `test_a_market_session_early_close_from_the_contract_yields_seven`
      deleted; `test_a_holiday_yields_no_interval` keeps only `session_on(SESSIONS, date(2025,
      11, 27)) is None` and builds no `MarketSession`; the module docstring gives the 13 / 7
      counts to the fixture windows, a holiday's 0 to its absent window and the other spans and
      the refusals to the hand-built `SessionWindow` values; `make_market_session` and
      `SessionKind` are no longer imported.
    - `test_session_calendar_v1_contract.py`: `test_a_trading_day_has_the_hand_written_utc_bounds`
      (nine cases) counts 13 / 7 over the window `session_windows(calendar, day, day)` projects,
      after asserting its `session_date`, `open_at` and `close_at` equal the hand-written UTC
      bounds; every `market_session` kind, exchange and version assertion stays.
      `test_a_holiday_has_no_bounds_and_no_interval` asserts the empty projection for the three
      holidays after the unchanged `HOLIDAY` and `(None, None)` assertions.
    - `test_aggregation.py`: `_derive` composes `select_bars` (through a new `_selected`),
      `closed_intervals` and `interval_bars_from_minutes`, the composition
      `reclaim.evaluate_reclaim` performs for each row (here at `as_of`, there at the row's
      `known_at`; Review 2); a new `_session_bar` returns
      `aggregate_interval` over the whole session (`Timeframe.DAY`) once
      `interval_bars_from_minutes` yields the last interval. Rewritten through `_session_bar`:
      `test_the_session_bar_equals_the_daily_row_the_fixture_ships` (four cases) and the second
      half of `test_no_bar_exists_for_an_interval_that_has_not_ended_at_the_cutoff` (its
      docstring adds that all 390 minutes are selected at 19:59:59Z); through `_derive`, besides
      that test's first half: `test_thirty_minute_bars_equal_the_scripted_half_hours` (four
      cases), `test_the_triggering_bar_carries_readiness_and_lineage`,
      `test_an_interval_is_unavailable_until_its_last_minute_is_ready`,
      `test_a_missing_minute_leaves_the_interval_unavailable_never_partial`,
      `test_the_open_snapshot_cannot_complete_the_last_interval` and
      `test_bars_of_another_feed_or_quality_are_ignored`, each body unedited.
    - `test_revision_selection.py`: the two `derive_interval_bars` calls of
      `test_the_open_snapshot_listed_last_never_beats_the_closed_revision` became `select_bars`
      and `interval_bars_from_minutes` over `closed_intervals(session)`.
  - Docs: `tests/reference/README.md` (`test_sessions.py` no longer names `MarketSession`),
    `fixtures/demo/README.md` (the daily/30-minute consistency check is `test_aggregation.py`'s,
    not the engine's), the per-area row (the new ADR section last in its ADR column, the `[w28]`
    definition after `[lr]`), the ADR section, `docs/current-decisions.md` (the Stage-6 "Bars"
    bullet cites #28 and states the 13 / 7 / none rule and the whole-number refusal; 447 lines,
    34,238 characters).
- **No case was observed red** (the issue's DoD): the rewrites are pins of behaviour that never
  depended on the `MarketSession` branch or on `derive_*`; their first run, against the unchanged
  `src/` (`git diff --stat -- src` empty), was green (`96 passed` over the four files; HEAD's
  copies collect 97 items in a detached worktree, the difference being the deleted test), and so
  was every run after the deletion. To show the session bar's 19:59:59Z case still needs `src/`'s
  rule (the issue's "must survive whatever the tests compose"), `<scratch>/probe28b.py` imports
  the rewritten test module and calls its `_session_bar`: `None` with the rule, a 390-minute bar
  closing at 101.00 with `aggregation.interval_ended` replaced in memory by `lambda interval,
  cutoff: True`.
- **The acceptance criteria, read against the result.** The import list "`closed_intervals` is
  imported by `reclaim.py`, `aggregation.py`, `tests/reference/test_sessions.py` and
  `tests/reference/test_session_calendar_v1_contract.py`" describes the tree before the deletion
  (the set the issue's own reproduction prints): with `derive_*` gone, `aggregation.py` has no use
  for it (an unused import fails `ruff`), and `test_aggregation.py` and
  `test_revision_selection.py` import it for their compositions. Every remaining caller passes a
  `SessionWindow`. The other criteria hold as written (Verification below).
- **Review against the issue** (`mattpocock-skills:code-review`, two read-only subagents; the
  issue body as the spec; the root and `calculation` `CLAUDE.md` files and decimal-v1/utc-v1 as
  the standards; the diff `git diff HEAD`, no untracked file then). Spec: no missing requirement
  and no scope creep; every acceptance criterion and In-scope bullet checked, the anchor's slug
  matches the heading, both replaced sentences are quoted verbatim, the importer reading above
  agreed, and the view edit is the 2026-10-09 rule's. Standards: no hard violation (the ADR only
  appended to, the view within its budget, the bounds through `to_utc_instant`). Taken, all
  wording: the `test_sessions.py` docstring gave the 13 / 7 counts to the hand-built windows too,
  which give 5, 1 or a refusal; "the three public calls `reclaim._evaluate_row` makes" (two test
  comments and the ADR draft) was imprecise, since `select_bars` runs in `evaluate_reclaim`'s
  cached `minutes_at` closure and `aggregate_interval` only inside `interval_bars_from_minutes`,
  so both comments and the ADR now name `reclaim.evaluate_reclaim` and the ADR gives
  `aggregate_interval` to the session bar; the `aggregation.py` module docstring still said
  "minute-to-daily" and "the engine holds this rule itself" (both axes); `sessions.py`'s "which
  holds none for a holiday" now reads "none for a holiday" after "projects"; the ADR's "(decision
  1: this section)" label and `_session_bar`'s "none exists until" were reworded; the view's
  "Bars" bullet gained the whole-number clause of the replaced #4 sentence (Spec). The
  suggestions not taken are under Not done.
- **Records.** The ADR section "`closed_intervals` takes a `SessionWindow` only; test-only
  aggregation helpers removed (2026-10-09, issue #28)", quoting the #4 and #12 sentences as
  replaced sentences; the historic #4, #7 and #12 text and the historic 2026-09-13 and 2026-09-15
  entries stay. `docs/design/06-mvp-scope.md`'s M2-13 row stays `open` until the owner closes
  #28. This entry and its row.
- **Review 2 (2026-10-09, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-28-review-prompt.md` on this tree at `cb946c4`; the prompt's step-0
  hashes held at its start and again after the interruption below. It ran the built-in
  `/code-review max`: ten finder angles, whose candidates its lead merged into fourteen (V1 to
  V14). While the lead's fifteen verifiers ran at once, the machine ran out of memory and the app
  quit, so the session took the candidates from the agents' transcripts, kept the five verdicts
  that had finished (V7, V10, V12, V13, V14) and verified the other nine itself, as lead. Its own
  evidence, one heavy run at a time, HEAD in a detached worktree, all before the fixes:
  - **No pin lost.** 25 in-memory mutants on code both trees share (in `closed_intervals`,
    `interval_ended`, `interval_bars_from_minutes`, `aggregate_interval` and `select_bars`; one a
    control), each over HEAD's four test files with HEAD's `src/` and over the tree's four with
    the tree's: the kill sets are equal, and per test the only failures on HEAD alone are those
    of the deleted `test_a_market_session_early_close_from_the_contract_yields_seven`. Three
    survive both sides and the whole non-database suite (`917 passed, 105 skipped`; `916 passed,
    105 skipped`): `aggregate_interval` without its `interval_end` check, its minute-timeframe
    check or its empty-interval return, none reachable through `select_bars` and
    `closed_intervals` and all older than #28. Two more, a 14 s and a 15 s slack in
    `interval_ended`, die on both sides in the same two tests.
  - **`closed_intervals` unchanged for every `SessionWindow`.** HEAD's `sessions.py`, loaded
    beside the tree's, on 21,361 windows (the fixture's 261; the calendar's 849 over its whole
    coverage; 251 hand cases: a close at and before the open, whole and partial spans, lengths
    from a microsecond to a day, zero and negative lengths, non-UTC and mixed offsets, naive and
    offset-less bounds, the datetime range edges; 20,000 random): 0 differences of result or of
    exception type and text; a count-off-by-one control differs on 11,139.
  - **The rewritten helpers equal `derive_*`.** HEAD's `aggregation.py`, loaded beside the tree,
    against the rewritten tests' `_derive` and `_session_bar`: equal on the four `_derive` inputs
    the first probe left out (the 389-minute set, the set without its last minute plus the open
    snapshot, another feed, a `suspect` minute, all at 20:05Z) and on 6,000 random variants
    (dropped, early, late, `suspect`, other-feed, open and corrected minutes, shuffled lists,
    other instruments' minutes, cutoffs on and around interval ends; 488 build a session bar):
    0 differences; `_session_bar` without its gate differs on 22.
  - **Stage 6 byte-identical.** Every `evaluate_reclaim` call of the non-database suite (78 from
    `test_reclaim.py`, 12 through `replay.original` in `test_replay.py`, 2 from
    `test_revision_selection.py`), dumped as a walk of every field, is byte-identical in order
    at HEAD and on the tree, as are the 128 `closed_intervals` calls made from `reclaim`.
  - **The record.** Both replaced sentences are verbatim (the #4 one whole, the #12 one to
    "claims"); the holiday sentence matches
    `test_reclaim.py::test_a_holiday_on_the_expiry_date_cannot_trigger` (`WAIT_ABOVE`, UNKNOWN
    `session_unknown`, 0 expected, 0 available); `[w28]` resolves to one heading; the counts (96
    against 97, 211, 916 and 105) and both probes reproduce. Outside the contract, a hand-built
    `MarketSession` now gets: a holiday, `AttributeError` (HEAD: no interval); a non-holiday
    with bounds, HEAD's intervals. mypy refuses the call (`arg-type`), so no guard.
  - **Findings and the owner's choices** (one round, each the recommended option). Taken, record
    only: the `git diff --name-only` row now records the `grep` that ran (V10); the "Measured"
    bullet says twelve of the sixteen inputs (V11); `uv lock --check --offline` runs again below,
    which the first review's re-run had left out (V12); the Not done bullet on markers (V14). Taken,
    comments and the ADR: the tests' "composition `reclaim.evaluate_reclaim` performs" comments
    and the ADR sentence now say reclaim selects and derives at the row's `known_at`, the cutoff
    capped at the close plus the completion wait (`reclaim.py:213-221`; V3: a minute ready later
    than that would give the two compositions different bars; every fixture minute is ready by
    then); the stale clause in `test_a_session_closing_at_its_open_is_refused` replaced, its code
    byte-identical (the acceptance criterion's "green unedited" was met during the change). The
    rest is under Not done. The review's own gap sweep never ran; the lead's (the session-list
    producers, the docstrings and READMEs naming the removed route) found nothing new.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout` and `ulimit -u` of the measured thread count (1,658 to 1,679) plus 1,000. The
Compose database was stopped at the start; it was started for the database runs and stopped again
after the last one. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe28.py` (the measurements above) | 0 | as listed under "Measured before writing code" |
| the four rewritten test files against the unchanged `src/` (`git diff --stat -- src` empty) | 0 | `96 passed in 1.54s` |
| the same four files and `test_reclaim.py` and `test_replay.py` after the `src/` change | 0 | `211 passed in 25.39s` (`test_replay.py` checks `BASELINE_RESULT_HASH` `aafd5feb…eaca5`, untouched) |
| `uv run --frozen --offline python <scratch>/probe28b.py` | 0 | `rule in place: None`; `rule disabled: (390, '101.00')` |
| `ruff format --check`; `ruff check` on the six touched Python files | 0; 0 | `6 files already formatted`; `All checks passed!` |
| `make … check` | 0 | `All checks passed!`, `201 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form) | 0 | `916 passed, 105 skipped in 32.13s` (HEAD: 917 passed, 105 skipped; one test deleted) |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0)`; `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`), `timeout 900`; `swing_test_%` counted after | 0; 0 | `1021 passed in 126.08s` (HEAD: 1022); `0` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.79ms` |
| `git diff --check` | 0 | no output |
| `grep -n "MarketSession\|SessionKind" src/swing/calculation/sessions.py`; `grep -rn "derive_interval_bars\|derive_session_bar\|_selected_minutes" src tests fixtures/demo/README.md tests/reference/README.md`; `grep -rn "import _" tests --include='*.py'` | 1; 1; 1 | no output for each (no match) |
| `git diff --name-only \| grep -E` over the names of the files the issue keeps unchanged (`session_calendar.py`, `contracts.py`, `types.py`, `series.py`, `funnel.py`, `reclaim.py`, `market_data.py`, `migrations/`, `golden_master.py`) | 1 | no output: `grep` found none of them (none touched) |
| `git worktree add --detach <scratch>/wt-head HEAD`; HEAD's four test files collected there with its own `src/` on `PYTHONPATH`; `git worktree remove --force` | 0; 0; 0 | `97 tests collected in 0.38s` |
| after the review's edits: `make … check`; `make … LOAD_ENV=: test` | 0; 0 | the same four lines as above; `916 passed, 105 skipped in 33.79s` |
| after them: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); `swing_test_%` counted after | 0; 0 | `1021 passed in 124.87s`; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1 | `All checks passed!`, `202 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0` |

Review 2 ran each heavy command alone, under `timeout` and `ulimit -u` of the measured thread
count (1,598 to 1,695) plus 1,000; HEAD's side ran with the repo's `.venv/bin/python` and the
worktree's `src/` first on `PYTHONPATH` (`swing.__file__` in the worktree). Scratch paths are
`<scratch>`.

| Command | Exit | Result |
|---|---|---|
| the step-0 check (`git rev-parse HEAD origin/main`, `git status --short`, both diff hashes, this entry's hash), at the start and after the interruption | –; – | as the prompt pinned both times: `cb946c4`, the 13 files, `9e10b5ff…`, `b1659ec9…`, `2df95192…` (the exits were not captured) |
| `git worktree add --detach <scratch>/wt-head HEAD`; HEAD's four test files there; the tree's four | 0; 0; 0 | a worktree of `cb946c4`; `97 passed in 2.30s`; `96 passed in 1.37s` |
| `<scratch>/diff28.py` (HEAD's `closed_intervals` beside the tree's) | 0 | 21,361 windows, 0 differences; the control differs on 11,139; the `MarketSession` cases as above |
| `<scratch>/run_mutants28.py` (25 mutants, both sides; a survivor's whole suite on both) | 0 | 22 killed on both sides (pytest 1 each, every marker naming its own side's file, no `SyntaxError`); 3 survived on both (`917 passed, 105 skipped`; `916 passed, 105 skipped`) |
| the dump plugin over the non-database suite: HEAD; the tree; `cmp` of the `evaluate_reclaim` lines | 0; 0; 0 | `917 passed, 105 skipped`; `916 passed, 105 skipped`; byte-identical, 92 calls, sha256 `cbc0954f…` |
| the built-in `/code-review max` | – | stopped in its verify phase when the app quit for lack of memory |
| `run_mutants28.py IE-slack14 IE-slack15` | 0 | both killed on both sides by the same two tests |
| `probe28.py` with HEAD's `src/`; `probe28b.py` on the tree | 0; 0 | the values under "Measured before writing code"; `rule in place: None`, `rule disabled: (390, '101.00')` |
| `<scratch>/equiv28.py <scratch>/wt-head 6000` | 0 | the four omitted inputs equal; 6,000 variants, 0 differences, 488 session bars, the control differs on 22 (a first run, whose variants built 7 session bars and gave the control nothing to see, was rebalanced) |
| `mypy --strict` on a scratch file passing a `MarketSession` to `closed_intervals` | 1 | `incompatible type "MarketSession"; expected "SessionWindow"  [arg-type]` |
| `git diff --name-only --` the nine paths of the row above (V10) | 0 | no output |
| the four test files, `test_reclaim.py` and `test_replay.py` | 0 | `211 passed in 42.52s` |
| after the fixes: `ruff format --check`; `ruff check` on the three edited test files | 0; 0 | `3 files already formatted`; `All checks passed!` |
| `make … check` | 0 | `All checks passed!`, `202 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form) | 0 | `916 passed, 105 skipped in 59.35s` |
| `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 8ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | –; 0; 0 | `Exited (0)` (its exit was not captured); `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`, output through `grep -iv password`); `swing_test_%` counted after | 0; 0 | `1021 passed in 217.47s`; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit before the commits, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'`; `grep -n 'ponytail:'` on this entry | 0; 0; 1; 1; 0 | `All checks passed!`, `202 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0`; four lines, the two rows that record the searches and the two lines of the Not done bullet |

The close-out (part B of the review prompt, on the owner's yes):

| Command | Exit | Result |
|---|---|---|
| `git fetch origin`; `git rev-parse HEAD origin/main`; `gh repo view onurqnel/swing-trade --json visibility` | 0; 0; 0 | both `cb946c4`, nothing pending; `PRIVATE` |
| `git add` of the eight files; `git commit -F …` | 0; 0 | `083cec1` the code, tests and READMEs (8 files, 86 insertions, 171 deletions) |
| `git add` of the five record files; `git commit -F …` | 0; 0 | `230f8d1` the ADR section, the view, the per-area row, this entry and its row (5 files, 337 insertions, 3 deletions) |
| `git push origin main` | 0 | `cb946c4..230f8d1` |
| `gh run list --branch main` until the run for `230f8d1` appeared; `gh run watch 38004794412 --exit-status`; `gh run view 38004794412 --json status,conclusion,headSha`; `gh run view 38004794412 --log` | –; 0; 0; 0 | run `38004794412` (the list's exit was not captured); `completed`, `success`, `230f8d1e…`; its log: `All checks passed!`, `202 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `916 passed, 105 skipped in 44.18s` (no database in CI) |
| the closing comment checked against this entry (one point taken: the acceptance criteria name one holiday test, not two); its hygiene grep (`passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad`, agent ids); `gh repo view … --json visibility`; `gh issue close 28 --reason completed --comment …`; `gh issue view 28 --json state,stateReason,closedAt,comments` | –; –; 0; 0; 0 | every count `0` (the grep exits were not captured); `PRIVATE`; `CLOSED`, `COMPLETED`, `2026-10-09T23:32:23Z`, `issuecomment-6091044481`, the posted body equal to the checked draft |
| `docs/design/06-mvp-scope.md`: M2-13 `open` → `closed`, its Blocked-by cell `–` | – | the next open row is M2-14 (#29); 14,551 characters |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `202 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **Review 2's points not chosen or refuted.** V1: the `aggregation.py` module docstring states
  the #3 selection rule, which no function of the module applies any more (the caller does, as
  `interval_bars_from_minutes`' own docstring says); the owner did not choose the clause naming
  `series.select_bars`. V4 (one helper for the two inline pairs in `test_revision_selection.py`)
  and V5 (`_session_bar` gating on `interval_ended` directly): decision 3 chose the seams, and
  the equivalence run shows the gate holds the rule. V6: the public `aggregate_interval` holds
  no cutoff rule, as at HEAD; a later issue that builds bars of another length meets it. V8
  and V9 repeat the first review's suggestions below. V7 and V13: refuted by their verifiers.
- **The built-in `/code-review max` of Review 2** did not finish: its verify phase and gap
  sweep stopped when the app quit for lack of memory; the lead verified the open candidates and
  swept itself (Review 2).
- **Review suggestions not taken (judgement calls):** renaming
  `test_a_holiday_yields_no_interval` (the acceptance criteria name it); `_selected` →
  `_selected_minutes` (the issue's grep criterion must find no `_selected_minutes` under
  `tests`); keeping one of the three sentences on where a `SessionWindow` comes from (the issue's
  In scope asks both `sessions.py` docstrings to state it, and `types.SessionWindow` is out of
  scope); the Duplicated Code, Speculative Generality (`aggregate_interval`'s `timeframe` takes
  `DAY` in tests only) and Shotgun Surgery smells, which the reviewer itself suppressed under the
  decisions and the root "Working protocol"; and the #12 quote ending at "claims", the span the
  issue quotes.
- **The CI run of the commit recording the close-out** (this entry's last rows and the M2-13
  row): it starts after this edit, so it is reported in the session's report, not here.
- **`make web-build`, `make web-test`, `make compose-check`:** not run; no web or Compose file
  changed.
- **`ponytail:` markers:** none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`; in the
  one untracked file, this entry, `grep -n 'ponytail:'` finds only this bullet and the
  Verification rows that record the two searches.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist; the
  tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
