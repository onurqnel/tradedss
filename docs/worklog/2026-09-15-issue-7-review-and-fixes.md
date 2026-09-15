# 2026-09-15: Issue #7: review of the uncommitted tree, the owner's fixes and `report-v2`

## Work

- **Trigger and scope.** The owner asked for a correctness review of the uncommitted #7 work
  (base HEAD 5a3b88a: `git diff HEAD` plus the untracked calendar, schema, module, boundary,
  test and worklog files) before any commit, findings first, then only the fixes the owner
  chose.
  - Read: issue #7 and its comments (the 2026-09-14 scope comment holds), the ADR #7 section
    with the [session entry](2026-09-15-issue-7-session-calendar.md), decimal-v1, utc-v1, and
    the `CLAUDE.md` of calculation, replay, ingestion and reporting.
  - The five items the session entry keeps on purpose were not re-raised: the calculation
    package reading the tzdata package's files, the demo's double read of the calendar file,
    the uncached zone, the three helpers, tzdata without an upper bound.
- **Review** (read-only; every finding reproduced by the lead before it was reported).
  - The built-in `/code-review` at high reported no finding.
  - Ultracode was on, so the review also ran as the workflow `issue-7-correctness-review`:
    five finders (time, calendar builder, replay and records, tests, CI on a fresh machine),
    each required to reproduce, then one skeptic per medium finding. 9 agents, 0 errors.
  - The lead re-ran every finding with in-memory mutants (a pytest plugin that loads one
    module with one string replaced) and probes, all under the scratchpad.
  - None was high, and no finding gave a wrong result on today's inputs:

  | # | Finding | Severity | Evidence before the fix |
  |---|---|---|---|
  | 1 | calendar rules no test pinned | medium | 13 mutants of `session_calendar.py` survived (a control was killed); a repeated 2025-11-28 early close would have evaluated 17:00Z |
  | 2 | replay branches no test reached | low | mutants on the parse except, the short-coverage except and the both-version check survived |
  | 3 | #5/#6 artifact sets refused without the reason | low | the preview served the placeholder for `artifacts/demo` without saying why; `swing verify` named no file |
  | 4 | `report-v1` changed shape without a bump | low, decision | both `report.json` files on disk hold `run.session_list_hash` under `report-v1` |
  | 5 | a repeated JSON key | low | a second `holidays` key without 2026-11-26 loaded; Thanksgiving evaluated as a regular session |
  | 6 | tzdata failure modes | low | an empty `IANA_VERSION` escaped `replay_original_run` as `TimePolicyError`; a missing one escaped `packaged_zone` as `AttributeError` |
  | 7 | `session_windows` edges | low | `OverflowError` at `date.max`; a reversed range returned `()` |
  | 8 | the decoy test could not catch a cached plain lookup | low | a `functools.cache` over `ZoneInfo(key)` passed (75 passed) and read the decoy when it came first |
  | 9 | no test read back the stored versions | low | grep found no `SELECT` of the two columns |

  Checked and holding:
  - **CI on a fresh machine.** A fresh environment synced from the lock passed with the
    default, empty and decoy system `TZPATH` and with `LC_ALL=C`, and the `import-untyped`
    ignore is used.
  - **The DST guard.** A brute force over every zone from 1970 to 2041 checked 7,672,196 wall
    clocks near transitions, with 0 mismatches in the C and the pure-Python `zoneinfo`.
  - **Replay on other data.** A missing calendar, another version, another release, both, or
    a dataset wider than the calendar each gave `non_reproducible`, with nothing evaluated.
  - **Leaks.** Neither the decoy test nor the `IANA_VERSION` monkeypatch leaks into another
    test.
- **Owner decisions** (2026-09-15, one AskUserQuestion round):
  - `report-v2`;
  - the test additions #1, #2, #8, #9 and the code fixes #3, #5, #6, #7;
  - the Compose `db` started for the database runs and stopped afterwards.
- **Measured before writing code** (`.venv/bin/python -B`, CPython 3.14.7, tzdata 2026c):
  - An `object_pairs_hook` sees each object's pairs in order, the inner object first, so a
    repeated inner key is seen.
  - `bytes.decode("utf-8")` keeps a byte-order mark, and `json.loads` then refuses it
    (`Unexpected UTF-8 BOM`), while `json.loads(bytes)` accepts it.
  - 9999-12-30 and 9999-12-31 are a Thursday and a Friday, and New York is −05:00 on
    9999-12-30.
  - The packaged `America/Chicago` is −06:00 on 2026-01-15 and −05:00 on 2026-08-28.
  - `getattr(tzdata, "IANA_VERSION", None)` is `None` once the attribute is deleted.
