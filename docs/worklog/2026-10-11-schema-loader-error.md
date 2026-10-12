# 2026-10-11: Issue #33: schema-loader failures translated once in `load_schema_validator`

## Work

- **Trigger.** M2-18 (#33), the first open work-order row (its blocker #29 is closed); worked as
  `/work-issue 33`. Read first: the root `CLAUDE.md` and `src/swing/ingestion/CLAUDE.md` (the
  change touches `ingestion/dataset.py`; `src/swing/infrastructure/` has no directory file, so
  the root rules it); the issue (no comments); `docs/current-decisions.md` (Deferred, Tool
  choices, Storage, Market-data ingestion, Untrusted text and claims, CLI); the ADR `decimal-v1`
  and `utc-v1` sections; the "Storage, settings and migrations", "Market-data ingestion",
  "Untrusted text and claims", "Daily funnel and versioned setups" and "Stage 6, sessions and
  calendar" rows of the per-area table; the last two entries (#32's C1 and C2). No plan file:
  the issue fit one session. The issue's references were written at `dad6c8b`. At HEAD
  `22decba` they sit at:
  - `schemas.py`: `load_schema_validator` `:14`;
  - `setups.py`: the wrapper's `except` `:30`, the data file's `RecursionError` `:37`;
    `calendars.py`: `:33` and `:41`;
  - `dataset.py`: `_REJECTED_ERRORS` `:104`, `load_manifest`'s `RecursionError` `:232`, the two
    schema loads `:234` and `:409`, `_error_text` `:568`, `_load_validator` `:751`;
  - `runs.py`: `run_demo`'s post-commit tuple `:300`, `note_input` `:369` and its `except`
    `:387`, `printable_text` `:543`; `cli.py`: the catch tuple `:360`; `replay/record.py`: the
    `RecursionError` `:349`;
  - `test_session_calendar_v1_contract.py`: the missing-schema assertion `:599`–`:600`;
    `test_setup_definition.py`: the deep-nesting case `:514`; `docs/design/README.md`: the
    Storage row `:55`.

  No conflict between the issue and the design was found.
- **Owner decisions** (2026-10-11; one `AskUserQuestion` round before any code, the grilling
  skill loaded; each the recommended option):
  1. Open point 1: `text.load_claim_schema` stays a pass-through.
  2. Open point 2: one loader wording, which the three wrappers pass on unchanged:
     `<path>: cannot load the JSON schema: <cause>`, and `<path>: the JSON schema is nested too
     deeply`.
  3. Open point 3: `str(error)` for every cause. A missing file's `OSError` text names the path
     a second time, as before; a `SchemaError`'s text runs over several lines, which
     `printable_text` keeps on one cli line.
  4. The seams: L1–L7 in a new `tests/reference/test_schema_loader.py`, against a new
     `SchemaFileError(ValueError)` in `schemas.py` (the issue's suggested name); C1 in
     `test_setup_definition.py`, C2 in `test_session_calendar_v1_contract.py` after the
     existing schema case, C3 in `test_manifest_contract.py` (database-free), C4 in
     `test_text_fixture.py`; plus N1 beside L7, a direct database-free case of
     `swing.runs.note_input`.
  5. (Review 2, 2026-10-12, one round after the correctness review; each the recommended
     option) A `SchemaError` is worded as jsonschema's one-line text at its path in the schema,
     `{json_path}: {message}`, which reverses decision 3 for that cause only; `str(error)`
     stays for a read, decoding, JSON or overflow failure. The loader is one flat `try` with
     three catches; the inner guard and the first L8 go.
  6. The regex compiler's `OverflowError` is caught (L9); L2's literal quotes the path as
     `repr` does; four prose trims (the module docstring's per-caller sentence, the error
     class's sentence naming `swing.runs`, the setup wrapper's stale "#11" comment, the test
     file's `DEMO` constant in favour of `conftest.FIXTURE_DIR`). The nesting message is not
     generalised.
  7. Part B (the close-out) goes ahead; part C takes C1 (the end-to-end pin through
     `swing.cli.main`) and a standing import guard; N1's move and a follow-up issue draft for
     unresolvable references are not taken.
- **Measured before writing code** (`uv run --frozen --offline python <scratch>/probe33.py`,
  `probe33b.py` and `probe33c.py`, exit 0 each, on the unchanged tree; Python 3.14.8,
  jsonschema 4.26.0, `ulimit -s` 8192):
  - `issubclass(jsonschema.SchemaError, ValueError)` is false; the class derives from `_Error`
    and `Exception`.
  - `Draft202012Validator.check_schema({"type": 12})` raises `SchemaError` with the message
    `12 is not valid under any of the given schemas`; its `str()` runs over 11 lines (358
    characters, the metaschema part dumped), and `printable_text` of it holds no line break.
  - `b"\xff{"` read with `read_text(encoding="utf-8")` raises `UnicodeDecodeError`, a
    `ValueError`: `'utf-8' codec can't decode byte 0xff in position 0: invalid start byte`.
  - `json.loads("{")` raises `json.JSONDecodeError`, a `ValueError`: `Expecting property name
    enclosed in double quotes: line 1 column 2 (char 1)`.
  - A missing file raises `FileNotFoundError`, whose text equals the hand text `[Errno 2] No
    such file or directory: '<path>'`.
  - The nesting, re-measured: `"[" * 100_000 + "]" * 100_000` raises `RecursionError`
    (`Stack overflow (used 988 kB) while decoding a JSON array from a unicode string`) on a
    1 MiB thread stack, read through `read_text` too; the largest depth that still parses
    there is 6,280. On the main thread under `ulimit -s` 8192 it overflows as well (8,152 kB).
  - The unchanged loader let each of the five faults escape raw (`FileNotFoundError`,
    `UnicodeDecodeError`, `JSONDecodeError`, `SchemaError`, `RecursionError`); the four
    shipped schemas load as `Draft202012Validator`.
  - Beyond the issue's list: `{"type": <1,000 nested lists>}` (2,010 bytes) decodes and is
    refused by `check_schema`, but `str()` of that `SchemaError` raises `RecursionError`
    (`pprint` against the recursion limit of 1,000; the smallest such depth is 332). A valid
    schema nested 300 `items` deep makes `check_schema` itself raise `RecursionError` (100
    deep passes). A message built from a `SchemaError` must therefore sit inside the nesting
    guard.
  - `CommandError`'s text is its problems joined by `; `. Without a database, `load_manifest`
    of the demo manifest and a fresh `RawArchive` holding `text/note-0001.md` and
    `text/note-0001.claim.json` (their hashes equal to the manifest's) give a `NoteInput`;
    with `{"type": 12}` as the claim schema a raw `SchemaError` escaped `note_input`.
  - 19 exception classes outside `src/swing/calculation/` at HEAD (18 `^class .*Error`
    matches plus `StoredRecordConflict`), as at `dad6c8b`.
  - Review 2 (2026-10-12, `.venv/bin/python -I` probes, exit 0 each): `error.json_path` and
    `error.message` of the `SchemaError` for `{"type": 12}` are `$.type` and `12 is not valid
    under any of the given schemas`; for a `type` of 12 under `properties.dataset_id` the path
    is `$.properties.dataset_id.type`; for the depth-1,000 `type` list the one-line message
    has 2,044 characters and prints; for `{"pattern": "("}` it is `'(' is not a 'regex'`.
    `re.compile("a{4294967296}")` raises `OverflowError` (`the repetition number is too
    large`), an `ArithmeticError` and no `re.error`, which `check_schema` lets through and the
    first loader let escape raw; `(` × 2,000 as a `pattern` makes `check_schema` raise
    `RecursionError`. Under pytest the recursion limit is 1,000 and the first `type`-list
    depth whose dump overflows is 321, not the bare script's 332 (the finders' probe: the
    caller's frames count), so the first L8's wording depended on the call stack. A schema
    with an unresolvable `$ref` (`urn:swing:absent`) loads, and `first_error_text` then raises
    `jsonschema.exceptions._WrappedReferencingError`, an `Exception` and no `ValueError`;
    jsonschema 4.26.0's default registry (`validators.py:108`–`:132`, `:238`–`:239`) would
    fetch a remote `$ref` with `urlopen` at validation time, and nothing in `src/` passes a
    registry. `uv.lock` pins `jsonschema==4.26.0` and `referencing==0.37.0`;
    `.python-version` is `3.14`, which CI reads.
- **Red, then green** (`.venv/bin/python -m pytest -p no:cacheprovider -q` on the files named):
  1. L1 alone, on the unchanged tree: `4 passed`, the pin green from the start.
  2. L2–L8 and N1 added, importing `SchemaFileError`: exit 2, `ImportError: cannot import name
     'SchemaFileError'`, L7's red (no such type).
  3. The bare class `SchemaFileError(ValueError)` added, translating nothing: `7 failed, 5
     passed`. L2 met a raw `FileNotFoundError`, L3 a `UnicodeDecodeError`, L4 a
     `JSONDecodeError`, L5 a `SchemaError`, L6 the `RecursionError` that `in_a_small_stack`
     returned, L8 a raw `SchemaError` whose text could not print (`<exception str()
     failed>`), N1 a raw `SchemaError` out of `note_input`; L1 and L7 passed.
  4. C1–C4 added, the loader still untranslated: `4 failed`. C1 and C2 had no cause (their
     wrappers raised `from None`), C3's cause was the raw `SchemaError`, and C4 let a raw
     `SchemaError` escape.
  5. The loader translating: L1–L8, N1 and C4 green; C1 and C2 still red on the cause; C3 now
     red on `dataset-manifest.schema.json` occurring twice (the old wrapper's prefix over the
     loader's).
  6. The three wrappers catching only `SchemaFileError`: the five files `166 passed`.
  7. Review 2 (2026-10-12), the tests first: L5, L8 and N1 reworded to the one-line form, L9
     added, L2 through `repr`, C1–C4 asserting the whole message: `8 failed, 159 passed` on
     the first loader (L5, L8, N1 and C1–C4 on the wording, L9 on a raw `OverflowError`).
  8. The flat loader: the five files `167 passed`.
- **The change.**
  - `src/swing/infrastructure/schemas.py`: `SchemaFileError(ValueError)`. `load_schema_validator`
    reads, decodes, parses and checks inside one `try` with three catches, each raising
    `SchemaFileError` `from` the original error: a `SchemaError` as `<path>: cannot load the
    JSON schema: <json_path>: <message>` (jsonschema's one-line text at its path in the
    schema; its multi-line `str()` dumps the refused part and recurses once per nesting
    level, so a message built from it could itself overflow); `OSError`, `ValueError` and the
    regex compiler's `OverflowError` as `<path>: cannot load the JSON schema: <cause>`; a
    `RecursionError` as `<path>: the JSON schema is nested too deeply`. The module docstring
    names the four loaders and the one error mode. (The first version, until Review 2, embedded
    `str(error)` inside an inner `try` under the nesting guard; see "Review 2" below.)
  - `setups.py` and `calendars.py`: one `except SchemaFileError` each, re-raising
    `SetupFileError(str(error))` or `CalendarFileError(str(error))` `from error`; their
    `jsonschema` import goes.
  - `dataset.py`: `_load_validator(path)`, its label parameter gone, catches only
    `SchemaFileError` into `IngestionError(str(error)) from error`; both loads keep their
    place, before any write; the `SchemaError` import goes.
  - The loader's tuple is written `(OSError, SchemaError, ValueError)`. The issue's emptiness
    grep for the wrappers' tuple, in the wrappers' order, runs over all of `src/`, the loader
    included; it aims at the three copies.
  - 17 new pytest items: 13 in the new file (L1 as four parameters, L2–L9, N1) and C1–C4 in the
    callers' files. No existing test was edited, and no expected value changed. L8 now pins
    the one-line wording of the refusal whose dump could not print, and L9 the overflowing
    `pattern`.
  - `tests/reference/README.md`: one bullet naming the new file and where the callers' cases
    sit; the Storage row of `docs/design/README.md`: `test_schema_loader`.
- **What a user now reads.** The setup and calendar schema texts change from `cannot load the
  setup schema` and `cannot load the calendar schema` to the loader's wording. The ingestion
  texts `cannot read schema <path>: …`, `schema <path> is not a valid JSON schema: …` and their
  `claim schema` forms become `<path>: cannot load the JSON schema: …`. An invalid schema is
  one line, `<path>: cannot load the JSON schema: $.type: 12 is not valid under any of the
  given schemas`, where the first version carried jsonschema's 11-line dump, which
  `printable_text` wrote onto the `swing:` line as 388 characters with `\x0a` escapes. A claim
  schema that does not load during the note projection no longer prints a traceback:
  `run_demo` reports `run <id> is stored, but its artifacts could not be written to <dir>: the
  source note cannot be rendered: <path>: cannot load the JSON schema: …`, exit 1, as for a
  missing claim schema before, whose text moves into the same form. No test matched an old
  phrase.
- **Outcome checks** (the issue's list, on the reviewed tree). `grep -rn SchemaError src/`
  matches only `schemas.py`. The wrappers' tuple and the four old phrases match nothing under
  `src/`, and no test matches an old phrase. Each wrapper holds one `except SchemaFileError`.
  `git diff --stat` lists neither `src/swing/runs.py`, `src/swing/cli.py` nor
  `tests/reference/golden_master.py`, so `BASELINE_RESULT_HASH` keeps `aafd5feb…eaca5`. The
  three named PostgreSQL regressions pass unedited under `SWING_REQUIRE_DATABASE=1`, as do the
  deep-nesting case of `test_setup_definition.py`, the `load_claim_schema` cases of
  `test_text_fixture.py` and the calendar file's schema-refusal case. `test_mvp_acceptance.py`,
  `test_cli_demo.py`, `test_results_persistence.py` and `test_replay.py` pass in both database
  runs. There are 20 exception classes outside `src/swing/calculation/`, and every earlier name
  is kept.
- **Review against the issue** (step 5; `mattpocock-skills:code-review` with two read-only
  agents; Spec: the issue body and the four owner decisions; Standards: the root and
  `src/swing/ingestion/` `CLAUDE.md` files and the ADR `decimal-v1` and `utc-v1` sections; the
  diff `git diff HEAD` plus the untracked test file). No hard violation and no missing
  requirement. Taken, before the second verification run:
  - Both axes: the module docstring said every caller re-raises the loader's error as its own;
    the claim loader passes it on. It now names the setup, calendar and ingestion loaders as
    the ones that re-raise.
  - Standards point 2: C4's `isinstance(…, ValueError)` repeated L7, so C4 also asserts the
    loader's message unchanged; mutant M11 below shows the new line able to fail.
  - Standards point 5: the new file's docstring and the README credited "the standard
    library's texts", but one expected text is jsonschema's; both now name the two sources.
  - Not taken, each under Not done: N1's move to `test_run_defaults.py` (Standards point 3), a
    shared literal for jsonschema's first line (point 4), and dropping L8 (Spec (b)1,
    Standards point 6).
  - Spec (c)1 asked which reds were observed while every new case's module imports
    `SchemaFileError`: steps 2 to 4 above; the bare class came after L7's red and before
    C1–C4 were written, and changed no behaviour.
- **In-memory mutants** (`<scratch>/mut/drive.py`: an import hook compiles one module with one
  anchor replaced, with no repo edit; each run covers the five touched test files; every mutant
  was live by its marker file, and none died of a `SyntaxError`). M1–M10 ran after the wrappers'
  change, and all thirteen again after the review:

  | Mutant | Killed by |
  |---|---|
  | M1 the loader's cause dropped (`from None`; the control) | L2, L3, L4, L5 |
  | M2 one flat `try`, the message built outside the nesting guard | L8 only |
  | M3 `SchemaFileError(Exception)` | L7, C4, N1 |
  | M4a `OSError` not caught | L2, C1 (its missing schema), the calendar file's existing missing-schema case |
  | M4b `ValueError` not caught | L3, L4 |
  | M4c `SchemaError` not caught | L5, L8, C1, C2, C3, C4, N1 |
  | M5 the setup cause dropped | C1 |
  | M6 a second setup prefix (`<schema path>: <loader text>`) | C1 |
  | M7 the calendar cause dropped | C2 |
  | M8 a second ingestion prefix (`schema <path>: <loader text>`) | C3 |
  | M9 the ingestion cause dropped | C3 |
  | M10 the nesting cause dropped | L6, L8 |
  | M11 the claim loader rewrites the message (after the review) | C4, N1 |

  Review 2's mutants of the final loader (`<scratch>/mut/drive2.py`, the same hook, the five
  files; each live, none a `SyntaxError`):

  | Mutant | Killed by |
  |---|---|
  | M1 the read branch's cause dropped (the control) | L2, L3, L4, L9 |
  | M1b the schema branch's cause dropped | L5, L8 |
  | M2a the `json_path` dropped from the schema text | L5, L8, C1, C2, C3, C4, N1 |
  | M2b `str(error)`, the dump, in place of the one-line text | L5, L8, C1, C2, C3, C4, N1 |
  | M3 `SchemaFileError(Exception)` | L7, C4, N1 |
  | M4a `OSError` not caught | L2, C1 (its missing schema), the calendar file's existing missing-schema case |
  | M4b `ValueError` not caught | L3, L4 |
  | M4c `OverflowError` not caught | L9 |
  | M4d `SchemaError` not caught | L5, L8, C1, C2, C3, C4, N1 |
  | M5 the setup cause dropped | C1 |
  | M6 a second setup prefix | C1 |
  | M7 the calendar cause dropped | C2 |
  | M8 a second ingestion prefix | C3 |
  | M9 the ingestion cause dropped | C3 |
  | M10 the nesting cause dropped | L6 |
  | M11 the claim loader rewrites the message | C4, N1 |
  | M14a `path.name` in the read message | L2, L3, L4, L9 |

- **Review 2 (the owner's correctness review, 2026-10-12).** Run from
  `~/.claude/plans/issue-33-review-prompt.md` in the building session itself (the `/clear`
  meant to open a fresh session arrived mid-turn); step 0's hashes held. The built-in
  `/code-review max` started on 2026-10-11 at 19:33 with 3.9 GB free; its lead fork returned
  before its ten finders finished, five finders reported, and the five correctness angles
  stopped at the account's session limit. Overnight the scratchpad, with the lead's three
  context files and the worktrees, was wiped. On 2026-10-12 the five prompts and the context
  file were recovered from the lead's transcript (its `Agent` and `Write` calls), the diff from
  git and the issue from `gh`, the worktrees rebuilt, and the five relaunched as this session's
  agents; all ten reported, and a fact-check agent checked the entry. No correctness defect in
  what the change does. The findings and what was done:
  - Pre-existing, inside the loader's new promise: a `pattern` whose repetition count
    overflows the regex compiler escaped raw as `OverflowError` on every command (three
    angles; verified): caught, with L9 (decision 6).
  - Pre-existing, outside the issue: a schema with an unresolvable `$ref` loads and fails only
    at validation as `jsonschema.exceptions._WrappedReferencingError`, which no tuple catches
    (four angles; verified), and jsonschema's default registry would fetch a remote `$ref`
    with `urlopen` at that point (the wrapper angle; verified in `validators.py`). The shipped
    schemas hold no such reference. A follow-up issue candidate; the owner declined a draft in
    this round (decision 7).
  - The dump: three angles showed that embedding `str(error)` forced the inner guard and the
    first L8, made a borderline schema's wording depend on the caller's stack depth, and tied
    L8 to the recursion limit (item 3: it failed at 5,000). Decision 5, the one-line
    `json_path: message` form, which `first_error_text` and `dataset.py` already use.
  - A deeply nested regex inside a flat schema is worded "nested too deeply": translated, but
    imprecise; not generalised (decision 6).
  - L2's literal hard-coded Python's quoting of the path, which flips to double quotes for a
    path holding an apostrophe: through `repr` now (decision 6).
  - Prose: the module docstring's per-caller sentence, the error class's sentence naming
    `swing.runs`, the setup wrapper's stale "#11" comment and the test file's `DEMO` constant
    (`conftest.FIXTURE_DIR` exists): trimmed (decision 6).
  - The record: the dash cell of the pre-round probe row and the diff-stat rows taken before
    the index row (the conventions and cross-file angles, the fact-check agent): corrected in
    the table.
  - Not taken, each against the issue's literal wording or the siblings' style: dropping C4's
    `ValueError` line and L5's not-a-`SchemaError` line; trimming C1–C3's `match=` and count
    assertions; `re.escape` in `match=`; a shared literal across test modules (the finder's
    precedent, `conftest.DEMO_MANIFEST_HASH`, noted); parametrising L2–L4; reordering the
    loader's tuple; the README bullet's provenance sentence (the README's own pattern); the
    ADR's line naming three loaders (dated prose, never edited); N1's move (decision 7); a
    Draft-04 `$schema` accepted with 2020-12 semantics (pre-existing design).
  - The lead's own evidence, the prompt's items 1–6. Item 1: a scratch `postgres` case in a
    worktree copy, run through `make test` with `PYTEST_ADDOPTS` naming it, drove a
    `{"type": 12}` schema file through `swing.cli.main` on every command: `swing ingest` with
    the manifest schema, `swing replay` with the setup schema, `swing demo` with the calendar
    schema (no run stored) and, with `swing.runs.CLAIM_SCHEMA_FILE_NAME` pointed at a broken
    file so that ingestion read the good one, the note projection: each exit 1, one `swing:`
    line naming the file, no `Traceback`, the last one `run <id> is stored, but its artifacts
    could not be written to …: the source note cannot be rendered: …` with the run stored
    once and the output directory absent; on HEAD's code (`PYTHONPATH` at a HEAD worktree)
    the same note-projection run stored the run and let a raw
    `jsonschema.exceptions.SchemaError` out of `swing.cli.main` with nothing on stderr. After
    decision 5 the lines are one line each without `\x0a` escapes. Item 2: `uv.lock` pins
    jsonschema 4.26.0, `.python-version` 3.14 read by CI. Item 3 as above. Item 4: six further
    mutants of the first loader, M12 `except Exception` (killed by L6: the decoder's
    `RecursionError` is a `RuntimeError`), M13 the two guards exchanged (L6 and L8: the outer
    tuple then catches the loader's own `ValueError` and wraps it twice), M14a and M14b
    `path.name` (killed), M15 the validator built inside the inner `try` and M16 the ingestion
    wrapper catching `ValueError`, which survived the five files and the whole offline suite
    (`964 passed, 100 skipped` each): equivalent. Item 5: the fact-check agent confirmed every
    claim but the stat rows. Item 6: the docstrings read true.

- **Records.** This entry and its row. No ADR section, as the issue's definition of done says:
  the change restores the standing claim of the `schemas.py` docstring and of the #11 note
  ("the schema-loader wrapper … exist[s] once"). No open decision is taken, no fixed decision
  or parameter changes, and the Deferred list is untouched. `docs/current-decisions.md` is
  unchanged, because its jsonschema row already names the one loader. The note "names three
  loaders, not the calendar's" (`2026-09-24-post-mvp-docs-refresh.md:178`) is closed by the
  docstring.

## Verification (with exit codes)

Machine-local overrides as in the #32 entries: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u 2300` (1,279 threads measured plus about
1,000); `.env` sourced only inside make's recipe, no `POSTGRES_*` variable in the shell. The
Compose database was found stopped, started for the two database runs and stopped after them.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 33 --repo onurqnel/swing-trade`; the same with `--comments` | 0; 0 | the body; no output (no comments) |
| `.venv/bin/python -I -c '<check_schema({"type": 12}), str(), the MRO>'`, before the decision round | – (not captured) | 11 lines, 358 characters, `issubclass` false; re-measured by `probe33.py`, exit 0 |
| `uv run --frozen --offline python <scratch>/probe33.py` | 0 | the bullets under "Measured before writing code" |
| `uv run --frozen --offline python <scratch>/probe33b.py`; `… probe33c.py` | 0; 0 | the `type` list's text prints at depth 100 and overflows at 500 to 5,000, from 332 on by bisection; 300 `items` overflow `check_schema`, 100 pass; the depth-1,000 file is 2,010 bytes |
| `.venv/bin/python -m pytest -p no:cacheprovider -q tests/reference/test_schema_loader.py`, L1 alone | 0 | `4 passed in 0.14s` |
| the same with L2–L8 and N1 | 2 | `ImportError: cannot import name 'SchemaFileError'`; `1 error in 0.13s` |
| the same after the bare class, with `-rA` | 1 | `7 failed, 5 passed in 0.17s` |
| C1–C4: `-k does_not_load` over the four caller files | 1 | `4 failed, 150 deselected in 0.14s` |
| after the loader's change: `-k "does_not_load or schema_loader"` over the five files | 1 | `3 failed, 13 passed, 150 deselected in 0.32s` |
| after the wrappers' change: the five files | 0 | `166 passed in 0.78s` |
| `make … check` | 0 | `All checks passed!`, `215 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` | 0 | `964 passed, 100 skipped in 36.82s` |
| `uv … lock --check --offline` | 0 | `Resolved 34 packages in 0.83ms` |
| `git diff --check`; `git diff --no-index --check /dev/null tests/reference/test_schema_loader.py` | 0; 1 | no output; nothing printed (the two sides differ) |
| `grep -rn SchemaError src/` | 0 | three lines, all in `src/swing/infrastructure/schemas.py` |
| `grep -rn "except (OSError, ValueError, SchemaError)" src/`; `grep -rn -F` over `src/` for each of the four old phrases | 1; 1, 1, 1, 1 | no match |
| `grep -rn -F` over `tests/` for the four old phrases, `cannot read schema` and `cannot read claim schema` | 1 each | no match |
| `git diff --stat`, before this entry's row was added to `docs/worklog.md` | 0 | ten files; not `src/swing/runs.py`, `src/swing/cli.py` or `tests/reference/golden_master.py` (with the row, eleven files; Review 2 records the final stat) |
| `grep -rn '^class .*Error\|^class StoredRecordConflict' src/ --include='*.py'` outside `calculation/`, counted | 0 | `20`, the new one `SchemaFileError` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db` | 0 | `Healthy` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1064 passed in 122.22s (0:02:02)`, no skip; `0` |
| the three named PostgreSQL regressions: `make … test` with `PYTEST_ADDOPTS="-p no:cacheprovider -rA -q <three node ids>"` and `SWING_REQUIRE_DATABASE=1` | 0 | `3 passed in 4.86s`, each `PASSED` by name |
| `.venv/bin/python -I <scratch>/mut/drive.py`, M1–M10 | 0 | each live and killed, as in the mutant table |
| after the review edits: `make … check` | 2 | `E501 Line too long (128 > 100)` in the new file's docstring, left by a review edit |
| after rewrapping it: `make … check`; `make … LOAD_ENV=: test` | 0; 0 | the same four lines (`215 files already formatted`, 88 source files); `964 passed, 100 skipped in 36.22s` |
| `.venv/bin/python -I <scratch>/mut/drive.py`, M1–M11 | 0 | each live and killed, as in the mutant table |
| `uv … lock --check --offline`; `git diff --check`; the new-file check; the `src/` greps; `git diff --stat` (still before the row) | 0; 0; 1; 0, 1, 1, 1, 1, 1; 0 | as in the first run; ten files, `120 insertions(+), 32 deletions(-)` |
| `SWING_REQUIRE_DATABASE=1 make … test` (second run, `run_in_background`); `swing_test_%` counted | 0; 0 | `1064 passed in 116.03s (0:01:56)`, no skip; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |
| after the first version's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on the new test file; the `src/` greps, the old phrases over `src/` and `tests/`; `git diff HEAD \| grep -c 'ponytail:'` and the same count over the two untracked files | 0; 0; 1, 1; 0, 1, 1, 1, 1, 1; 1, 0 | `All checks passed!`, `216 files already formatted` (this entry included), `Success: no issues found in 88 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the sides differ); `SchemaError` only in `schemas.py`, the rest no match; `0`; this entry 2 lines (this row and the Not done bullet), the test file 0 |

Review 2 (2026-10-12; the same overrides; the Compose database started for its runs; the
scratch files under the session scratchpad, the probes beside the review prompt under
`~/.claude/plans/`):

| Command | Exit | Result |
|---|---|---|
| step 0 of the review prompt: `git rev-parse HEAD origin/main`; `git status --short`; the four diff hashes; the two untracked files' hashes; the row's hash | 0 each | all as the prompt records; 13 files |
| `/code-review max` (the built-in skill; 2026-10-11 19:33, 3.9 GB free) | – (a skill) | the lead fork returned early; 5 finders reported, 5 stopped at the session limit; relaunched 2026-10-12 from the recovered prompts, 10 reports in all |
| item 2: `grep -n '^name = "jsonschema"' -A 1 uv.lock`; `cat .python-version`; `grep -n python-version .github/workflows/ci.yml` | 0; 0; 0 | `4.26.0`; `3.14`; `python-version-file: .python-version` |
| item 3: the first L8 under `sys.setrecursionlimit(5000)` through `pytest.main`; at the default | 1; 0 | `1 failed` (`…cannot load the JSON schema: [[[[` ≠ `…nested too deeply`); `1 passed` |
| `.venv/bin/python -I` probes: the unresolvable `$ref`; `re.compile("a{4294967296}")`, the overflow, bad-regex and deep-regex schemas through the loader; the one-line `json_path: message` form of five refusals | 0; 0; 0 | `_WrappedReferencingError`, no `ValueError`; `OverflowError` raw through the first loader, `SchemaError` and `RecursionError` translated; `$.type: 12 is not valid …`, the depth-1,000 message 2,044 characters on one line |
| item 1, the first loader: `make … test` with `PYTEST_ADDOPTS="--rootdir <wt> -c <wt>/pyproject.toml -p no:cacheprovider -q -rA <wt>/tests/reference/test_review33.py"` and `SWING_REQUIRE_DATABASE=1`; the same with `PYTHONPATH=<head worktree>/src -k note_projection_path_alone` | 0; 2 | `2 passed in 24.04s`, every line one line, the dump escaped; HEAD: `swing from …/wt/head/src/swing/__init__.py`, `escaped swing.cli.main: jsonschema.exceptions.SchemaError; stderr ''; runs stored: 2`, `1 failed, 1 deselected` |
| item 4: `.venv/bin/python -I <scratch>/mut/drive_extra.py five`; the same over `tests` for M15 and M16 | 0; 0 | M12 killed by L6; M13 by L6 and L8; M14a by 9 cases, M14b by L6 and L8; M15 and M16 `166 passed` over the five files and `964 passed, 100 skipped` over the suite (equivalent) |
| item 5: the fact-check agent (read-only; `make … LOAD_ENV=: test`, `make … check`, the probes, the mutant driver, the greps, the line numbers) | – (an agent) | every claim confirmed but the stat rows (eleven files with the index row) |
| the Review 2 tests first, the five files on the first loader | 1 | `8 failed, 159 passed in 1.30s` (L5, L8, N1, C1–C4 on the wording; L9 `OverflowError: the repetition number is too large`) |
| the flat loader: the five files | 0 | `167 passed in 0.96s` |
| `.venv/bin/python -I <scratch>/mut/drive2.py` | 0 | the 17 mutants of the second table, each live and killed |
| `make … check` | 0 | `All checks passed!`, `216 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!` |
| `uv … lock --check --offline`; `git diff --check`; the no-index check on the two untracked files; `grep -rn SchemaError src/`; the wrappers' tuple over `src/`; the four old phrases over `src/` and `tests/`; `git diff --stat HEAD`, then `-- src tests docs/design`; the class count; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1, 1; 0; 1; 1, 1, 1, 1; 0, 0; 0; 1 | `Resolved 34 packages`; no output; nothing printed; two lines, both `schemas.py` (`:13`, `:24`); no match; no match; `11 files changed, 130 insertions(+), 33 deletions(-)` and `10 files changed, 129 insertions(+), 33 deletions(-)`; `20`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1065 passed in 231.96s (0:03:51)`, no skip (the review's own runs ran beside it); `0` |
| item 1 again, the flat loader: the scratch case against the tree | 0 | `2 passed in 21.31s`, each line `…: cannot load the JSON schema: $.type: 12 is not valid under any of the given schemas`, no `\x0a` |
| `make … LOAD_ENV=: test` | 0 | `965 passed, 100 skipped in 63.62s (0:01:03)` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry and on the new test file; `grep -rn SchemaError src/`, the wrappers' tuple over `src/`, the four old phrases over `src/` and `tests/`; `git diff HEAD \| grep -c 'ponytail:'` and the count over the two untracked files; `git status --porcelain`; `git diff HEAD` over `migrations`, `setups`, `schemas`, `calendars`, `runs.py`, `cli.py`, `text.py` and `golden_master.py`; `gh repo view --json visibility`; `git fetch origin`; `git rev-parse HEAD origin/main` | 0; 0; 1, 1; 0, 1, 1, 1, 1, 1; 1, 0; 0; 0; 0; 0; 0 | the same four lines; no output; nothing printed; `schemas.py:13` and `:24`, the rest no match; `0`, this entry 3 lines (this row, the first version's row and the Not done bullet), the test file 0; 13 files; 0 bytes; `PRIVATE`; both `22decba…`. Retaken hashes: `git diff HEAD -- src tests docs/design` `40b2181b7e4d…` (10 files, 129 insertions, 33 deletions; 11 files and 130 with the index row), `-- src` `f6f854112e1a…`, `-- tests` `44e10770d03a…`; the test file `01e20198ee38…` (160 lines), this entry `a8468d10086a…` (397 lines) before this row |

The close-out (part B of the review prompt, on the owner's yes in the Review 2 round):

| Command | Exit | Result |
|---|---|---|
| `git diff --check`; `git diff --no-index --check /dev/null` on this entry, once more before the commits | 0; 1 | no output; nothing printed |
| `git add <the 11 code, test and README files>` and `git commit -F <message>`; `git add` the entry and `docs/worklog.md` and `git commit -F <message>`; `git status --porcelain \| wc -l` | 0; 0; 0 | `89f4f40` "Translate schema-loader failures once in load_schema_validator (issue #33)" (11 files, 289 insertions, 33 deletions); `3545955` "Record issue #33: the worklog entry and its row" (2 files, 399 insertions); `0` |
| `git push origin main` | 0 | `22decba..3545955  main -> main` |
| `gh run list --branch main` (polled for `3545955`); `gh run watch 38268076738 --exit-status`; `gh run view 38268076738 --json status,conclusion,headSha`; `gh run view 38268076738 --log` | 0; 0; 0; 0 | run `38268076738` after one poll; `completed`, `success`, `3545955b…`; `All checks passed!`, `216 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!`, `965 passed, 100 skipped in 47.99s` |
| the hygiene grep over the close comment (`passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad`, agent ids) | 1 | no match |
| `gh issue close 33 --reason completed --comment …`; `gh issue view 33 --json state,stateReason,closedAt,comments` | 0; 0 | `Closed issue onurqnel/swing-trade#33`; `CLOSED`, `COMPLETED`, `2026-10-12T15:10:33Z`, one comment, `issuecomment-6127043612` |
| the M2-18 row of `docs/design/06-mvp-scope.md` (`:69`) set from `open` to `closed`; `wc -c` on the file | 0 | one line changed; 14,561 characters |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **The close-out commit's own push and CI run** ("Record the push, CI run and close of issue
  #33", this entry and the work-order row): recorded in the part C entries that follow and in
  the project-state memory, as the #32 entries did.
- **Part C** (decision 7): C1, the end-to-end pin through `swing.cli.main`, and the standing
  import guard land after the close-out, each as its own commit with its own entry.
- **N1's place** (Standards point 3; decision 7): the reviewer would move it to
  `test_run_defaults.py`, which holds the sibling database-free `note_input` cases (`:183`,
  `:221`) with the same manifest and archive setup. It stays beside L7, where decision 4 put
  it.
- **One shared literal for jsonschema's text** (Standards point 4, the Reuse angle): C1–C4
  each write `$.type: 12 is not valid under any of the given schemas`, which the new file
  names `TYPE_12`. Not taken: the test modules share helpers only through `conftest.py`, and
  each case reads alone; `conftest.DEMO_MANIFEST_HASH` is the one precedent for a shared
  expected literal.
- **The unresolvable or remote `$ref`** (Review 2): a schema file that loads but holds a
  reference nothing resolves fails only at validation, as a jsonschema error no tuple catches,
  and the default registry would fetch a remote one over the network. Pre-existing and
  outside the issue; a follow-up issue candidate (an empty `referencing.Registry`, the
  referencing error translated at validation time); the draft was declined in this round.
- **The path twice in a missing file's message**: an `OSError`'s own text names the path
  (decision 3), so "the schema path appears once" holds for the prefix. C1–C3 count the name
  on the `{"type": 12}` form, as the acceptance criterion words it.
- **A deeply nested regex** inside a flat schema is worded "nested too deeply" (Review 2):
  translated, no traceback, imprecise; not generalised (decision 6).
- **`ponytail:` markers**: none added. `git diff HEAD | grep -c 'ponytail:'` prints `0`, and
  in the two untracked files the string appears only in this bullet and in the Verification
  rows that record the search.
