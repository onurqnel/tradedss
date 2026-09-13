# 2026-09-13: Issue #12, the stage-6 and replay review follow-up (#4 findings)

## Work

- Ran `/work-issue 12` in plan mode: root and directory `CLAUDE.md` files
  (calculation, replay, ingestion), issue #12 with no comments (data, not
  instructions), the ADR (Deferred, the #4 and #11 sections), design 03
  stage 6, the design README and `06` rows for #12, the four latest worklog
  entries, and the modules and tests the issue names. The open item and the
  three either/or acceptance criteria were put to the owner and taken (all
  the recommended option); an independent read-only plan review then found
  that one rationale I had given was false (a minute delayed past the
  session's last interval still flips INVALID `interval_missing` into
  RECLAIMED at a later cutoff under either rule) and that two decided rules
  break existing hand-valued tests, so the three affected choices were put
  again with the corrected facts and confirmed: the session-complete gap rule
  with the caveat that #5 never persists `interval_missing` as final; the
  eight-decimal contract bound with a changed `test_core_contracts.py`
  expectation; the input-kind vocabulary with a re-derived
  `test_manifest_contract.py` hand hash. Also decided: a run identity naming
  another dataset manifest is `incompatible`; a dirty record matches no
  revision (`False`). Plan `~/.claude/plans/12-goofy-reef.md`.
- Measured before writing code (CPython 3.14, uv 0.12.10 at
  `.tools/bootstrap/bin/uv`, `UV_CACHE_DIR=.cache/uv`, scratch
  `probe_stdlib.py`): `Decimal("100.123456789").as_tuple().exponent == -9`,
  `"100.12345678"` → `-8`, `"1E-9"` → `-9`, `"100"` → `0`,
  `"9.9382716075"` → `-10`, `"100.5"` → `-1`, every exponent an `int`
  (typeshed types it `int | Literal[...]`, hence the `isinstance` guard);
  `all([])` is `True`; `dataclasses.replace` moves a `BarRevision`'s
  `ready_at` before its `interval_end` and `select_bars` then selects it at a
  cutoff 45 s into the minute (the defect reachable past the constructor);
  `replace(bar, high=Decimal("10.0617283925"))` keeps ten decimals; the
  current tree's `make_bar_revision` accepted ten decimals; a 140,258-byte bar
  file with an unbalanced quote raises `csv.Error: field larger than field
  limit (131072)` in `csv.reader` and `BarFileError: row 2: the csv structure
  is invalid: …` in `parse_bar_file` (the #11 root fix); the current resolver
  on the fixture manifest plus a second `bars/daily/SYN-B1.raw.csv` input
  under the correction's hash `60b8389e…c37f` reported 60 resolved objects,
  260 rows under the correction's hash, 260 under `e16b0b99…27fc`, and the
  correction's close `5.02` absent (defect 1 reproduced). Hand counts by
  `grep -c`: `SYN-B1.raw.csv` 260 rows, the correction file 3 rows (one per
  basis), `SYN-A1.raw.csv` 260 rows all `SYN-A1,1d,raw` with the last row
  `2026-08-27` ready `20:01:00Z` and none ready after the daily cutoff,
  `next_session/daily.raw.csv` 15 rows all `2026-08-28` ready
  `2026-08-28T20:01:00Z`; the 14:03 minute of `SYN-A1` is `100.38 / 100.38 /
  100.37 / 100.37` ready `14:05:00Z`, the last minute ready `20:01:00Z`.
  `reclaim_snapshot_document` has the six keys `as_of`, `session_date`,
  `feed`, `price_basis`, `timeframe`, `evaluations` (read from `result.py`).
  `sha256sum` over the rewritten 413 hand bytes of the manifest-contract test
  (`"input_kind":"bar_file"`) → `c48712a9d0397e5026fd14f0002ee9efbe0a73d0
  b4156012b6cee97797e81c10`.
- Test first (16 new cases, hand values): `test_core_contracts.py` (more than
  eight decimals in a close or a volume is a `ContractError`),
  `test_manifest_contract.py` (the six-name vocabulary equals the schema enum
  and the ingestion table; `bar_files` refused), `test_aggregation.py` (no bar
  for an interval that has not ended at 14:59:45Z, no session bar at
  19:59:59Z), `test_reclaim.py` (the delayed 14:03 minute across cutoffs in
  two variants, the validated session list, minutes usable before their end,
  a hole pending while the last interval is unavailable, every hole a gap once
  it is), `test_replay.py` (two objects under one ref → 61 resolved, 260 and 3
  rows under their own hashes, closes `4.99` and `5.02`; a run identity
  naming another dataset → `incompatible`; a dirty record → `False`; the csv
  object → `non_reproducible`; `bar_files` → `RecordError` on load; the
  daily-only and `raw`-basis record rules). Red: `test_manifest_contract.py`
  failed at collection (`cannot import name 'DATASET_INPUT_KINDS'`); the
  other five files `14 failed, 108 passed`, each failure the predicted one
  (DID NOT RAISE, `interval_missing` where `interval_pending` was expected,
  `60 == 61`, `UNVERIFIED is INCOMPATIBLE`, `True is False`). Two new cases
  were green before any code and are recorded as such: the csv object
  (root cause closed by #11, the test pins the replay boundary) and the
  minute delayed to 20:30Z (INVALID at 20:05Z, RECLAIMED at 20:35Z under both
  rules). One of my own new assertions was wrong before it ever passed (the
  reclaim bar is ready at 16:01Z, so a cutoff of 15:15Z cannot reclaim) and
  was corrected to explicit later cutoffs (20:05Z, 20:35Z).
- Code: `contracts.py` (`DATASET_INPUT_KINDS`, `make_dataset_manifest_input`
  vocabulary check, `_contract_decimals` on the five OHLCV values,
  `require_sha256` public); `aggregation.py` (`interval_bars_from_minutes`
  with `interval.end <= cutoff`, `derive_session_bar` `None` before the
  close); `reclaim.py` (`RECLAIM_TIMEFRAME`, `RECLAIM_PRICE_BASIS`,
  `validate_sessions`, one `select_bars` per run, the session-complete gap
  rule naming every unavailable start); `replay/record.py` (constants
  imported from `reclaim`, `require_sha256` inside the error boundary, the
  daily-only `as_of` rule, the `raw` basis rule, the private sha256 helper
  deleted); `replay/original.py` (payloads keyed by (kind, ref, hash), the
  retained-only kinds named and any other a `ContractError`, the dataset
  hash in `compatibility_problems` and `evaluate_recorded_inputs`, a dirty
  record → `False`). Test-only cleanups: both selection functions asserted
  against the shipped row counts instead of each other, the two document
  tautologies replaced by hand literals, four docstring pointers to the
  2026-09-13 worklog, `_replay -> ReplayOutcome`. Expected-value changes,
  each for the owner's own commit: `test_core_contracts.py`
  `test_ohlcv_stays_unquantized` (`100.12345678` and `100.5` instead of the
  now-refused `100.123456789`); `test_manifest_contract.py` (kind `bar_file`,
  `DATASET_HASH` `b623408e…0141` → `c48712a9…1c10`). The ATR robustness tests
  keep every hand value by injecting the ten-decimal ranges with `replace`.
  No fixture literal of #4 changed (event key, lineage and configuration
  hashes, demo dataset hash).
- Documents: README "Stage 6, events and replay (#4)" (gap rule, `missing`,
  `split_pending` wording, the cutoff and decimal bounds, the record rules,
  the replay's triple keying, dataset-hash `incompatible`, dirty record),
  `tests/reference/README.md`, the ADR section "Stage-6 and replay review
  follow-up (2026-09-13, issue #12)", this entry and its index row.
- Low items taken into #12 on the owner's instruction after the first report
  (the review's item 8 list, not the issue's "In scope" list). Measured first
  (scratch `probe_low.py`): `json.dumps` renders a `StrEnum` member as its
  value (`{"event_kind":"reclaim_observed"}`), so the enum changes no canonical
  byte; 1,000 and 10,000 nested JSON arrays parse, 100,000 nested arrays or
  objects raise `RecursionError` ("Stack overflow (used 8152 kB) while
  decoding a JSON array"). Test first (5 cases): `test_core_contracts.py` (a
  `|` in an instrument id or feed is refused by `make_bar_key` and
  `make_instrument`), `test_reclaim.py` (`event_kind is
  EventKind.RECLAIM_OBSERVED`, `signal_event_key` reproduces `EVENT_KEY`, the
  document refuses a replaced key and a replaced pivot; rows stopped by an
  absent corporate-action source or a pending split report 13 available bars
  at 20:05Z and 5 at 16:01Z), `test_replay.py` (a 100,000-deep file is a
  `RecordError` naming the nesting). Red: `test_reclaim.py` failed at
  collection (`cannot import name 'EventKind'`), the other two files
  `2 failed, 57 passed` (DID NOT RAISE on the separator; the nested file's
  `RecursionError`). Code: `reasons.EventKind`, `SignalEvent.event_kind:
  EventKind`, `reclaim.signal_event_key` and the check in
  `result.signal_event_document` (rendering `.value`), `_require_key_text` in
  `contracts.py` for `make_bar_key` and `make_instrument`,
  `intervals_available` computed before the corporate-action and split
  outcomes, `RecursionError` → `RecordError` in `load_run_record`. The
  existing assertion `event.event_kind == EVENT_KIND_RECLAIM ==
  "reclaim_observed"` was restated as `is EVENT_KIND_RECLAIM` plus
  `.value == "reclaim_observed"` (strict mypy `comparison-overlap`); the
  expected text is unchanged. Documents: README (event vocabulary, key check,
  key-text injectivity, `intervals_available`, the nested file), the ADR
  bullet "Low items taken into #12", `tests/reference/README.md`.
- Code review (`/code-review high` over the working tree, on the owner's
  instruction): the forked skill returned before its lead phase both times it
  was invoked, so the eight finder angles ran twice (16 reports: line-by-line,
  removed-behaviour, cross-file, efficiency, reuse, simplification,
  conventions, altitude) and I acted as the lead: deduplicated, reproduced by
  reading and by probe, decided each. Accepted and fixed, test first where a
  behaviour changed (5 new cases red then green: the engine refuses a
  non-`raw` basis; a non-UTF-8 record file is named as such; a dirty current
  checkout matches nothing; the separator rule covers the manifest's
  instrument ids and feed; a 23-digit close is refused by
  `quantize_contract_value` before any range check): the mis-attached constant
  docstring; `_MIN_EXPONENT` derived from `CONTRACT_QUANTUM`; the width check;
  `_require_key_text` in all six instrument-id constructors and the manifest
  feed; the unreachable `ContractError` inside the resolver's own error
  boundary removed with `_RETAINED_ONLY_KINDS`; the dataset-identity rule in
  one helper; `_event` building the key through `signal_event_key` and the
  `EVENT_KIND_RECLAIM` alias dropped; `available` passed into `_walk` and the
  unavailable tail computed once; `interval_bars_from_minutes` taking the
  intervals already derived and the one `sessions.interval_ended` predicate;
  `make_run_record`'s reclaim rules as a flat chain; `canonical_result_hash`
  inside the replay's error boundary; `current_code_revision_dirty`; the two
  replay tests reusing the module archive; `_range_bar`'s content hash
  recomputed over the injected texts; the snapshot document's fourteen keys
  pinned by a hand literal (the deleted whole-document equality had pinned the
  embedding); the `wc -l` comment aligned with the `grep -c` count; the
  docstring and ADR clarified that a hole after a terminal state changes
  nothing (`["50.30", "49.70", "50.30", None, "50.40"]` reclaims). Recorded as
  a consequence, not fixed: a session whose last interval never becomes
  available keeps its rows pending forever (no completeness signal but the
  bars exists; #7/#5 follow-up). Rejected: payloads keyed by hash alone (the
  decision names the triple); the cutoff guard in `select_bars` (the decision
  names the aggregation); a finality field (canonical-output contract change,
  #5); an `InputKind` enum (a follow-up); a watchlist filter in `select_bars`
  (performance, #5/#6); deriving the run hash from the record (owner chose
  `incompatible`); a readiness re-check inside `interval_bars_from_minutes`
  (a second copy of the selection rule); counting availability without
  aggregating (a second definition of "available"); `setup_instance_id`'s
  `:` join in the #3 funnel (a #3 form, follow-up). Low items the finders
  raised about ingestion (`_PRICE_TEXT` already bounds file text) needed no
  change.
- Working notes: the first `make check` found Ruff `B007` (a loop variable my
  rewrite left unused) and five `E501` lines in the new tests (`ruff format`
  rewrapped them); the second found two mypy errors from a `**{field: …}`
  construction in a new test, rewritten as two explicit calls; after the low
  items the fourth found the `comparison-overlap` above. The recorded runs are
  the ones after those fixes. The Compose database was `healthy`
  throughout; the test output was searched for the word "password" (0) before
  it was read.

## Verification (with exit codes)

Exit codes read from `$?` directly after each command with output redirected
to a scratch file; `uv` is not on `PATH`, so every call used
`UV=.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=.cache/uv` under `ulimit -u
2000` and `timeout 600`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python probe_stdlib.py` (scratch, before the code) | 0 | the measurements listed under Work |
| `sha256sum manifest_hand_bytes.json` (scratch, 413 bytes) | 0 | `c48712a9…1c10` |
| `uv run --frozen --offline pytest tests/reference/{test_core_contracts,test_manifest_contract,test_daily_funnel_robustness,test_aggregation,test_reclaim,test_replay}.py -q` (before the code) | 2 | `ImportError: cannot import name 'DATASET_INPUT_KINDS'`, `1 error during collection` |
| the same without `test_manifest_contract.py` (before the code) | 1 | `14 failed, 108 passed in 15.32s` |
| the six files after the code (first run) | 1 | `1 failed, 148 passed`: my own later-cutoff assertion, corrected |
| the six files after the correction | 0 | `149 passed in 10.57s` |
| `make UV=.tools/bootstrap/bin/uv check` (first run) | 2 | Ruff `Found 6 errors` (`B007`, 5 × `E501`) |
| `make UV=.tools/bootstrap/bin/uv check` (second run) | 2 | mypy `Found 2 errors in 1 file` (`test_core_contracts.py:141`) |
| `make UV=.tools/bootstrap/bin/uv check` (after the six defects and item 8) | 0 | `All checks passed!`, `117 files already formatted`, mypy `Success: no issues found in 64 source files` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (after the code, before the mypy fix) | 0 | `571 passed in 48.04s`, 0 skipped |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (after the six defects and item 8) | 0 | `collected 570 items`, `570 passed in 44.52s`, 0 skipped |
| `uv run --frozen --offline python probe_low.py` (scratch, before the low-item code) | 0 | the StrEnum rendering and the recursion depths listed under Work |
| `uv run --frozen --offline pytest tests/reference/{test_core_contracts,test_reclaim,test_replay}.py -q` (before the low-item code) | 2 | `cannot import name 'EventKind'`, `1 error during collection` |
| the same without `test_reclaim.py` (before the low-item code) | 1 | `2 failed, 57 passed in 8.63s` |
| the three files after the low-item code | 0 | `92 passed in 9.13s` |
| `make UV=.tools/bootstrap/bin/uv check` (after the low items, first run) | 2 | mypy `Found 1 error in 1 file` (`test_reclaim.py:218` `comparison-overlap`) |
| `make UV=.tools/bootstrap/bin/uv check` (after the low items) | 0 | `All checks passed!`, `118 files already formatted`, mypy `Success: no issues found in 64 source files` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (after the low items) | 0 | `collected 574 items`, `574 passed in 62.24s`, 0 skipped |
| `uv run --frozen --offline pytest tests/reference/{test_core_contracts,test_reclaim,test_replay,test_daily_funnel_robustness,test_aggregation}.py -q` (review cases, before the review code) | 1 | `15 failed, 112 passed`: DID NOT RAISE on the basis and the separator, `TypeError` on the new `current_code_revision_dirty` argument (12 cases through `_replay`), the UTF-8 message |
| the same plus `test_sessions.py` after the review code | 0 | `138 passed in 14.31s` |
| `make UV=.tools/bootstrap/bin/uv check` (recorded) | 0 | `All checks passed!`, `118 files already formatted`, mypy `Success: no issues found in 64 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` (recorded) | 0 | `collected 576 items`, `576 passed in 54.88s`, 0 skipped (554 before this issue; 22 new) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 3ms` |
| `git diff --check` (after the code and the documents) | 0 | no whitespace errors |

Not run: `make web-build`, `make web-test`, `make compose-check` (no web or
Compose change).

## Not done

- Commits, push, CI run and the close of #12 follow on the owner's
  instruction of 2026-09-13 and are recorded in the entry of that step. The
  two expected-value changes are committed first, each alone (both pass on
  the previous code as well), then the code with its tests (the six defects,
  item 8, the four low items and the review fixes in one commit, since they
  interleave in the same functions; the test-only cleanups ride with it),
  then the documents.
- Of the review's low items only the `|` form of `bar_logical_key_text`
  itself is untouched: the separator is now refused inside the parts, the
  text form and every hand literal stay.
- The gap rule keeps `interval_missing` non-final across cutoffs (recorded in
  the ADR for #5); a rule that never flips, and one that ends a row whose
  last interval never arrives, would need the session's data to be declared
  complete by something other than its bars, which no issue owns.
- Follow-up candidates the review named outside #12: an `InputKind` enum
  across schema, ingestion and contract; the precision bound for setup
  thresholds and dividend amounts (the same rendered-versus-compared class);
  the `:` join of `setup_instance_id` in the #3 funnel; a watchlist filter in
  `select_bars`; a finality field for #5.
- Persistence and the `swing demo/replay/verify` commands (#5), the calendar
  (#7), the end-to-end acceptance (#6).
