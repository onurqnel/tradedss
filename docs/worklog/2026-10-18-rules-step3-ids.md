# 2026-10-18: Step 3's rules panel, the p + u table removed and its items made a 3a to 3c check table

## Work

- On the owner's asks in chat: remove the "Durum / Sonuç / Neden" table (the
  `p + u` cases) from step 3's panel; label the panel's three items 3a, 3b and
  3c like the other panels' check ids, not 1, 2 and 3; then give them the same
  head, `#`, `Kontrol`, `Sonuç`, for consistency.
- Measured before writing code: `web/tests/rules.spec.ts` pinned the table's
  row headers and verdict cells, and `docs/development.md` called them "step 3's
  three cases". The engine rule itself (`selection_rank`, `sector_cut_unknown`)
  stays in design 07 and the current decisions; only the panel's wording goes.
- `web/src/rules.tsx`: step 3's numbered list and its inner table are now one
  `Table ids` with `head={["#", "Kontrol", "Sonuç"]}` and the rows 3a, 3b and 3c.
  Each item's bold lead became its Kontrol cell and the rest of its text the
  Sonuç cell, the owner's words unchanged. In 3c, "elenir" and "bilinmiyor"
  carry the verdict marks the other tables' Sonuç cells have (the owner's live
  text had them plain). The `Badge` import and the `pill` colour map, unused
  after the removal (`noUnusedLocals`), are gone.
- `web/tests/rules.spec.ts`: the step 3 assertion expects the column heads `#`,
  `Kontrol`, `Sonuç` and the row ids 3a, 3b and 3c, as the step 1 assertion does.
- `docs/development.md`: "step 3's three cases" now reads "3a to 3c for step 3".
  `docs/current-decisions.md` never recorded the table, so it is unchanged.
- The owner's other live edits to `rules.tsx` (removed subtitles, notes and
  parentheticals, the `p > 3` row) were left as they were, unformatted lines
  included.
- The panel test of `rules.spec.ts` stops at its summary-text assertion before it
  reaches step 3, so a scratch spec (written, run and deleted) ran the step 3
  assertions and the screen check with all five panels open.

## Verification (with exit codes)

| Command | Exit | Result |
| --- | --- | --- |
| `tsc --noEmit` in `web/` | 0 | clean |
| `oxlint --deny-warnings` in `web/` | 0 | clean |
| `prettier --check tests/rules.spec.ts` | 0 | clean |
| `prettier src/rules.tsx`, diffed against the file | 1 | four hunks, at lines 203, 232, 254 and 343, all in the owner's live edits; none in the new table, lines 257 to 277 |
| `make web-build` | 0 | built |
| Vite SSR render of `EveningRules` (`node --input-type=module`, no listener) | 0 | five panels; one table in each of the first four and two in the fifth, no list; step 3's column heads and id class as step 1's; row ids 3a, 3b, 3c; verdicts elenir and bilinmiyor; none of "p + u", "geçer", "Durum", "Neden" in the markup |
| `make web-test` | 2 | Playwright 40 passed, 2 failed: the rules panel test on desktop and mobile, at its line 101, the summary texts the owner's live edits left stale |
| scratch spec via `npm --prefix web test` (file deleted after) | 0 | 2 passed, desktop and mobile: step 3's column heads, row ids, one table, no "p + u", and the screen check with all five panels open |
| `git diff --check` | 0 | clean |

## Not done

- The panel test of `rules.spec.ts` stays red: the owner's live removal of the
  subtitles ("Günde bir kez bakılır", "Her hisse için") left its summary-text
  assertion stale, and its `Nasdaq-100 üyeliği bunu zaten sağlar` line is stale
  for the removed paragraph. Only the step 3 assertion was changed here; the rest
  waits for the owner's word on the final text.
- Prettier on `src/rules.tsx` is left failing, for the owner's unformatted lines
  only; rewriting them would touch lines the owner is editing.
- The new look was not seen in a browser by the agent; the running dev server on
  5173 reloads it.
