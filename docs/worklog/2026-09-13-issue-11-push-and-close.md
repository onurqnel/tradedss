# 2026-09-13: Issue #11 review, push, CI run and close

## Work

- On the owner's choice of 2026-09-13 (review first, then the rest if clean): `/code-review
  high` over `f739dd4..9b975bf` (eight finder angles; the confirmed findings and their
  fixes are recorded in the same-day entry
  `2026-09-13-issue-11-review-follow-up.md` and the ADR paragraph "Review refinements"),
  then the eleventh commit `939556e`, then `git push origin main`
  (`f739dd4..939556e`), the CI run watched to completion, the verification comment on
  #11, its eleven boxes ticked (a copy with the boxes unticked again was identical to the
  original body) and the close as completed. `make db-upgrade` was run against the
  owner's local database on request (`0003` then `0004` applied). No source file changed
  in this step.
- Working conditions: three memory outages on this machine during the session, two from
  a test-spawned pytest inheriting `PYTEST_ADDOPTS` (fixed in `7081a41`) and one from a
  catastrophically backtracking regex in an edit script (replaced by index slicing);
  every later heavy command ran under `ulimit -u` and `timeout`.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git push origin main` | 0 | `f739dd4..939556e  main -> main` |
| `gh run watch 34775194592 --exit-status` | 0 | `success`; log: `All checks passed!`, mypy `Success: no issues found in 64 source files`, `499 passed, 55 skipped in 16.65s` (no database service in CI by the minimum-CI decision; the skips are the `postgres` tests) |
| `gh issue comment 11 --body-file …` | 0 | issuecomment-5655272684 |
| `gh issue edit 11 --body-file …` | 0 | 11 boxes ticked, 0 open; body otherwise identical |
| `gh issue close 11 --reason completed` | 0 | `CLOSED COMPLETED 2026-09-13T18:39:02Z` |
| `make UV=.tools/bootstrap/bin/uv db-upgrade` (owner's local database, twice) | 0 / 0 | `0003 constraint_shapes applied`; later `0004 closed_bar_readiness applied` |
| `git diff --check` (before this commit) | 0 | no whitespace errors |

Not run: `make check`, `make test`, `make web-build`, `make web-test`,
`make compose-check`; only this document and the index changed after the
same-day entry's verification of `939556e`.

## Not done

- The CI run for this record's own commit is not watched.
- Issue #12 is next in the work order; its open owner decision (delayed data versus a
  gap across cutoffs) is still open.
