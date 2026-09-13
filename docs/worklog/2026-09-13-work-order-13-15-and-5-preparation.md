# 2026-09-13: Work-order placement of #13–#15 and the document preparation for #5

## Work

- On the owner's instruction of 2026-09-13 ("we do not move to #5 now; arrange
  the documents and prepare for #5") the documents a #5 session reads first
  were brought to the current state; no source, test, fixture, schema or
  configuration file changed and no issue was edited.
- Two placement decisions were put to the owner and taken (both the
  recommended option): #13 (the stage-6 completeness signal, depending on #7)
  goes after #7, so the order is #5, #6, #7, #13, #8, with #5 persisting
  stage-6 states under derived finality (`interval_missing` and
  `interval_pending` never final, no canonical-output contract change); #14
  and #15 (P2) go after #8 as post-MVP cleanups. The order is now #9, #1–#3,
  #10, #4, #11, #12, #5, #6, #7, #13, #8, #14, #15.
- Edited: the root `CLAUDE.md` work-order sentence; the `docs/worklog.md`
  intro sentence; `README.md` (the work-order link, the migration list
  `0001_core.sql` to `0004_closed_bar_readiness.sql` in "Current status" and
  "Layout", the stage-6 completeness signal #13 under the core's missing
  items); `docs/design/README.md` (the status paragraph names the #11 and #12
  review fixes; the source-of-procedure sentence and the `06` file row cover
  #10–#15; the per-issue table gains #13, #14 and #15 rows and the #12 row
  points to the #12 ADR section); `docs/design/06-mvp-scope.md` (the
  work-order table gains the three rows at the decided positions and the #12
  row points to its ADR section; the status paragraph records #11's two
  migrations and #12's corrections; the CLI-contract paragraph lists every
  test family `make test` runs).
- Not changed on purpose: the design rules themselves (the #12 gap rule lives
  in the ADR, design 03's "data gap: the setup is invalid" stands); #5's row
  and prerequisites (`#1–#4, #11 and #12`).
- Issue #5's body was updated on the owner's instruction (the owner chose
  "Context + Dependencies + two new acceptance criteria"): the 2026-09-07
  scaffold description became the 2026-09-13 state (what #1–#4 and #10–#12
  built, what is not built, the contracts this issue consumes and never
  re-implements, the three items folded from the #12 review, the unchanged
  presentation boundary, the read-first list); Dependencies names the closed
  prerequisites and that #7 and #13 come after #6; two acceptance boxes were
  added (stage-6 finality derived in the persistence layer with
  `interval_missing` and `interval_pending` never final; `calculation_run_id`
  without `:` so `setup_instance_id` is injective). In scope, Out of scope and
  Definition of done are byte-identical to the previous body (checked); the
  box count went from 14 to 16.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` (`UV_CACHE_DIR=.cache/uv`, after the edits) | 0 | `All checks passed!`, `121 files already formatted`, mypy `Success: no issues found in 64 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 3 JSON schema(s), and 3 payload(s).`, Prettier `All matched files use Prettier code style!` |
| `gh issue edit 5 --body-file …` | 0 | In scope, Out of scope, Definition of done identical to the previous body; 14 → 16 boxes; the live body differs from the prepared file only in the trailing newline GitHub appends |
| `git diff --check` (before this commit) | 0 | no whitespace errors |

Not run: `make test`, `make web-build`, `make web-test`, `make compose-check`;
only documents and the root instruction file changed.

## Not done

- No #5 code, by instruction; this entry and the document edits were committed
  and pushed on the owner's instruction ("commit push"); the CI run for that
  commit is not watched (documents and the root instruction file only).
