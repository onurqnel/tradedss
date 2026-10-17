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
| 2026-10-16 | [Issue #45: Tailwind CSS v4 and shadcn/ui in `web/`, the skeleton restyled](worklog/2026-10-16-issue-45-tailwind-shadcn.md); `make check` 0, `make LOAD_ENV=: test` 0 (1118 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0, `make web-build` 0, `make web-test` 0 (12 passed) |
| 2026-10-16 | [Issue #46: one writer for the dataset directory; both generators move onto it](worklog/2026-10-16-issue-46-dataset-writer.md); `make check` 0, `make LOAD_ENV=: test` 0 (1167 passed, 113 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1280 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Note for #44 from the #46 review (follow-up C4)](worklog/2026-10-16-issue-44-note-from-46.md); `make check` 0, `make LOAD_ENV=: test` 0 (1167 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #47: the original run in one call, `record_original_run`; `RunContext` flattened](worklog/2026-10-16-issue-47-record-original-run.md); `make check` 0, `make LOAD_ENV=: test` 0 (1180 passed, 113 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1293 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #47 follow-up C1: the CLI context's mapping pinned offline](worklog/2026-10-16-issue-47-cli-context-test.md); `make check` 0, `make LOAD_ENV=: test` 0 (1181 passed, 113 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #44: the owner-run Alpaca fetch writes the evening-scan dataset](worklog/2026-10-16-issue-44-alpaca-fetch.md); `make check` 0, `make LOAD_ENV=: test` 0 (1204 passed, 114 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1318 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #48: stage 5's value names beside the setup rules; report-v3 checked offline](worklog/2026-10-16-issue-48-stage-5-names.md); `make check` 0, `make LOAD_ENV=: test` 0 (1205 passed, 114 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1319 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #44: a fractional split rate becomes its exact ratio](worklog/2026-10-16-issue-44-fractional-split.md); `make check` 0, `make LOAD_ENV=: test` 0 (1207 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #44: the owner's fetch and run; the issue closes](worklog/2026-10-16-issue-44-owner-run.md); `make check` 0, `make LOAD_ENV=: test` 0 (1207 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #50 filed as M6-01, forward returns of the evening watchlist](worklog/2026-10-16-issue-50-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1207 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issues #51 and #52 filed; the work order and the licence default](worklog/2026-10-16-issues-51-52-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1207 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #49: typed writers for the demo and replay artifact sets](worklog/2026-10-16-issue-49-typed-artifact-writers.md); `make check` 0, `make LOAD_ENV=: test` 0 (1218 passed, 114 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1332 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #53 filed as M2-24, the stage-6 finality derived in one place](worklog/2026-10-16-issue-53-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1218 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-16 | [Issue #52: the evening results in the web app, in Turkish](worklog/2026-10-16-issue-52-evening-views.md); `make check` 0, `make LOAD_ENV=: test` 0 (1249 passed, 114 skipped), `make web-build` 0, `make web-test` 0 (32 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-17 | [The documentation size caps lifted](worklog/2026-10-17-doc-size-caps-lifted.md); `make check` 0, `make LOAD_ENV=: test` 0 (1249 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-17 | [Issue #54 filed as M5-03, the evening funnel served and drawn](worklog/2026-10-17-issue-54-filed.md); `make check` 0, `make LOAD_ENV=: test` 0 (1249 passed, 114 skipped), `uv lock --check --offline` 0, `git diff --check` 0 |
| 2026-10-17 | [Issue #54: the evening's gate funnel, served and drawn as EvilCharts' sankey](worklog/2026-10-17-issue-54-gate-funnel.md); `make check` 0, `make LOAD_ENV=: test` 0 (1255 passed, 114 skipped), `SWING_REQUIRE_DATABASE=1 make test` 0 (1369 passed), `make web-build` 0, `make web-test` 0 (34 passed), `uv lock --check --offline` 0, `git diff --check` 0 |
