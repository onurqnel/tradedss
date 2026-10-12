# 2026-10-12: #33 follow-up C2: a standing guard that only the loader names `SchemaError`

## Work

- **Trigger.** The second part C item of the #33 review prompt, chosen by the owner in the
  Review 2 round (entry `2026-10-11-schema-loader-error.md`, "Review 2", decision 7): the
  Altitude finder observed that the one-loader rule was guarded only by a docstring and a
  hand-run grep, and that the identical drift had happened once before, from #11's single
  wrapper (`d544275`) to three copies (`b304e57`, `e8553f3`) under an ADR sentence that still
  said "once". Read first: that entry's Review 2, the "Storage, settings and migrations" row
  of the per-area table and `tests/reference/test_schema_loader.py`. Tests only, no `src/`
  change.
- **Measured before writing the test.** The issue's outcome check on the final tree:
  `grep -rn SchemaError src/` prints two lines, both in `src/swing/infrastructure/schemas.py`
  (the import and the `except`); the token `SchemaError` with word boundaries does not match
  `SchemaFileError`, and the sibling scans in `test_text_fixture.py` (`_imported_modules`,
  an `ast` walk over imports) would miss an attribute access such as
  `jsonschema.exceptions.SchemaError`, so the guard scans the source text.
- **The change.** One database-free case at the end of `test_schema_loader.py`,
  `test_jsonschema_schema_error_is_named_only_by_the_loader`: the set of files under
  `src/swing/` whose text matches `\bSchemaError\b` equals `{"infrastructure/schemas.py"}`;
  `PACKAGE = ROOT / "src" / "swing"` and `import re` added. One sentence in the loader's
  bullet of `tests/reference/README.md`. A pin of current behaviour: green from the start.
- **Falsification.** `from jsonschema import SchemaError` added at the top of
  `src/swing/infrastructure/calendars.py` (a scratch edit), the case run: `1 failed`
  (`{"infrastructure/calendars.py", "infrastructure/schemas.py"} != {"infrastructure/schemas.py"}`);
  the file restored byte for byte (sha256 compared); the rerun `1 passed`.
- **The C1 commit's CI run** (recorded here, as the C1 entry says): `caed240` ("Pin the
  note-projection path through the CLI for a broken claim schema (#33 follow-up C1)") was
  pushed as `8c3c5ed..caed240`; CI run 38269391499 finished `completed`, `success`, `headSha`
  `caed240…`: `All checks passed!`, `217 files already formatted`, `Success: no issues found
  in 88 source files`, `All matched files use Prettier code style!`, `965 passed, 101 skipped
  in 61.46s`.
- **Records.** This entry and its row. No ADR section: no trigger applies;
  `docs/current-decisions.md` is unchanged.

## Verification (with exit codes)

Machine-local overrides as in the #33 entry: `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u 2300`; `.env` sourced only inside make's recipe,
no `POSTGRES_*` variable in the shell. The Compose database was up from the #33 review and is
stopped after this entry's database run.

| Command | Exit | Result |
|---|---|---|
| `gh run watch 38269391499 --exit-status`; `gh run view 38269391499 --json status,conclusion,headSha`; `gh run view 38269391499 --log` | 0; 0; 0 | `completed`, `success`, `caed240…`; the four check lines and `965 passed, 101 skipped in 61.46s` |
| `.venv/bin/python -m pytest -p no:cacheprovider -q -rA -k <the guard> tests/reference/test_schema_loader.py` | 0 | `1 passed, 13 deselected in 0.06s` |
| the falsification: `from jsonschema import SchemaError` added to `calendars.py` (a scratch edit), the same run; the file restored, `sha256sum` before and after; the same run again | 1; 0; 0 | `1 failed` (`{'infrastructure/calendars.py', 'infrastructure/schemas.py'} != {'infrastructure/schemas.py'}`); `644b303c0480c752…` both times, `git diff --stat HEAD -- src` empty; `1 passed, 13 deselected in 0.03s` |
| `make … check` | 0 | `All checks passed!`, `218 files already formatted`, `Success: no issues found in 88 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` | 0 | `966 passed, 101 skipped in 43.60s` |
| `uv … lock --check --offline`; `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'`; `git diff --stat HEAD`; `git status --porcelain`; `grep -rn SchemaError src/` | 0; 0; 1; 0; 0; 0 | `Resolved 34 packages`; no output; `0`; `2 files changed, 20 insertions(+), 3 deletions(-)`; `tests/reference/README.md`, `tests/reference/test_schema_loader.py` and this entry; `schemas.py:13` and `:24` only |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 900`); `swing_test_%` counted | 0; 0 | `1067 passed in 130.78s (0:02:10)`, no skip; `0` |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'`; `git status --porcelain` | 0; 0; 1; 1; 0 | `All checks passed!`, `218 files already formatted` (this entry included), `Success: no issues found in 88 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); `0`; the three modified files and this entry |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0)` |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
- **This change's commit, push and CI run**: recorded in the project-state memory and the
  session report; no later entry follows in this session.
- **The unresolvable or remote `$ref`** (the #33 entry's Not done): still a follow-up issue
  candidate; no guard here covers validation-time failures.
- **`ponytail:` markers**: none; `git diff HEAD | grep -c 'ponytail:'` prints `0`, and in this
  untracked entry the string appears only in this bullet and in the Verification rows that
  record the search.
