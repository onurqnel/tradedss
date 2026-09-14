# 2026-09-14: Plugin skills: planning-with-files, ponytail and mattpocock-skills in one workflow

## Work

- Trigger: the owner asked how to use the user-scope plugins
  planning-with-files, ponytail and mattpocock-skills together most
  effectively in this repository.
- Read before deciding, from the plugin cache: the skills, hooks and scripts
  of planning-with-files 3.18.0, ponytail 4.9.0 and mattpocock-skills 1.2.3
  (25 skills, 11 of them model-invocable), and the hook list of superpowers
  6.3.0 (one SessionStart hook). Each plugin's defaults contradict a rule here:
  ponytail's "one runnable check" and "ship the lazy version, ask after";
  mattpocock's `docs/adr/` files, its `/implement` commit and its
  `code-review` diff against committed history; planning-with-files' root
  files and its behaviour with two plans. The resolutions are recorded in the
  ADR section "Plugin skills: planning-with-files, ponytail and
  mattpocock-skills (2026-09-14)".
- Owner decisions, 2026-09-14, through AskUserQuestion:
  1. `superpowers` disabled in this repository.
  2. The rules go into `CLAUDE.md` and `/work-issue`.
  3. planning-with-files only for an issue that spans sessions.
  4. Hooks of user-scope plugins that only add context, and read-only
     subagents started by skills, leave the Deferred list.

  The optional extras (a `CONTEXT.md` glossary, ponytail's statusline badge, a
  `/ponytail-audit` pass) were left open, so none was added. The change waited
  for the #5 commit: `git status --short` was empty at `5cccf7e` before the
  first edit.
- Measured before editing, with the plugin's own scripts, in the session
  scratchpad:
  - `init-session.sh "issue-6"` exits 0. It creates
    `.planning/2026-09-14-issue-6/` with `task_plan.md`, `findings.md` and
    `progress.md`, and writes `2026-09-14-issue-6` to `.planning/.active_plan`.
  - `resolve-plan-dir.sh` returns that directory while it is the only plan.
    With a second plan directory it returns nothing, and `--check-ambiguity`
    prints `PWF_PLAN_AMBIGUOUS_V1`. With `PLAN_ID` set it resolves again.
  - `hooks/claude-hook.sh user-prompt-submit` injects 2,298 bytes beginning
    `[planning-with-files] ACTIVE PLAN` for one plan. For two plans it injects
    188 bytes:
    `Multiple plans are available. Set PLAN_ID=<slug> for this session; nothing injected.`
    That is why `/work-issue` deletes a plan at close.
  - ponytail's level lives in the machine-wide file
    `~/.claude/.ponytail-active`, which holds `full` and was written at 09:42,
    the start of this session.
  - Side effect: the hook run writes a turn marker under `~/.cache/pwf-turn`.
- `.claude/settings.json`: `superpowers@claude-plugins-official` set to
  `false`, the seventh disabled plugin.
- `.gitignore`: `.planning/` added to the tools and generated-output block.
- `CLAUDE.md`: new "Plugin skills" section of five bullets, before
  "Instruction files"; the file grows from 152 to 170 lines. It covers:
  - precedence and the job of each skill
  - ponytail's "explicitly requested" exemption applied to the tests an issue
    asks for and to the Done / Not done report, and decision-class questions
    reaching the owner before code
  - `domain-modeling` decisions going into this ADR
  - `.planning/` as scratch that is never the record
  - the mattpocock skills that commit or write to GitHub

  It was worded with mattpocock's `writing-for-agents`. Sentences that ponytail
  or `domain-modeling` already state (validation at trust boundaries,
  `CONTEXT.md` holding terms only) were cut rather than repeated.
