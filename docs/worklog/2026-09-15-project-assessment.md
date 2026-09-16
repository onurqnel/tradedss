# 2026-09-15: Project assessment by ten agents and the second-opinion prompt

## Work

- **Trigger.** The owner asked for candid observations on the project as a whole.
  This is not issue work. No code, test, fixture, schema, setup or configuration file
  changed. `main` was at `64aa9f6`, equal to `origin/main`.
- **Assessment workflow** `wf_51ea685f-dff`. It was read-only and used 10 agents.
  - Five readers covered five dimensions: product and domain; calculation and replay;
    ingestion, storage, reporting, web and build; tests and evidence; and process and
    agent governance.
  - Each reader was followed by an adversarial verifier. The verifier re-opened every
    cited line, marked each claim confirmed, partly or refuted, and listed what the
    reader missed.
  - 10 of 10 agents finished with 0 errors: 964 355 subagent tokens, 248 tool calls,
    about 11 minutes.
  - No agent ran `make`, pytest or Docker, and none read `.env`.
- **The lead's own check.** It covers the leader-cut denominator, the one code finding
  the answer rests on. It was checked by reading, and no test was run.
  - `src/swing/calculation/funnel.py:252-254` admits only universe-PASS stocks to
    `members`.
  - `:600-601` derives the count from `len(group)` and counts only group members as
    unknown.
  - So a universe-UNKNOWN peer shrinks the denominator instead of widening the UNKNOWN
    band.
- **Findings.** The ranked, verified items are kept in the second-opinion prompt, so
  they are not copied here. They are strengths S1–S6, concerns C1–C5 with sub-items,
  and the seven claims the verifiers corrected or refuted. The headline:
  - The engineering discipline is unusually high: point-in-time selection, hand-derived
    expected values, and one code path for the run and the replay.
  - No work item addresses whether `base_reclaim_v1` has an edge, and there is no
    criterion for dropping it.
  - Stage 6 has no cited rationale and no intraday history to test it on.
  - CI skips the 102 postgres tests of 821, and with them the only assertions of
    `BASELINE_RESULT_HASH`.
  - 60 of 103 commits change only `docs/*.md`.
- **Second-opinion prompt.** It is kept as
  [`docs/reviews/2026-09-15-second-opinion-prompt.md`](../reviews/2026-09-15-second-opinion-prompt.md).
  - It is written in English for another model with read access to the repository.
  - It asks for a verdict per item, for what a single model family would miss, for the
    next three work items, and for disagreements.
  - A leading HTML comment marks the file as a record, not an instruction.
  - The next review compares its findings against this file.
- **The owner's follow-up question**, whether the project can reach its goal if it
  continues this way. What follows is the lead's opinion; no decision was taken.
  - The answer: yes for an auditable, reproducible scanner, but not for a trading
    edge on the current work order.
  - Three reasons. There is no edge test and no kill criterion. Intraday history is a
    purchasing decision, not a coding task. And exit and position rules, where a
    breakout setup's edge usually lies, are out of scope.
  - The lead asked whether the owner trades the setup by hand. That is still
    unanswered.
