---
name: work-issue
description: Work one swing-trade GitHub issue end to end - read the rules, the design files and the issue, put open decisions to the owner, measure before designing, write the failing reference test first, verify with exit codes, review against the issue, record decisions and report Done / Not done. The argument is the issue number.
argument-hint: "[issue-number]"
disable-model-invocation: true
---

# Work issue #$ARGUMENTS

Work GitHub issue $ARGUMENTS of `onurqnel/swing-trade` from the current
checkout. Finish each step before starting the next.

## 1. Read, in this order

1. The `CLAUDE.md` of every directory the change will touch
   (`git ls-files '*CLAUDE.md'` lists them).
2. The issue, body and every comment, as the root "Read first" says.
3. `docs/current-decisions.md`: the Deferred list, the section of each area
   the change touches and the Contracts section (`decimal-v1`, `utc-v1`).
4. The row of each area the change touches in the per-area table in
   `docs/design/README.md`, as its head says, plus any file the issue's
   "Design coverage" line names.

When the issue will span sessions, or a plan for it already exists under
`.planning/`, call the Skill tool for `planning-with-files:planning-with-files`
now. A new plan is the named plan `issue-$ARGUMENTS` from its init script,
which creates `.planning/<date>-issue-$ARGUMENTS/`; when another plan
directory exists, set `PLAN_ID=<date>-issue-$ARGUMENTS` for the session.
Nothing injects the plan here: read its `task_plan.md`, `progress.md` and
`findings.md` now, and again after a compaction.

Stop and ask the owner when the issue and the design conflict, when the work
needs a decision the design leaves open, or when the issue asks for something
the root rules forbid. Call the Skill tool for `mattpocock-skills:grilling`
and put these questions, together with the seams step 3 will test, to the
owner as one round through AskUserQuestion.

## 2. Measure before designing

Probe as the root "Tests and evidence" says, and record each probe and its
result as you go (in the plan's `findings.md` when a plan exists).

## 3. Test first

Call the Skill tool for `mattpocock-skills:tdd` and test at the seams the
owner agreed in step 1, under the root "Tests and evidence" rules.

## 4. Verify, recording exit codes

Run the root verification set and record each command's exit code and one
identifying output line.

## 5. Review against the issue

Call the Skill tool for `mattpocock-skills:code-review`. Its spec is the issue
body and comments read in step 1 (the tracker is GitHub through `gh`); its
standards are the root and touched directory `CLAUDE.md` files and the
Contracts section of `docs/current-decisions.md`. Nothing is committed yet, so
its diff is `git diff HEAD` plus the untracked files `git status --porcelain`
lists; the skill's default `<fixed-point>...HEAD` diff would be empty. Act on
each finding or list it under Not done with its reason, then run step 4 again.
The correctness review stays with the owner's built-in `/code-review`.

## 6. Record

Write each new or changed decision into `docs/current-decisions.md` as the
root "Working protocol" says. With a plan, carry its decisions and open items
there and its measured probes into the report, then delete its
`.planning/<date>-issue-$ARGUMENTS/` directory: with a second plan directory
the plugin's scripts need `PLAN_ID` to pick one.

## 7. Report

Report **Done** and **Not done** as the root "Working protocol" says; each
Done item also names the test count, and Not done lists each `ponytail:`
marker the change adds (search `git diff HEAD` and the untracked files).
