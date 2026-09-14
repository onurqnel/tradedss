# 2026-09-14: Context audit: always-on context pruned, `/work-issue` deduplicated, six plugins disabled

## Work

- **Trigger:** the owner's brief "Part A — context files" (A0–A3). Part B, the issues and the
  work order, is a separate session.
- **Rules and standard.** Read first: root `CLAUDE.md`, the ADR section "Plugin skills:
  planning-with-files, ponytail and mattpocock-skills (2026-09-14)" and
  `2026-09-14-plugin-skill-roles.md`. mattpocock `writing-for-agents` was loaded before any edit.
- **A0 fresh-session checks.** This session started after the 2026-09-14 plugin change. The
  evidence is this session's transcript attachments, because the agent cannot type `/context`.
  All four checks pass:
  - one `hook_success` attachment, ponytail's SessionStart (5,228 B), and no superpowers block
  - no `superpowers:*` skill in the listing
  - `PONYTAIL MODE ACTIVE — level: full` present
  - the loaded instruction files are exactly root `CLAUDE.md` and `MEMORY.md`

  This settles the first Not done item of `2026-09-14-plugin-skill-roles.md` for the listing and
  the hook. `/context` itself is still not run (see Not done).
- **Measured before editing**, per turn, from the transcript attachments:

  | Source | Bytes |
  |---|---|
  | `CLAUDE.md` | 9,974 |
  | `MEMORY.md` | 4,443 |
  | Skill listing, total | 18,821 |
  | · built-in / ponytail / mattpocock-skills | 8,598 / 2,729 / 2,578 |
  | · obsidian / planning-with-files / claude-md-management | 1,689 / 1,647 / 473 |
  | · claude-security / skill-creator / frontend-design / code-review | 463 / 351 / 240 / 54 |
  | ponytail SessionStart | 5,228 |
  | Agent listing, total (claude-security 2,749; built-in 2,527; code-simplifier 227) | 5,548 |
  | Deferred-tool names, total (playwright 1,274) | 1,756 |
  | context7 MCP instructions | 667 |

  From the API usage fields: 49,878 tokens at the first request, 56,267 after 2 tool calls and
  70,208 after 8.
- **planning-with-files, measured.**
  - Without a plan, the Stop hook prints "[planning-with-files] No task_plan.md found — no active
    planning session." on every turn (`check-complete.sh:81`). The dispatcher sends it as a
    system message the owner sees; it blocks nothing.
  - So the 2026-09-14 ADR wording "lifecycle hooks, which stay silent without a plan" does not
    hold for Stop. The dated section stays as written, and this entry records the correction.
  - Its default mode injects the plan head on every tool call as well as every turn (the mode
    table in its SKILL.md).
- **Audit.** A read-only workflow, `wf_4df92c99-688`, ran 5 finders, 5 skeptics and 1 critic:
  238 findings survived, the skeptics refuted 1, and the critic added 12. Four plugin claims were
  spot-checked against the skill files, and all held:
  - `wizard` reads `.env` and `.env.*`
  - `research` writes a repo file from a background agent
  - `resolving-merge-conflicts` stages everything and commits
  - `prototype` commits to a branch and posts to the issue

  The approved plan with the full migration table (rows R1–R26) is
  `~/.claude/plans/context-swing-trade-read-claude-md-reflective-clover.md`, outside the repo.
- **Owner decisions, 2026-09-14, through AskUserQuestion**, each the recommended option:
  - Q1: a rule by effect replaces the no-op list of five user-only mattpocock skills.
  - Q2: the agent-runner secret rule covers hosted runners only.
  - Q3: six off-topic plugins are disabled for the project.
  - Q4: the eight closed-issue memories stay as written, and only their index lines change.

  Q1–Q3 are recorded in the ADR section "Context audit: plugin guard, hosted-runner scope and six
  plugins disabled (2026-09-14)". The trigger: parameters of fixed decisions change.
