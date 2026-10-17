# 2026-10-17: The evening's instruments as a paged table

## Work

- **Trigger.** The owner pasted two 21st.dev prompts for "Bütün enstrümanlar": animated table
  rows (shadcn's table primitives, framer-motion rows, a delete button, a stock total), then a
  table pagination (radix select and label, "1–10 of 100", a 10/20/50/100 size select). Both
  took the section menu's route of the same day: rebuilt in Tailwind with the existing Button
  and lucide icons, so no registry item, no `components/ui/` file and no new package enter
  (`web/CLAUDE.md` would need each item's registry URL). Left out: the delete button, the exit
  animation, the computed total and the caption.
- **Owner's rounds on the pager.** The range is the page's first and last instrument, not a
  count; a native select of 10, 20, 50 and 100 rows, which amends the digit rule; the page in
  the address. Mine: 20 rows by default, a size change keeps the current first row on screen.
- **Measured.** Tailwind 4.3.3 emits `@keyframes row-in{0%{opacity:0;transform:translate(-20px)}}`
  and `motion-reduce:animate-none` inside `@media (prefers-reduced-motion:reduce)` (read from
  the built CSS after the first edit, before the browser run). Before the pager code, a
  Chromium probe: `#root`'s `innerText` holds every option of a native select
  (`…satır \n10\n20\n50\n100\n…`), and the select's `scrollWidth` equals its `clientWidth`
  (43, 43), so the digit check needs an exception and the cut check does not.
- **Test first.** The newest-evening scenario asserts the columns "Enstrüman" and "Aşamalar"
  and 11 rows; the gate scenario finds a leader's `row`. Red at line 80 on both projects, then
  green. A new scenario doubles the report's instruments (copies named with "-B") and checks
  the options, 20 rows by default, the range, the disabled arrows, the size change, page two,
  a row and back, a reload, and `?sayfa=9&satir=7` falling back to twenty rows. Red at line
  129 on both projects, then green.
- **`web/src/views.tsx`.** `Instruments`: a two-column table (link, stage badges) whose rows
  slide in from 20 px over 0.4 s with a 50 ms stagger stopping at the tenth row (the owner's
  sets hold over a hundred instruments); then the size select, the range and two arrows,
  each a link, or a disabled button at an end. `web/src/App.tsx`: the route carries the query
  (`#/?sayfa=2&satir=50`), and the scroll to the top follows the path only, so a page turn
  stays where it is.
- **Found on the way.** On mobile the data-shortage set's "Kurulum ve piyasa kapısı:
  Bilinmiyor" badge (`whitespace-nowrap`) made its row wider than the card's 311 px, and the
  cut check failed (1 failed, 21 passed); a stage badge now wraps its words when it alone is
  wider than its cell.
- **`web/tests/screen.ts`.** Each option of `select[name=satir]` is excused once from the
  digit check. Mutant: without it, the new scenario fails at `screen.ts:88` on both projects
  with "10", "20", "50", "100"; restored byte for byte (`cmp`).
- **A column per stage, on the owner's next asks.** The headers are "Enstrüman" and every
  stage a row holds, in the funnel's order, a context stage marked "(bağlam)" once from
  `stage_counts`; a cell shows its status alone, "—" where the row holds none (a universe
  failure holds only its universe cell, README). Geçti green and Kaldı red in every column
  and in the row view (`statusColours` replaces `statusVariants`; context no longer greys a
  cell); the badge wrap went with the long labels. Test first: the README's headers and rows
  (BENCH, LR-1, LR-2, LR-X; the market-closed leaders), red at line 82 on both projects; then
  mobile red at `screen.ts:70` on the new `overflow-x-auto` wrapper, so the cut check now
  spares a box whose `overflow-x` is `auto` or `scroll`; then green.
- **Context grey again, on the owner's later ask** ("etkisiz oldukları için"). A context
  badge, in the table and in the row view, keeps the grey secondary look whatever its status
  (`statusColour`). The newest-evening scenario compares computed backgrounds: LR-1's context
  Sektör (Kaldı) and Birikim (Geçti) match, and differ from LR-1's Lider (Geçti) and LR-2's
  Lider (Kaldı), which differ from each other. Red on both projects at line 137 (the context
  Birikim green), then green.
- **Olumlu and Olumsuz on a context stage, the owner's choice of pair.** `contextStatusLabels`
  in `web/src/labels.ts` (Olumlu, Olumsuz, Bilinmiyor) for a context cell in the table and on
  the row's page (`statusText`); the stage counts keep Geçti and Kaldı, since #54 redraws
  them. Test first: `test_evenings_api.py`'s label check lists the new record (red: missing),
  and the table, detail and gate scenarios expect the pair (red at lines 118 and 224), then
  green.
- **The context badge's edge, on the owner's next ask.** Grey stays the fill; Olumsuz gets a
  red edge, Olumlu a green one (`contextEdges`: `border-destructive`, `border-primary`). The
  scenario now also asserts that the context badges' edge is the deciding badges' text colour:
  Olumsuz's edge Kaldı's red, Olumlu's Geçti's green. Red on both projects at line 150 (a
  transparent edge), then green.
- **Fainter edges, on the owner's next ask.** At 1px the edge cannot be thinner, so it is 40 %
  of its colour (`border-destructive/40`, `border-primary/40`). The scenario asserts the edge
  is the deciding badge's own colour with an alpha below 1. Red on both projects (the opaque
  edge), then green.
- **"Stocks", "Stock" and no "(bağlam)" in a header, on the owner's next asks.** The section's
  title is "Stocks" and its first column "Stock"; a stage's header is its name alone, the
  context showing in its cells; `Instruments` lost its `counts` prop. The spec's four region
  lookups (swing-trade-51's scenario among them, on its yes) and its heading name follow. Red
  on both projects at lines 95 (the headers) and 594 (the heading), then 26 passed.
- **Records.** `docs/current-decisions.md`: the digit clause's exception and the table,
  columns and pager after the menu, dated; `web/CLAUDE.md`'s digit rule names the exception;
  `docs/development.md`: the evening bullet, twelve scenarios, both screen-check exceptions.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npx playwright test -g "newest evening shows\|gate stops\|market-closed"` (from `web/`) before the table | 1 | 2 failed at line 80 (no `columnheader`) |
| `make web-check`; `make web-build` with the table | 0; 0 | Prettier clean; `built` |
| `make web-test` before the badge wrap; after | 2; 0 | 1 failed (mobile, data shortage, `cut`), 21 passed; 22 passed |
| `npx playwright test -g "newest evening shows\|data shortage is" --repeat-each=10` | 0 | 40 passed |
| `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `uv lock --check --offline`, with the table | 0; 0; 0 | `147 files already formatted`; `1249 passed, 114 skipped`; `Resolved 34 packages` |
| `npx playwright test -g "instrument table pages"` before the pager | 1 | 2 failed at line 129 (no options) |
| `make web-check`; `make web-test` with the pager | 0; 0 | Prettier clean; 24 passed |
| The same scenario with the exception removed from `screen.ts` | 1 | 2 failed at `screen.ts:88` (the four options) |
| With the pager: `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `make web-build` | 0; 0; 0; 0 | `All checks passed!`, `148 files already formatted`, mypy 98 files, Prettier clean; `1249 passed, 114 skipped`; `Resolved 34 packages`; `built` |
| With the pager: `make web-test`, first try; after the peer's run ended | 2; 0 | not run: `127.0.0.1:18001` already in use (peer swing-trade-51's browser run); 24 passed, on the tree holding the peer's liquid-glass change too |
| `npx playwright test -g "newest evening shows\|market-closed evening"` before the columns | 1 | 2 failed at line 82 (the old headers) |
| `-g "newest evening shows"` with the columns, before the scroll exception | 1 | desktop passed; mobile failed at `screen.ts:70` (the `overflow-x-auto` wrapper) |
| `make web-test` while the peer edited `card.tsx` and `styles.css` | 2 | 2 desktop scenarios (row view, section menu) failed, 22 passed: Vite reloaded mid-run |
| With the colours, after the peer's edits: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 24 passed |
| With the columns and colours: `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 0; 0; 1 | `All checks passed!`, `150 files already formatted`, mypy 98 files, Prettier clean; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output; no output |
| `npx playwright test -g "newest evening shows"` before the grey context | 1 | 2 failed at line 137 (`oklab(0.492 …)`, green, against the context Sektör's red) |
| With the grey context: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 24 passed |
| `pytest tests/reference/test_evenings_api.py -k turkish_label` before the labels; after | 1; 0 | 1 failed (no `contextStatusLabels`); 1 passed |
| `npx playwright test -g "newest evening shows\|candidate's detail\|market-closed evening"` before the labels | 1 | 4 failed, at lines 118 and 224 |
| With Olumlu and Olumsuz: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 24 passed |
| `npx playwright test -g "newest evening shows"` before the edges | 1 | 2 failed at line 150 (`rgba(0, 0, 0, 0)` against `oklch(0.577 0.245 27.325)`) |
| With the edges: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 24 passed |
| `npx playwright test -g "newest evening shows"` before the faint edges | 1 | not run: `127.0.0.1:18001` already in use (peer swing-trade-51's run) |
| With the faint edges: `make web-check`; `make web-build`; `make web-test` | 0; 0; 2 | Prettier clean; `built`; 18 passed, 8 failed: exactly the peer's four test-first scenarios (past evenings, no evening set, the section menu, Stocks) on both projects, its code not yet in; every scenario of this entry passed |

## Not done

- **Commit and push**: on the owner's ask. `App.tsx`, `views.tsx`, `styles.css` and
  `evenings.spec.ts` also hold the section menu entry's, swing-trade-c7's Aurora and
  swing-trade-51's glass and border-beam changes, uncommitted.
- **A test of the animation, of reduced motion or of the scroll on a page turn**: none; the
  built CSS was read for the first two.
- **The owner's real sets in a browser**: not opened from this session.
- **A sticky instrument column on a phone**: not built; the ticker scrolls away with the
  stages.
- `make compose-check`: no Compose file.
