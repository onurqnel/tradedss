# 2026-10-17: The section menu as a floating pill, and the header removed

## Work

- **Trigger.** The owner pasted 21st.dev's prompt for an animated navigation (framer-motion,
  plus shadcn button, sheet, input and label the menu never uses) and asked for the navbar in
  that style. The owner's rounds: rebuild it in Tailwind with no new package (`web/CLAUDE.md`'s
  intake rule would need the item's registry URL), and one pill at the top with the title and
  the connection badge below it, the header strip gone. `main` was fast-forwarded to 29bf88b
  on the owner's yes before any edit.
- **Measured before writing code.** oxlint 1.82 with `web/.oxlintrc.json` passes an
  `aria-hidden` `div` with `onClick` (an `img` without `alt` in the same run exits 1, so the
  probe was linted); Tailwind 4.3.3 emits `group-has-focus-visible:opacity-100` as
  `:is(:where(.group):has(:focus-visible) *)`, and `motion-reduce:transition-none` and the
  arbitrary easing as written. Later: all five `z.` uses in `web/src/api/client.ts` belong to
  the health schema, so its `zod` import goes with it.
- **Test first.** A scenario in `web/tests/evenings.spec.ts` folds the menu by scrolling down,
  opens it by scrolling back up and by a click, and, folded again, reaches a link with Tab,
  which must show the pill, and opens the history with Enter. Red on both projects (no
  `data-state`, line 432, exit 1), then green.
- **`SectionMenu` in `web/src/App.tsx`.** A fixed pill (logo icon, "Son akşam", "Geçmiş
  akşamlar") with an `aria-hidden` round button over it. It folds past 150 px on the way down
  and opens 80 px back up or on a click; the links stay in the tab order, keyboard focus shows
  the pill through CSS, and reduced motion drops the transition.
- **Found on the way.** An overshooting scale made the growing pill wider than its `nav` for a
  moment, and `screen.ts`'s cut check failed once on mobile. Only the round button overshoots
  now; ten repeats per project passed 20 of 20.
- **Mutants.** Without the focus reveal (`group-has-focus-visible:opacity-100`) the scenario
  fails at line 454 on both projects, without the closed-state hide at line 439; `App.tsx` was
  restored byte for byte (`cmp`).
- **The header removed.** On the owner's next ask the title "Swing Trade", the connection
  badge with its refresh button and the evening view's "Akşam taraması" and "Akşam listesi"
  heading go; `fetchHealth` and its schema went with the badge, and `web/tests/health.spec.ts`
  (its six scenarios) was deleted. The first scenario asserts no level-1 heading, no status
  and no "Swing Trade" above the evening: red on both projects at line 45 (one heading), then
  green; three other anchors on that heading wait for the "Akşam bilgisi" region instead.
- **Peer session.** swing-trade-c7 added the Aurora background (`App.tsx`, `styles.css`,
  `components/ui/aurora-background.tsx`) at the same time; on the owner's choice this session
  left `App.tsx` alone until it finished. Its first layer overflowed its box, which the cut
  check catches (reported from here, confirmed and fixed there). Every check below ran on the
  tree holding both changes.
- **Records.** `docs/development.md`: the menu paragraph, the page no longer calling
  `/api/health`, the badge's test paragraph gone, eleven scenarios; `docs/current-decisions.md`:
  the health clause replaced and the menu line, both dated; the Web app row of
  `docs/design/README.md` and `tests/reference/README.md` without `health.spec.ts`.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npm --prefix web test -- -g "section menu"` before the menu code; after | 1; 0 | 2 failed at line 432; 2 passed |
| The same with the opacity checks, before the easing fix; after, `--repeat-each=10` | 1; 0 | desktop passed, mobile failed at line 461 (`cut`: the `nav`); 20 passed |
| `make web-test` with the menu, before the header went | 0 | 34 passed |
| `npm --prefix web test` with the absence checks, before the removal | 1 | 2 failed at line 45 (heading count 1), 20 passed |
| `make web-check`; `make web-test`; `make web-build` | 0; 0; 0 | Prettier clean; 22 passed; `built` |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `147 files already formatted`, mypy 98 files, Prettier clean |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | `1249 passed, 114 skipped` |
| `.tools/bootstrap/bin/uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; no output |

## Not done

- **Commit and push**: on the owner's ask. The tree also holds swing-trade-c7's uncommitted
  Aurora change, partly in the same `App.tsx`; how to split the commits is the owner's call.
- **The Aurora record**: not in this entry. Whether it stays, and the note that it came in
  pasted and ported by hand rather than by the registry URL route, are the owner's call.
- **The other views' headings** ("Geçmiş akşamlar", the row view's instrument, the notices):
  kept, the owner named only the evening view's.
- `make compose-check`: no Compose file.
