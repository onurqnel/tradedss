# 2026-10-16: Note for #44 from the #46 review (follow-up C4)

## Work

- **Trigger.** The review of #46 (closed 2026-10-16, comment 6218233697) collected what the
  dataset writer fixes for the evening fetch of #44 and two placement facts; the owner chose C4
  of the review prompt and approved the draft before it was posted.
- **Posted** on #44 as comment 6218369955: the fetch calls `write_dataset` (open point 7
  answered); bar files as `BarRow`s with the producer's receipts, a file received and ready when
  its latest row is, so the fetch time has no file-level field; typed cells (`is_closed` a bool,
  aware instants, `Decimal` or `int` prices with at most eight decimals, an int volume) refused
  naming file, row and column; `format(…, "f")` writes the plain form; no quality-status cell;
  one note and one claim required; a header-only corporate-actions file refused; the response
  list in `other_data_only` under the schema's `input_ref` pattern; the write-time check about
  0.5–0.8 s. Placement: a new target 0o700; an existing target replaced file by file after a
  conflict pre-flight, so a fetch writes a new `dataset_version` directory; the temporary
  directory is a sibling, so the parent must be writable and on the same filesystem.
- **Also** re-wrapped the last line of the #46 entry (101 characters) within its 40 lines.

## Verification (with exit codes)

| Command (`make UV=.tools/bootstrap/bin/uv`; `uv` is that binary, `UV_CACHE_DIR=.cache/uv`) | Exit | Result |
|---|---|---|
| hygiene grep on the note (passw, secret, token, api key, private, local paths, the db port, .env) | 1 | nothing |
| `gh issue comment 44 --body-file …`; `gh issue view 44 --json comments` | 0; 0 | issuecomment-6218369955 |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `128 files already formatted`, mypy 92 files; `1167 passed, 113 skipped` |
| `uv … lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; nothing printed |

## Not done

- **No database run**: docs and a GitHub comment only; no database test changed.
- **Part C items not chosen** by the owner: C1, C2, C5–C7, C8 (the prototype worktrees stay).
