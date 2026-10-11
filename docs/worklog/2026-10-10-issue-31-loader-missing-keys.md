# 2026-10-10: #31 follow-up C1: the loader's two missing-key refusals pinned

## Work

- **Trigger.** Part C item C1 of the owner's #31 review prompt, chosen in part A's round
  (2026-10-10) to land after part B as its own change. #31 gave `ReclaimConfiguration.timeframe`
  and `price_basis` defaults; the root rule that missing data stays explicit requires that the
  loader never fills a loaded document from them. `_from_document` passes all three reclaim
  fields (`record.py:438`–`:446`), and
  `test_a_run_record_v3_document_without_the_completion_wait_is_refused` pinned only the third
  key. Read first: the root `CLAUDE.md`, `src/swing/replay/CLAUDE.md`, the #31 entry
  (`2026-10-10-issue-31-start-run-record.md`: review 2, its item on the loader, and C1).
- **Measured before writing code** (the #31 review's probe re-run on the tree, `probe31.py`
  lines `[9]`): a v3 document without `reclaim.timeframe` is refused with `RecordError` "the
  run record is malformed: KeyError('timeframe')", one without `reclaim.price_basis` with
  "… KeyError('price_basis')"; `grep -rn "ReclaimConfiguration(" src` lists `runs.py:228`
  (`()`) and `record.py:438` (`_from_document`, all three fields passed), so no default reaches
  the loader today.
- **Red, then green.** The two cases ran first against an in-memory mutant of `_from_document`
  (the #30 import hook: `swing.replay.record` compiled with `reclaim_block["timeframe"]` and
  `reclaim_block["price_basis"]` replaced by `.get(…, RECLAIM_TIMEFRAME.value)` and
  `.get(…, RECLAIM_PRICE_BASIS.value)`): `2 failed`, both `Failed: DID NOT RAISE <class
  'swing.replay.record.RecordError'>`, exit 1. On the tree, with the completion-wait case:
  `3 passed`, exit 0.
- **The change.** `tests/reference/test_replay.py`: two cases in the #31 section, in the shape
  of the completion-wait case, `test_a_run_record_v3_document_without_the_reclaim_timeframe_is_refused`
  and `…_price_basis_is_refused`, each deleting one key from
  `run_record_document(_record(dataset))` and expecting a `RecordError` matching `malformed`
  and the quoted key. `_from_document` and `ReclaimConfiguration` are unedited; no `src/` file
  changes.
- **The #31 close-out, recorded here** (the #31 entry's Not done item points here): commit
  `3833c7e` ("Record the push, CI run and close of issue #31": the entry's close-out rows and
  the M2-16 row set to `closed`) was pushed (`211c626..3833c7e`); CI run 38096780138 finished
  `success` (`make check` clean, `941 passed, 99 skipped`).
- **Records.** This entry and its row. No dated ADR section: no trigger applies (a test pin of
  an existing rule).

## Verification (with exit codes)

`uv` is not on this machine's `PATH`: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …` with
`UV_CACHE_DIR=<repo>/.cache/uv`, under `timeout` and `ulimit -u` (the measured thread count
plus 1,000), `PYTEST_ADDOPTS` unset. No `postgres` test changed, so the database run was not
repeated; the Compose database stays stopped (`Exited (0)`, 0 leftover `swing_test_%`
databases after the #31 review's last run).

| Command | Exit | Result |
|---|---|---|
| the two cases against the `.get` mutant (`pytest tests/reference/test_replay.py -q -p mutant_hook -p no:cacheprovider -k without_the_reclaim`, marker written) | 1 | `2 failed, 69 deselected`; both `Failed: DID NOT RAISE <class 'swing.replay.record.RecordError'>` |
| the same on the tree, with the completion-wait case (`-k "without_the_reclaim or without_the_completion_wait"`) | 0 | `3 passed, 68 deselected` |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `210 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `943 passed, 99 skipped in 31.80s` (941 before); `Resolved 34 packages in 0.44ms`; no output |
| `grep -rn "import _" tests --include='*.py'`; `git diff \| grep -c 'ponytail:'` | 1; 1 | no output; `0` |
| the #31 close-out: `git push origin main` (`3833c7e`); `gh run watch 38096780138 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log` | 0; 0; 0; 0 | `211c626..3833c7e`; `completed`, `success`, `3833c7e…`; `941 passed, 99 skipped in 55.91s` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the same four lines, with `211 files already formatted` (this entry included); no output; nothing printed |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no `postgres` test changed (the #31
  entry's review-2 run, `1040 passed`, is the last database run).
- **C2** (the `runs.py` module docstring naming `start_run_record`): not chosen in part A's
  round.
- **C3 and C4**: notes for #32 (the moved refusals and the demo's `finished_at` pinned through
  the fixed adapter; who supplies `tzdata_version`), as the #31 entry records.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added.
- **The commit and push of this change, and their CI run**: the owner's part C ask covers
  them; they are recorded in the project-state memory, since this entry is committed with the
  change and cannot name its own commit.
