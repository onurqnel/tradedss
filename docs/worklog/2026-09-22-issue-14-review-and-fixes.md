# 2026-09-22: Issue #14: correctness review of the uncommitted tree and the owner's fixes

## Work

- **Trigger.** The owner's correctness review of the uncommitted #14 work before any commit
  (`git diff HEAD` on `main` at `44b01a7`, plus the untracked `tests/typecheck/input_kind.py`
  and the [2026-09-22 entry](2026-09-22-issue-14-input-kind-vocabulary.md)). The brief is
  `~/.claude/plans/issue-14-review-prompt.md`, outside the repository; this entry is the
  record. The spec is issue #14 with its 2026-09-14 comment, which holds where they differ,
  and the ADR section "One `InputKind` vocabulary (2026-09-22, issue #14)", whose four owner
  decisions are fixed.
- **Review, read-only, in plan mode.**
  - The built-in `code-review` skill at `high` over the scope, the two untracked files
    included: five candidates (the `_vocabulary` message, the `_loader_for` `assert_never`,
    the `InputKind | str` type, `RawInput.input_kind`, the attempt test's member path), each
    handed to a lens below with a verdict required.
  - A lens workflow (`wf_79f75a19-efe`, 26 agents, 0 errors, 509 tool uses, 34 minutes): five
    read-only lens agents (test strength, typing, bytes, documents, records), each reproducing
    its own findings; a reproduction skeptic and a by-design skeptic per finding; a
    completeness critic. The lead closed the critic's one un-run mutant (`TP`) and re-measured
    the config option before reporting.
  - Ten findings, all reproduced; no code correctness defect. The owner chose the fixes in one
    `AskUserQuestion` round (typing kept wide; worklog and ADR corrections; the mypy config
    line; the full database set).
- **Measured before writing code.**
  - `git status` matched the brief's list; HEAD `44b01a7`; Python 3.14.7, mypy 1.20.2,
    psycopg 3.3.5, uv 0.12.10; 1 310 threads in the desktop session, so `ulimit -u 4000`.
  - The mutant harness of the memory note (a pytest plugin loaded with `-p` that re-executes
    one module with one string replaced and installs it in `sys.modules` and on its parent
    package) was rebuilt in the scratchpad. Controls before any new mutant: the identity
    mutant on `swing.replay.original` exited 0 (`50 passed`); the killed control
    (`InputKind.CLAIM` dropped from the retained-only case) exited 1 (`15 failed, 28 passed,
    7 errors`, `AssertionError: Expected code to be unreachable`).
  - A scratch copy of the tree (`git ls-files` plus the untracked files, no `.env`) for every
    mypy probe, `.venv/bin/mypy` from the copy root: `Success: no issues found in 85 source
    files`.
- **Test strength: nine mutants killed, one survives by construction.** Each is one string
  replaced in one module; the test files named in the table below.

  | Mutant | Module: replacement | Exit | Result |
  |---|---|---|---|
  | T3 | original.py: the `INSTRUMENT_FILE` and `SECTOR_MEMBERSHIP_FILE` cases exchanged | 1 | `14 failed, 29 passed, 7 errors` (`EvidenceError: … the header must name exactly the columns …`) |
  | T4 | original.py: the retained-only case parses its bytes as instruments | 1 | `14 failed, 29 passed, 7 errors` |
  | T7 | contracts.py: `make_dataset_manifest_input` builds with a raw `InputKind(input_kind)` | 1 | `2 failed, 110 passed`: the #12 record test (`RecordError: the run record is malformed: ValueError(…)` misses `match="input_kind"`) and the #12 vocabulary test |
  | T8 | contracts.py: the same in `make_ingestion_attempt` | 1 | `1 failed, 32 passed` (`ValueError` where `ContractError` is expected) |
  | TP | contracts.py: `make_ingestion_attempt` stores the text as given | 1 | `1 failed, 32 passed` (`assert 'bar_file' is <InputKind.BAR_FILE: 'bar_file'>`) |
  | T10 | generator: the `later_revisions` kind becomes `InputKind.NOTE` (on the scratch copy; the test loads the script by path) | 1 | `1 failed, 1 passed`; `manifest.json` differs by one line |
  | T11 | types.py: `BAR_FILE = "bar_files"` | 1 | `11 failed, 18 passed` |
  | T12 | dataset.py: the note media type becomes `text/csv` | 1 | `1 failed, 30 passed` (the regeneration test; `test_manifest_contract.py` alone sees nothing) |
  | T16 | dataset.py: the `CLAIM` row removed from `INPUT_KINDS` | 1 | `1 failed, 28 passed` (the vocabulary test) |
  | T5 | original.py: `assert_never(item.input_kind)` → `pass` | 0 | `50 passed`; mypy `Success` |

  `T5` is the resolver's static guard: `case _: pass` type-checks, and the block plus its
  `assert_never` import deleted passes `ruff check`, `ruff format --check`, mypy and every
  test, after which a member dropped from the retained-only case is silent. The dispatch is
  guarded by its `Loader` return type (`dataset.py:573: error: Missing return statement` once
  the `NOTE` case goes). No runtime test can catch `T5`: every kind reaching the `match` is a
  member. Two further survivors were declined by the owner: `TX` (`!r` on the problem line
  `original.py:204`, unchanged since HEAD, `50 passed`) and `TCR5` (a contrived member/text
  asymmetry in `make_ingestion_attempt`, `33 passed`). CR2 was refuted: `_loader_for`'s only
  caller iterates the typed table, so no path hands it a non-member.
- **Typing: measured; the owner keeps the wide type.** `contracts.py` has eight `_vocabulary`
  calls; the two #14 constructors are the only ones annotated `InputKind | str`, and every
  other vocabulary converts text in its parser or loader (`Timeframe(row["timeframe"])` at
  `market_data.py:285`, `Timeframe(_text(…))` at `record.py:385`). Callers: two members and
  two JSON texts in `src` and `scripts`, 15 text sites in tests. Narrowing both annotations on
  the copy: `Found 15 errors in 8 files` (`record.py:430` and 14 test lines in seven files,
  five of which import no `InputKind`); the attempt alone: 2 (both in the new #14 test); the
  naive `InputKind(_text(…))` at `record.py:430` fails the #12 record test's regex
  (`ValueError("'bar_files' is not a valid InputKind")`), so a public `input_kind_from_text`
  in `contracts` (13 source lines, messages unchanged) would be needed, and the #12 vocabulary
  test changes at two lines either way. A misspelt literal at a typed call site type-checks
  today (`Success: no issues found in 1 source file`) and is refused at run time
  (`ContractError: input_kind must be one of […]`). The owner chose to keep `InputKind | str`;
  the Not done item of the 2026-09-22 entry is thereby decided. CR4 (`RawInput.input_kind:
  str` receiving members): member and text values are equal, hash-equal and JSON-identical
  and differ only in `repr`; nothing compares a live report with a rebuilt one; not new
  evidence.
- **Bytes: every write site renders the value.** `canonical_json_bytes` (the manifest
  document, the run-record document, the jsonb `canonical_document`), `render.py:96` and its
  two `_code` lines, `cli.py:295` and the error f-strings; `make_dataset_manifest` orders
  members as their values; psycopg 3.3.5 hands libpq `b'bar_file'` as text (`StrDumperUnknown`,
  oid 0) for `PyFormat.AUTO` and `TEXT` and `StrBinaryDumper` for `BINARY`, exactly as for a
  plain `str`, and `database.py:451-479` uses `%s` placeholders with no binary flag; the hand
  literal `c48712a9…1c10`, the demo hash `de0b542f…50b8` and `fixtures/demo/manifest.json` are
  untouched by the diff. Mixed text and member keys hit (`payloads[(item.input_kind, …)]`,
  `refs.get(name) != kind`, `item.input_kind == kind`).
- **Documents and records.** Every statement of the ADR section, the design row and the two
  README bullets was checked against the tree, and every number of the 2026-09-22 entry
  re-ran (`make check` with `163 files already formatted` and `85 source files`, `uv lock`,
  `git diff --check`, `29 passed`, `33 passed`, the non-database suite `721 passed, 102
  skipped`, the AC2 probe lines `original.py:202` and `dataset.py:607`, the seven probe codes,
  the 122-link check, the format). Three record errors and two document wordings found and
  fixed below; two ADR wordings declined (Not done).
- **Fixed, as the owner chose** (no application file changed).
  - [The 2026-09-22 entry](2026-09-22-issue-14-input-kind-vocabulary.md): lines 46-47 said the
    `input_kind must be one of […]` message "is unchanged"; HEAD printed the sorted set plus
    `, not 'bar_files'` (`git show HEAD:src/swing/calculation/contracts.py`, line 444), the
    tree prints the members in declaration order with no offending value (probe); the
    sentence now names what is unchanged, the `input_kind` name the #12 tests match. Line 60
    said "nine member spellings"; `grep -c 'InputKind\.'` over the generator is 10, the tenth
    in `later_revisions` after the step-5 review. Row 150's Exit cell held `0 matches` for a
    grep that exits 1 (row 142 records the same grep as `1`); it is `1`, `no match`.
  - [The ADR section](../architecture-decisions.md#one-inputkind-vocabulary-2026-09-22-issue-14):
    "five readers … read the enum" counted the schema enum, a JSON string list that reads
    nothing, and omitted the `contracts` constructors; the bullet now says the four code sites
    spell every member from the enum, the constructors map text onto it and the schema list is
    pinned by the test. "(the #12 tests, unchanged)" is now "(the #12 `bar_files` assertions,
    unchanged)": the #12 vocabulary test changed in two hunks under decision 1. The
    "Exhaustive dispatch" bullet records the config line below.
  - `pyproject.toml`: `enable_error_code = ["exhaustive-match"]` under `[tool.mypy]`. Red
    before, green after, on a fresh scratch copy: the unedited copy with the line `Success: no
    issues found in 85 source files`; the silent shape (the resolver's `case _:` block and its
    import deleted, `InputKind.CLAIM` dropped) with the line exits 1,
    `src/swing/replay/original.py:187: error: Match statement has unhandled case for values of type "Literal[InputKind.CLAIM]"  [exhaustive-match]`
    (`ruff check` clean); the same shape without the line: `Success`. `scripts/check_scaffold.py`
    still validates the TOML. No decision of the section changes, so no dated bullet.
- **The database set (the owner's yes).** `db` started with `docker compose -f compose.yaml
  -f compose.local.yaml up -d --wait --wait-timeout 60 db` and stopped afterwards.
  - `SWING_REQUIRE_DATABASE=1 make test` after every edit: `823 passed`.
  - The four ingestion-only mutants, each through `make test` with
    `PYTEST_ADDOPTS="-p mutant_plugin -p no:cacheprovider -q tests/reference/test_fixture_ingestion.py"`
    (only that file collected, so no child pytest is spawned), controls first:

    | Mutant | Module: replacement | Exit | Result |
    |---|---|---|---|
    | identity | dataset.py: the feed rule replaced by itself | 0 | `27 passed in 31.47s` |
    | killed control | dataset.py: `for kind in INPUT_KINDS:` → `for kind in list(INPUT_KINDS)[1:]:` | 2 | `10 failed, 14 passed, 3 errors` (`ForeignKeyViolation`) |
    | ML | dataset.py: the `INSTRUMENT_FILE` and `IDENTIFIER_HISTORY_FILE` loaders exchanged | 2 | `10 failed, 14 passed, 3 errors` (`IngestionError: instruments/instruments.csv: BarFileError: the header must name exactly …`) |
    | MA | contracts.py: `make_ingestion_attempt` breaks the member path (the `TCR5` spec) | 2 | `14 failed, 10 passed, 3 errors` (`ContractError: input_kind must be one of […]`) |
    | MG | dataset.py: the note kind's grammar version becomes `BAR_FILE_GRAMMAR_VERSION` | 0 | `27 passed in 27.76s` |
    | MF | dataset.py: `feed=manifest.feed if kind is InputKind.BAR_FILE else None` → `feed=manifest.feed` | 0 | `27 passed in 29.66s` |

    Liveness of the two survivors, a scratch probe reading `ingestion_attempt` grouped by
    kind, feed and grammar version after a demo ingest: the control gives
    `('note', None, 'markdown-note-v1', 1)` and a `None` feed on every non-bar kind; under
    `MG` the note row is `('note', None, 'fixture-csv-v1', 1)`; under `MF` every kind carries
    `'fixture'`. Both columns are #2/#11 behaviour on lines the #14 diff touched only in
    spelling; the ingestion tests assert neither (`_attempts` reads status and error).
    Recorded, not fixed (Not done).
  - End-to-end: a scratch test ingests the demo set into a throwaway database and reads
    through the server: `SELECT DISTINCT input_kind` from `dataset_manifest_input` and from
    `ingestion_attempt`, and `e->>'input_kind'` over
    `jsonb_array_elements(canonical_document->'inputs')` of `dataset_manifest`, each
    `['bar_file', 'claim', 'identifier_history_file', 'instrument_file', 'note',
    'sector_membership_file']`; `pg_typeof` is `text` for both columns; 58 rows each;
    `1 passed`.
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`; direct `uv` as
    `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv`; mypy on the scratch copies
    as `<repo>/.venv/bin/mypy` from the copy root. uv warned that the shell's pyenv
    `VIRTUAL_ENV` does not match `.venv` and ignored it.
  - Exit codes were captured by redirecting to a file (the Bash tool is zsh). Database runs
    used `ulimit -u 4000`, `timeout 520`, `PYTEST_ADDOPTS="-p no:cacheprovider"` and were read
    through `grep -iv password`; `.env` was sourced only by the `test` recipe and never read.
    In-memory mutants ran one at a time as `MUTANT_SPEC="$(cat <spec>.json)"
    PYTHONPATH=<scratch>/plug … pytest -p mutant_plugin -p no:cacheprovider -q <files>` (no
    database) or through `make test` with the same options in `PYTEST_ADDOPTS` (database).
  - The harness, the specs, the scratch copies and the two scratch tests stay in the session
    scratchpad, which is wiped between sessions; this entry holds the tables and the commands.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --porcelain`; `git rev-parse --short HEAD` | 0; 0 | the brief's file list; `44b01a7` |
| `uv run --frozen --offline python -c` (versions) | 0 | Python 3.14.7, mypy 1.20.2, psycopg 3.3.5 |
| `code-review` skill at `high` | n/a | five candidates, no correctness bug |
| workflow `wf_79f75a19-efe` | 0 agent errors | 26 agents, 509 tool uses, 34 minutes |
| harness controls: identity; killed (`test_replay.py`) | 0; 1 | `50 passed`; `15 failed, 28 passed, 7 errors` |
| T3; T4; T5 (`test_replay.py`) | 1; 1; 0 | `14 failed, 29 passed, 7 errors`; the same; `50 passed` |
| T7 (`test_replay.py test_manifest_contract.py test_core_contracts.py`); T8; TP (`test_core_contracts.py`) | 1; 1; 1 | `2 failed, 110 passed`; `1 failed, 32 passed`; `1 failed, 32 passed` |
| T10 (copy, `test_demo_fixture_generator.py`); T11 (`test_manifest_contract.py`); T12 (`test_demo_fixture_generator.py test_manifest_contract.py`); T16 (`test_manifest_contract.py`) | 1; 1; 1; 1 | `1 failed, 1 passed`; `11 failed, 18 passed`; `1 failed, 30 passed`; `1 failed, 28 passed` |
| TX; TCR5 (declined) | 0; 0 | `50 passed`; `33 passed` |
| copy mypy: unedited; T5; T5 with `CLAIM` dropped; T6 with the `NOTE` case dropped | 0; 0; 0; 1 | `Success: no issues found in 85 source files` three times; `dataset.py:573: error: Missing return statement` |
| copy mypy: both annotations narrowed; the attempt only; the manifest only | 1; 1; 1 | `Found 15 errors in 8 files`; `Found 2 errors in 1 file`; `Found 13 errors in 7 files` |
| copy pytest over the two #12 tests: control; naive `InputKind(_text(…))`; public helper; local helper | 0; 1; 0; 0 | `2 passed`; `1 failed, 1 passed`; `2 passed`; `2 passed` |
| `make_dataset_manifest_input(input_kind="bar_files", …)`: mypy on the copy; run | 0; 1 | `Success: no issues found in 1 source file`; `ContractError: input_kind must be one of […]` |
| bytes probes (`json.dumps`, f-string, `str()`, psycopg `Transformer` AUTO/TEXT/BINARY, `RawInput` equality) | 0 | the values above |
| non-database suite, `pytest -p no:cacheprovider -q tests` (records lens) | 0 | `721 passed, 102 skipped` |
| AC2 probe on the copy: control; resolver minus `CLAIM`; dispatch minus the `NOTE` case | 0; 1; 1 | `Success`; `original.py:202 … "Literal[InputKind.CLAIM]"`; `dataset.py:607 … "Literal[InputKind.NOTE]"` |
| `input_kind.py` with `CLAIM` handled, on the copy | 1 | `Unused "type: ignore" comment  [unused-ignore]` |
| relative-link check and trailing-space grep over the five changed Markdown files (records lens) | 0; 1 | 122 links, 1 reported missing (the utc-v1 grammar text, not a link); no match |
| config red/green on a fresh copy: unedited with the line; silent shape with the line; `ruff check` of that shape; silent shape without the line | 0; 1; 0; 0 | `Success … 85 source files`; `original.py:187: … [exhaustive-match]`; `All checks passed!`; `Success … 85 source files` |
| `uv run --frozen --offline python scripts/check_scaffold.py` | 0 | `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).` |
| after the edits: `make check` | 0 | Ruff `All checks passed!`, `163 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| database mutants through `make test`: identity; killed control; MG; MF; ML; MA | 0; 2; 0; 0; 2; 2 | the table above |
| liveness probe through `make test`: control; MG; MF | 0; 0; 0 | the attempt rows above, `1 passed` each |
| scratch column test through `make test` | 0 | the six values three times, `text`, 58 rows, `1 passed in 1.96s` |
| `SWING_REQUIRE_DATABASE=1 make test` | 0 | `823 passed in 105.79s (0:01:45)` |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.52ms` |
| `git diff --check`; `git diff --no-index --check /dev/null tests/typecheck/input_kind.py` | 0; 1 | no whitespace error; exit 1 only because the sides differ |
| `ponytail:` grep over `git diff HEAD`; over the untracked file | 1; 1 | no match |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `164 files already formatted` (this entry is the 164th), mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 1 | no whitespace error; exit 1 only because the sides differ |
| relative-link check over the six changed Markdown files (inline Python); trailing-space grep over them | 0; 1 | 126 links, 1 reported missing: the utc-v1 grammar `(Z\|+hh:mm\|-hh:mm)` in the ADR, text rather than a link; no match |
| on the owner's ask: `git push origin main` | 0 | `44b01a7..1e243ce  main -> main` |
| `gh run watch 35739636247 --exit-status` | 0 | `All checks passed!`, `164 files already formatted`, `Success: no issues found in 85 source files`, `721 passed, 102 skipped in 38.03s` |
| `gh issue close 14 --comment …` | 0 | `Closed issue onurqnel/swing-trade#14`; `CLOSED 2026-09-22T14:22:11Z` |
| after the row flip and these rows: `make check`; `git diff --check` | 0; 0 | Ruff `All checks passed!`, `164 files already formatted`, mypy `Success: no issues found in 85 source files`, Prettier clean; no whitespace error |

## Not done

- **The two surviving database mutants (`MG`, `MF`).** The note kind's grammar version and
  the feed rule are asserted by no ingestion test; both are #2/#11 behaviour on lines #14
  touched only in spelling. Each would take one assertion over `ingestion_attempt` in
  `test_fixture_ingestion.py`; a later issue's call, not a #14 fix.
- **`T5`, the resolver's `assert_never` line,** stays deletable by hand; the
  `exhaustive-match` config now reports the deleted block once a member is also dropped, and
  `case _: pass` remains mypy's declared opt-out, a review matter.
- **The declined findings:** the ADR's "imports no vocabulary" (true as "imports no
  `InputKind`"; the decision is already judged) and its "two statements superseded" (the
  issue comment directs "supersedes both"); `TX`'s two problem-line prefix assertions
  (unchanged code, no problem-line grammar named anywhere); `TCR5`'s member-path assertion
  (both paths are one `InputKind(value)` call); the `, not {value!r}` echo in `_vocabulary`
  (outside #14, and it would echo untrusted manifest text into every vocabulary's error).
- **The typing item** stays `InputKind | str` by the owner's decision; the 2026-09-22 entry's
  Not done item records the question as it stood.
- **The three source URLs** of the ADR section were checked by form only; no network.
- **`make compose-check`, `make web-build`, `make web-test`:** not run; no Compose or web file
  changed (`make check` ran the web static checks).
- **The harness** stays in the session scratchpad, which is wiped between sessions; this
  entry holds its tables and commands.
- **`ponytail:` markers:** none added.
- **Nothing:** on the owner's ask, the work was committed as `076e025` (the vocabulary) and
  `1e243ce` (the records) and pushed as `44b01a7..1e243ce`. CI run 35739636247 finished
  success: `make check` clean with `164 files already formatted` and mypy `Success: no issues
  found in 85 source files`, and `make test` `721 passed, 102 skipped`, the skips being the
  PostgreSQL tests, since CI has no database service. Issue #14 was closed with a summary
  comment naming the kept wide type and the two surviving ingestion mutants, and work-order
  row M2-01 now reads `closed`. This commit records all of them.
