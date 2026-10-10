# 2026-10-10: Each note fact pinned to its own field, and a non-UTF-8 note refused (#29 follow-up C3)

## Work

- **Trigger.** Part C3 of `~/.claude/plans/issue-29-review-prompt.md`, widened in its review
  round (the owner left the choice to the reviewing session), after C2 landed (`3a4c293`).
  [The #29 entry](2026-10-10-issue-29-loaded-manifest.md)'s Review 2 found that N1
  (`test_the_note_facts_come_from_the_loaded_manifest_and_the_archive`) cannot tell six field
  swaps of `runs.note_input` apart, because the demo's instants coincide, and that no test pins
  the projection's own refusal of a note that is not UTF-8.
- **Measured before writing code** (`.venv/bin/python`, offline): a copy of the demo manifest
  with its `fixture` block edited as below loads under the shipped hash `de0b542f…`, the block
  being outside the hash. The content revision, received at 01:11 and ready at 01:12, is not
  received or ready after the note's raw object (both 01:12); the claim input is received at
  01:12:30 and ready at 01:13. The note's last byte is its newline.
- **Red, then green.** Seven in-memory mutants of `note_input`, each over the whole non-database
  suite before the tests, all survive (`923 passed, 105 skipped`): `note_ready_at` read from the
  revision's `received_at`, `rights_display` from `rights_storage`, `extraction_finished_at` from
  `started_at`, `claim_ready_at` from the claim input's `received_at` or from the run's
  `finished_at`, `published_at` from the claim's, and the note decoded with replacement
  characters. Then two tests in `tests/reference/test_run_defaults.py`, beside N1 and N2:
  - `test_each_note_fact_comes_from_its_own_field`: a copy with `rights.display` false, the
    revision published at 01:05 and received at 01:11, the extraction run started at 01:12:30
    and finished at 01:12:50, and the claim input received at 01:12:30. Each expected value is
    read by hand from that edit or from a field it leaves alone: `rights_display` is `False`,
    `published_at` 01:05, `note_ready_at` 01:12 (the revision's `ready_at`),
    `extraction_finished_at` 01:12:50, `claim_ready_at` 01:13 (the claim input's `ready_at`).
  - `test_a_note_that_is_not_utf8_cannot_be_rendered`: the note with a `0xff` byte before its
    final newline, its `content_hash` updated in the manifest and the manifest rehashed with
    `conftest.plain_manifest_hash`; an archive holding that note and the claim makes
    `note_input` raise `CommandError` matching "cannot be rendered: 'utf-8' codec can't decode".

  Both pass on the tree. Each mutant now fails exactly one test: the six field swaps the first,
  the replacement decode the second. The module docstring and the README's
  `test_run_defaults.py` entry name the new pins.
- **Records.** No dated ADR section: no trigger applies. This entry and its row.

## Verification (with exit codes)

`make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …` under `timeout` and
`ulimit -u` of the measured thread count (1,706) plus 1,000; the scratch scripts ran with the
repo's `.venv/bin/python` and no `POSTGRES_*` or `PYTEST_ADDOPTS`. No `postgres` test changed,
so no database run. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| the measuring script (the edited copy through `load_manifest`); `tail -c 3 fixtures/demo/text/note-0001.md \| od -c` | –; – | loads, `de0b542f`; `) . \n` (neither exit was captured) |
| `<scratch>/run_mutants29.py suite` with the seven mutants, before the tests | 0 | each pytest exit 0: `923 passed, 105 skipped`; markers written |
| `ruff format --check tests/reference/test_run_defaults.py`; the two tests (`pytest … -k "own_field or not_utf8"`) | 0; 0 | `1 file already formatted`; `2 passed, 10 deselected` |
| `run_mutants29.py suite` with the seven mutants, after the tests | 0 | each pytest exit 1: `1 failed, 924 passed, 105 skipped`, the failing test as above |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `206 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `925 passed, 105 skipped in 39.48s` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.48ms`; no output |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |
| `git commit -F …` (this entry, its row, the tests, the README); `gh repo view onurqnel/swing-trade --json visibility`; `git fetch origin`; `git push origin main` | 0; 0; 0; 0 | `05ee844`; `PRIVATE`; `origin/main` at `3a4c293`; `3a4c293..05ee844` |
| `gh run list --branch main` until the run for `05ee844` appeared; `gh run watch 38074880444 --exit-status`; `gh run view 38074880444 --json status,conclusion,headSha`; `gh run view 38074880444 --log` | –; 0; 0; 0 | run `38074880444` (the list loop's exit was not captured); `completed`, `success`, `05ee8444…`; its log: `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `925 passed, 105 skipped in 46.34s` |
| after the follow-ups' record commit's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not run; no `postgres` test changed (the prompt's
  rule for these follow-ups).
- **The archive built above the manifest load in `cli._ingest`**, the one #29 mutant still
  alive: harmless, because `RawArchive` writes nothing before a store, so no test should kill it.
- **The CI run of the commit recording the follow-ups' pushes**: it starts after that commit, so
  it is reported in the session's report, not here.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