- **Tests that close a gap** (tests only, hand values; red = the mutant survives, green = it
  is killed):
  - **#1.** Refusal cases in `test_session_calendar_v1_contract.py`:
    - an early close repeated with 12:00, and two early closes swapped;
    - a repeated holiday, and a holiday on 2029-01-02;
    - an early close at 09:30, and a 09:30–09:30 regular session;
    - no source, an unknown top-level key, and the date text `20250901`.

    `_coverage_reversed` now empties both lists and matches `before its start`, so it reaches
    its own check. The last covered day, the Sunday 2028-12-31, is `None`, and 2028-12-25..31
    holds 4 windows (Christmas Monday, then Tuesday to Friday).
  - **#2** in `test_replay.py`, each `non_reproducible` with one problem naming what it
    should:
    - a record whose calendar hash is the corporate-action file's;
    - `nyse-v1` cut at 2026-06-30, which names 2026-07-01 as outside the coverage;
    - `nyse-v9` with `2099z`, which names two problems.

    The damaged-evidence payload is now `b"x"`, which no one can take for a parse test.
  - **#8.** The decoy directory also holds UTC as `America/Chicago`, which nothing else
    loads. Its first lookup is inside the decoy: −06:00, and a Chicago calendar opens
    2026-01-15 at 15:30Z.
  - **#9.** The `postgres` end-to-end demo test reads `calendar_version`, `tzdata_version` and
    both keys of `canonical_document` back from `calculation_run` as
    `('nyse-v1', '2026c', 'nyse-v1', '2026c')`.
- **Fixes, each test first** (red observed, then green):
  - **#4, `report-v2`.** `test_reporting.py` asserts `report_version == "report-v2"` (red:
    `'report-v1' == 'report-v2'`). Green: `REPORT_VERSION` in `reporting/model.py`, and the
    docstrings of `render.py` and `artifacts.py`. No existing literal changed:
    `report-v1` was pinned by no test.
  - **#3.** Red:
    - `read_side` on a set whose `run.json` says `run-record-v1` must match
      `run\.json: record_version 'run-record-v1'`;
    - `preview.refusal` did not exist.

    Green:
    - `load_run_record` prefixes `the run record <path>:` to a refusal;
    - `preview.refusal` returns `read_side`'s reason, and `main` prints it with `!r`, which
      escapes what `runs.printable_text` escapes; reporting cannot import `runs`.
  - **#5.** Red:
    - the loader accepted a repeated `holidays` key;
    - a replay of that copy was `diverged`, so it was evaluated;
    - a replay of a byte-order-marked copy also went on.

    Green: `session_calendar.parse_calendar_json(data: bytes) -> Mapping[str, object]`
    (strict UTF-8, a hook refusing a repeated key, a JSON object required). The loader and
    `original.py` both use it, and the loader's own object check went.
  - **#6.** Red: the `AttributeError`, the escaping `TimePolicyError`, and one problem where
    two were due. Green:
    - `tzdata_version` reads `getattr(tzdata, "IANA_VERSION", None)`;
    - `packaged_zone`'s message no longer calls it;
    - `resolve_recorded_inputs` checks the release on its own (`_unavailable_tzdata`) and the
      calendar version after a successful parse, and derives sessions only when neither
      failed.
  - **#7.** Red: `DID NOT RAISE` for a reversed range, and `OverflowError` at `date.max`.
    Green: `session_windows` refuses `end < start` and counts
    `range((end - start).days + 1)`.
- **After the fixes.**
  - The mutant runner, on anchors updated to the new code, killed all 17 mutants: the 13
    above, the reversed range, the non-strict parse, the dropped tzdata check and the
    one-problem check. The control was killed too.
  - The cached-lookup mutant fails the decoy test.
  - The database mutant writing `None` for both stored versions fails the end-to-end demo
    test.
  - Tests: 783 → 805:
    - `test_session_calendar_v1_contract.py` 36 → 49;
    - `test_replay.py` +7;
    - `test_artifacts.py` +1;
    - `test_preview.py` +1.