- `.claude/skills/work-issue/SKILL.md`, 88 to 110 lines:
  - A paragraph before step 1 starts or resumes a named planning-with-files
    plan.
  - Step 1 asks the open decisions and the test seams as one `grilling`
    round.
  - Step 3 calls `tdd`.
  - A new step 5 runs `mattpocock-skills:code-review` against the issue on
    `git diff HEAD` plus the untracked files.
  - Record (now step 6) lists the change's `ponytail:` markers under Not done
    and carries a plan into the worklog and ADR before deleting it.
  - Steps renumbered to seven, and the human-facing description updated.
  - Step 1.2's directory list gains `src/swing/reporting/`, whose `CLAUDE.md`
    #5 added. That line was stale and is not part of the plugin change.
- `docs/architecture-decisions.md`, 1307 to 1381 lines:
  - "Local infrastructure and agent tooling" names `superpowers` among the
    disabled plugins, replaces the `/work-issue` bullet's "No hooks, no
    subagents." and adds a bullet for the three plugins.
  - The first Deferred bullet is narrowed to hooks defined in the project
    settings.
  - A new dated section is added.

  Triggers: a fixed parameter changes (the disabled-plugin list and the
  `/work-issue` description), and scope leaves the Deferred list.
- `docs/worklog.md`: this entry's row.
- Concurrent tree change: after this change's first edit, three
  reference-test files were edited in another session at 10:18:
  `tests/reference/conftest.py`, `test_manifest_contract.py` and
  `test_setup_definition.py`. The #5 session committed them at the owner's
  request at 10:22 as `eec0c59`
  "Run the deep-nesting loader tests on a fixed thread stack", together with
  the #5 review worklog entry. None of it is part of this change. `make check`
  and `make test` ran while the test edits were on disk, so they covered the
  code and tests that `eec0c59` plus this change now hold.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `jq -e '.enabledPlugins["superpowers@claude-plugins-official"] == false' .claude/settings.json` | 0 | `true` |
| `git check-ignore -v .planning/x/task_plan.md` | 0 | `.gitignore:32:.planning/` |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `142 files already formatted`, mypy `Success: no issues found in 80 source files`, scaffold check `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, web `tsc`/Oxlint/Prettier clean |
| `make UV=.tools/bootstrap/bin/uv test`, under `ulimit -u 8192` and `timeout 580` | 0 | `725 passed in 94.50s`, no skip: the Compose database was up |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.55ms` |
| `git diff --check` | 0 | no whitespace error in the tracked changes |
| `init-session.sh "issue-6"` in the scratchpad probe | 0 | the layout and the resolver and hook outputs measured above |

`uv` is not on this machine's `PATH`. Each command used the machine-local
`.tools/bootstrap/bin/uv`, recorded with the command as the working rules
require.

## Not done

- The fresh-session check was not run. A new Claude Code session in this
  repository should show no superpowers SessionStart block and no
  `superpowers:*` skills, and still show `PONYTAIL MODE ACTIVE — level: full`.
  Plugin enablement and the SessionStart context are fixed when a session
  starts, so this session cannot show either. The `jq` row proves the setting,
  not the loader's behaviour.
- No plan was created in the repository itself; the probe ran the same scripts
  in the scratchpad. The first issue that spans sessions will be the first
  real run.
- The new `/work-issue` steps, the `grilling` round and the `code-review` Spec
  review have not yet run on an issue.
- `make web-build`, `make web-test` and `make compose-check` were not run: no
  web or Compose file changed.
- No extras: no `CONTEXT.md`, no statusline badge, no `/ponytail-audit` pass.
  Also not adopted: `PONYTAIL_SUBAGENT_MATCHER`, planning-with-files
  `inject-smart`, its autonomous and gated modes, `/plan-goal` and
  `/plan-loop`.
- The 2026-09-09 "Claude Code replaces Codex" section keeps its sentence
  deferring hooks and subagents as written; the new section narrows it.
- `superpowers` stays enabled at user scope for other repositories.
- ponytail's level file is machine-wide. A `/ponytail lite` or
  `stop ponytail` in one session changes what the subagents of every session
  receive.
- No commit, push or GitHub issue edit.
