# 2026-09-10: Issue #1 commit, push, CI run and close

## Work

- On the owner's instruction of 2026-09-10 the issue #1 work recorded in
  [the same-day entry](2026-09-10-issue-1-core-contracts.md) was committed
  as `e5a3cc1` (28 files: 13 new, 15 modified; no machine-local file staged,
  `.env` and `compose.local.yaml` stay ignored), pushed to `origin/main`,
  and issue #1 was closed with a comment linking the commit, the CI run and
  the worklog. The issue body was not edited; its checkboxes stay as written.
- The ADR status sentence of the "Core contracts and migration runner"
  section was corrected from 183 to 184 tests before the commit.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git add -A && git status --short` | 0 | 28 staged paths, none ignored or machine-local |
| `git commit` | 0 | `e5a3cc1 Implement issue #1: core contracts, schema, migration runner and the swing CLI` |
| `git push origin main` | 0 | `4f7f106..e5a3cc1  main -> main` |
| `gh run watch 34497154410 --exit-status` | 0 | `completed success`; log: `All checks passed!`, `169 passed, 15 skipped in 1.46s` (CI has no database service by the minimum-CI decision; the 15 skips are the `postgres` tests with their explicit reason) |
| `gh issue comment 1 --body-file …` | 0 | issuecomment-5621363568 |
| `gh issue close 1 --reason completed` | 0 | `state=CLOSED`, `closedAt=2026-09-10T15:41:17Z` |
| `gh run watch 34497355239 --exit-status` (CI for `868a1bc`) | 0 | `completed success` |
| `gh issue edit 1 --body-file …` (on the owner's instruction, after the close) | 0 | 13 boxes ticked, 0 open; a diff of the body with the boxes unticked against the original was empty |

Not run: `make web-build`, `make web-test`; no web change. The full local
verification set with the database is in the same-day entry.

## Not done

- The CI run for this record's own commit is not watched.
- The database tests ran only locally; CI shows them skipped by design.
