# 2026-10-08: Work order reordered: M3-01 and M3-02 before the remaining M2 cleanup

## Work

- **Trigger.** After the `leader_reclaim` round (entry
  [2026-10-07](2026-10-07-leader-reclaim-spec.md)) the owner asked whether the
  remaining M2 cleanup should come before or after the M3 issues. The lead
  compared the files each issue touches: M3-01 (#34) and M3-02 (#35) change
  only the funnel, the setup builder and schema, the reason vocabulary, a
  migration and the funnel tests, which none of #28–#33 touches, and M3-01
  needs only #27's test-file edits committed first; M3-03, M3-05, M3-06 and
  M3-07 build on the files #28–#33 change (`aggregation.py`, `sessions.py`,
  `dataset.py`, `replay/original.py`, `replay/record.py`, `runs._demo`, the
  schema loader), as their bodies say.
- **Owner decision (2026-10-08).** The row order of the
  [work order](../design/06-mvp-scope.md#work-order) is now M2-12, M3-01,
  M3-02, M2-13…M2-18, M3-03…M3-09. Plan IDs, milestones and the native
  blocked-by links are unchanged; the table stays the only copy of the order.
- **Edits.** `docs/design/06-mvp-scope.md`: the sixteen open rows reordered
  and one sentence under the table; `docs/architecture-decisions.md`: the
  "Work order" bullet of the 2026-10-07 section records the order and its
  reason; issues #34 and #35: the Placement line now reads "right after M2-12
  and before the remaining M2 cleanup" (`gh issue edit --body-file`, each
  re-read and diffed). No ADR section: a row order set under the existing
  work-order rule meets none of the three triggers, as on 2026-10-01.
- **Prompt for the next sessions** (outside the repository):
  `~/.claude/plans/next-session-leader-reclaim-sequence-prompt.md`: #27's
  review and commit, then M3-01, M3-02, #28–#33, M3-03…M3-09, and the drafting
  of #16's re-scope to `leader_reclaim` for the owner's approval.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used
`.tools/bootstrap/bin/uv`. #27's uncommitted changes were in the working tree
and are not part of this commit.

| Command | Exit | Result |
|---|---|---|
| `gh issue edit 34 --body-file …`; `gh issue edit 35 --body-file …`; each `gh issue view N --json body` diffed against its file | 0; 0; 0 | no content difference |
| `wc -lm docs/design/06-mvp-scope.md` | 0 | 240 lines, 14,611 characters |
| the link and anchor script over 06 and the ADR | 0 | 110 targets, none broken |
| `make -C <repo> UV=.tools/bootstrap/bin/uv check`, `timeout 900`, `ulimit -u 2042` (1,542 threads + 500) | 0 | Ruff, mypy, `check_scaffold`, the web check and Prettier pass |
| `make -C <repo> UV=… LOAD_ENV=: test` (the CI form; `run_in_background`), `timeout 600`, `ulimit -u 2042` | 0 | `864 passed, 103 skipped` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 1ms` |
| After this entry: `git diff --check`; `git diff --cached --name-only` (only 06, the ADR, this entry and `docs/worklog.md` staged from HEAD plus this row) | 0; 0 | no whitespace error; #27's files and row not staged |

## Not done

- **The CI run of the push** of the commit that holds this entry is not
  recorded here; the session reports it.
- **No issue was started;** #27 (M2-12) stays the first open row, uncommitted
  in the tree for the owner's review.
- **`SWING_REQUIRE_DATABASE=1 make test`, `make web-build`, `make web-test`,
  `make compose-check`:** not run; only Markdown changed.
- **The #16 re-scope** is not done; the prompt above drafts it for the owner's
  approval.
- **`ponytail:` markers:** none added.
