# 2026-10-10: The text-binding refusals `note_input` relies on, pinned offline (#29 follow-up C2)

## Work

- **Trigger.** Part C2 of `~/.claude/plans/issue-29-review-prompt.md`, chosen in its review
  round (the owner left the choice to the reviewing session), after #29 closed and C1 landed
  (`52a7cfd`). Since #29, `runs.note_input` indexes the note and claim inputs directly by
  `fixture.text`'s bindings, relying on `load_manifest` to refuse a binding that names no input
  of its kind and a second note or claim input. No test that CI runs asserted those refusals:
  [the #29 entry](2026-10-10-issue-29-loaded-manifest.md)'s Not done, and C1's two-note test is
  `postgres`.
- **Measured before writing code** (`.venv/bin/python`, a copy of the demo manifest per case,
  offline): `fixture.text.content_revision.input_ref` set to `text/other.md` is refused with
  "manifest … names text/other.md in fixture.text but not as a note input";
  `fixture.text.extraction_run.claim_ref` set to `text/other.json` with "… names text/other.json
  in fixture.text but not as a claim input" (the `fixture` block is outside the hash, so the
  shipped hash holds); a second note input `text/note-0000.md` sorted into the contract's order,
  given its `fixture.inputs` entry and rehashed with `conftest.plain_manifest_hash`, with "…
  lists more than one note input (text/note-0000.md); fixture.text binds exactly one to
  text/note-0001.md". Left unsorted, the same copy is refused on its `manifest_hash` instead.
- **Red, then green.** Two in-memory mutants of `load_manifest`'s binding loop, each over the
  whole non-database suite before the test: the "names … but not as a … input" check disabled
  (`if refs.get(name) != kind:` made `if False:`) and the one-note check disabled (`if others:`
  made `if others and False:`) both survive (`920 passed, 105 skipped`). Then
  `test_a_text_binding_fault_is_refused_when_the_manifest_is_loaded` in
  `tests/reference/test_run_defaults.py`, beside the run-default refusals and in their style
  (a hand edit of a copy of the manifest document, refused by `load_manifest`), with the three
  cases above, each matching its refusal's text: green on the tree; the first mutant now fails
  exactly the two reference cases, the second exactly the second-note case. The module docstring
  and the README's `test_run_defaults.py` entry name the new refusals.
- **Records.** No dated ADR section: no trigger applies. This entry and its row.
- **Correction, after C3** (its own commit before the follow-ups' record commit). The helpers
  were first named `_note_ref_not_a_note_input` and `_a_second_note_input`; followed by `(`,
  both names contain the pattern of #29's acceptance grep for the old underscore name, so after
  this change that grep printed two lines in `tests/`. They are now `_note_ref_names_no_note`
  and `_a_second_note`, and the claim helper `_claim_ref_names_no_claim` to match; the grep prints
  nothing again. No assertion and no case changed.

## Verification (with exit codes)

`make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …` under `timeout` and
`ulimit -u` of the measured thread count (1,704) plus 1,000; the scratch scripts ran with the
repo's `.venv/bin/python` and no `POSTGRES_*` or `PYTEST_ADDOPTS`. No `postgres` test changed,
so no database run. Scratch paths are `<scratch>`.

| Command | Exit | Result |
|---|---|---|
| the measuring script (four copies of the manifest document through `load_manifest`) | – | the three refusals above; the unsorted copy refused on its `manifest_hash` |
| `<scratch>/run_mutants29.py suite` with the two binding mutants, before the test | 0 | each pytest exit 0: `920 passed, 105 skipped`; markers written |
| `ruff format --check tests/reference/test_run_defaults.py`; the new test (`pytest … test_run_defaults.py -k binding`) | 0; 0 | `1 file already formatted`; `3 passed, 7 deselected` |
| `run_mutants29.py suite` with the two binding mutants, after the test | 0 | pytest exit 1 each: `2 failed, 921 passed, 105 skipped` (the two reference cases); `1 failed, 922 passed, 105 skipped` (the second-note case) |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `205 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `923 passed, 105 skipped in 32.76s` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.41ms`; no output |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `206 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |
| `git commit -F …` (this entry, its row, the test, the README); `gh repo view onurqnel/swing-trade --json visibility`; `git fetch origin`; `git push origin main` | 0; 0; 0; 0 | `3a4c293`; `PRIVATE`; `origin/main` at `52a7cfd`; `52a7cfd..3a4c293` |
| `gh run list --branch main` until the run for `3a4c293` appeared; `gh run watch 38074108879 --exit-status`; `gh run view 38074108879 --json status,conclusion,headSha`; `gh run view 38074108879 --log` | –; 0; 0; 0 | run `38074108879` (the list loop's exit was not captured); `completed`, `success`, `3a4c293e…`; its log: `All checks passed!`, `206 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `All matched files use Prettier code style!`, `923 passed, 105 skipped in 56.24s` |
| the correction: `ruff format --check tests/reference/test_run_defaults.py`; the three cases (`-k binding`); `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; #29's old-name grep, as the issue writes it and as `_note_input[(]` | 0; 0; 0; 0; 0; 0; 1 and 1 | `1 file already formatted`; `3 passed, 9 deselected`; `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `925 passed, 105 skipped in 31.77s`; `Resolved 34 packages in 1ms`; no output; no output either way |
| after the follow-ups' record commit's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `207 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: not run; no `postgres` test changed (the prompt's
  rule for these follow-ups).
- **A second claim input**: no case; the one-note and one-claim checks are one loop body, which
  the second-note case pins, and the claim half of the loop is reached by the claim-reference
  case.
- **The CI run of the commit recording the follow-ups' pushes**: it starts after that commit, so
  it is reported in the session's report, not here.
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