- **Applied:**
  - **Root `CLAUDE.md`** (170 → 150 lines, 9,974 → 8,762 B):
    - The work-order list becomes a pointer to the 06 table.
    - Issues are read as the body plus `--comments`, because the Bash tool's `--comments` omits
      the body.
    - The issue-scope sentence moved in from `/work-issue`.
    - The worklog pointer now reads "the last two rows"; a prose request points to the skill
      file; the ADR pointer gains a Deferred trigger.
    - Deleted: the toolchain versions, the `engine/` history, the CI description, the web/api
      rule (owned by their directory files) and the `.env` sentence that restated `.gitignore`.
    - "Commands" merged into "Working protocol", with a pointer to `docs/development.md`.
    - The stale "Once #2's fixtures exist" clause went, and the measure-first recording time was
      fixed.
    - Five prohibitions became positive: second engine, expected value, certify, report, commit.
    - The Plugin skills no-op clauses went, and the rule by effect replaced the five-skill list.
    - The instruction-file list went; "per table" became "per addressing scheme"; "add to or
      narrow, never replace" moved in from `/work-issue`.
  - **`.claude/skills/work-issue/SKILL.md`** (110 → 77 lines): steps keep only what the root
    lacks. Fixes:
    - the plan starts after the issue is read, uses the "span sessions" wording, and sets
      `PLAN_ID` when another plan exists
    - skill names are fully qualified
    - the per-issue design table comes first
    - step 4 runs again after review fixes
    - code-review gets its standards sources and the tracker
    - the owner's review is named as "built-in `/code-review`"
    - `ponytail:` markers are searched in the diff
    - the exact `.planning/` directory is deleted
    - "Never edit a GitHub issue body" went; root's owner-ask rule governs
  - **Nested `CLAUDE.md` files:** deleted lines that restated root rules. That is 3 in
    calculation, the second-engine line in replay, the no-live-calls line in ingestion, and the
    partial verification list in web.
  - **`docs/design/README.md`:** the protocol pointer now names the skill file.
  - **`.claude/settings.json`:** `obsidian`, `frontend-design`, `skill-creator`,
    `claude-md-management`, `code-simplifier` and `playwright` set to `false`, 13 disabled in all.
  - **ADR:** the living "Local infrastructure and agent tooling" line names the six, and the new
    dated section is appended.
  - **Auto-memory** (machine-local, outside the repo):
    - Four files deleted, whose content the repo already records or which were stale:
      `claude-code-only-no-codex`, `review-issues-1-2-facts`, `measure-stdlib-before-designing`,
      `report-protocol-yapildi-yapilmadi`.
    - `MEMORY.md` 22 → 18 lines (4,443 → 2,668 B).
    - Stale lines fixed in `onur-working-style`, `claude-code-project-settings-switches` and
      `local-machine-database-quirks`.
- **Per turn after.** All measured always-on sources go from 46,437 to 39,196 B (−7,241, −15.6%):

  | Source | Δ bytes |
  |---|---|
  | `CLAUDE.md` | −1,212 |
  | `MEMORY.md` | −1,775 |
  | Skill listing | −2,753 |
  | Agent listing | −227 |
  | Deferred-tool names | −1,274 |

  The plugin figures are computed from the per-plugin measurements above; a fresh session
  measures them. Live duplicate copies in the instruction layer fall from 63 to 18.
