# 2026-10-11: Issue #32: a fixed `RunContext` adapter that pins `replay.json` and `run.json` by hand

## Work

- **Trigger.** M2-17 (#32), the first open work-order row; worked as `/work-issue 32`. Read
  first: the root `CLAUDE.md`, and `src/swing/replay/CLAUDE.md`, which the issue cites as
  binding (the change touches only `tests/reference/`, which falls under the root file); the
  issue (no comments); `docs/current-decisions.md` (Deferred, Contracts, Replay and verify,
  CLI, runs and result persistence, Reporting and artifacts); the ADR `decimal-v1` and
  `utc-v1` sections; the "Replay and verify" and "CLI, runs and result persistence" rows of
  the per-area table; the last two entries (#31 and its C1), with the notes #31 left for #32
  (C3, C4 and the unpinned dirty flag). No plan file: the issue fit one session. The issue's
  references were written at `dad6c8b`. At HEAD `ded7f92` they sit at:
  - `runs.py`: `RunContext` `:116`, `_setup_beside` `:407`, `run_replay`'s identity wiring
    `:451`–`:461`;
  - `cli.py`: `_context` `:264`, its constructor `:266`, its calls `:315` and `:336`;
  - `original.py`: `replay_original_run` `:392`;
  - `test_replay.py`: the literals `CODE_REVISION`, `OTHER_REVISION`, `EMPTY_SHA256` at
    `:132`–`:134`, `_replay_run` `:276`, the golden-master case `:516`, the identity case
    `:800`, the 59-input case `:991`, the dirty-record case `:1035`, the 60-input case `:1158`;
  - `test_cli_demo.py`: `sets` `:179`, the run-id regex `:635`, the `_context` monkeypatch
    `:764`;
  - `tests/reference/README.md`: the `test_replay.py` passage `:234`, the `test_cli_demo.py`
    passage `:331`.

  `replay_record_document` (`artifacts.py:218`), `report_document` (`render.py:55`) and
  `_replay_document` (`:341`) have not moved. No conflict between the issue and the design
  was found.
- **Owner decisions** (2026-10-11; decisions 1–4 in one `AskUserQuestion` round before any
  code, the grilling skill loaded; decision 5 in a second one after the review; each the
  recommended option):
  1. Open point 1 taken, with one addition. After the clean demo and its replay, the same
     adapter, made dirty, runs a second demo, and its `run.json` must record
     `code_revision_dirty` true. That pins the mutant `code_revision_dirty=False` in `_demo`,
     which #31's review found surviving every test.
  2. The fixed clock advances one second per reading instead of the issue's constant instant,
     so a start reused as the finish fails; #30's review saw that mutant survive even the
     database tests. P1's `finished_at` hand value is therefore `2026-09-01T09:00:01.000000Z`,
     not the issue's `…09:00:00.000000Z`.
  3. The seams as proposed: `fixed_run_context` in `conftest.py`, with `CODE_REVISION` and
     `EMPTY_SHA256` moved there unchanged; the cases as one parametrised database-free test in
     `test_replay.py`, each comparing the whole `replay.json`; the CLI case in
     `test_cli_demo.py`.
  4. #31's notes C3 and C4 recorded only (under Not done).
  5. A fifth case, P5, beyond the acceptance criteria (the review's Spec point (c)1, below):
     `fixed_run_context` takes `revision=CODE_REVISION`, and P5 replays a clean record under a
     context at `OTHER_REVISION`: `replay.code_revision` `fedcba98…`, `code_revision_matches`
     false, the lock true.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe32.py`,
  exit 0, on the unchanged tree):
  - `canonical_instant_text` of 2026-09-01T09:00Z plus 0 to 5 s gives
    `2026-09-01T09:00:00.000000Z` to `…09:00:05.000000Z` (six microsecond digits), and
    `to_utc_instant` keeps `UTC`.
  - Plain `json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=True)` sorts nested
    keys too, and writes `true`, `false`, `null` and `[]`:
    `{"count":60,"problems":[],"text":"run-fixed-1","z":{"a":false,"b":true,"c":null}}`. Those
    bytes equal `canonical_json_bytes` of the same document; the test uses only the plain
    form.
  - `fixtures/demo/manifest.json` lists 58 inputs (plain `json`), so a replay resolves 60
    objects: the 58, the calendar and the corporate actions.
  - `RunContext` is frozen and slotted. `dataclasses.replace` with another `CodeIdentity`
    keeps the same clock and minter callables, so their counts continue across the two
    contexts (`run-fixed-1` at 09:00:00, then `run-fixed-2` at 09:00:01 from the replaced
    one, then `run-fixed-3` at 09:00:02 from the first). Two calls of a factory start fresh
    counts (`run-fixed-1`, `run-fixed-2`, then `run-fixed-1`).
  - The installed tzdata release is `2026c`, the record's `TZDATA_RELEASE`, so the replay is
    not `non_reproducible`.
- **Red, then green.** The P1 case came first and imported `fixed_run_context` from
  `conftest.py` before the adapter existed: exit 2, `ImportError: cannot import name
  'CODE_REVISION' from 'conftest'`. After the adapter: `1 passed`. With the P2–P4 rows:
  `4 passed`; with P5 after the review: `5 passed`. These are pins of current behaviour (no
  `src` change), so they could be red only before the adapter existed. The falsification runs
  and mutants below show each one able to fail.
- **The change** (tests only; no file under `src/`, `migrations/` or `docs/` other than this
  entry and its row):
  - `tests/reference/conftest.py`: `CODE_REVISION` and `EMPTY_SHA256`, moved from
    `test_replay.py` with their values unchanged, and `fixed_run_context(*,
    revision=CODE_REVISION, dirty=False, dependency_lock_hash=EMPTY_SHA256)`. It returns a
    `RunContext` of hand inputs only: a clock reading 2026-09-01T09:00:00Z, then one second
    later at each further reading; a minter answering `run-fixed-1`, `run-fixed-2`, … in
    order; and the given code identity and lock hash. Each call starts both counts afresh. The
    module docstring lists the helper among the shared inputs, never expected values.
  - `tests/reference/test_replay.py`: the two literals now come from `conftest`
    (`OTHER_REVISION` stays); `SETUP_FILE` names `setups/base_reclaim_v1.json` for the `setup`
    fixture and the new test. A #32 section holds one parametrised test, P1–P5 (ids
    `P1-clean`, `P2-dirty-context`, `P3-other-lock`, `P4-dirty-record`,
    `P5-other-revision`). Each case writes a hand `run.json` (`run_record_document` of
    `_record(dataset, result_hash=BASELINE_RESULT_HASH, code_revision_dirty=…)`) and copies the
    setup file beside it as `setup.json`. It then runs `swing.runs.run_replay` with
    `setup_path=None` (the CLI's default, through `_setup_beside`), the module archive's root
    as `raw_dir` (read only) and a fresh fixed context. It asserts:
    - the whole `ReplayResult` (`reproduced`, no problems, `run-fixed-1`, the output path);
    - the five file names;
    - `replay.json` byte for byte against a hand `replay-v1` document serialised with the
      plain form. The document holds `recorded.run_manifest_hash` as the relation
      `record.manifest.manifest_hash` of the record the test wrote, the first two clock
      readings, the context's revision, dirty flag and lock hash, 60 resolved inputs, the
      baseline hash twice and the case's flags;
    - `report.json`'s `["replay"]["execution"]` equal to the same hand block, and its two
      flags;
    - `result.json`'s sha256 equal to `BASELINE_RESULT_HASH`.

    The module docstring names the cases and the adapter.
  - `tests/reference/test_cli_demo.py`: one `postgres` case,
    `test_the_commands_take_their_execution_identity_from_the_cli_context`. With
    `swing.cli._context` answering one fixed adapter, it runs:
    - a demo: `run.json`'s `execution` is `run-fixed-1` at …:00 and …:01; its manifest holds
      `CODE_REVISION`, `false` and `EMPTY_SHA256`; its `result_hash` is the baseline; the run
      is stored once;
    - the replay of that demo through `swing.cli.main`: `replay.json`'s `replay` block is
      `run-fixed-2` at …:02 and …:03 with the same identity, and both flags are true;
    - a second demo with the adapter `replace`d to a dirty copy of its code identity, so the
      counts continue (`run-fixed-3`): its `run.json` records `code_revision_dirty` true, the
      run is stored once, and the module still holds exactly one `signal_event` row (the one
      the `sets` fixture's first run recorded).
  - `tests/reference/README.md`: the `test_replay.py` passage names the #32 cases and where
    their expected values come from; the `test_cli_demo.py` passage names the CLI case.
- **Falsification runs** (the definition of done: each pin shown able to fail), on the final
  tree. A scratch driver (`<scratch>/falsify32.py`) replaced one hand value in the test file,
  after checking that it occurs exactly once. It ran the case, wrote the file back byte for
  byte, checked the sha256 and ran the case again:
  - P1: its row's `code_matches` `True` → `False`: `1 failed`, at the `replay.json` comparison
    (index 25, `t` against `f`);
  - P2, P4 and P5: their `code_matches` `False` → `True`: `1 failed` each, index 25;
  - P3: its `lock_matches` `False` → `True`: `1 failed`, index 56;
  - the clock: the hand `finished_at` set to the issue's constant `…09:00:00.000000Z`: all
    five failed, index 547;
  - the CLI case, through `make test` with the database: the replay's minted id
    `run-fixed-2` → `run-fixed-1`: `1 failed` (pytest exit 1, make exit 2;
    `{'calculation_run_id': 'run-fixed-2'} != {'calculation_run_id': 'run-fixed-1'}`).

  Every restored file hashed as before (`test_replay.py` `21fc9d249c0e…`,
  `test_cli_demo.py` `144e398a73b6…`), and every rerun passed. The same runs on the
  pre-review text (P1–P4, the clock and the CLI case) had failed and passed the same way.
- **Mutants of the wiring** (the claims behind decisions 1, 2 and 5, and the issue's "asserted
  by no test", checked by running). The #30 import hook
  (`~/.claude/plans/issue-30-mutant_hook.py`, copied to the scratchpad) compiled `swing.runs`
  with one call site changed; each mutant wrote its liveness marker. On the final tree, the
  failing tests are exactly the new cases named, and no older test fails:
  - over the whole offline suite (`pytest tests`, no `POSTGRES_*`), each `1 failed, 947
    passed, 100 skipped` unless noted:
    - `run_replay` passing `current_code_revision_dirty=False`: P2;
    - `run_replay` passing the record's lock hash as the current one: P3;
    - `run_replay` passing the record's revision as the current one: P5;
    - `finished_at=started_at`: P1–P5 (`5 failed, 943 passed`);
    - `ReplayExecution` with `code_revision_dirty=False`: P2;
    - `ReplayExecution` with the record's lock hash: P3;
    - `ReplayExecution` with the record's revision: P5;
  - over `test_cli_demo.py` and `test_mvp_acceptance.py` with the database (through `make
    test`), each `1 failed, 30 passed`:
    - `_demo` recording `code_revision_dirty=False` (#31's surviving D3): the CLI case, at
      the dirty demo (`assert False is True`);
    - `_demo` attaching at `finished_at=started_at` (#30's start-as-finish): the CLI case
      (`finished_at` `…09:00:00…` against the hand `…09:00:01…`).

  Before P5 the two revision mutants survived the offline suite (`947 passed, 100 skipped`)
  and both database modules (`31 passed`). On the pre-review tree the other seven were killed
  by the same cases (the finish by P1–P4).
- **Review against the issue** (`mattpocock-skills:code-review`). Two read-only subagents ran
  it. Spec was the issue body and the owner's round; Standards were the root and `replay`
  `CLAUDE.md` files with `decimal-v1` and `utc-v1`. The diff was `git diff HEAD`, with no
  untracked file then.
  - Spec found nothing missing and no scope creep. Three points:
    - (c)1: the code revision wiring was still unpinned, because every case used
      `CODE_REVISION` on both sides. The two revision mutants above confirmed it. Put to the
      owner as decision 5: P5 added.
    - (c)2: the dirty demo's execution block is not asserted. Not taken (Not done).
    - (c)3: the docstring did not name the lock hash. Taken.
  - Standards found no hard violation beyond the entry, not yet written then, and P1's clock
    text, which decision 2 settles. Taken:
    - `replace(context.code_identity, dirty=True)` instead of a second `CodeIdentity`, one
      import fewer;
    - the docstring naming the lock hash and the manifest-hash relation;
    - the README saying the identity literals are inputs the documents carry back unchanged;
    - `context_dirty` and `context_lock` as the parameter names;
    - `SETUP_FILE` beside `CALENDAR_FILE`;
    - the README re-flow.

    Not taken:
    - renaming `fixed_run_context`: it is the issue's name, and the docstring says the clock
      steps;
    - the execution blocks the two tests repeat: they are hand literals, by rule;
    - the latent run-id collision (Not done).
- **Review 2 (the owner's correctness review, 2026-10-11).** The built-in `/code-review max`
  started at 14:58 local time and stopped at 15:26 at the account's session limit, after its
  ten finders and eight of its sixteen verifiers had reported. It was not re-run: the lead
  recovered the reports and verdicts from the subagent transcripts and verified the eight cut
  candidates itself. No correctness defect. Taken, in this entry and the README (the owner's
  round of 2026-10-11): the run-id collision bullet named a `persist_run` refusal where the
  primary key of `calculation_run` refuses through psycopg and `cli.main`; the identity-literal
  bullet omitted `test_preview.py`, `test_session_calendar_v1_contract.py` and
  `test_raw_archive.py`; the `test_cli_demo.py` README sentence did not attribute the #32 hand
  values. Not taken: a parsed-document assert before the byte compare (pytest would then name
  the differing key instead of a byte index); a docstring line on the two clock reads per
  command the hand values rest on; the conftest's module-level `swing.runs` import (about
  136 ms more per light-module collection, nothing for the full suite; a `TYPE_CHECKING` form
  passes ruff and mypy); the plain serialiser's ninth spelling across seven modules;
  `SETUP_FILE` as the fourteenth spelling of the setup path; the README's #32 clause order.
  Refuted: a `run-fixed-2 not stored` pin (`test_replay_and_verify_need_no_database` is
  stronger); the "frozen `setup.json`" wording (the repo's own); the adapter forwarding
  unvalidated identity text (a `src` matter, today's inputs match both regexes); the null
  `finished_at` beside a result hash (the issue's `_record` shape); `shutil.copyfile` (the
  module's precedent). The lead's own evidence, each in the table below:
  - the hand P1 `replay.json` rebuilt from the issue and this entry alone, plain `json`, equals
    the test's bytes (755); its manifest hash recomputed by hand from `run.json`'s 15-key block
    (the set `test_manifest_contract.py` pins) equals the recorded one; the issue's constant
    clock first differs at index 547, the flags sit at 25 and 56;
  - `RunContext` is read only in `runs.py`, at 15 sites, four fields; the nine mutants above
    pin nine of them and six new mutants (the replay id and start, the demo id, start,
    revision and lock) are each killed by exactly the new case that reads the site; after the
    CLI case the shared database holds `run-fixed-1` (clean, 09:00:00/01) and `run-fixed-3`
    (dirty, 09:00:04/05) beside `sets`'s two real-identity runs and one `signal_event`, and
    every later test started with the original `_context`;
  - renderer mutants in `replay_record_document` and `_replay_document`: the ids, the instants
    and `resolved_inputs` are killed by P1–P5 and by no older offline test, the match flags by
    P2–P5, the report's dirty flag by P2, the report block from the recorded run by P1–P5 and
    `test_reporting`; `recorded.result_hash` taken from the outcome survives everywhere
    (equivalent on the reproduced path, unread on the non-reproduced one) and a dropped
    problems list survives offline and dies in one acceptance database test: both pre-existing
    gaps outside #32;
  - a demo under the fixed adapter replayed through the real `_context`: `code_revision` HEAD
    `ded7f92…`, dirty true, both match flags false, `reproduced`, `result.json` at the
    baseline, 60 inputs; the recorded manifest hash equals the hand record's;
  - the record: a fact-check agent over this entry and the review's logs found the three
    points taken above and nothing else; HEAD's counts measured from a worktree are 943 and 99
    offline and 1042 with the database (one failure each being the worktree artefact of the
    provenance test, `default_repository()` is the main checkout);
  - the docstrings' claims reproduce: the probe's sharing and fresh-count lines, the
    manifest-hash relation, the readings 0/1, 2/3 and `run-fixed-3` at 4/5 in the stored row.

  The owner chose part B (the close-out) and, after it, C1 (the design index row) and C2 (the
  dirty demo's execution block) as their own changes.
- **The acceptance criteria, read against the result.**
  - P1 holds as written, except `finished_at`, which is `…09:00:01.000000Z` by decision 2.
    P2–P4 hold, each also comparing the whole `replay.json`, and P5 adds the other revision.
    `result.json` hashes to `BASELINE_RESULT_HASH` in all five cases.
  - `make LOAD_ENV=: test` gives `948 passed, 100 skipped` (HEAD: 943 and 99): the five cases
    run with no git, no database and no `postgres` mark, and the CLI case is the one new skip.
  - `grep -rn 'RunContext(' src tests` finds `src/swing/cli.py:266` and
    `tests/reference/conftest.py:193` only. `grep -rn 'context=' tests/reference` finds one
    line, the `run_replay` call (`test_replay.py:1044`).
  - `git diff --stat -- src` and `-- migrations` are empty, so `runs.py` lines 6–7,
    `cli._context`, `BASELINE_RESULT_HASH`, canonical-output-v1 and the `replay-v1` and
    `run-record-v3` key sets are unchanged. The `runs.py` sentence is now true: tests fix the
    clock, the minter and the code identity through `fixed_run_context`.
  - `CODE_REVISION` and `EMPTY_SHA256` in `conftest.py` are line-identical to HEAD's
    `test_replay.py` lines. `OTHER_REVISION`, `DATASET_HASH`, `CONFIGURATION_HASH` and the
    `_record` function are unchanged. `test_artifacts.py`, `golden_master.py` and
    `test_mvp_acceptance.py` have no diff.
  - The module `archive` fixture is read only: `run_replay` builds `RawArchive(raw_dir)` and
    calls only `read`, and the new test stores nothing.
  - `grep -rn 'import _' tests --include='*.py'` prints nothing.
  - The README, the `test_replay.py` docstring and the `conftest.py` docstring name the cases
    and the adapter, and keep the "inputs, never expected values" rule.
  - The CLI case asserts what open point 1 lists: the execution block, the code identity, the
    baseline hash, the run stored once, the second minted id with both flags true, and one
    event. It also asserts decision 1's dirty demo.
- **Records.**
  - No dated ADR section, as the issue's definition of done states: none of the three triggers
    applies. Decisions 1–5 shape tests only.
  - `docs/current-decisions.md` is unchanged. Its "Runs" bullet (provenance reads HEAD and
    the dirty state with git and never makes up a revision) stays true: the production
    adapter `cli._context` is unedited, and the hand identity exists only under `tests/`.
  - `docs/design/README.md` is unchanged (see Not done).
  - The M2-17 row of `06-mvp-scope.md` stays `open` until the close-out.
  - This entry and its row.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout`, with `ulimit -u` set to the measured thread count (1,265) plus 1,000, and
with `PYTEST_ADDOPTS` unset except where a row names it. No `POSTGRES_*` variable was set in the
shell; `.env` was sourced only inside make's recipe. The Compose database was found stopped,
started for the database runs and stopped again after the last one. Scratch paths are
`<scratch>`. A falsification or mutant row's exit is its driver's; the exits of the runs it
drove are in the Result column.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe32.py` | 0 | as listed under "Measured before writing code" |
| P1 before the adapter (`uv run … pytest tests/reference/test_replay.py -q -p no:cacheprovider -k fixed_context`) | 2 | `ImportError: cannot import name 'CODE_REVISION' from 'conftest'`; `1 error in 0.30s` |
| the same after the adapter | 0 | `1 passed, 71 deselected in 1.65s` |
| the same with the P2–P4 rows (`-v`) | 0 | `4 passed, 71 deselected in 3.20s` |
| `ruff format` of the three Python files; `ruff check` of them; `mypy` | 0; 0; 0 | `1 file reformatted, 2 files left unchanged` (one long line of the CLI case wrapped); `All checks passed!`; `Success: no issues found in 87 source files` |
| `python3 <scratch>/falsify32.py` for P1–P4 (`-k "fixed_context and Pn"`) and the clock (`-k fixed_context`), pre-review text | 0 each | red: pytest exit 1, `1 failed, 74 deselected` (the clock: `4 failed, 71 deselected`); restored sha256 `1899bc69bcce…`; green: exit 0 |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 16 hours ago`; `Container swing-trade-db-1 Healthy`; `0` |
| the CLI case: `PYTEST_ADDOPTS="-p no:cacheprovider -q -k test_the_commands_take_their_execution_identity_from_the_cli_context tests/reference/test_cli_demo.py" SWING_REQUIRE_DATABASE=1 make … test` | 0 | `1 passed, 26 deselected in 9.82s` |
| `python3 <scratch>/falsify32.py CLI …` around the same make command, pre-review text | 0 | red: make exit 2 (pytest exit 1), `1 failed, 26 deselected in 7.73s`; restored sha256 `e27f4336759e…`; green: exit 0, `1 passed, 26 deselected in 9.32s` |
| `python3 <scratch>/run_mutants32.py offline` (five mutants, each over `uv run … pytest -p mutant_hook tests`) and `… db` (two, each through `SWING_REQUIRE_DATABASE=1 make … test` over `test_cli_demo.py` and `test_mvp_acceptance.py`), pre-review tree | 0; 0 | each live; pytest exit 1 each, `1 failed, 946 passed, 100 skipped` (the finish: `4 failed, 943 passed`); make exit 2 each, `1 failed, 30 passed` |
| `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` (pre-review) | 0; 0; 0; 0; 0; 0 | `All checks passed!`, `211 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `947 passed, 100 skipped in 34.74s`; `1047 passed in 117.32s (0:01:57)`; `0`; `Resolved 34 packages in 6ms`; no output |
| the review (`mattpocock-skills:code-review`, two read-only subagents) | – | Spec: nothing missing, no scope creep; (c)1 the revision wiring, (c)2 the dirty demo's execution block, (c)3 the lock hash in the docstring. Standards: no hard violation; six judgement calls taken, three not |
| `python3 <scratch>/run_mutants32.py revision` (the two revision mutants over `pytest tests`) and `… revision-db` (over the two database modules), before P5 | 0; 0 | each live; pytest exit 0, `947 passed, 100 skipped`; make exit 0, `31 passed`: both survived |
| after the review's edits and P5: `ruff format`; `ruff check`; `pytest tests/reference/test_replay.py -v -k fixed_context` | 0; 0; 0 | `3 files left unchanged`; `All checks passed!`; `5 passed, 71 deselected in 5.34s` |
| `python3 <scratch>/falsify32.py` for P1–P5 and the clock, final text | 0 each | red: pytest exit 1, `1 failed, 75 deselected` (the clock: `5 failed, 71 deselected`); restored sha256 `21fc9d249c0e…`; green: exit 0 |
| `python3 <scratch>/run_mutants32.py offline`, `… revision`, `… db`, final tree | 0; 0; 0 | each live; pytest exit 1 each, `1 failed, 947 passed, 100 skipped` (the finish: `5 failed, 943 passed`); make exit 2 each, `1 failed, 30 passed` |
| `python3 <scratch>/falsify32.py CLI …`, final text | 0 | red: make exit 2, `1 failed, 26 deselected in 6.86s`; restored sha256 `144e398a73b6…`; green: exit 0, `1 passed, 26 deselected in 9.36s` |
| final: `make … check`; `make … LOAD_ENV=: test` (the CI form); `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the same four lines; `948 passed, 100 skipped in 35.75s` (HEAD: 943 passed, 99 skipped); `Resolved 34 packages in 0.44ms`; no output |
| final: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1048 passed in 113.73s (0:01:53)`; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `grep -rn 'RunContext(' src tests`; `grep -rn 'context=' tests/reference`; `grep -rn 'import _' tests --include='*.py'`; `git diff --stat -- src`; `git diff --stat -- migrations`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 0; 0; 1; 0; 0; 1 | `All checks passed!`, `212 files already formatted` (this entry included), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `cli.py:266` and `conftest.py:193`; `test_replay.py:1044`; no output; empty; empty; `0` |
| Review 2: the built-in `/code-review max` | – | stopped at the session limit after ten finders and eight of sixteen verifiers; read from the transcripts |
| Review 2: P1 alone with `--basetemp` (`uv run … pytest tests/reference/test_replay.py -q -p no:cacheprovider -k "fixed_context and P1"`) | 0 | `1 passed, 75 deselected in 1.19s` |
| Review 2: `<scratch>/item1.py` (plain `json` and `hashlib` over P1's `run.json` and `replay.json`) | 0 | bytes equal, 755 and 755; 15 hashed keys equal `RUN_DOCUMENT_KEYS`; the hand hash equals the recorded one; the issue's constant clock differs first at index 547; the flags at 25 and 56; report block equal; `result.json` at the baseline |
| Review 2: `uv run … python probe32.py` again | 0 | the same six lines as under "Measured before writing code" |
| Review 2: 14 offline mutants (`<scratch>/mutants_review.py`, each `uv run … pytest -q -p mutant_hook -p no:cacheprovider tests`, no `POSTGRES_*`) | 0 | each live; the control M1: `1 failed, 947 passed, 100 skipped`, P2; ids swapped, `resolved_inputs` 0, report instants swapped, replay id constant, replay start from the record: `5 failed, 943 passed`, P1–P5; flags swapped in the record and in the report: `4 failed, 944 passed`, P2–P5; the report's dirty flag `False`: P2; the report block from the recorded run: `6 failed, 942 passed`, P1–P5 and `test_the_replay_report_is_labelled_an_observation_not_a_live_signal`; `recorded.result_hash` from the outcome and the problems dropped: `948 passed, 100 skipped`, survived; the two revision mutants with P5 deselected: `947 passed, 100 skipped, 1 deselected`, survived |
| Review 2: 6 database mutants (`SWING_REQUIRE_DATABASE=1 make … test` over `test_cli_demo.py` and `test_mvp_acceptance.py`) | 0 | each live; the demo start, revision and lock taken elsewhere: `1 failed, 30 passed`, the CLI case; the demo id constant: `6 failed, 25 passed`, the CLI case and five tests the colliding id breaks; `recorded.result_hash` from the outcome: `31 passed`, survived; the problems dropped: `1 failed, 30 passed`, `test_removing_original_evidence_is_non_reproducible_never_the_later_revision` |
| Review 2: `test_cli_demo.py` with the `probe_sets32` plugin (`PYTEST_ADDOPTS`, `SWING_REQUIRE_DATABASE=1 make … test`) | 0 | `27 passed in 35.61s`; after the CLI case: `run-fixed-1` clean at 09:00:00/01, `run-fixed-3` dirty at 09:00:04/05, two `ded7f92` dirty runs, `signal_event` 1; every test's setup saw the original `_context` |
| Review 2: `<scratch>/review_cli32.py` through `make … test` (a demo under the adapter, the replay under the real `_context`) | 0 | `1 passed in 5.65s`; `code_revision` `ded7f92…`, dirty `true`, both match flags `false`, `reproduced`, `result_hash` the baseline, 60 inputs |
| Review 2: HEAD's tests from a worktree of `ded7f92` (`PYTEST_ADDOPTS="--rootdir <wt> -c <wt>/pyproject.toml … <wt>/tests"`, the same `src`), the CI form and with the database | 2; 2 | `1 failed, 942 passed, 99 skipped in 34.06s`; `1 failed, 1041 passed in 129.29s`: the failure each time is `test_the_code_identity_is_read_from_the_package_checkout_not_the_working_directory`, a worktree artefact |
| Review 2, on the reviewed tree: `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test`; `uv … lock --check --offline`; `git diff --check`; `swing_test_%` counted | 0; 0; 0; 0; 0; 0 | the same four lines; `948 passed, 100 skipped in 40.45s`; `1048 passed in 146.37s (0:02:26)`; `Resolved 34 packages in 0.80ms`; no output; `0` |
| Review 2: the fact-check agent over this entry and the logs above | – | three precision points (taken, see Review 2), nothing else |
| after the Review 2 edits (this entry and the README): `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `grep -rn 'RunContext(' src tests`; `grep -rn 'context=' tests/reference`; `grep -rn 'import _' tests --include='*.py'`; `git diff --stat -- src`; `git diff --stat -- migrations`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 0; 0; 0; 0; 1; 0; 0; 1; 0; 0; 1 | the same four lines; `948 passed, 100 skipped in 43.28s`; `1048 passed in 128.88s (0:02:08)`; `0`; `Resolved 34 packages in 0.49ms`; no output; nothing printed; `cli.py:266` and `conftest.py:193`; `test_replay.py:1044`; no output; empty; empty; `0` |
| the gate: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git status --porcelain` (the six files of the issue, nothing else); `git fetch origin`, `git rev-parse HEAD origin/main` | 0; 0; 1; 0; 0 | the same four lines; no output; nothing printed; the six files; both `ded7f92` |
| `git add` the four test files and `git commit -F` (the tests and the test README); `git add` this entry and `docs/worklog.md` and `git commit -F` | 0; 0 | `e791c26`; `6d29c88` |
| `gh repo view onurqnel/swing-trade --json visibility`; `git push origin main` | 0; 0 | `PRIVATE`; `ded7f92..6d29c88  main -> main` |
| `gh run watch 38180163722 --exit-status`; `gh run view 38180163722 --json status,conclusion,headSha`; `gh run view 38180163722 --log` | 0; 0; 0 | `completed`, `success`, `6d29c88…`; `All checks passed!`, `212 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`, `948 passed, 100 skipped in 60.86s` |
| the hygiene grep over the comment draft (`passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad`, agent ids); `gh repo view … --json visibility`; `gh issue close 32 --reason completed --comment …`; `gh issue view 32 --json state,stateReason,closedAt,comments` | 1; 0; 0; 0 | nothing found; `PRIVATE`; `Closed issue onurqnel/swing-trade#32`; `CLOSED`, `COMPLETED`, `2026-10-11T22:24:47Z`, one comment, `issuecomment-6114567476` |
| the M2-17 row of `docs/design/06-mvp-scope.md` set from `open` to `closed`; `wc -c` of the file | –; 0 | `closed`, Blocked-by `–`; `14559` (under 15,000) |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the same four lines; no output; nothing printed |

## Not done

- **C3, the refusals #31 moved behind the ingestion** (decision 4): a short code revision, a
  malformed lock hash and a tzdata package without a release, plus a backwards clock refused
  at the attach inside the demo (#30's note). They stay unpinned: the issue's In scope does not
  list them. The adapter now reaches each one, for example `fixed_run_context(revision=…)`
  with a short revision.
- **C4, who supplies `tzdata_version`** (#31's open point 3; decision 4): `_demo` keeps
  calling `tzdata_version()`. A `RunContext` field would change `src/swing`, which #32 rules
  out.
- **The dirty demo's execution block** (the review's Spec point (c)2) is not asserted: the
  first demo pins the same wiring, and the dirty demo exists for its flag. The owner chose it
  as C2, its own change after the close-out (Review 2).
- **The latent run-id collision** (a Standards point): the CLI case leaves `run-fixed-1` and
  `run-fixed-3` in the module database, so a second test there built on a fresh
  `fixed_run_context()` would mint `run-fixed-1` again. `persist_run` makes no check of its
  own: the primary key of `calculation_run` (migration 0001) refuses the insert, psycopg raises
  `UniqueViolation`, and `swing.cli.main` prints `swing: database error: UniqueViolation: …`
  and exits 1 (Review 2 corrected this bullet, which named a `persist_run` refusal). No such
  test exists.
- **Outside the issue's scope, as it lists them:**
  - the ingestion wall clock (`swing.ingestion.dataset._now`);
  - `_context()` evaluated before `run_demo`'s output check;
  - the identity literals `test_artifacts.py` duplicates (`test_reporting.py`,
    `test_results_persistence.py`, `test_manifest_contract.py`, `test_provenance.py`,
    `test_preview.py`, `test_session_calendar_v1_contract.py` and `test_raw_archive.py` hold
    their own copies too);
  - `test_mvp_acceptance.py`'s self-referential provenance check and the run-id regex in
    `test_cli_demo.py`;
  - CI and a PostgreSQL service there. The CLI case, like every `postgres` test, runs only
    with a database, never in CI.
- **The per-area table's "CLI, runs and result persistence" row** does not name
  `test_replay`, which now pins `run_replay`. The issue's In scope does not list the design
  index; the owner chose the one-word change as C1, its own change after the close-out
  (Review 2).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`; in
  this untracked entry the string appears only in this bullet and in the Verification row
  that records the search.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist.
  The tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
- **The owner's steps** are done (Review 2 and the close-out rows above): commits `e791c26`
  (the tests and the test README) and `6d29c88` (this entry and its row), pushed together; CI
  run 38180163722 green; #32 closed as completed with its summary comment
  (`issuecomment-6114567476`); the M2-17 row of `06-mvp-scope.md` set to `closed` in the
  close-out commit, whose own CI run the C1 entry that follows records.
