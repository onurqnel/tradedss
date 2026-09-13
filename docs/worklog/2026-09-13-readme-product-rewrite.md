# 2026-09-13: Root README rewritten as a product document, runbook moved to docs/development.md

## Work

- Trigger: the owner's reading that the root `README.md` had become
  agent-oriented and too long. Measured before editing: 367 lines, 7 headings,
  two unheaded prose runs of 105 and 56 lines, a status table whose "Core" cell
  is a single 1,400-character string, and no line that says what the product
  does for a person. The intro had accreted one dated clause per closed issue
  ("and since 2026-09-11 …, and since 2026-09-13 …").
- Checked the facts against the tree, the worklogs and GitHub before rewriting:
  issues #1–#4 and #9–#12 closed, #5–#8 and #13–#15 open; `src/swing/cli.py`
  registers `db upgrade` and `ingest` only; `src/swing/reporting/__init__.py` is
  still a TODO docstring; `web/tests/` absent; `routes.py` returns
  `mode=scaffold`. The README's status claims were accurate, so this is a
  presentation change, not a correction.
- Checked that the removed engine prose is held elsewhere before deleting it:
  the ADR carries #3 at lines 642–745, #10 at 746–812, #4 at 813–919, #11 at
  920–1044 and #12 at 1048–1154, and `docs/design/03-funnel-and-reclaim.md`
  specifies the stages. README lines 139–303 were duplication.
- Four owner decisions taken before the work started: the runbook moves to a new
  `docs/development.md` rather than being deleted; the engine-internals prose is
  deleted rather than moved; the issue-keyed Ready/Missing table is replaced by
  short honest prose; `docs/design/01-architecture.md` and
  `tests/reference/README.md` are fixed in the same change, while
  `docs/design/README.md` is left as it is.
- `README.md` rewritten, 367 → 126 lines: what the tool does and what it
  explicitly does not do (no orders, no broker, no trade decision); a day with
  it in three beats; the funnel as one seven-row table in human units; the
  versioned setup file with its `status: hypothesis` and "not investment advice"
  caveat; where it stands as two bullet lists naming capabilities, not modules;
  a three-command quickstart; the layout as a fenced tree instead of a 13-row
  table; four reading links. Every threshold in the funnel table was read from
  `setups/base_reclaim_v1.json` while writing it, not from the old README.
- Removed on purpose, to stop the recurring edit: every "since \<date\>",
  "today" and "currently" clause, the embedded 2026-09-08 `make web-test`
  transcript, and all test counts. Capability names replace module lists.
- `docs/development.md` created (182 lines) from README lines 37–137 and
  305–345, reorganised under eight headings: toolchain, what each command runs,
  what a passing run does not prove (the skip-is-not-a-pass rule and the
  `--tb=short` reason kept in substance), local database, loading the demo
  dataset, the API and web app, browser tests, Compose and tool overrides. The
  `parse_instant_text` grammar paragraph was dropped rather than moved: it is
  ADR content and said so itself; a pointer replaces it.
- `docs/design/01-architecture.md`: deleted `## Implementation status
  (2026-09-09)` (lines 164–192) and the clarification bullet that only described
  it (207–209), 214 → 181 lines. Its line 186 claimed "Ingestion, database
  tables, indicator/funnel/ranking code, replay, the CLI and generated reports
  do not exist", which five closed issues contradict, and the block broke the
  design set's own rule at `docs/design/README.md:20-22` that implementation
  state lives in the ADR and the worklog, never in the design files. The
  terminology table above it and the rest of the clarifications list stay.
- `tests/reference/README.md`: added the two shipped test files the inventory
  omitted — `test_daily_funnel_robustness.py` (the #10 review follow-up) to the
  issue #3 entry, and `test_revision_selection.py` (the SYN-A2 19:59 pair) as
  its own entry under the #11 review. No expected value in any test was touched.
- `docs/worklog.md`: the index's "current setup guide" link repointed from
  `../README.md` to `development.md`. It is the only live cross-reference the
  move breaks; of the rest, 28 are inside past worklog entries and one is in the
  ADR's 2026-09-09 section, and both record what was true then, so they stay as
  written.
- No ADR section: none of the three triggers fires. No open decision was taken,
  no fixed decision or parameter changed, and nothing entered or left the
  Deferred list.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, 122 files already formatted, mypy `Success: no issues found in 64 source files`, scaffold check `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, web `tsc`/Oxlint/Prettier clean |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 1ms` |
| `git diff --check` | 0 | no whitespace error |
| Relative-link check over the six changed files (throwaway script, scratchpad) | 0 | 74 relative links checked, 0 missing, including the `#` anchors |
| `wc -l README.md docs/development.md` | — | 126 and 182; README was 367 at `HEAD` |
| `wc -l docs/design/01-architecture.md` | — | 181; was 214 at `HEAD` |

`uv` is not on this machine's `PATH`; both commands used the machine-local
`.tools/bootstrap/bin/uv`, recorded here with the command as the working rules
require. `npm` came from `PATH` and warned that npm 12.0.2 does not support this
Node 20.20.2; the web checks ran and passed anyway.

## Not done

- `make test`, `make web-build`, `make web-test` and `make compose-check` were
  not run. No source, test, fixture, schema, Compose or configuration file
  changed — the diff is five documents — so nothing they cover was touched. They
  are recorded here as not run, not as passed.
- No GitHub issue was edited or closed. The commit, push and CI run of this
  change are recorded in the section added below them, not claimed here.
- `docs/design/README.md` keeps its self-dating "and, since 2026-09-13, …"
  intro, by the owner's decision; it carries the same staleness trap the README
  just lost.
- The work order is still hand-synced across `CLAUDE.md`, `docs/worklog.md`,
  `docs/design/README.md` and `06-mvp-scope.md`; four copies, unchanged.
- Past worklog entries were not edited, including the ones that describe the
  README as the setup guide.
- The README's claim that expected values are hand-computed rests on
  `tests/reference/README.md` and the previous worklogs; no test was re-derived
  in this session.

## Commit, push and CI

- One commit, `086441c` "Rewrite the root README as a product document and move
  the runbook to docs/development.md": six documents, no source, test, fixture,
  schema or configuration change. Pushed `634240b..086441c` to `main`, exit 0.
- CI run 34785062469 watched to `success` with
  `gh run watch --exit-status` (exit 0). `make check` printed `All checks
  passed!` and `Success: no issues found in 64 source files`; `make test`
  printed `521 passed, 55 skipped in 25.18s` — the same counts as the issue #12
  run 34781781922 earlier today, which is the evidence that these six document
  edits reached no test. The 55 skips are the `postgres` tests: CI has no
  database service, by the minimum-CI decision.
- This record is itself a second commit; CI for that commit is not watched.
