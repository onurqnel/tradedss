# 2026-09-14: Work order: plan IDs, milestones and current-scope comments on the open issues

## Work

- **Trigger and rules**
  - The owner's brief "Part B — issues and the work order": B1 inventory, B2 proposal, and B3
    after "go". It follows [the context audit](2026-09-14-context-audit.md), Part A.
  - Part A's edits were committed as `f7d85f9` before this session's first check, and the
    tree was clean.
  - Rules: root `CLAUDE.md`, the two ADR sections of 2026-09-14 on the plugin skills and the
    context audit, and ponytail at `full`.
  - No planning-with-files plan was used. `writing-for-agents` was not loaded, because
    neither `CLAUDE.md` nor `/work-issue` was edited.
- **Measured before proposing** (read-only; exit codes in the table below):
  - `gh` is 2.100.0.
  - The repository has 10 labels (GitHub's 9 defaults plus `accessibility`), and no issue
    carries one.
  - There was no milestone and no pinned issue.
  - The sub-issue, blocked-by, blocking and parent endpoints answered for #5 and for every
    open issue, and all were empty.
  - `gh issue create` and `gh issue edit` have native `--milestone`, `--parent`,
    `--add-sub-issue` and `--add-blocked-by` flags.
- **B1 inventory.** A read-only workflow, `wf_ddc4979e-5ca`, ran 15 agents with no error:
  - 6 assessors, one per open issue
  - 6 skeptics, each re-checking one assessment on the tree
  - an ordering-copy sweep, a contradiction sweep and a completeness critic

  An issue is OVERSIZED when any of these holds:
  - (a) it has several independently deliverable outcomes
  - (b) its body plus the code it touches does not fit one fresh 200k-token window (about
    800 KB, measured with `wc -c`)
  - (c) it names stale paths or code
  - (d) its criteria are missing or cannot be checked

  Verdicts after the skeptics:

  | Issue | (a) outcomes | (b) size | (c) stale | (d) criteria | Verdict |
  |---|---|---|---|---|---|
  | #6 | one: the acceptance record needs the tests | ≈130 KB reading list | yes | no | OVERSIZED (c) |
  | #7 | the calendar could merge before its wiring, but alone it has no consumer | 359 KB; ≤ ≈666 KB with `MarketSession` and the skill loads | yes | yes | OVERSIZED (c)(d) |
  | #8 | one | 228 KB | yes | no | OVERSIZED (c) |
  | #13 | one | ≈520 KB | yes | yes | OVERSIZED (c)(d) |
  | #14 | one | 389 KB | yes (mild) | no | OVERSIZED (c) |
  | #15 | one | 320 KB | no | no | current |

  Two readings were applied to all six issues:
  - Recording and commit clauses ("recorded in a worklog entry", "its own commit") are
    checked by steps 4 and 6 of `/work-issue`, not by the step-5 diff review, which runs
    before either exists.
  - The mattpocock skill loads (about 48 KB) count toward (b).
- **What was stale, per issue.** The comment on each issue holds the full list; the main
  points:
  - #6:
    - The context describes the 2026-09-07 scaffold.
    - AC1, AC3, AC6 and AC7 are already delivered by #2–#5 tests.
    - The leaked-manifest mechanism of the 2026-09-10 comment does not flip anything at the
      original cutoff.
  - #7:
    - "#4 depends on this issue" is history: #4 closed on sessions as an explicit input.
    - The version fields exist since #1.
    - Criteria are missing for reproducing the fixture session list and for proving that the
      packaged tzdata is the data loaded.
  - #8:
    - The UI has three states, and every failure shows "API connection failed".
    - Its list of files that say `web/tests/` is absent is wrong.
  - #13:
    - The README section it names was removed.
    - #5 built the finality table that #13 must change, so "persistence (#5)" is no longer
      out of scope.
  - #14: there are five places, not four, and `EventKind` lives in `reasons.py`.
  - #6, #7 and #8: they record checks "in `docs/worklog.md`", which is only the index now.
- **Owner decision** (2026-09-14, AskUserQuestion, the recommended option):
  - No issue is split.
  - Each stale issue gets one dated current-scope comment, which `/work-issue` reads with the
    body.
  - The scheme is recorded in the new ADR section "Work order: plan IDs, milestones and
    blocked-by links (2026-09-14)". Triggers: a parameter of the 2026-09-09 English-design-set
    decision changes, and a decision the design leaves open is taken.
- **GitHub changes** (each command exited 0):
  - milestone 1 `M1 Core MVP`, holding #6, #7, #13 and #8
  - milestone 2 `M2 Post-MVP cleanup`, holding #14 and #15
  - #13 blocked by #7
  - comments `5667274919` (#6), `5667275184` (#7), `5667275446` (#8), `5667275659` (#13) and
    `5667275929` (#14)

  No label was added, no sub-issue created, no body edited and no issue closed.
- **Open issues after the change.** There are no sub-issues, so the tree is milestone → plan
  ID → issue:
  - `M1 Core MVP`: M1-01 #6, M1-02 #7, M1-03 #13 (blocked by #7), M1-04 #8
  - `M2 Post-MVP cleanup`: M2-01 #14, M2-02 #15
- **Repository edits.** Every copy of the order other than the 06 table became a pointer.
  - `docs/design/06-mvp-scope.md`:
    - The work-order table now reads plan ID → issue → status → blocked by. It holds the open
      rows only, plus one line listing the closed issues in order.
    - The "Read first" column went. It duplicated the per-issue table, which `/work-issue`
      actually reads.
    - The stale #7 prerequisite of #4 went with the closed rows.
    - "Read this for" drops its issue numbers.
    - The dated build-log paragraph became one line.
    - "blocks #1–#8" now reads "blocks the work order".
    - The clarification "The #4 -> #7 prerequisite …" is deleted.
    - Size: 251 → 233 lines and 17,214 → 13,236 characters, now under the design set's cap of
      250 lines and 15,000 characters.
  - ADR:
    - The living head's work-order sentence and the Deferred "#6–#8" backlog point to the
      table.
    - Deferred "None of these is in #1–#8" now reads "No issue owns them".
    - The new dated section is appended.
  - Pointers replaced the copies in:
    - the `docs/worklog.md` intro
    - `docs/design/README.md`: the status paragraph, the source-of-procedure sentence and the
      06 file row
    - `README.md` "Not built yet"
    - the calculation row of `docs/design/01-architecture.md`
    - the priority-checks intro of `tests/reference/README.md`
  - Design README rows #13 and #4 now cite the ADR #4 section instead of the removed README
    section and the dead #7 edge.
  - After B3, on the owner's ask, the design README's 01 file row and its section-mapping row
    stopped naming 01's "Implementation status" section, which `086441c` removed on
    2026-09-13. The mapping row now points to the ADR and the work order.
  - Not edited, on purpose:
    - `CLAUDE.md`: its "first open row of the work-order table" still holds
    - `/work-issue`
    - the dated ADR sections and the worklog entries
    - the issue bodies
- **Consequences of the settled order.** They are flagged in the comments, and the order is
  unchanged:
  - #6 runs before #7, so the calendar clause of 06 criterion 5 and the version fields of
    criterion 6 stay pending #7.
  - #6 runs before #13, so #6 asserts stage-6 outcomes at the recorded cutoff only.
  - #6 runs before #8, so #6 makes no web change.
  - #7 runs before #14, so a new input kind added by #7 would be a seventh value.
  - #13's dependency on #7 is soft; the link follows the owner's placement.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `gh --version` | 0 | `gh version 2.100.0 (2026-09-04)` |
| `gh label list --repo onurqnel/swing-trade --limit 100` | 0 | 10 labels |
| `gh api 'repos/onurqnel/swing-trade/milestones?state=all'` (before) | 0 | `[]`; the first, unquoted try exited 1 on a zsh glob |
| `gh api …/issues/N/sub_issues`, `…/dependencies/blocked_by`, `…/dependencies/blocking` for #5, #6, #7, #8, #13, #14, #15 | 0 | all `[]` |
| `gh api …/issues/N/parent`, same issues | 1 | HTTP 404 "No parent issue found" |
| GraphQL `pinnedIssues(first:10)` | 0 | empty |
| `gh api -X POST repos/onurqnel/swing-trade/milestones -f title='M1 Core MVP' …` | 0 | `1 M1 Core MVP` |
| `gh api -X POST repos/onurqnel/swing-trade/milestones -f title='M2 Post-MVP cleanup' …` | 0 | `2 M2 Post-MVP cleanup` |
| `gh issue edit 6 7 13 8 --repo onurqnel/swing-trade --milestone 'M1 Core MVP'` | 0 | four issue URLs |
| `gh issue edit 14 15 --repo onurqnel/swing-trade --milestone 'M2 Post-MVP cleanup'` | 0 | two issue URLs |
| `gh issue edit 13 --repo onurqnel/swing-trade --add-blocked-by 7` | 0 | #13's URL |
| `gh issue comment N --repo onurqnel/swing-trade --body-file …` for 6, 7, 8, 13, 14 | 0 each | the five comment ids above |
| `gh api 'repos/onurqnel/swing-trade/milestones?state=all'` (after) | 0 | `1 M1 Core MVP open 4`, `2 M2 Post-MVP cleanup open 2` |
| `gh issue list --repo onurqnel/swing-trade --state open --json number,milestone` | 0 | #6, #7, #8, #13 in M1; #14, #15 in M2 |
| `gh api …/issues/13/dependencies/blocked_by`, `…/issues/7/dependencies/blocking` | 0 | `[7]`, `[13]` |
| `gh api …/issues/N/sub_issues` for the six open issues (after) | 0 | all `[]` |
| `wc -lc docs/design/06-mvp-scope.md docs/design/README.md CLAUDE.md` | 0 | 233 / 13,236; 73 / 7,026; 150 / 8,762 (unchanged) |
| `git grep -nE` for the old order phrases (`#4–#8`, `#6–#8`, `#10–#15`, `then #1–#3`, `issues #1–#6 implement`, the old 06 table header, `The #4 -> #7`), outside `docs/worklog/` | 1 | no match: no copy of the old order is left outside worklog entries |
| `git diff --check` | 0 | no whitespace error |
| `grep -nE ' +$'` over the new entry (untracked, so outside `git diff`) | 1 | no trailing whitespace |
| added lines starting with `#<digit>` (MD018), over `git diff -U0` and the new entry | 1 | none |
| `UV_CACHE_DIR=.cache/uv make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `145 files already formatted`, mypy `Success: no issues found in 80 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |

`uv` is not on this machine's `PATH`. `make check` used the machine-local
`.tools/bootstrap/bin/uv`, which is recorded with the command.

Not run:

- `make test`: only Markdown files changed.
- `make web-build`, `make web-test`, `make compose-check`: no web or Compose file changed.
- `uv lock --check --offline`: no dependency changed.

## Not done

- **Closed rows of the design README still cite removed README sections.** Rows #10 and #12
  name README sections that `086441c` removed. They are reading lists of closed issues and
  were left as they are.
- **`fixtures/demo/manifest.json:25`** still says the corporate actions are "not loaded until
  … (#3/#4)". The file is generated and hashed, and never edited by hand.
- **Size cap.** 03 and 05 are over the 15,000-character cap by 36 and 35 characters.
- **#15 got no comment.** Its condition "earlier if #5 adds a programmatic setup or
  corporate-action path" did not fire: #5's `--setup` goes through the schema-validated
  loader. Its body is current.
- **Historical copies of the order stay as written:**
  - the dated ADR sections (405-406, 1064-1066 and others) and the worklog entries
  - line 49 of closed #5's body
  - the auto-memory issue files, frozen by the owner's decision Q4 of 2026-09-14
- **The step-5 review of `/work-issue` cannot check recording or commit clauses.** This is a
  consequence noted in B1; the skill was not changed.
- **ADR head index.** The one Part A listed as Not done is outside this brief.
- **Markers.** No `ponytail:` marker was added; only Markdown changed.
- **Commit and push.** On the owner's ask, this entry is committed and pushed together with the
  edits. The commit hash and the CI run of that push are reported in the session, not recorded
  here.
- **Scratchpad.** The raw workflow results under the session scratchpad will be wiped. This
  entry, the ADR section and the five issue comments hold what they established.