- **Records.**
  - The ADR #7 section gains a "Review follow-up" bullet (`report-v2`, the one parse, the
    range, the separate release check, the named file) and a Status link to this entry.
  - `docs/development.md`: the replay and verify paragraph, the preview paragraph, and the
    `report.json` row.
  - `tests/reference/README.md`.
  - This entry and its index row.

## Verification (with exit codes)

`uv` is not on this host's `PATH`. Every `make` ran as
`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`, and direct uv commands used
`UV_CACHE_DIR=<repo>/.cache/uv`. Pytest ran with `-p no:cacheprovider` and without
`PYTEST_ADDOPTS` unless noted, under `ulimit -u 4096` and `timeout`. Database output was read
through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `gh issue view 7 --repo onurqnel/swing-trade`, then with `--comments` | 0, 0 | body and both comments |
| built-in `/code-review` at high | completed | no finding |
| hand hashes with `hashlib` (the configuration literal 377 B, the old 381 B, the calendar file, the definition 2270 B) | 0 | all equal the literals |
| non-DB suite under a decoy `PYTHONTZPATH` (the calendar file first), then under an empty one | 0, 0 | `682 passed, 101 skipped` each |
| workflow `issue-7-correctness-review` | completed, 0 errors | the findings above; the CI finder found none |
| lead mutant runner (before), probes, cached-lookup mutant and its liveness | 0, 0, 0, 0 | 13 survived and the control was killed; every probe reproduced; `75 passed`; decoy first reads `0:00:00` |
| Step 0 probe | 0 | as measured above |
| mutant runner after the test additions | 0 | all 13 killed |
| cached-lookup mutant after #8 | 1 | `1 failed, 86 passed` (the decoy test) |
| red: `test_reporting.py -k test_every_row_links` | 1 | `'report-v1' == 'report-v2'` |
| red batch (calendar, replay, artifacts, preview, reporting) | 1 | `10 failed, 157 passed`: exactly the new tests of #3, #5, #6, #7 |
| non-DB suite after the fixes | 0 | `704 passed, 101 skipped` |
| `make check` (first) | 2 | 5 × `E501` in the new tests; `ruff format` on the two files (0) |
| `make check` (second) | 2 | mypy `arg-type` at `original.py:204`; `parse_calendar_json` now returns a mapping |
| mutant runner on the final code, cached-lookup mutant | 0, 1 | all 17 and the control killed; `1 failed, 94 passed` |
| `docker compose -f compose.yaml -f compose.local.yaml ps`, `up -d db` | 0, 0 | not running before; healthy after 6 s |
| database mutant (stored versions `None`) through `make test`, `PYTEST_ADDOPTS` naming `test_cli_demo.py -k end_to_end` | 2 | `1 failed, 25 deselected`: `None != 'nyse-v1'` |
| `SWING_REQUIRE_DATABASE=1 make test` | 0 | `805 passed in 116.03s`, none skipped |
| `make check` | 0 | Ruff `All checks passed!`, `152 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s)`, Prettier |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace error in the tracked changes |
| trailing-space grep over the untracked files; added `ponytail:` markers | 123, 0 | no trailing space; the one hit is the #7 prose naming the existing marker |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Exited (0)`, the state it was found in |

## Not done

- **Commit, push, the issue comment and close.** These wait for the owner's ask. This work
  lies on the uncommitted #7 tree, so its split joins the session entry's split:
  1. the test-only gap closures (#1, #2, #8, #9), with the `_coverage_reversed` match
     narrowed from `coverage` to `before its start`, a test input and not a reference value;
  2. `report-v2` with its test;
  3. the fixes #3, #5, #6, #7 with their tests;
  4. the documentation.

  No reference expected value changed in this entry.
- **The setup loader** keeps `json.loads`, so a repeated key in a setup file is not refused.
  The fix is the same hook, but setups are outside #7.
- **Report files written before #7** keep their `report-v1` label and `session_list_hash`;
  nothing reads `report.json` back. `make demo` rewrites the demo set.
- **`make web-build`, `make web-test` and `make compose-check`**: not run. Nothing under
  `web/`, `src/swing/api/` or a Compose file changed.
- **The work-order row M1-02 still reads `open`.** The owner closes the issue, and with it the
  row.
