# 2026-09-13: Issue #4 push, CI run, follow-up #12 and close

## Work

- On the owner's approval of 2026-09-13 the three local commits were pushed
  to `origin/main` (`59a6811..fc687fd`): `d30a977` the #4 implementation
  with its documents and worklog, `602cad8` the pre-commit review worklog,
  `fc687fd` the SYN-A2 19:59 revision-selection reference test (issue #11
  item 15). The CI run for the head commit was watched to completion
  (`success`). Before the commits the verification set was rerun on the exact
  tree (all exit 0, `447 passed`).
- Five decisions the review left to the owner were put and answered (all the
  recommended option): the stage-6 guard `interval.end <= as_of` now and the
  contract rule `ready_at >= interval_end` for closed revisions with #11; the
  replay keys its payloads by (kind, ref, hash) and the manifest contract
  stays; a daily-only record requires `manifest.as_of == snapshot_as_of`;
  `make_bar_revision` rejects more than eight decimals and stage 6 keeps the
  raw comparison; the #3 precedent on the whole-result hash is accepted (parts
  pinned by hand, the whole checked for byte equality across execution
  identities). Still open: delayed data versus a gap across cutoffs
  (`interval_missing` at one cutoff, RECLAIMED at a later one). The decisions
  are recorded in issue #12 and here; the ADR section follows with #12's
  work, as #10's did.
- Issue #12 "[MVP P0] Fix the stage-6 and replay review findings before #5
  (follow-up to #4)" was created from the review's draft with the seven
  high/medium findings as confirmed defects, the low findings, the decisions
  and the acceptance criteria, and placed before #5 in the work order:
  the `06-mvp-scope.md` table (a #12 row after #4, `#12` added to #5's
  prerequisites), the design `README.md` sentence and per-issue row, the root
  `CLAUDE.md` work-order sentence and the worklog index sentence.
- Issue #4 was commented with the commits, the CI run and the verification
  results, its 14 checkboxes were ticked (a copy of the body with the boxes
  unticked again was identical to the original) and it was closed as
  completed. No source file changed in this step.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git push origin main` | 0 | `59a6811..fc687fd  main -> main` |
| `gh run watch 34768206847 --exit-status` | 0 | `completed success`; log: `All checks passed!`, `113 files already formatted`, mypy `Success: no issues found in 64 source files`, `423 passed, 24 skipped in 15.64s` (no database service in CI by the minimum-CI decision; the 24 skips are the `postgres` tests) |
| `gh issue create … --body-file issue-body.md` | 0 | https://github.com/onurqnel/swing-trade/issues/12 |
| `gh issue comment 4 --body-file …` | 0 | issuecomment-5654503629 |
| `gh issue edit 4 --body-file …` | 0 | 14 boxes ticked, 0 open; body otherwise identical |
| `gh issue close 4 --reason completed` | 0 | `state=CLOSED`, `stateReason=COMPLETED`, `closedAt=2026-09-13T16:23:46Z` |
| `make UV=.tools/bootstrap/bin/uv check` (after the placement edits) | 0 | `All checks passed!`, `114 files already formatted`, mypy `Success: no issues found in 64 source files`, configuration checker and Prettier clean |
| `git diff --check` (before this commit) | 0 | no whitespace errors |

Not run: `make test`, `make web-build`, `make web-test`, `make compose-check`;
only documents and instruction files changed after the same-day entries'
verification.

## Not done

- The CI run for this record's own commit is not watched.
- The ADR section recording the #12 decisions is written with #12's work, as
  the #10 section was; until then the decisions live in #12 and here.
- The open decision (delayed data versus a gap across cutoffs) waits for the
  owner before #12's code.
- The other session's untracked entry `2026-09-13-review-issues-1-2.md` and
  its index row stay uncommitted here; that session commits them.
