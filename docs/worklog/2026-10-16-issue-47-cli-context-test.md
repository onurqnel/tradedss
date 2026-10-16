# 2026-10-16: Issue #47 follow-up C1: the CLI context's mapping pinned offline

## Work

- **Trigger.** Review 2 of #47 (the owner's choice C1, 2026-10-16): the two `swing.cli` mutants
  `code_revision_dirty=False` and `code_revision="0" * 40` survived the offline (1180) and the
  database (1293) suites; the tests that assert those fields patch `_context` whole, and no test
  compares a real-context run's revision or dirty flag with git's answer.
- **Measured before writing code.** `_context` reads `current_code_identity` and
  `dependency_lock_hash` as `swing.cli` globals at call time: with both replaced in-process,
  `_context()` carries the replacements' values (`aaaa True bbbb`; `_context.__globals__ is
  vars(swing.cli)`), so a monkeypatch on the module reaches it.
- **Built.** `test_the_cli_context_carries_the_code_identity_and_the_lock_hash_it_reads` in
  `test_cli.py`: `current_code_identity` monkeypatched to a hand 40-hex revision, dirty, and
  `dependency_lock_hash` to `"1" * 64`; the three code fields of `_context()` asserted against the
  hand values. No `src/` change; the `test_cli.py` row of the reference README names it.
- **Red first.** Green unmutated (1 passed); under each mutant through the import hook (its marker
  written) 1 failed: the dirty flag `False` against `True`, then `"0" * 40` against the revision.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv, its uv cache) | Exit | Result |
|---|---|---|
| the test alone; under mutant 1 (dirty dropped); under mutant 2 (revision zeroed) | 0; 1; 1 | `1 passed`; `1 failed` (`False` ≠ `True`); `1 failed` (`"0" * 40` ≠ the hand revision) |
| `make check`; `make LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `130 files already formatted`, mypy 92 files; `1181 passed, 113 skipped` |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`**: no database test changes; this session stopped the
  Compose database after #47's last run. **`make web-build`, `web-test`, `compose-check`**: no web
  or Compose file.
- **Commit, push, CI**: the entry travels in its own commit, so they are in the session report and
  the project memory, not here.
- No `ponytail:` marker added.
