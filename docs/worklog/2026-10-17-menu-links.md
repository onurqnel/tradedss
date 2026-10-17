# 2026-10-17: The section menu as Home, Results, Stocks and History, and no report notes

## Work

- **Trigger.** The owner asked, in turn: a "Stocks" link to the instrument table; "kapanış"
  in place of "akşam" in the menu's names; a "Sonuç" link to the outcome in place of "Son
  kapanış"; "Geçmiş" alone; then "Results" and "History"; and the "Rapor notları" section
  gone.
- **Menu (`web/src/App.tsx`).** Results (`#/?bolum=sonuc`), Stocks (`#/?bolum=enstrumanlar`)
  and History (`#/history`). An `EveningLink` scrolls its section itself when the address is
  already its own, since an unchanged hash fires no `hashchange`. The scroll-to-top effect
  now keys on the path as `parseRoute` reads it, so `""`, `#` and `#/` are one view; before,
  opening the app at `/` and clicking Stocks scrolled to the table and then straight back to
  the top (React runs the table's effect before the app's).
- **Home.** The open pill's chart icon is a "Home" link to `#/` that also scrolls to the top,
  as `#/?bolum=…` and `#/` are one view; folded, the round button still only opens the pill.
  The keyboard walk reaches Home first. The icon came before its test: a mutant whose click
  does nothing failed the new Home step (2 failed, 2 passed; control 4 passed; restored,
  `cmp` clean).
- **Sections (`web/src/views.tsx`).** `Section` takes an optional `anchor` id with
  `scroll-mt-24`, clear of the floating menu; Sonuç is `sonuc`, the instrument table
  `enstrumanlar`. `EveningReport` scrolls the section the `bolum` query names once the report
  has loaded. The history page's heading and its link in the unknown-evening notice say
  "Geçmiş kapanışlar"; every other "akşam" on screen stays.
- **Report notes.** The banner lines (the run and dataset, the no-notification/no-order/not
  advice line, the setup's hypothesis status) are no longer shown. The run, dataset and setup
  references and both cutoffs stay in the evening's facts, which `web/CLAUDE.md` asks a result
  view to keep; no decision required the banner on screen.
- **Not measured before writing code.** The effect order and the hash cases were reasoned
  from React's and the browser's documented behaviour, then measured by two mutants of
  `App.tsx` on the new scenario: the old `hash.split("?")[0]` path failed its bare-address
  step, a click handler that does nothing failed its second click (2 failed each, control 2
  passed; the file restored, `cmp` clean).
- **Test first.** `web/tests/evenings.spec.ts`: a new scenario, Results and Stocks open the
  newest evening's Sonuç and instrument table from a bare address, again from the top, and
  from History, measured as the section's distance from the window's top (under 200 px, over
  200 px before). The menu's keyboard walk takes one more Tab; the renamed links follow. Red
  on both projects before the code (8 failed), then green.
- **Peers.** swing-trade-8f renamed the table "Stocks" and changed the section headings in the
  same files meanwhile; the sessions took turns on `web/src` and the browser suite, and 8f
  wrote this change's lines in `docs/development.md`.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npx playwright test -g "Stocks in the section menu\|section menu folds\|past evenings list\|no evening set yet"` (from `web/`) before the code | 1 | 8 failed (no Stocks link, old labels) |
| the same four scenarios after the code | 0 | 8 passed |
| the Stocks scenario against two `App.tsx` mutants (old path, no-op click) | 1; 1 | 2 failed each; control 2 passed |
| the menu and Results/Stocks scenarios against a no-op Home click | 1 | 2 failed, 2 passed; control 4 passed |
| `make web-check` | 0 | Prettier, Oxlint and tsc clean |
| `make web-test` (swing-trade-8f's heading edit in, ports agreed with swing-trade-fd) | 0 | 26 passed |
| `make web-build` | 0 | `built` |
| `make LOAD_ENV=: test` | 0 | 1249 passed, 114 skipped |
| `uv lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0 | lock current |
| `make check`; `git diff --check` after the records | 0; 0 | clean; no output |

## Not done

- **Commit and push**: on the owner's ask; the tree also holds swing-trade-8f's uncommitted
  web changes.
- **`web/CLAUDE.md`'s "Screen text is Turkish"**: the owner chose English menu labels; the
  rule's text is not changed here, the owner's call.
- **The rest of "akşam" on screen** (Akşam bilgisi, "Henüz akşam seti yok", "Akşam listesine
  dön" and others): not renamed; the owner asked about the menu.
- **The owner's real sets in a browser**: not opened from this session.
- `make compose-check`: no Compose file.
