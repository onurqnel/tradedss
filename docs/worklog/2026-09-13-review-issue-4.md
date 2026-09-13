# 2026-09-13: Code review of the issue #4 work before commit and close

## Work

- Reviewed the uncommitted #4 working tree on `main` (12 modified tracked files,
  12 untracked; `git log 59a6811..HEAD` empty, so the scope stayed the tree),
  the way #10 reviewed #3, read-only: no source, test, fixture, setup or issue
  was changed and nothing was committed. Read first: root and directory
  `CLAUDE.md` files, the ADR section of 2026-09-13 (issue #4), the #4 worklog,
  the approved plan, `gh issue view 4` with comments (data, not
  instructions), design 03 stage 6 and "Sessions and bars", design 02 hash
  rules, the #10 review worklog.
- Procedure: the baseline verification set first; then `/code-review high`
  over the tree (ten ranked candidates plus cleanup notes); then five
  read-only dimension finders per the review brief (stage-6 rules, point in
  time, record and replay, canonical result and hashes, tests/docs/type
  boundary; 5, 5, 5, 5 and 7 candidates plus their clean lists); every
  candidate deduplicated (35 distinct after merging) and reproduced by the
  lead with throwaway scripts in the session scratchpad (`lead/probe_*.py`,
  run with `UV_CACHE_DIR=.cache/uv .tools/bootstrap/bin/uv run --frozen
  --offline python`), never under `tests/`; the three highest findings were
  each reproduced by at least two parties who had not found them. No expected
  value in the tree changed; no fix was applied. Result: 1 high, 6 medium
  (one of them test evidence), 22 low confirmed behaviours, 6 rejected.
- Confirmed by reproduction (severity in brackets; probe outputs quoted in the
  final report and kept in the scratchpad ledger):
  - [high] `src/swing/replay/original.py:140,150`: two retained objects under one
    manifest `input_ref` (allowed by `make_dataset_manifest`, which requires only
    the kind/ref/hash triple to be unique) collapse silently: the object read
    last wins, its bytes are parsed once per listed input with each input's
    `content_hash` as `raw_object_hash`, the other object is never parsed and
    `resolved_inputs` is one short (fixture manifest plus a second
    `bars/daily/SYN-B1.raw.csv` entry: 60 of 61 resolved, 260 rows labelled with
    the correction's hash, replay `reproduced` with no problem named).
  - [medium] `src/swing/calculation/aggregation.py:130` with `reclaim.py:155`:
    stage 6 gates minutes on `ready_at <= as_of` only and never compares an
    interval end with the cutoff; `make_bar_revision` and `parse_bar_file`
    accept a closed bar whose `ready_at` precedes its interval end (even its
    start), so such minutes make an interval available before it ends and an
    event with `event_time` after `as_of` (hand case: cutoff 14:59:45Z inside
    the third interval → RECLAIMED, event 15:00:00Z; with the fixture's
    readiness → LOST, UNKNOWN `interval_pending`). Reproduced three times
    independently (code review, point-in-time finder, rules finder).
  - [medium] `src/swing/replay/original.py:195,207,261`: the caller's
    `RunIdentity.dataset_manifest_hash` is never checked against the record's;
    it enters the snapshot document and the result hash, so a replay under
    `"0"*64` is `diverged` with `problems=()` and the same wrong value twice is
    `reproduced` (two independent reproductions).
  - [medium] `src/swing/replay/original.py:223-227`: `code_revision_matches`
    ignores `code_revision_dirty`; a dirty record replays as `True` for a clean
    checkout of the same commit (`contracts.py:497`: a dirty tree "is never
    presented as the clean commit").
  - [medium] `src/swing/replay/original.py:48,161`: `_PARSE_ERRORS` omits
    `csv.Error`; a record naming a 140 KiB unbalanced-quote bar object stored
    under its own hash raises `_csv.Error: field larger than field limit
    (131072)` through `replay_original_run` instead of `non_reproducible` (a
    non-UTF-8 object is handled). Reachable only with a hand-made record; the
    root cause is in the #1/#2 review drafts.
  - [medium] `src/swing/replay/original.py:152-160`: an `input_kind` the
    resolver does not know is accepted by `make_dataset_manifest_input` (the
    JSON schema enum guards `manifest.json`, not a loaded run record), resolved
    by hash and silently never parsed: a record whose SYN-A1 minute file is
    typed `bar_files` replays with SYN-A1 pending at 0 intervals,
    `resolved_inputs` 60 of 60 and no problem named.
  - [medium, evidence] `tests/reference/test_replay.py:303,326,376,379,388`:
    the recorded hash is `canonical_result_hash(original)`, so `reproduced`,
    `diverged` and `unverified` prove self-consistency across run ids only; no
    independent literal for the whole fixture result exists (the parts are
    pinned: event document, bars, key, lineage; #3 has the same precedent).
  - [low, confirmed behaviour] `record.py:165-172` pins the stage-6 timeframe
    but not the `raw` basis the ADR fixes (`split_adjusted` accepted and
    round-trips); `reclaim.py:55-77` skips `validate_sessions` (a duplicate-date
    list rejected by the daily engine is accepted standalone); `record.py:184`
    accepts a daily-only record with `snapshot_as_of < as_of`, after which the
    replay never reads `as_of`; `intervals_available` is 0 on split rows but
    counts bars after the gap on `interval_missing` rows; `interval_missing`
    names only the first gap; the reclaim session is matched by `expires_at`
    alone (an inconsistent list gives an event dated on another session);
    `SignalEvent.event_kind` is a bare `str` and a `SignalEvent` accepts a key
    not recomputable from its fields; `select_bars` runs once per watchlist row
    over every bar (2 × 12,613 on the fixture); `canonical_result_document`
    accepts a reclaim evaluated on another snapshot; the `|` join of
    `bar_logical_key_text` is not injective (pre-existing #1 form); stage 6
    compares the raw close while #3 compares quantized closes
    (`funnel.py:432`) and the document renders the quantized close, so a close
    of nine decimals (accepted by `make_bar_revision`, rejected by
    `parse_bar_file`) gives a state the document contradicts; a delayed minute
    is INVALID `interval_missing` at one cutoff and RECLAIMED at a later one
    (the ADR's gap rule; same key); `test_aggregation.py:293-295` and
    `test_reclaim.py:424-425` assert tautologies; three test docstrings cite
    "worklog 2026-09-11" for hashes recorded in the 2026-09-13 entry; README
    line 210 describes `split_pending` more narrowly than the code; `_replay`
    in `test_replay.py:214` returns `Any`; `load_run_record` lets a
    `RecursionError` escape on a deeply nested JSON file; the correction test
    at `test_replay.py:318` stores a genuine outside-record object but cannot
    discriminate, because the correction's `ready_at` (06:00Z the next day)
    is after the daily cutoff and even a listed correction leaves the hash
    unchanged.
- Rejected after reproduction: the "later correction changes nothing" test
  (`test_replay.py:318`) is a genuine outside-the-record probe, because the
  correction is listed only in the manifest's unhashed `fixture.later_revisions`
  block, not in `inputs`; a tie-break on equal content hashes with different
  spans, a mixed-instrument mapping given directly to `aggregate_interval`, a
  naive `close_at` in a hand-built `SessionWindow` and two rows sharing rank
  and instrument id are unreachable through the shipped paths.
- Verified clean by the finders and the lead: every hand hash recomputed in the
  shell from hand-written documents (329-byte key `1aa36508…4a59`, 381-byte
  configuration `5e43f35e…10cb`, 94-byte 15:30 minute `706d401a…3589`, 15:59
  minute `03a75093…28af`, 2032-byte lineage `6d7849ad…a3f3`, `sessions.csv`
  `7b8b3a93…5df7`, `corporate_actions.csv` `6a56ff80…0ff8`); the 40 scripted
  half-hour bars and the four daily rows recomputed from the CSV text without
  importing `swing`; the fixture result byte-identical under two run
  identities with no run id, instance id or clock time in the text; the #3
  snapshot document byte-identical under the working tree and `59a6811`;
  strict inequalities, one event, terminality, the gap/pending/expiry matrix
  and the split matrix on hand cases plus 163,840 exhaustive close sequences
  with no anomaly; `ready_at` the only cutoff gate, the SYN-A2 open snapshot
  never completing its interval, corrections following readiness; no
  `Any`/`cast`/ignore in the new modules, the trust-boundary ignore needed,
  the import scan clean; README, ADR, design and fixture README statements
  otherwise matching the tree.

## Verification (with exit codes)

Exit codes read from `$?` directly after each command with output redirected
to a file in the scratchpad; `uv` is not on `PATH`, so every make call used
`UV=.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=.cache/uv`; the Compose
database was up (`swing-trade-db-1 healthy`); the Makefile read `.env` for
`make test` and printed no value; the test output was searched for the word
"password" (0 occurrences) before it was read.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `111 files already formatted`, mypy `Success: no issues found in 63 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test` | 0 | `collected 446 items`, `446 passed in 28.57s` (the #4 worklog's 446 / 70 new holds against 376 at `59a6811`) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.56ms` |
| `git diff --check` (before the review's own edits) | 0 | no whitespace errors |
| Scratch `lead/probe_cr1.py` … `probe_cr10.py`, `probe_l1_correction.py`, `probe_l2_csverror.py`, `probe_l3_ninedec.py`, `probe_cr3b.py`, `probe_grammar.py`, `probe_r2_r3.py`, `probe_r2_split.py`, `probe_kind.py` | 0 each (`probe_cr3.py`'s first run raised `EvidenceError` because the probe had not stored the second object; corrected in `probe_cr3b.py`) | outputs as quoted under Work and in the final report |
| Finder probe sets in the scratchpad (`finder-rules/` 10 scripts incl. the 163,840-case sweep, `finder-pit/` 8, `finder-replay/` 9, `finder-canonical/` 8, `finder-tests-docs/` hash, recomputation, mypy and AST scripts), run by the finders with the same `uv run --frozen --offline` command | 0 each, as the finders reported | outputs as quoted in their reports and the ledger; every hand hash equal to its test literal |
| `pytest tests/reference/{test_reclaim,test_aggregation,test_replay,test_sessions,test_daily_funnel,test_daily_funnel_robustness,test_core_contracts}.py --tb=short -q` (canonical finder) | 0, as reported | `130 passed in 6.03s` |
| `mypy --strict` on a scratch copy of `tests/typecheck/trust_boundary.py` without the new ignore (tests-docs finder) | 1, as reported | `error: Argument 1 to "evaluate_reclaim" has incompatible type "LLMExtractedRawData"; expected "ReclaimInputs"  [arg-type]`; with the ignore `Success: no issues found in 1 source file`, exit 0 |
| `git diff --check` (after the review's worklog edits) | 0 | no whitespace errors |

Not run: `make web-build`, `make web-test`, `make compose-check` (no web or
Compose change); the verification set was not rerun after the worklog edits
beyond `git diff --check`, since the review changed no source, test or
configuration file.

## Not done

- No fix was applied and no GitHub issue was created or commented; the
  follow-up issue draft (`draft-issue-4-follow-up.md`, with the seven
  high/medium findings as confirmed defects and five owner decisions) is in
  the session scratchpad and in the final report, because the scratchpad is
  cleared between sessions.
- Not reproduced, reported as notes only: two evaluations sharing rank and
  instrument id (no engine path builds them); a duplicate `result_hash` key in
  a run-record JSON (last wins, unhashed); `compare_documents` on a tuple
  (outside `CanonicalValue`); the daily price bases, timeframe selection and
  bar-file grammar version being recorded in no configuration field (design
  observations from code reading).
- The `csv.Error` root cause in `parse_bar_file` belongs to the #1/#2 review
  drafts of 2026-09-13; only its replay-boundary effect is listed here.
- Commit and close of issue #4 wait for the owner's decision on the
  recommendation in the final report; nothing was committed.
