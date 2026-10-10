# 2026-10-10: Issue #31: the draft record started from its inputs in `replay/record.py`

## Work

- **Trigger.** M2-16 (#31), the first open work-order row once #30 closed; worked as
  `/work-issue 31`. Read first: the root `CLAUDE.md` and `src/swing/replay/CLAUDE.md` (the one
  touched directory that has one; `runs.py` and `tests/reference/` fall under the root file);
  the issue (no comments; `gh issue view 31` still lists the closed #30 under blocked-by);
  `docs/current-decisions.md` (Deferred, Contracts, Replay and verify, CLI, runs and result
  persistence); the ADR `decimal-v1` and `utc-v1` sections; the "Replay and verify" and "CLI,
  runs and result persistence" rows of the per-area table; the last two entries (#30 and its
  C4 cleanups). No plan file: the issue fit one session. The issue's references were written
  at `dad6c8b` and have moved:
  - the cited ADR sentences by 94 lines each: the manifest field sentence is at `:445` (its
    calculation-run part begins at `:446`), the producer of `configuration_hash` at `:826`,
    the daily-only record at `:1025`, and the five `make_run_record` sentences at `:1025`,
    `:1028`, `:1125`, `:1499` and `:1598`;
  - at HEAD `2595114`: `make_run_record` at `record.py:149`, `ReclaimConfiguration` at `:72`;
    `_demo` at `runs.py:198`, with the configuration at `:230`, the fifteen-keyword manifest at
    `:239` and the draft at `:263`; in `test_replay.py` the record import block at `:71`, the
    constants at `:89`–`:133`, `_configuration` at `:189`, `_record` at `:221`, the round trip
    at `:325` and the daily-only case at `:988`; `test_results_persistence._record` at `:720`;
    the README passage at `:234`–`:262`.

  No conflict between the issue and the design was found.
- **Owner decisions** (2026-10-10, one AskUserQuestion round, the grilling skill loaded; each
  the recommended option):
  1. Open point 1: the setup enters as the triple `setup_id`, `setup_version`,
     `setup_definition_hash`, so `record.py` imports no `swing.calculation.setup`.
  2. Open point 2: the three finished-record helpers and `test_replay._record` stay on the
     fifteen-keyword maker, with no follow-up.
  3. `started_at`, which #30's review left for #31: passed to `RunExecution` as given, with no
     `to_utc_instant` in the seam.
  4. The seams as the issue lists them, E3 included: the four cases in `test_replay.py` on the
     module `dataset` fixture, the seam imported through the record import block;
     `test_results_persistence._record` through the seam with the same hand values, its
     explicit `ReclaimConfiguration` kept.

  The round also stated three session defaults, which the owner did not object to: the name
  `start_run_record`; the run-id keyword `calculation_run_id`; `calendar_version` and
  `tzdata_version` typed `str` (a record requires both; a `None` still reaches the maker's
  `RecordError` at runtime). Open point 3, who supplies `tzdata_version` long term, the issue
  itself leaves undecided: the caller passes it.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe31.py`,
  exit 0, on the unchanged tree; the hand configuration is `_configuration()`'s literals):
  - `run_configuration_hash` of the hand configuration is `CONFIGURATION_HASH`
    (`b8f4452e…c156`).
  - The explicit `ReclaimConfiguration(timeframe=Timeframe.THIRTY_MINUTE,
    price_basis=PriceBasis.RAW)` and the pinned `ReclaimConfiguration(timeframe=RECLAIM_TIMEFRAME,
    price_basis=RECLAIM_PRICE_BASIS)` compare equal (`RECLAIM_TIMEFRAME is
    Timeframe.THIRTY_MINUTE`, `RECLAIM_PRICE_BASIS is PriceBasis.RAW`). `ReclaimConfiguration()`
    raises `TypeError: … missing 2 required positional arguments: 'timeframe' and
    'price_basis'`.
  - A frozen, slotted dataclass with an `Enum` default (and a `timedelta` one) constructs with
    no arguments and equals its explicit form. Two instances holding equal `dict` fields,
    inserted in another order, compare equal; they are unhashable.
  - `make_run_record` refuses a `reclaim=None` record at `RECLAIM_AS_OF` with the `RecordError`
    "a daily-only record runs at its snapshot cutoff: snapshot_as_of
    2026-08-27T20:05:00.000000Z is not the run's as_of 2026-08-28T20:05:00.000000Z"; at
    `DAILY_AS_OF` it accepts it.
  - Two hand records from equal inputs, and their documents, are equal. The document holds
    `run_mode` `1` (`RunMode` is an `IntEnum`), the three versions, the execution block with
    `finished_at` `None`, and `result_hash` `None`.
  - What a seam would pass through unwrapped:
    - `code_revision='0123456'`: `ContractError` "code_revision must be a full 40-character
      lowercase commit hash";
    - a lock hash `abc`: `ContractError` "dependency_lock_hash must be a 64-character
      lowercase sha256 hex digest";
    - a naive `as_of`: `TimePolicyError` from the manifest maker;
    - a naive `snapshot_as_of`: `TimePolicyError` from `run_configuration_hash`.

    Two refusals come out already wrapped by `make_run_record`: a naive `started_at` as a
    `RecordError`, and `calendar_version=None` as the `RecordError` "a record names the
    calendar_version its sessions were derived with". A `+02:00` start stays `+02:00` on the
    record object. Its document text is still `2026-08-28T20:06:00.000000Z`, and the record
    equals the UTC one.
  - The loader refuses a v3 document without `reclaim.timeframe` or `reclaim.price_basis`
    (`RecordError` "the run record is malformed: KeyError(…)"). `_from_document` passes all
    three fields, so no default can reach it.
  - The fixture's run defaults are UTC-aware (`2026-08-27T20:05:00+00:00`,
    `2026-08-28T20:05:00+00:00`). `_demo` passes an explicit cutoff through `to_utc_instant`
    before any database work, so a naive `as_of` never reaches the manifest maker from the
    demo.
- **The change.**
  - `src/swing/replay/record.py`:
    - `ReclaimConfiguration.timeframe` and `price_basis` default to `RECLAIM_TIMEFRAME` and
      `RECLAIM_PRICE_BASIS`, as `completion_wait` already did. The field order is kept. The
      docstring says each field defaults to the one value the engine implements, and that
      `make_run_record` refuses any other.
    - `start_run_record(*, configuration, dataset_manifest, as_of, setup_id, setup_version,
      setup_definition_hash, code_revision, code_revision_dirty, dependency_lock_hash,
      calendar_version, tzdata_version, calculation_run_id, started_at) -> RunRecord` sits
      beside `make_run_record`. It computes the configuration hash, names `RunMode.ORIGINAL`
      and the three version constants, and delegates to the two makers with `finished_at` and
      `result_hash` `None`. It adds no rule and wraps no error; its docstring names the
      configuration hash as the third source of a refusal.
    - Three names are imported from modules the file already imported
      (`CANONICAL_OUTPUT_CONTRACT_VERSION`, `NUMERIC_POLICY_VERSION`, `TIME_POLICY_VERSION`),
      so no module edge is new.
  - `src/swing/runs.py`: `_demo` writes `ReclaimConfiguration()`. It builds the draft through
    `start_run_record` where it built it before: inside the connection, after the run id and
    the start. The fifteen-keyword manifest block is gone, and with it nine imported names
    (`make_calculation_run_manifest`, `NUMERIC_POLICY_VERSION`, `RECLAIM_TIMEFRAME`,
    `RECLAIM_PRICE_BASIS`, `TIME_POLICY_VERSION`, `RunMode`, `RunExecution`, `make_run_record`,
    `run_configuration_hash`). `tzdata_version()` is still called here, and
    `CANONICAL_OUTPUT_CONTRACT_VERSION` stays for `run_verify`. The module docstring names no
    maker and is unchanged.
  - `src/swing/replay/__init__.py`: the `record.py` sentence names `start_run_record`.
  - `tests/reference/test_replay.py`: a #31 section holds the defaults case, a `_start` helper
    with `_record`'s hand values, and E1–E3. `start_run_record` joins the record import block.
  - `tests/reference/test_results_persistence.py`: `_record` starts its draft through the seam
    with the same hand values. Five unused imports are gone; `RunMode` stays for the
    enum-domain check.
  - `tests/reference/README.md`: the `test_replay.py` passage names the #31 cases and where
    their expected values come from.
- **Red, then green** (`pytest tests/reference/test_replay.py -q`, offline):
  - The defaults case came first. It failed with the issue's reason: exit 1,
    `TypeError: ReclaimConfiguration.__init__() missing 2 required positional arguments:
    'timeframe' and 'price_basis'`. After the two defaults: `1 passed`.
  - E1–E3 came next. Exit 2, the collection error `ImportError: cannot import name
    'start_run_record' from 'swing.replay.record'`: no seam started a record, the issue's
    reason. After the seam: `5 passed`, the four #31 cases plus #30's case 1, whose name holds
    "draft". E2 and E3 pin rules older than #31, so they could be red only before the seam
    existed, as the issue states.
- **The moved refusals** (the definition of done's note). The manifest is now built inside
  the connection after `ingest_dataset`, where the draft already was; before, it was built
  ahead of the raw archive and `connect`. A scratch test (`<scratch>/test_demo31.py`) measured
  this. It ran through `make test`, one throwaway database per case, once with the tree's
  `swing` and once with HEAD's from a worktree. It ran `run_demo` with a code revision
  `0123456`, a lock hash `abc`, and a tzdata package without `IANA_VERSION`:
  - HEAD and the tree raise the same exception and text in all three cases: `ContractError`
    "code_revision must be a full 40…", `ContractError` "dependency_lock_hash must be a 64…",
    `TimePolicyError` "the installed tzdata package names no IANA release".
  - At HEAD nothing had happened yet: no run id minted, no clock reading, no `bar_revision`
    row, no raw object.
  - On the tree, one run id was minted and the clock read once. The dataset was ingested
    (12,613 `bar_revision` rows and 58 `ingestion_attempt` rows, one per manifest input; the
    attempt rows are the one side effect that accumulates per refused run) and archived (60
    raw objects: the 58 dataset files, plus the calendar and corporate-action files stored
    before `connect`). No `calculation_run` row exists.
  - In both, no output directory and no staged directory remain: `run_demo` discards the
    staged output and re-raises.

  Ingestion is content-addressed and idempotent, and no run row exists yet. The state left is
  therefore the one a draft-time `RecordError` leaves today (HEAD's runs write the same attempt
  rows). The issue's list leaves out the tzdata refusal, which moved with the manifest build
  (the Spec review's note). From
  `swing demo` only the tzdata refusal can take this path. Provenance refuses a revision that
  is not 40 hex before `run_demo` runs, and the lock hash is a sha256 digest, so the other two
  need a hand-built `RunContext`. `_demo`'s own `to_utc_instant` still refuses a naive
  `as_of` before any database work.
- **The acceptance criteria, read against the result.**
  - E1, E2, E3 and the defaults case pass offline: `make LOAD_ENV=: test` gives `941 passed,
    99 skipped`, HEAD's 937 and 99 plus these four.
  - The issue's `runs.py` grep prints nothing. `CANONICAL_OUTPUT_CONTRACT_VERSION` stays
    (`run_verify`, `runs.py:519`). The evaluating, attaching and persisting calls of `_demo`
    are unchanged.
  - Eighteen definitions are byte-identical to HEAD (`<scratch>/frozen31.py` compares the
    `ast` source segment of each): `make_calculation_run_manifest`,
    `_require_policy_versions`, `calculation_run_manifest_document`, `RUN_RECORD_VERSION`,
    `make_run_record`, `run_configuration_hash`, `run_configuration_document`,
    `run_record_document`, `run_record_from_document`, `_from_document`, `RunConfiguration`,
    `RunExecution`, `RunRecord`, `persist_run`, `_insert_run`, `AttachedRun`, `attach_result`
    and `BASELINE_RESULT_HASH`.
  - These have no diff: `calculation/`, `infrastructure/`, `original.py`, `migrations/`,
    `golden_master.py`, the ADR, `current-decisions.md`, and the test files the issue keeps
    unedited.
  - With the Compose database, `SWING_REQUIRE_DATABASE=1 make test` gives `1040 passed`. That
    run includes, unedited: `test_cli_demo.py` (the demo's `run.json`: `run-record-v3`,
    `nyse-v1`, the installed tzdata release, `BASELINE_RESULT_HASH`); `first_run`, which
    re-hashes to the baseline with the stored 12:00:00Z and 12:00:02Z; and
    `test_mvp_acceptance.py`.
  - `grep -rn "import _" tests --include='*.py'` prints nothing. `make_run_record` in
    `docs/*.md docs/design/*.md` lists only the five ADR sentences.
  - `CONFIGURATION_BYTES`, `CONFIGURATION_HASH`, `DATASET_HASH` and `TZDATA_RELEASE` are
    untouched.
- **Review against the issue** (`mattpocock-skills:code-review`). Two read-only subagents ran
  it. Spec was the issue body and the owner's round. Standards were the root and `replay`
  `CLAUDE.md` files with decimal-v1 and utc-v1. The diff was `git diff HEAD`, with no
  untracked file then.
  - Spec found nothing missing. Taken:
    - The README's #31 expected-value sentence named the wrong source: `_record` computes the
      hash and uses constants. It now names `_record`'s hand assembly, the module literal
      `CONFIGURATION_HASH` and the hand-written texts.
    - The tzdata refusal moves too; it is noted above.
  - Standards found no hard violation. Taken: the seam's docstring said every error was one of
    the two makers', but the configuration hash raises first for a naive `snapshot_as_of`; it
    is reworded. Standards also raised the same README sentence.
  - The suggestions not taken are under Not done.
- **Review 2** (the owner's review prompt, after the paragraphs above were written). The
  built-in `/code-review` at `max` ran to completion on the working tree and this untracked
  entry (ten finder angles, 7 candidates after dedup; 2 confirmed, 1 plausible, 4 refuted, 1
  from the gap sweep). The lead's own evidence, each command in the table below:
  - A differential of `start_run_record` against HEAD's fifteen-keyword recipe written out by
    hand, fed `test_replay.py`'s literals varied one field at a time (38 states) and two at a
    time (636 pairs): 164 accepted states with equal records and documents, 511 refused with
    the same exception type and text, no mismatch.
  - Demo sets from HEAD (a worktree's `src`) and the tree on throwaway databases: `result.json`
    and `setup.json` byte-identical, `result.json` hashing to `BASELINE_RESULT_HASH`;
    `run.json` and `report.json` identical once the run id, the two clock fields, the manifest
    hash and the dirty flag are masked (the worktree is clean, the tree dirty); `report.html`
    differs only in its "working tree dirty" cell. Both `run.json` hold the same `reclaim`
    block, `run_mode` 1 and the three module versions.
  - The tzdata refusal at the CLI face: `swing demo` with `tzdata.IANA_VERSION` deleted exits
    1 on both sides with the one line `swing: the installed tzdata package names no IANA
    release`, no traceback and no output directory; the tree keeps the ingestion measured
    above, HEAD has nothing. A naive `--as-of` is refused by argparse before `run_demo`, and
    `_demo` normalises an explicit cutoff before the archive and the connection.
  - Mutants through an import hook: in `start_run_record`, another run mode, the hash of
    another configuration, the two versions swapped, `finished_at=started_at` and a result
    hash are each killed by E1 (the hash by E2 too); `to_utc_instant(started_at)` survives
    everything, equivalent since `_demo` already normalises the clock reading (decision 3).
    In `_demo`, the daily cutoff as `as_of` is killed by nine database tests, a tzdata literal
    by the calendar-and-tzdata test, a split-adjusted basis by the maker's refusal in every
    demo; `code_revision_dirty=False` survives everything, a pre-existing gap for #32.
  - The probe and the 18 frozen definitions re-run unchanged; the counts reproduced on the
    tree (941/99, 1040) and on HEAD (937/99, 1036); a fact-check agent over these logs found
    five precision points in this entry, corrected above (the 58 `ingestion_attempt` rows and
    the composition of the 60 raw objects, which four files the format row names, the ADR's
    `:446`, the `CodeIdentity` wording).
  - Malformed configurations on the seam's path: a value canonical JSON accepts (an `int`
    feed, a non-string proxy, a `None` hash) passes the hash and is `make_run_record`'s
    `RecordError`; a value of the wrong type (an `int` `completion_wait`, a text
    `snapshot_as_of`) fails inside `run_configuration_document` as a plain `TypeError` or
    `AttributeError`, as at HEAD. The docstring's claim covers the contract refusals; no word
    changed.

  The owner's round (2026-10-10, one `AskUserQuestion`): taken, the entry's precision points,
  one sentence on `started_at` in the seam's docstring (a naive start is `make_run_record`'s
  `RecordError`, another offset is kept as given; the review's finding 2) and the re-flow of
  the README's orphan line (finding 4, lines 269–275, no word changed); not taken, a hoist of
  `tzdata_version()` above the archive (finding 1: no defect, the issue accepted the move,
  and #32's adapter gives the pin); part B goes ahead, then C1 as its own commit.
- **Records.**
  - No dated ADR section: no trigger applies, as the issue's definition of done states.
  - `docs/current-decisions.md` is unchanged; its "Run record" bullet stays true.
  - `docs/design/README.md` is unchanged: the "Replay and verify" row already names
    `record.py`, `test_replay` and `test_results_persistence`.
  - The M2-16 row of `06-mvp-scope.md` stays `open` until the close-out.
  - This entry and its row.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout`, with `PYTEST_ADDOPTS` unset except for the scratch test, and with
`ulimit -u` set to the measured thread count (1,443 to 1,499) plus 1,000. No `POSTGRES_*`
variable was set in the shell, and `.env` was sourced only inside make's recipe. The Compose
database was found stopped; it was started for the database runs and stopped again after the
last one. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe31.py` | 0 | as listed under "Measured before writing code" |
| the defaults case before the code (`pytest tests/reference/test_replay.py -q -p no:cacheprovider -k defaults_to_the_pinned`) | 1 | `1 failed, 65 deselected in 0.30s`; `TypeError: ReclaimConfiguration.__init__() missing 2 required positional arguments: 'timeframe' and 'price_basis'` |
| the same after the two defaults | 0 | `1 passed, 65 deselected in 0.14s` |
| E1–E3 before the seam (`-k "draft or defaults_to_the_pinned"`) | 2 | `ImportError: cannot import name 'start_run_record' from 'swing.replay.record'`; `1 error in 0.38s` |
| the same after the seam | 0 | `5 passed, 64 deselected in 1.75s` (the four #31 cases and #30's case 1) |
| after the callers moved: `ruff format --check` on four Python files (the diff holds five; `replay/__init__.py`, the fifth, is covered by the `make check` rows below); `ruff check src tests`; `mypy` | 0; 0; 0 | `4 files already formatted`; `All checks passed!`; `Success: no issues found in 87 source files` |
| the issue's `runs.py` grep; `grep -rn "import _" tests --include='*.py'`; `grep -n make_run_record docs/*.md docs/design/*.md` | 1; 1; 0 | no output; no output; the ADR's `:1025`, `:1028`, `:1125`, `:1499` and `:1598` only |
| `python3 <scratch>/frozen31.py`, then `.venv/bin/python <scratch>/frozen31.py` | 1, then 0 | `python3` here is a pyenv 3.11 and cannot parse the 3.14 `type` statement (`SyntaxError`); with the project's 3.14.8, all 18 definitions `same` |
| `git diff --quiet HEAD --` `calculation/`, `infrastructure/`, `replay/original.py`, `migrations/`, `golden_master.py`, `test_manifest_contract.py`, `test_session_calendar_v1_contract.py`, `test_artifacts.py`, `test_preview.py`, `test_reporting.py`, `test_cli_demo.py`, `test_mvp_acceptance.py`, the ADR, `current-decisions.md` | 0 | no diff |
| `make … check`; `make … LOAD_ENV=: test` (the CI form) | 0; 0 | `All checks passed!`, `209 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `941 passed, 99 skipped in 33.20s` (HEAD: 937 passed, 99 skipped) |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 55 minutes ago`; `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted after | 0; 0 | `1040 passed in 112.53s (0:01:52)`; `0` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.48ms`; no output |
| `git worktree add --detach <scratch>/wt-head HEAD`; `<scratch>/test_demo31.py` through `SWING_REQUIRE_DATABASE=1 make … test` with `PYTEST_ADDOPTS` naming it, on the tree and then with `PYTHONPATH=<scratch>/wt-head/src`; `swing_test_%` counted; `git worktree remove` | 0; 0 and 0; 0; 0 | `HEAD is now at 2595114`; `3 passed in 6.34s` and `3 passed in 0.71s`, printing the states listed under "The moved refusals"; `0`; removed |
| the review (`mattpocock-skills:code-review`, two read-only subagents) | – | Spec: nothing missing; the README's source sentence and the tzdata note. Standards: no hard violation; the seam's docstring and the README sentence |
| after the review's edits (the seam's docstring, the README sentence): `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | the same four lines; `941 passed, 99 skipped in 32.58s`; `1040 passed in 108.14s (0:01:48)`; `0`; `Resolved 34 packages in 0.47ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the issue's `runs.py` grep; `grep -rn "import _" tests --include='*.py'`; `grep -n make_run_record docs/*.md docs/design/*.md`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1; 0; 1 | `All checks passed!`, `210 files already formatted` (this entry included), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no output; no output; the five ADR lines only; `0` |
| review 2: `/code-review max` (the built-in skill) | – | 4 findings: the moved tzdata refusal, the seam's docstring on `started_at`, this entry's omitted attempt rows, the README orphan line |
| review 2: `<scratch>/probe31.py`; `<scratch>/frozen31.py` (3.14.8); `<scratch>/diff31.py`; `<scratch>/probe_doc31.py` | 0; 0; 0; 0 | the values above (`[2b]` now accepted); 18 `same`; 675 states, 0 mismatches; the outcomes under Review 2 |
| review 2: demo sets through `<scratch>/sets/test_sets31.py` on the tree and with `PYTHONPATH=<scratch>/wt-head/src`; `compare_sets.py` (the #30 script, run-id composites masked) | 0; 0; 0 | `1 passed` twice; `OK` |
| review 2: `<scratch>/test_demo31.py` on the tree and HEAD; `<scratch>/test_cli_tzdata31.py` on the tree and HEAD | 0; 0; 0; 0 | `3 passed` twice (the states above); `1 passed` twice (exit 1, the `swing:` line; 58 attempt rows on the tree, none at HEAD) |
| review 2: ten mutants over the offline suite, then the five survivors over `test_cli_demo.py` and `test_mvp_acceptance.py` with the database (`swing_test_%` counted after) | 0; 0; 0 (the drivers; a killed mutant's pytest exits 1 or 2) | M1–M5 killed, M6 and D1–D4 survive offline; D1, D2 and D4 killed, D3 and M6 survive; `0` |
| review 2: `make … LOAD_ENV=: test` on the tree and HEAD's worktree; `SWING_REQUIRE_DATABASE=1 make … test` on both; `swing_test_%` counted | 0; 0; 0; 0; 0 | `941 passed, 99 skipped`; `937 passed, 99 skipped`; `1040 passed`; `1036 passed`; `0` |
| review 2: the fact-check agent over the logs above (read-only) | – | 5 points, corrected in this entry |
| after the review-2 edits (the seam's docstring, the README re-flow, this entry): `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | `All checks passed!`, `210 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `941 passed, 99 skipped in 31.32s`; `1040 passed in 102.17s (0:01:42)`; `0`; `Resolved 34 packages in 0.45ms`; no output |
| after this entry's last edit, these two rows included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the issue's `runs.py` grep; `grep -rn "import _" tests --include='*.py'`; `grep -n make_run_record docs/*.md docs/design/*.md`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1; 0; 1 | the same four lines; no output; nothing printed (the two sides differ); no output; no output; the five ADR lines only; `0` |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main` | 0; 0 | both `2595114` |
| part B: `git commit` of the code, the tests and the test README (`c4ec4dc`); `git commit` of this entry and its row (`211c626`); `git status --short` | 0; 0; 0 | clean after both |
| part B: `git push origin main`; `gh run list --branch main` until the run for `211c626` appears; `gh run watch 38096591366 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log` | 0; 0; 0; 0; 0 | `2595114..211c626`; run 38096591366; `completed`, `success`, `211c626…`; the result lines `All checks passed!`, `210 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`, `941 passed, 99 skipped in 55.42s` |
| part B: the hygiene grep over the summary comment; `gh repo view --json visibility`; `gh issue close 31 --reason completed --comment …`; `gh issue view 31 --json state,stateReason,closedAt,comments` | 1; 0; 0; 0 | nothing found; `PRIVATE`; closed; `CLOSED`, `COMPLETED`, `2026-10-10T23:55:48Z`, comment `issuecomment-6103512736` |
| part B: the M2-16 row of `docs/design/06-mvp-scope.md` set to `closed` (Blocked-by `#30` kept); `wc -c` | –; 0 | M2-17 (#32) is the next open row; 14,557 characters |
| after the close-out edit of this entry: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the same four lines; no output; nothing printed |

## Not done

- **Open point 3**, who supplies `tzdata_version` long term, is left open by the issue. `_demo`
  keeps calling `tzdata_version()` and passing the value in, so only that call site would move.
- **The three finished-record helpers** (`test_artifacts.py`, `test_preview.py`,
  `test_reporting.py`) **and `test_replay._record`** stay on the fifteen-keyword maker. They
  are out of scope, and the owner chose no follow-up (decision 2).
- **`started_at` is kept as given** (decision 3). A `+02:00` start stays `+02:00` on the
  record object, though its document text is UTC. A naive start is still `make_run_record`'s
  `RecordError`. `attach_result`, by contrast, normalises `finished_at`. #30's note on this
  asymmetry is answered by the decision, not by a change; the seam's docstring says so since
  review 2.
- **No test pins the moved refusals.** A malformed code revision or lock hash, and a tzdata
  package without a release, now refuse the demo after ingestion. Each consumes one run id
  and one clock reading (measured above). The issue asks only for the note.
- **Review suggestions not taken:**
  - The `runs.py` module docstring naming `start_run_record` beside `attach_result`: the issue
    edits that docstring only if it names the old maker, and it names none.
  - E2 folded into `test_a_daily_only_record_runs_at_its_snapshot_cutoff`, parametrised over
    `_record` and `_start`: the issue asks for E2 as its own hand case, and the existing case
    stays the direct pin of the maker's rule, unedited.
  - The thirteen keywords as a Data Clump. The setup triple is the owner's choice. The code
    identity's type, `CodeIdentity`, lives in an infrastructure adapter that `record.py` keeps
    out under the root separation rule (no test pins that).
- **The hoist of `tzdata_version()`** above the archive, offered in part A's round, was not
  taken: the moved refusal is no defect, the issue accepted the move, and #32's fixed adapter
  is where the three refusals get their pins (C3).
- **Nothing pins the recorded dirty flag** against the real tree: the mutant
  `code_revision_dirty=False` survived every test. A pre-existing gap, for #32.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **`ponytail:` markers**: none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`. In
  this untracked entry the string appears only in this bullet and in the Verification rows
  that record the search.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist.
  The tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
- **The owner's steps** ran on the owner's yes in part A's round of the review prompt: the
  built-in `/code-review` (review 2 above), the two commits `c4ec4dc` and `211c626`, the push
  and CI run 38096591366, the close of #31 (comment `issuecomment-6103512736`) and the M2-16
  row set to `closed`. The commit that records this close-out, and its CI run, are recorded in
  the C1 entry that follows and in the project-state memory.
