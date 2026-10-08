# 2026-10-08: Work order reordered: M3-01 and M3-02 before the remaining M2 cleanup

## Work

- **Trigger.** After the `leader_reclaim` round (entry
  [2026-10-07](2026-10-07-leader-reclaim-spec.md)) the owner asked whether the
  remaining M2 cleanup should come before or after the M3 issues. The lead
  compared the files each issue touches: M3-01 (#34) and M3-02 (#35) change
  the funnel, the setup builder and schema, the reason vocabulary, a migration,
  their tests and README sentences, none of which #28–#33 change, and M3-01
  needs only #27's test-file edits committed first; M3-03, M3-05 and M3-06 name
  #28–#33 as file sequences and M3-07 the same files through M3-06
  (`aggregation.py`, `sessions.py`, `dataset.py`, `replay/original.py`,
  `replay/record.py`, `runs._demo`, the schema loader), as their bodies say.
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
- **Landing check and its fixes (the fourth commit).** The audit's adversarial
  pass was stopped when its dedup step stalled; a read-only workflow
  `wf_1e3165f1-bda` (eight checkers, one per file group, 113 items) verified
  every applied fix in the committed tree and on GitHub. Five items were not
  ok, all record or citation precision, and the checkers' extra findings were
  taken: the ADR line ranges in #34, #35, #36 and #39 had shifted by two lines
  when `a3d4078` grew the ADR's "Work order" bullet, and were re-derived from
  the final ADR together with every design-07 citation (#34–#40 edited with
  `gh issue edit --body-file`, each re-read and diffed); #37's paraphrase of
  07's context sentence aligned with 07; #39's "File order only" relabelled
  "File sequence"; #40's "Growth and technology" sentence marked as 07's
  assumption; the ADR's "Main setup" bullet re-wrapped at 80 columns; design
  07: item 11 re-asks ETFs as well as ADS, item 7 labelled F2 and F11, item 9
  cites F10 and F14, `P` and `ε` attributed to 03's stage sections, "fail the
  common-stock gate", the plan-private label "(O2)" dropped, Q32 reworded (249
  lines, 13,987 characters); 06's paragraph under the table refilled; the
  2026-10-07 entry's record made exact (07's final size, the first-session rows
  labelled, the #39 intermediate diff named, the link-check counts explained,
  the CI run of `2d3043b` added, one long line wrapped).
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
| `gh run watch 37738179774 --exit-status` (the commit `a3d4078`) | 0 | `completed success`, [run 37738179774](https://github.com/onurqnel/swing-trade/actions/runs/37738179774) |
| Fourth commit: `gh issue edit N --body-file …` for #34–#40, each `gh issue view N --json body` diffed against its file | 0 each; 0 each | no content difference |
| `uv run --frozen --offline python -I <scratch>/linkcheck.py` over the eleven changed documents (logged) | 0 | 338 link targets, none broken |
| `wc -lm docs/design/*.md` | 0 | 07 249 lines / 13,987 chars; 06 240 / 14,611; every file ≤ 250 / ≤ 15,000 |
| `make -C <repo> UV=… check`, `timeout 900`, `ulimit -u 1734` (1,234 threads + 500) | 0 | Ruff, mypy, `check_scaffold`, the web check and Prettier pass |
| `make -C <repo> UV=… LOAD_ENV=: test` (the CI form; `run_in_background`), `timeout 600`, `ulimit -u 1734 (1,234 + 500)` | 0 | `864 passed, 103 skipped in 28.50s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.45ms` |
| `git diff --check` after the edits | 0 | no whitespace error |

## Not done

- **The CI run of the fourth commit** is not recorded here; the session reports
  it (the run of `a3d4078` is in the table).
- **No issue was started;** #27 (M2-12) stays the first open row, uncommitted
  in the tree for the owner's review.
- **`SWING_REQUIRE_DATABASE=1 make test`, `make web-build`, `make web-test`,
  `make compose-check`:** not run; only Markdown changed.
- **The #16 re-scope** is not done; the prompt above drafts it for the owner's
  approval.
- **`ponytail:` markers:** none added.
