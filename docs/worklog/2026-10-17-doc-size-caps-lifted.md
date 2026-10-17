# 2026-10-17: The documentation size caps lifted

## Work

- **Trigger.** The owner, during #52's close-out: its entry stood at 40 lines with no room for the
  push row, and the current decisions at 500 of 500 lines. Lift every cap, keep writing short.
- **Measured before editing.** No test, script, Makefile target or CI step reads a cap (`git grep`
  over `tests`, `scripts`, `Makefile`, `.github`); the caps were written rules only.
- **Root `CLAUDE.md`.** A worklog entry is "kept short" instead of "at most 40 lines"; its three
  sections and the 5–10 Work bullets stay.
- **Current decisions.** The Docs line drops 500 lines and 43,000 characters for this file and 40
  lines for an entry, with the dated reason; the Work order line names 06's cap as history.
- **Design index.** A design file is "short enough for one agent read" instead of at most 250
  lines and 15,000 characters.

## Verification (with exit codes)

| Command (worktree `swing-trade-issue-52`; `UV=` the main checkout's uv and cache) | Exit | Result |
|---|---|---|
| `make check`; `make LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `146 files already formatted`, mypy 98 files; `1249 passed, 114 skipped` |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |

## Not done

- **Commit and push**: on the owner's ask.
- `make web-build`, `web-test`, `compose-check`: no web or Compose file.