- **Post-apply review.** A read-only workflow, `wf_4e78fb75-e55` (3 checkers, 2 skeptics),
  compared the applied diff with the approved table. It found no discrepancy in root `CLAUDE.md`.
  Of the 10 it reported elsewhere, the skeptics confirmed 6:
  - Fixed: the new ADR section called the `code-review` plugin "the owner's `/code-review`"
    (the owner's review is the built-in command).
  - Fixed: the ADR called the 4,254 B saving "measured"; it is computed, and now reads
    "expected".
  - Fixed: dangling links to deleted memories in `local-machine-database-quirks` and
    `zsh-exit-codes`.
  - Fixed: `onur-working-style` cited the ADR for a rule that lives in root `CLAUDE.md`, and
    repeated its language history.
  - Left, per Q4: dangling links in four frozen issue memories (see Not done).

  Two rejected points were applied anyway because they are harmless: the ADR now links this
  entry by name, and a sentence in a memory file now starts with a capital letter.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --short` before the first edit | 0 | empty at `af8dbc3` |
| `git diff --check` | 0 | no whitespace error |
| `jq -e '(.enabledPlugins \| length) == 13 and ([.enabledPlugins[]] \| all(. == false))' .claude/settings.json` | 0 | `true` |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `143 files already formatted`, mypy `Success: no issues found in 80 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test`, under `ulimit -u` and `timeout 580` | 0 | `725 passed in 99.99s`, no skip (the Compose database was up and healthy) |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 0.50ms` |
| `wc -lc CLAUDE.md .claude/skills/work-issue/SKILL.md …/memory/MEMORY.md` | 0 | 150 / 8,762; 77 / 3,560; 18 / 2,668 |
| Diff review, workflow `wf_4e78fb75-e55` (read-only) | n/a | 10 reported, 6 confirmed: 5 fixed, 1 left per Q4; 4 rejected with cited evidence |
| `/context` in a fresh session, run by the owner | n/a | 27.4k tokens at start. Memory files: `CLAUDE.md` 3.1k and `MEMORY.md` 1.2k, nothing else. Skills 5.3k, none from obsidian, frontend-design, skill-creator, claude-md-management or superpowers. Custom agents 662, claude-security only (no code-simplifier). MCP tools 1.4k, context7 only (no playwright) |
| `claude plugin list`, the loader's view | 0 | `✘ disabled`: obsidian (user and project scope), frontend-design, skill-creator, claude-md-management (user and project), code-simplifier, playwright, superpowers. `✔ enabled`: claude-security, code-review, context7, mattpocock-skills, ponytail, planning-with-files |

`uv` is not on this machine's `PATH`. Each command used the machine-local
`.tools/bootstrap/bin/uv`, recorded with the command.

## Not done

- **Part B items, not touched here.** They are work-order and roadmap copies:
  - ADR:9-11 (stale "then #4–#8"), `docs/worklog.md:7-9`, and design README:27-29 and 40
  - the 06 table's "Read first" column and its stale #7 prerequisite of #4
  - the implementation-status paragraphs in design README and 06
  - the backlog wording of the ADR Deferred bullet (#6–#8, "#1–#8")
  - a head index for the ADR, whose dated log is 87% of its 1,381 lines
- **Deferred-hook candidates, not added.** Hooks in `.claude/settings.json` stay Deferred:
  1. PreToolUse Bash `git commit|push` and `gh issue|pr create|edit|comment|close|merge` → ask.
     A commit gate, P4, was rejected on 2026-09-10.
  2. PreToolUse Read/Bash/Grep naming `.env` but not `.env.example` → block.
  3. PreToolUse Bash pytest or `make test` with `PYTEST_ADDOPTS` and without `ulimit -u` → block.
  4. PreToolUse Bash `git commit` staging `tests/reference/**` together with
     `src/swing/calculation/**` → ask.
  5. PreToolUse Write/Edit `.github/workflows/**` → ask.
- **Contradictions left to precedence, no edit.** Root, the issue and the ADR outrank the plugin
  defaults below, so these conflicts are already settled:
  - ponytail's "ship the lazy version and question it", its single `demo()`/`__main__` check,
    its three-line output cap, and "no config for a value that never changes"
  - code-review's `<fixed-point>...HEAD` diff
  - grilling's markdown rounds
  - planning-with-files' plan for every multi-step task
  - domain-modeling's `docs/adr/`
  - to-tickets publishing
  - diagnosing-bugs' commit message and live-data loops
- **Consequences noted, no change:**
  - ponytail's SubagentStart gives its persona to review and grilling subagents.
  - "One grilling round" leaves open where a seam that depends on an open decision goes.
  - Root `CLAUDE.md` is at exactly 150 lines, so the next rule needs an equal cut or a
    path-scoped rule file.
- **Bucket-B rules kept in root:** the docs-prose line, decimal-v1/utc-v1 and the infrastructure
  settings. A `.claude/rules/` file for one to five lines costs more than it saves, so none was
  created.
- **ADR text left as it stands:**
  - The living `/work-issue` bullet (ADR "Local infrastructure and agent tooling") still lists
    what the skill "fixes". Its verification set and worklog shape now point to the root; the
    bullet was kept as a summary.
  - The 2026-09-14 plugin section keeps its "stay silent without a plan" wording (see Work).
- **Dangling memory links, accepted under Q4.** `issue-2-fixture-design-facts.md:26` and
  `issue-3-daily-funnel-facts.md:32` link `[[measure-stdlib-before-designing]]`;
  `issue-11-decisions.md:25` and `issue-4-review-facts.md:36` link `[[review-issues-1-2-facts]]`.
  Both targets were deleted, and Q4 keeps the issue files as written.
- **One sentence not carried over.** The deleted report-protocol memory said "Documentation
  alone never counts as done", and no copy of it remains in the instruction layer. The deletion
  was approved, and the root evidence and report rules cover it only in part. The owner decided
  on 2026-09-14 not to restore it.
- **Expected-value scope, unchanged from HEAD.** Root `CLAUDE.md` says "independent reference
  expected value … numeric code". The broader wording (any `tests/reference/` expected value and
  any code) lives at ADR:354-356 and `tests/reference/README.md:182-183`.
- **Not run:** `make web-build`, `make web-test` and `make compose-check`. No web code and no
  Compose file changed; `web/CLAUDE.md` is instruction text.
- **`ponytail:` markers:** none added.
- **Scratchpad:** the raw workflow results under the session scratchpad will be wiped; this entry
  and the ADR section hold what they established.
- **No commit, push or GitHub issue edit.**