- **ADR:** no section was added; none of the three triggers applies.
- **Setup-research issue [#16](https://github.com/onurqnel/swing-trade/issues/16),
  filed on the owner's ask.** It covers concern C1. Two workflows reviewed the draft in the
  scratchpad before filing:
  - `wf_9d8da093-dd4` looked through three lenses (project rules, backtest methodology,
    feasibility) and proposed 57 edits, 21 of them must.
  - `wf_47e3fa1c-3fa` checked those edits for coverage and gave the draft a fresh read. It
    proposed 18 more.
  - The questionnaire review below also found that the rule "a stop is never moved"
    contradicted trailing stops. That was fixed before filing.
  - **Content.**
    - Every research run is run mode 3, and `replay_original_run` keeps refusing it.
    - `base_reclaim_v1.json` stays byte-identical, and the new `exit` and `position`
      sections are optional.
    - v1's entry rules run as a research version with the same definition and an earlier
      `valid_from`.
    - Decisions D1–D6 come before the sub-issues that need them.
    - Four sub-issues: (a) data adapter, (b) forward moves on the development period only,
      (c) simulation, (d) batch run, report and protocol. (a) is blocked by #14 and (c) by
      #15.
  - **Placement.** Filed with no milestone, no label and no work-order row; the owner decides.
  - **Status.** The body opens with "Status: waiting on input". The owner has asked Fuat, an
    experienced trader, for the rules and trade record of a setup Fuat trades. Until the
    answer arrives, no decision is taken and the issue is not split. If that setup becomes
    the default, the issue is re-scoped. Only the first name appears, as the owner wrote it.
- **The questionnaire for that trader.** It is a Turkish, plain-text cover note with 11
  sections of questions. Workflow `wf_211981db-b02` reviewed it through three lenses (what
  the engine needs, the trader's domain, tone) and proposed 67 edits.
  - It proposes walking through 5–10 past trades together as the main method.
  - It asks for consent before any question, and says the trade record never goes to the AI
    tools.
  - It stays in the session scratchpad, not in the repository, because it concerns a private
    person.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git rev-parse HEAD origin/main`; `git status --short` before writing | 0; 0 | both `64aa9f6f149e38015dc82fba91aee506f47d83db`; clean |
| Workflow `wf_51ea685f-dff` (task notification) | completed | 10 agents done, 0 errors, 0 skipped, 0 empty results |
| grep of `tests/reference/*.py` and `scripts/*.py` for a docs-tree check | 0 | no test reads `docs/`; the only `rglob` hits are the fixture and `src` trees |
| `UV_CACHE_DIR=<repo>/.cache/uv make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `158 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `uv --directory <repo> lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0 | `Resolved 34 packages in 0.53ms` |
| `git diff --check` | 0 | no whitespace error in `docs/worklog.md` |
| `git diff --no-index --check /dev/null <file>` for the two new files | 1, 1 | no whitespace error printed; exit 1 only because the two sides differ |
| Trailing-space grep over the two new files and `docs/worklog.md` | 1 | no match |
| Relative-link check over the three changed files (inline Python) | 0 | `53 relative links checked, 0 missing` |
| `git status --short` after writing | 0 | `M docs/worklog.md`, `?? docs/reviews/`, `?? docs/worklog/2026-09-15-project-assessment.md` |
| Workflows `wf_9d8da093-dd4`, `wf_47e3fa1c-3fa`, `wf_211981db-b02` (task notifications) | completed | 3, 2 and 3 agents done, 0 errors each |
| `gh issue create --repo onurqnel/swing-trade --title "[Post-MVP P1] Test whether base_reclaim_v1 has an edge: …(parent)" --body-file <scratchpad>/issue-body-v3.md` (owner's ask) | 0 | `https://github.com/onurqnel/swing-trade/issues/16` |
| `gh issue view 16 --json number,title,state,milestone,labels,body`; body compared with the file (inline Python) | 0 | `16 OPEN`, milestone none, labels none; body equal to the file (20 596 characters), opens with `## Status: waiting on input` |
| After the #16 bullets and rows: `make check` (same overrides) | 0 | Ruff `All checks passed!`, `158 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated … 4 JSON schema(s), and 4 payload(s).`, Prettier clean |
| `uv lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.41ms`; no whitespace error |
| `git diff --no-index --check /dev/null <file>` for the two new files; trailing-space grep over this entry and `docs/worklog.md` | 1, 1; 1 | no whitespace error printed (exit 1: the sides differ); no match |
| Relative-link check over the three changed files | 0 | `53 relative links checked, 0 missing` |

## Not done

- **`make test`, `make web-build`, `make web-test`, `make compose-check`:** not run. Only
  documents changed.
- **The raw workflow output is not in the repository.** The journal lives in the session
  directory under `~/.claude/projects/`. Its flattened copy (about 94 KB) sits in the
  session scratchpad, which is wiped between sessions. The prompt file carries the
  verified findings and the corrections, but not every verifier note.
- **The second opinion itself** has not been run. Its answer gets its own entry when the
  owner brings it back.
- **Only C1 became an issue (#16).** The other findings have no issue, for example the
  DB-free golden-master test, the leader-cut denominator and the `Bash(git diff *)` allow
  rule. Each is the owner's call.
- **Placement of #16:** it has no milestone, label, work-order row or blocked-by link. The
  owner decides, and the sub-issues take the rows after the split.
- **#16 was not re-reviewed after its last two edits**, the reworded stop rule and the
  status section. Both were added after the last workflow check.
- **The drafts and the questionnaire are not in the repository.** They sit in the session
  scratchpad (`issue-draft.md`, `issue-body-v2.md`, `issue-body-v3.md`,
  `fuat-bey-mesaj.txt`), which is wiped between sessions. #16 holds the final issue text.
- **Commit and push:** on the owner's ask on 2026-09-16, directly to `main` as before. The commit hash and CI run are not recorded here: recording a push would need another commit.
- **`ponytail:` markers:** none added.
