# 2026-10-18: Issue #58: the funnel's Evren without the type-excluded rows, and Ulaşmadı for a stage never reached

## Work

- **Owner round** (one round, every answer the recommended one): a never-reached cell reads
  "Ulaşmadı" in amber (open point 1 (a)), and the unknown leg sentence takes the table's amber;
  the funnel starts at the instruments the setup's types admit (open point 2 (a)), report-v5 kept
  (open point 3); the seams as listed, the database suite on the Compose db a peer had started.
- **Measured before the code.** The three engine-written test sets serve Evren 10/5/5/0: the four
  etf rows fail on `universe_instrument_type_excluded`, LR-X on `universe_not_index_member`. In
  `_evaluate_universe` the type check sets the first fail and every later check keeps it, and
  `_status` puts a fail before an unknown, so a reason-code filter is exact. A probe of the
  fixture's original run (`uv run --frozen --offline python`): every universe reason is a
  `ReasonCode` member, and without the type-excluded instruments Evren reads 6/5/1/0.
- **Engine.** `gate_funnel` (`src/swing/calculation/funnel.py`) leaves out an instrument whose
  universe evaluation names `universe_instrument_type_excluded`. No key changes: `stage_counts`,
  `result.json`, both golden masters and report-v2's pinned bytes stay.
- **Reference tests**, hand values from `fixtures/leader_reclaim/README.md`: `test_gate_funnel.py`
  gains the fixture's ten instruments (Evren 6/5/1/0, Lider 5/2/3/0, the market and Kurulum
  2/2/0/0); `test_leader_reclaim_fixture.py`'s `UNIVERSE_AND_LEADER_STEPS` goes from 10/5/5/0 to
  6/5/1/0.
- **Web.** `unreachedLabel` ("Ulaşmadı") in `web/src/labels.ts`, shown by the `cell === undefined`
  badge of `Instruments` in the same amber; `legColours.unknown` takes the table's amber.
- **Browser scenarios** (`web/tests/evenings.spec.ts`): the figure's name from Evren on and the
  sankey's labels in the three sets, their shared head as `FUNNEL_HEAD` and `SANKEY_HEAD`; LR-X's
  row reading Ulaşmadı in the newest and the data-shortage sets, there beside LR-1's Bilinmiyor
  Kurulum in one fill; the unknown VIX sentence in the table's Bilinmiyor colour.
- **Review** (`mattpocock-skills:code-review`, a Standards and a Spec agent): nothing missing or
  wrong, no scope creep. Taken: the decision line's consequences moved into its text, a dated
  pointer, `make evenings`' trigger in `development.md`, the labels header, three comments (a row
  unknown at the universe never reaches a stage either), the shared funnel head.
- **Records.** Current decisions: the Gate funnel bullet; Web app: the never-reached word, the
  left-out rows the funnel no longer counts, the leg colour. `development.md`: the table, the VIX
  colour, the scenarios, the `funnel` contract, `make evenings`. `tests/reference/README.md`: two
  rows.
- **Landing** (the owner's "yapılmayanları yapalım"): four commits, #58's filing records first,
  byte for byte from the main checkout (the 06 row and sentence, the filing entry, its row), then
  the tests alone (red), the code and these records; rebased onto #57's push (`114aff0`) and the
  gate run again there.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `pytest tests/reference/test_gate_funnel.py tests/reference/test_leader_reclaim_fixture.py`, HEAD's `funnel.py` | 1 | red: 4 failed, 15 passed; each the universe step 10/5/5/0 against 6/5/1/0 |
| `playwright test tests/evenings.spec.ts -g "newest evening shows\|past evenings list\|data shortage shows"` in `web/`, HEAD's code | 1 | red: 6 failed; the figure's name Evren 10 against 6 (four), the unknown VIX sentence `oklch(0.556 0 0)` against the amber `oklch(0.555 0.163 48.998)` (two) |
| the same, `funnel.py` changed, `web/src/` not | 1 | 4 failed, 2 passed: the market-closed scenario green; LR-X's cells Bilinmiyor against Ulaşmadı (two), the VIX colour (two) |
| the same pytest, `funnel.py` changed | 0 | 19 passed |
| `git rebase origin/main` onto #57's `114aff0` | 1, 1, then 0 | conflicts: `docs/worklog.md` in the filing commit (append against append, #57's row kept first), `docs/development.md`'s `report.json` row in the records commit (#57's line with #58's `funnel` clause added) |
| `make check` | 0 | `All checks passed!`, `175 files already formatted`, mypy no issues in 99 source files, the config check, tsc, oxlint and Prettier clean |
| `make LOAD_ENV=: test` | 0 | 1268 passed, 114 skipped (#57's 1267 and the new hand case) |
| `SWING_REQUIRE_DATABASE=1 make test` (the main checkout's make, sourcing its `.env`, with a `UV=` wrapper running uv in this worktree) | 0 | 1382 passed (#57's 1381 and the new hand case), none skipped; no `swing_test_%` database left |
| `make web-build` | 0 | built (the chunk-size warning of the ECharts bundle as before) |
| `make web-test` | 0 | 50 passed (#57's scenario on both projects too); peers told before and after each browser run (shared ports) |
| `make compose-check` | 0 | no output; no Compose file changed |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check 114aff0 HEAD` | 0 | no output |

Every row from `make check` down ran on the four commits rebased onto `114aff0`. Before the
rebase, on `9667866`, the same set exited 0: 173 files, 1268 passed and 114 skipped, 1382 with
the database, 48 browser tests.

The machine-local overrides: `make UV=<main checkout>/.tools/bootstrap/bin/uv
UV_CACHE_DIR=<main checkout>/.cache/uv` for `check` and `test` (this worktree has no `.tools/`),
and the same uv for `uv lock --check --offline`.

## Not done

- **Criterion 3**, the owner's look at a real evening: run `make evening` (or `make evenings`)
  first, since a set written before still counts the etf rows at Evren.
- **The push's CI run**: recorded with the close-out, after these commits are pushed.
- **Not taken from the review:** the engine's filter and the web's `isStock` both read
  `universe_instrument_type_excluded` (one source needs a served key, and report-v5 was kept);
  `legColours.unknown` repeats the table's text classes, as pass and fail do.
- The change adds no ponytail marker.
- **The main checkout** still holds the filing records uncommitted, now equal to the first
  commit's, and another session's uncommitted Stocks row-animation work (`views.tsx`,
  `evenings.spec.ts`, `development.md`, `worklog.md` and its entry). Bringing it onto origin/main
  is that checkout's, since this worktree's guard refuses git aimed at it.
