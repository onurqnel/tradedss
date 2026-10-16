# Worklog

Chronological verification record, one file per session under
[`docs/worklog/`](worklog/). Commands, tool versions, and counts describe the
run they belong to. The current setup guide is in
[`development.md`](development.md) and the decisions in force in
[`current-decisions.md`](current-decisions.md).

Rows and entries before #43, 2026-09-07 to 2026-10-15: `git show docs-archive-2026-10:docs/worklog.md` (the table), `git show docs-archive-2026-10:docs/worklog/<file>` (an entry).

| Date | Entry |
|---|---|
| 2026-10-15 | [Issue #43: the ADR, the worklog entries and the reviews leave the tree](worklog/2026-10-15-issue-43-docs-cleanup.md); `make check` 0, `make LOAD_ENV=: test` 0 (1118 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-15 | [Issue #46 filed as M4-02, the dataset writer before M4-01; #44 edited](worklog/2026-10-15-issue-46-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1118 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-15 | [Issues #47–#49 filed as M2-21 to M2-23 from the run-pipeline review](worklog/2026-10-15-issues-47-49-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1118 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
