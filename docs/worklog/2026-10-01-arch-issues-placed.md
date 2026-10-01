# 2026-10-01: Issues #22–#33 placed in the work order as M2-07 to M2-18

## Work

- **Trigger.** No work-order row was open after M2-06 (#20). Asked what came next, the lead
  listed #16 (waiting on Fuat's answer, no GitHub activity since 2026-09-15) and the twelve
  architecture tickets #22–#33 of the 2026-09-30 review (index #21), filed without plan IDs,
  milestone or priority tags. The owner asked to put the twelve into the work-order table with
  plan IDs, a milestone and priorities. The session planned it in plan mode
  (`~/.claude/plans/d-n-a-lan-on-iki-peaceful-fairy.md`, outside the repository). No file under
  `src/`, `tests/`, `setups/`, `migrations/`, `schemas/`, `fixtures/` or `scripts/` changed.
- **Owner decisions (2026-10-01, one `AskUserQuestion` round, each the recommended option):**
  1. Milestone "M2 Post-MVP cleanup", plan IDs M2-07 to M2-18 in #21's landing order, which is
     the order of the issue numbers; the next issue is M2-07 (#22).
  2. The priority goes into the title tag, where the earlier issues carry it (`[Post-MVP P1]`):
     #21's proposed High, Medium and Low become P1, P2 and P3, so `[Post-MVP arch NN]` becomes
     `[Post-MVP P<n> arch NN]` and the rest of each title is unchanged. P1: #24, #30; P3: #28;
     P2: the other nine. #28 is the first issue tagged P3.
  3. Commit and push after the edits.
- **Links.** ADR "Work order: plan IDs, milestones and blocked-by links (2026-09-14)": the 06
  table is the only copy of the order, a real dependency is a native blocked-by link and a
  sequence alone is only the row order. The lead's first proposal took the links from #21's
  "Lands after" column; the plan corrected that to each ticket's own Dependencies section, where
  a code dependency gets a link and a file-sequence edge does not:

  | Issue | Native blocked-by link (what it uses) | File sequence only |
  |---|---|---|
  | #23 | – | #22 |
  | #24 | #22 (the pins its acceptance criteria name), #23 (`thresholds()`) | – |
  | #25 | #24 (the recorder and the evaluation builder) | #22, #23 |
  | #26 | #22 (the three pins), #24 | #25 |
  | #29 | – | #27 |
  | #30 | – | #29 (the same `runs._demo` block), #27 |
  | #31 | #30 (the attach seam) | – |
  | #32 | – | #31 |
  | #33 | #29 (the public `note_input`) | #28 |

  #22, #27 and #28 name no predecessor. #30 is the one judgement call: its body says 06 "lands
  first" without "file sequence only", but the reason it gives is the shared block and 07a
  "changes neither call", so the row order carries it.
- **Measured before the edits** (read-only; exit codes below): `main` at `dad6c8b`, equal to
  `origin/main`, with a clean tree; the twelve issues open, without a milestone, titled
  `[Post-MVP arch NN] …`; every `dependencies/blocked_by` of #21–#33 empty; milestone 2 with 0
  open and 6 closed issues; `docs/design/06-mvp-scope.md` at 225 lines and 12,747 characters
  (`wc -lm`) against the design index's cap of 250 and 15,000; `gh` 2.101.0, whose `issue edit`
  takes `--milestone`, `--title` and `--add-blocked-by` with comma-separated numbers.
- **GitHub changes:**
  - milestone "M2 Post-MVP cleanup" on #22–#33, one `gh issue edit`;
  - twelve titles, each computed from the measured title by inserting `P<n>` and a space and asserted to
    differ by that alone;
  - five `--add-blocked-by` edits that give the seven links of the table;
  - one dated comment on #21 (`issuecomment-5931880336`): the placement, the table as the only
    copy of the order, the links and the file-sequence edges. No body was edited, as on
    2026-09-14.
- **Repository.** Twelve `open` rows after M2-06 in the
  [work order](../design/06-mvp-scope.md#work-order), each a short noun phrase with its native
  links under "Blocked by"; the file is at 237 lines and 14,484 characters. The paragraph after
  the table already names `M2` "M2 Post-MVP cleanup". The per-area table needs no change: the
  tickets fall under the funnel, stage-6, ingestion, replay, CLI-and-persistence and storage
  rows (`infrastructure/schemas.py` for #33).
- **ADR:** no section. Rows placed under the existing work-order rule meet none of the three
  triggers, as for #19 and #20; the P3 level is a title tag, not a recorded decision.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv`, and the
Makefile set `UV_CACHE_DIR`. `make` ran under `timeout` and a `ulimit -u` of the measured thread
count plus 500 (1,602 and 1,603 threads, so 2,102 and 2,103).

| Command | Exit | Result |
|---|---|---|
| `git rev-parse HEAD origin/main`; `git status --short` | 0; 0 | both `dad6c8b0daa68dd1e4b1814af2320d16b5669d59`; clean |
| `gh issue view N --json number,title,milestone,state` for 22–33 (before) | 0 | open, no milestone, `[Post-MVP arch NN] …` |
| `gh api repos/onurqnel/swing-trade/issues/N/dependencies/blocked_by` for 21–33 (before) | 0 | all `[]` |
| `gh api 'repos/onurqnel/swing-trade/milestones?state=all'` (before) | 0 | `1 M1 Core MVP open=0 closed=4`, `2 M2 Post-MVP cleanup open=0 closed=6` |
| `gh issue edit 22 … 33 --milestone 'M2 Post-MVP cleanup'` | 0 | twelve issue URLs |
| `gh issue edit N --title …`, twelve times | 0 each | twelve issue URLs |
| `gh issue edit 24 --add-blocked-by 22,23`; 25 `24`; 26 `22,24`; 31 `30`; 33 `29` | 0 each | – |
| `gh issue view N --json number,title` for 22–33, `diff` against the computed titles | 0; 0 | no difference |
| `gh issue list --milestone 'M2 Post-MVP cleanup' --state open --json number` | 0 | `[22,23,24,25,26,27,28,29,30,31,32,33]` |
| `gh api …/dependencies/blocked_by` for 21–33 (after) | 0 | #24 `[22,23]`, #25 `[24]`, #26 `[22,24]`, #31 `[30]`, #33 `[29]`, the other eight `[]` |
| `gh api …/dependencies/blocking` for 22, 23, 24, 29, 30 | 0 | `[24,26]`, `[24]`, `[25,26]`, `[33]`, `[31]` |
| `gh api 'repos/onurqnel/swing-trade/milestones?state=all'` (after) | 0 | `2 M2 Post-MVP cleanup open=12 closed=6` |
| grep for `passw`, `secret`, `token`, `api key`, `PRIVATE` over the #21 comment | 1 | no match |
| `gh issue comment 21 --body-file …` | 0 | `https://github.com/onurqnel/swing-trade/issues/21#issuecomment-5931880336` |
| `wc -lm docs/design/06-mvp-scope.md` (after) | 0 | 237 lines, 14,484 characters |
| After the rows and this entry: `make -C <repo> UV=… check`, `timeout 900` | 0 | Ruff `All checks passed!`, `184 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make -C <repo> LOAD_ENV=: UV=… test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `815 passed, 103 skipped in 30.04s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 6ms` |
| After this table: `git diff --check`; trailing-space grep on this entry; `test -f` on every relative link target of this entry and of the new `docs/worklog.md` row | 0; 1; 0 | no whitespace error; no match; all present |
| `git diff -- src tests setups migrations schemas fixtures scripts \| wc -l`; `git diff \| grep -c 'ponytail:'` | 0; 1 (count 0) | `0`; no marker added |

## Not done

- **The CI run of the push** of the commit that holds this entry is not recorded here; the
  session reports it.
- **No issue was started.** M2-07 (#22) is next; its open point, the position of
  `bars_missing` among the stage-5 unknowns, goes to the owner in its own decision round.
- **The tickets are not native sub-issues of #21, and #21 has no milestone:** neither was asked,
  and the table holds the order. #21 stays the index, as #16 stays a parent without a milestone.
- **The "Placement:" line at the end of each ticket body** ("milestone, plan ID and priority tag
  are the owner's") is left as written; the #21 comment records the placement.
- **`make test` with the database, `make web-build`, `make web-test`, `make compose-check`:** not
  run; only Markdown changed.
- **The Not done items of the 2026-09-30 entries** are untouched by this entry.
- **`ponytail:` markers:** none added.
