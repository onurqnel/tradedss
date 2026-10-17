# 2026-10-17: The market gate reads its verdict first, over one table of the two legs

## Work

- **Trigger.** The owner pasted the Piyasa kapısı section of a real evening and called it
  confusing: each leg repeated Değer/Koşul/Referans, the numbers had eight decimals, and the
  verdict (the market reason) came last.
- **Owner round** (one `AskUserQuestion`, both recommended): the verdict first, then one
  table; the zeros past the cents dropped in the gate too, extending the price column's form.
  No verdict per leg: the report serves none, and a comparison in the browser is calculation.
- **Measured.** `(\.\d\d\d*?)0+$` → `$1` in Node on the gate's values: `728.00000000` →
  `728.00`, `16.46000000` → `16.46`, `622.57843137` unchanged, and `728.68232690` →
  `728.6823269` (a trailing zero past the cents goes, never a non-zero digit). Run after the
  code, not before it.
- **Test first.** The three market lines of `web/tests/evenings.spec.ts` expect the table's
  row text with the trimmed numbers and the new condition words, plus an order check (the
  reason before `Endeks 600.00`). Red: 4 failed on both projects, then green.
- **`web/src/views.tsx`.** `cents()` is the price column's trim, now shared by `rawClose`.
  `MarketGate` shows the reason's Turkish label large (or "Piyasa nedeni kaydedilmedi"), the
  report's sentence and statement, then a table: a Değer, Koşul, Referans header once, a row
  per leg, each number over its value name in small muted text; a missing value reads "eksik"
  over the missing names.
- **`web/src/labels.ts`.** The edges read "> üstünde olmalı" and "< altında olmalı", the sign
  held to its word by a no-break space (on a phone the sign wrapped alone).
- **Records.** `docs/current-decisions.md` Web app: the trimmed form names the gate, and a
  sentence describes the section. `web/CLAUDE.md`'s digit rule and the `screen.ts` comment name
  the gate. Screenshots (desktop, 375 px) checked by eye for the market-closed, newest and
  data-shortage sets.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npm --prefix web test -- evenings.spec.ts -g "market gate\|data shortage\|…"` before the code | 1 | 4 failed (newest evening, data shortage; both projects) |
| `npm --prefix web run check` | 0 | after one jsx-a11y fix (a labelled empty header cell) and Prettier on `views.tsx` |
| `make UV=.tools/bootstrap/bin/uv web-check`; `web-build`; `web-test` | 0; 0; 0 | Prettier clean; `built`; 28 passed |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `154 files already formatted` (155 with this entry, rerun), mypy 98 files |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | 1249 passed, 114 skipped |
| `.tools/bootstrap/bin/uv lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages`; no output |

## Not done

- **A verdict per leg**: the report serves only the first market reason; a per-leg status
  needs its own issue in the calculation and the report.
- **A mutant run** of the trim in the gate: not run; the `622.57843137` and `17.00` lines
  would catch a cut to the cents or no trim.
- **The owner's real sets in a browser**: not opened from this session.
- **Commit and push**: on the owner's ask. `views.tsx`, `labels.ts`, `evenings.spec.ts`,
  `screen.ts`, `web/CLAUDE.md`, `current-decisions.md` and `worklog.md` also hold the other
  uncommitted work of 2026-10-17.
- `make compose-check`: no Compose file changed.
