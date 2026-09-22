# 2026-09-22: Issue #14: one `InputKind` vocabulary across the schema, ingestion and the contracts

## Work

- **Trigger.** `/work-issue 14` in plan mode on `main` at `44b01a7` (clean tree). Read in the
  skill's order: the six directory `CLAUDE.md` files, the issue body and its 2026-09-14
  owner comment (which holds where they differ), the ADR Deferred list, `decimal-v1`,
  `utc-v1` and the #12 section, design 02 and the schema, the two #8 entries of 2026-09-17.
  No plan directory: the issue fits one session.
- **Decision round (grilling, one `AskUserQuestion`, every answer the recommended option).**
  1. `contracts.DATASET_INPUT_KINDS` is deleted; the #12 vocabulary test pins the schema
     enum and the ingestion table from `InputKind` itself, its hand literal unchanged.
  2. `IngestionAttempt.input_kind` and ingestion's `InputReport.input_kind` become
     `InputKind` through `_vocabulary`.
  3. `scripts/generate_demo_fixtures.py` spells the members; `GENERATOR_VERSION` stays.
  4. The AC2 evidence is a static negative case under `tests/typecheck/` plus the probe
     recorded below.
- **Measured before writing code** (Python 3.14.7, psycopg 3.3.5, mypy 1.20.2, uv 0.12.10).
  - A six-member `StrEnum` in `json.dumps(..., sort_keys=True, separators=(",", ":"))`
    gives `{"input_kind":"bar_file"}`; an f-string and `str()` give `bar_file`; `repr` is
    `<K.BAR_FILE: 'bar_file'>`. `hash(K.BAR_FILE) == hash("bar_file")`, `K.BAR_FILE ==
    "bar_file"`, a dict keyed by `("bar_file", 1)` is hit by `(K.BAR_FILE, 1)`,
    `frozenset(K) == frozenset({...})`, and `sorted` orders members by value. `K("bar_files")`,
    `K(123)`, `K(None)` and `K(True)` raise `ValueError` (`'bar_files' is not a valid K`);
    `K(K.NOTE)` returns the member. MRO `K, StrEnum, str, ReprEnum, Enum, object`.
  - psycopg 3.3.5 `Transformer().get_dumper(member, PyFormat.TEXT)` is `StrDumperUnknown`
    (oid 0), `PyFormat.BINARY` is `StrBinaryDumper` (oid 25); both dump `b'bar_file'`. A plain
    `str` selects the same text dumper: the stored text is unchanged. (The first probe passed
    `pq.Format` instead of `PyFormat` and raised `TypeError`; corrected.)
  - Seven scratch files under strict mypy 1.20.2, one invocation each: an exhaustive `match`
    over a six-member `StrEnum` ending in `case _: assert_never(kind)` passes (0); with one
    member removed, `Argument 1 to "assert_never" has incompatible type "Literal[K.F]";
    expected "Never"  [arg-type]` (1); a member-expression subject `match item.input_kind:`
    narrows: complete passes (0), a missing member is reported as `Literal[K.C]` (1); a
    `dict` literal typed `Mapping[K, int]` with one key missing passes (0), so a table
    cannot be the guard; the missing-case `assert_never(kind)  # type: ignore[arg-type]`
    passes under `warn_unused_ignores` (0) and is `Unused "type: ignore" comment
    [unused-ignore]` (1) once every member is handled.
- **Built.**
  - [`types.py`](../../src/swing/calculation/types.py): `InputKind(StrEnum)` with the six
    values in the schema's order; `DatasetManifestInput.input_kind` and
    `IngestionAttempt.input_kind` are `InputKind`.
  - [`contracts.py`](../../src/swing/calculation/contracts.py): `DATASET_INPUT_KINDS` and its
    docstring deleted; `make_dataset_manifest_input` and `make_ingestion_attempt` take
    `InputKind | str` and map it through `_vocabulary`, so the manifest loader and the record
    loader keep handing them JSON text; the `ContractError` still names `input_kind`, which is
    all the #12 tests match (`match="input_kind"`), while its list is now in declaration order
    and no longer echoes the offending value that `DATASET_INPUT_KINDS` printed.
  - [`dataset.py`](../../src/swing/ingestion/dataset.py): `INPUT_KINDS` is
    `Mapping[InputKind, InputKindSpec]` and `MEDIA_TYPES` `Mapping[InputKind, str]`;
    `InputReport.input_kind: InputKind`; the note and claim refs are checked against
    `InputKind.NOTE` and `InputKind.CLAIM`; the feed is set when `kind is InputKind.BAR_FILE`;
    `ingest_bar_file` passes the member; `_ingest_input`, `_loader_for` and
    `_in_receipt_order` take `InputKind`; `_loader_for` matches the members and ends in
    `case _: assert_never(kind)`, the runtime `IngestionError("unknown input kind …")`
    fallback gone (no test reached it).
  - [`original.py`](../../src/swing/replay/original.py): `resolve_recorded_inputs` matches
    `item.input_kind`: three parsers, one case naming `identifier_history_file`, `note` and
    `claim` as retained-only, `case _: assert_never(item.input_kind)`.
  - [`generate_demo_fixtures.py`](../../scripts/generate_demo_fixtures.py): `kinds: dict[str,
    InputKind]` and ten member spellings (the tenth, in `later_revisions`, after the step-5
    review); `GENERATOR_VERSION` stays `demo-fixtures-v1`.
  - Unchanged on purpose: `reporting.model.RawInput.input_kind: str` (it renders text),
    `cli.py`, `runs.py`, `database.py` (a member is a `str`; the text written is its value),
    the schema, every fixture and migration.
