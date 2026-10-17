# 2026-10-17: The Stocks paging above the table, a shadcn Select for its size and a Stock search

## Work

- **Trigger.** The owner, in turn: "tablonun altindaki pagination kisiminin tamamini tablonun
  ust tarafina tasiyalim"; "number ve number dropdown uygulamamizin UI ile ortusmuyor" (asked
  native select styled or shadcn Select: shadcn Select, then "devam" to the URL
  `https://ui.shadcn.com/r/styles/radix-nova/select.json`); "sayfa basina satirdan sonraki
  bosluga bir Stcok search bar ekler misin"; "rename Sayfa başına satır to Satır and Stock ara to
  Stock".
- **Peers.** swing-trade-15 (market gate, funnel, candidates, a dropped footer) and swing-trade-1d
  (Akşam bilgisi removal, the gate in the funnel's card) in the same checkout; hunks named to
  both, package installs and Playwright runs held for theirs and announced before mine.
- **Measured before writing code.** The registry item: one file, `dependencies` `["cn"]`, no
  `envVars`, imports `cn` and `radix-ui`; the CLI 4.21.4 resolved its icons to `lucide-react`
  and installed `cn` 0.4.0 but not `radix-ui`. The paging test's fixture doubled with "-B"
  copies gives LR-1, LR-1-B for "lr-1" and MKT-IDX, MKT-VOL, MKT-IDX-B, MKT-VOL-B for "mkt".
- **`web/src/components/ui/select.tsx`** from the CLI (`npm_config_before=2026-10-10`,
  `npm_config_save_exact=true`), `cn` uninstalled, `@radix-ui/react-select` 2.3.8 installed
  with `-E`, imports pointed at `@/lib/utils` and `@radix-ui/react-select`, source header added.
- **`web/src/views.tsx`, Instruments.** The paging row (size, range, previous and next) moved
  above the table; the size is a Select labelled "Satır" (`useId`), its trigger carrying
  `data-page-size`; after it a search box "Stock" (a native `type="search"` input with the
  trigger's border, height and focus ring, lucide's Search icon) keeps the rows whose ticker
  holds the text in any case, resets the address to the first page, and shows "Aramayla eşleşen
  stock yok" in the table where nothing matches, the range and page buttons then gone. The
  search is component state, not in the address.
- **`web/tests/evenings.spec.ts`.** The paging test: the nav ends above the table, the size is
  the trigger's text, the list opens with 10, 20, 50, 100 and 10 is clicked, the first stock link
  is read inside the table. A new test "a search keeps the stocks whose ticker holds it, from the
  first page": from page 2 of ten, "lr-1", "mkt", "zzz" and an empty box.
- **`web/tests/screen.ts`.** The excused fixed text is `[data-page-size]` (the size shown) in
  place of `select[name=satir] option`; the open list is drawn outside `#root`.
- **Records.** `docs/current-decisions.md`: the Web app paging sentence (above the table, the
  Select, the search) and `@radix-ui/react-select` in the Tailwind/shadcn row;
  `docs/development.md`: the evening view and the screen-check exception.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npx --yes shadcn@4.21.4 add <URL> --cwd web` | 0 | `Created 1 file: src/components/ui/select.tsx` |
| `make UV=.tools/bootstrap/bin/uv check`; `web-build`; `web-test`; `LOAD_ENV=: test`, the move only | 0; 0; 0; 0 | 38 passed; 1255 passed, 114 skipped |
| The same four with the Select, `uv lock --check --offline`, `git diff --check` | 0 each | 38 passed; 1255 passed, 114 skipped; `Resolved 34 packages` |
| `npx playwright test tests/evenings.spec.ts -g "a search keeps"` before the search code | 1 | 2 failed at line 275, no search box (desktop, mobile) |
| The search and paging tests with the code | 0 | 4 passed; a throwaway screenshot of the card on both projects, then removed |
| The verification set on the final tree, run before the commit by the session swing-trade-4c (this entry's session had left the row as a placeholder): `make UV=.tools/bootstrap/bin/uv check`, `LOAD_ENV=: test`, `uv lock --check --offline`, `git diff --check`, `web-build`, `web-test` | 0 each | 1255 passed, 114 skipped; `Resolved 34 packages`; 42 passed |

## Not done

- **Red before green for the move and the Select**: their checks were written with the code;
  peers' edits in the same files made a revert to the old view unsafe. The search test was red
  first.
- **The search in the address**: a reload or a shared link drops it; add `ara=` to the query if
  the owner wants it kept.
- **Chrome's own clear button** in the search box is drawn in the browser's blue; hidden only if
  the owner asks.
- **The owner's real sets in a browser**: not opened from this session.
- **Commit and push**: on the owner's ask; `views.tsx`, `evenings.spec.ts`, `screen.ts`,
  `package*.json`, `current-decisions.md`, `development.md` and `worklog.md` also hold the other
  uncommitted work of 2026-10-17.
- `make compose-check`: no Compose file changed.