- **Test-first order.** Two vertical slices at the seams agreed in the round.
  1. `test_manifest_contract.py`: the vocabulary test compares `frozenset(InputKind)`; new
     `test_a_manifest_input_carries_the_input_kind_member` (`is InputKind.BAR_FILE`, and the
     member passed back builds an equal item); plus the new
     [`tests/typecheck/input_kind.py`](../../tests/typecheck/input_kind.py). Red: pytest
     exit 2 (`ImportError: cannot import name 'InputKind'`), mypy exit 1 (`attr-defined`, and
     the ignore reported unused because the import was `Any`). Green after `types.py` and
     `contracts.py`: `29 passed`, mypy clean.
  2. `test_core_contracts.py`: `test_an_ingestion_attempt_names_its_input_kind_from_the_vocabulary`
     (hand values `HEX64_ZERO`, `BAR_RECEIVED`, `BAR_READY`). Red: exit 1, `assert 'bar_file'
     is <InputKind.BAR_FILE: 'bar_file'>`. Green: `33 passed`.

  Then the table, both dispatches and the generator, covered by the existing tests
  (`test_fixture_ingestion.py`, `test_replay.py`, `test_regeneration_reproduces_the_checked_in_tree_byte_for_byte`).
- **AC2 probe** (a script edits, runs `mypy <file>`, restores, and compares the sha256 before
  and after). `InputKind.CLAIM` dropped from the resolver's retained-only case:
  `src/swing/replay/original.py:202: error: Argument 1 to "assert_never" has incompatible type
  "Literal[InputKind.CLAIM]"; expected "Never"  [arg-type]`. The `NOTE` loader dropped from
  `_loader_for`: `src/swing/ingestion/dataset.py:607: … "Literal[InputKind.NOTE]" …`. Control
  (no change): `Success`. Both files restored byte for byte.
- **Documents.** The ADR section "One `InputKind` vocabulary (2026-09-22, issue #14)", which
  supersedes the #12 section's owner statement and its "any other kind is a `ContractError`";
  the #14 row of `docs/design/README.md`; two bullets of `tests/reference/README.md`. Root
  `README.md` and `src/swing/ingestion/CLAUDE.md` name no vocabulary, so nothing changed there.
- **Review (step 5).** `mattpocock-skills:code-review`: two read-only sub-agents over
  `git diff HEAD` plus the untracked file. Spec: the issue body, its 2026-09-14 comment and the
  four round decisions. Standards: the root and three directory `CLAUDE.md` files,
  `decimal-v1`, `utc-v1` and the skill's Fowler smell baseline.
  - Standards: no documented-standard violation; five judgement calls. Spec: no scope creep,
    one partial item, one item satisfied by condition, one questionable choice.
  - Acted on: the one string spelling left in the generator's `later_revisions` block
    (`"input_kind": "bar_file"`, found by both) is `InputKind.BAR_FILE`, the same bytes; the
    positive function of `tests/typecheck/input_kind.py` mirrored the resolver's `match` and
    proved nothing strict mypy on the resolver does not, so it is gone and the ADR bullet says
    the resolver is the positive case.
  - Suppressed by a documented rule: two `match` statements over one enum (ingestion and
    replay stay separate). Satisfied by condition: the definition-of-done line on `README.md`
    and the ingestion `CLAUDE.md`. Under Not done: the `InputKind | str` parameter type.
  - Step 4 ran again after the fixes (the rows below the review rows).
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`; direct `uv`
    commands as `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv`. uv warned that
    the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it.
  - Exit codes were captured by redirecting to a file (the Bash tool is zsh). Two zsh
    mistakes are recorded in the table: an unquoted variable is not word-split, so
    `ruff format $FILES` exited 2 and a variable holding `docker compose -f … -f …` exited
    127; both were rerun with the arguments spelled out.
  - `make test` ran with `SWING_REQUIRE_DATABASE=1`, `PYTEST_ADDOPTS="-p no:cacheprovider"`,
    `timeout 520` and `ulimit -u 4000`: the `1600` of the #8 entries failed with `fork
    failed: resource temporarily unavailable`, because this desktop session already holds
    1 635 threads (118 processes). Its output was read only through `grep -iv password`.
  - `.env` was not read; only the `test` recipe sourced it. `db` was started with
    `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`
    (no polling loop) and stopped afterwards.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| StrEnum and psycopg probe (`uv run --frozen --offline python -`) | 0 | the values above |
| mypy over the seven scratch probes, one run each | 0; 1; 0; 1; 0; 0; 1 | as itemised above |
| slice 1 red: `pytest tests/reference/test_manifest_contract.py`; `mypy tests/typecheck/input_kind.py` | 2; 1 | `ImportError: cannot import name 'InputKind'`; `Module "swing.calculation.types" has no attribute "InputKind"  [attr-defined]`, `Unused "type: ignore" comment` |
| slice 1 green: the same two | 0; 0 | `29 passed in 0.06s`; `Success: no issues found in 1 source file` |
| slice 2 red: `pytest tests/reference/test_core_contracts.py -k input_kind_from_the_vocabulary` | 1 | `assert 'bar_file' is <InputKind.BAR_FILE: 'bar_file'>` |
| slice 2 green: `pytest tests/reference/test_core_contracts.py` | 0 | `33 passed in 0.07s` |
| `ruff format $FILES` (zsh: one word) | 2 | `No such file or directory` |
| `ruff check .`; `ruff format --check .` before formatting | 0; 1 | `All checks passed!`; `1 file would be reformatted` (`contracts.py`) |
| `ruff format` over the eight touched files; `ruff format --check .`; `ruff check .` | 0; 0; 0 | `1 file reformatted, 7 files left unchanged`; `162 files already formatted`; `All checks passed!` |
| `mypy` (the configured files) | 0 | `Success: no issues found in 85 source files` |
| AC2 probe: resolver minus `CLAIM`; dispatch minus `NOTE`; control | 1; 1; 0 | the two `arg-type` lines above; `Success` |
| `make check` | 0 | Ruff `All checks passed!`, `162 files already formatted`, mypy `Success: no issues found in 85 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `$C up -d --wait …` with `C` holding the compose command (zsh: one word) | 127 | `no such file or directory: docker compose -f …` |
| `SWING_REQUIRE_DATABASE=1 make test` with no database running | 2 | `1 failed, 722 passed, 100 errors in 30.05s`, every one `connection to server at "127.0.0.1", port 55432 failed: Connection refused` (the failed test: `test_the_documented_connection_reads_the_same_settings`) |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.76ms` |
| `git diff --check`; `git diff --no-index --check /dev/null tests/typecheck/input_kind.py` | 0; 1 | no whitespace error; exit 1 only because the sides differ |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Container swing-trade-db-1 Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make test` | 0 | `823 passed in 110.94s (0:01:50)` (821 before #14 plus the two new reference tests) |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Container swing-trade-db-1 Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| `ponytail:` grep over `git diff HEAD` and the untracked file | 1 | no match |
| review fixes: `ruff format --check` and `mypy` over `tests/typecheck/input_kind.py` and the generator | 0; 0 | `2 files already formatted`; `Success: no issues found in 2 source files` |
| after the review: `make check` | 0 | Ruff `All checks passed!`, `163 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| after the review: `SWING_REQUIRE_DATABASE=1 make test` | 0 | `823 passed in 116.88s (0:01:56)` |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.53ms` |
| `git diff --check`; `git diff --no-index --check /dev/null` on `tests/typecheck/input_kind.py` and this entry | 0; 1, 1 | no whitespace error; exit 1 only because the sides differ |
| `ponytail:` grep over `git diff HEAD` and the untracked file, after the review | 1 | no match |
| relative-link check over the five changed Markdown files (inline Python); trailing-space grep over them | 0; 1 | 122 links, 1 reported missing: the utc-v1 grammar `(Z\|+hh:mm\|-hh:mm)` in the ADR, text rather than a link; no match |
| `ruff format --check --verbose .` | 0 | `163 files already formatted`; the resolver lists the Markdown files too, so this entry is the 163rd |
| after this entry, its index row and the review edits: relative-link check over the five changed Markdown files; trailing-space grep; `git diff --check` | 0; 1; 0 | 122 links, 1 reported missing: the utc-v1 grammar text in the ADR, not a link; no match; no whitespace error |

## Not done

- **Commit, push, CI, closing #14 and work-order row M2-01:** the owner decides, after their
  `/code-review` in another session.
- **`make compose-check`, `make web-build`, `make web-test`:** not run; no Compose or web
  file changed (`make check` ran the web static checks).
- **`reporting.model.RawInput.input_kind`** stays `str`: reporting renders text and the
  issue's scope names the manifest input, the table and the two dispatches.
- **`INPUT_KINDS` completeness** stays a test-time guard (the vocabulary test), because a
  mapping literal with a missing key type-checks (measured); the issue asks mypy to guard the
  two dispatches, which it now does.
- **`ponytail:` markers:** none added.
- **`input_kind: InputKind | str` on the two constructors** (both reviewers, a judgement
  call). The `_vocabulary` precedent types the parameter as the enum only (`timeframe:
  Timeframe`, `session_kind: SessionKind`) and converts text in the parser, so the wider type
  lets a typed call site pass `"bar_files"` past mypy, which `_vocabulary` still refuses at
  run time. Narrowing it would give `record.py` its own text-to-member conversion (with a
  `RecordError` still naming `input_kind`) and add `# type: ignore[arg-type]` to the #12
  tests that pass text, against AC1's "keep passing unchanged"; the ADR section records the
  wider type. The owner decides.
