# 2026-10-18: The landing hero without the menu, and an empty page below it drawing in the hero's lines

## Work

- **Trigger and owner rounds.** The owner pasted 21st.dev's prompt for a "Cinematic Footer"
  (gsap and ScrollTrigger, inline styles by `dangerouslySetInnerHTML`, a Google font, a marquee,
  magnetic buttons, demo copy "SOBERS", "Volvox", iOS and Android links, "© 2026") for the rest
  of the landing page, "scroll to reveal". AskUserQuestion: the simplified content and neither
  the magnetic buttons nor the badge. Asked during the work, one after another: the paste's dark
  background did not suit, the same background, light instead of dark (first read as plain
  white, then corrected: the Aurora's light effects stay), the section menu off the landing,
  every item of the second page removed, a third empty page on the hero's background, the
  hero's animated lines and dots on both (light blue on the white one), then the white page
  dropped and the third kept.
- **Route.** As for the hero: rebuilt, not copied; no registry URL, author or licence was given,
  and `web/CLAUDE.md` refuses `dangerouslySetInnerHTML`, fonts from another host and digit words.
  No package enters. What the intermediate steps added and the final page does not use (a CSS
  view timeline for the items, a fixed layer in a `clip-path` window, a `light` class with a
  `@custom-variant dark` skipping it, a second Aurora) went with the white page.
- **Measured before writing code** (Chromium 153, Playwright 1.63, a scratch page): a
  `position: fixed` child of a `clip-path` box stays at top 0 and shows only inside it, the clip
  also clipping hit testing; a named `view-timeline` on that box drove the child's animation
  with the scroll (opacity 0, 0.54, 0.86, 1 at 20, 50, 75, 100 % in). Both served the
  intermediate steps; the final page needs neither.
- **Test first.** `web/tests/landing.spec.ts`: the opening scenario finds no section menu on the
  hero, also after the menu's icon leads back to it; a scenario for the page below (one page,
  empty, hidden from the accessibility tree, the hero's six lines, five dots and eight marks,
  paused a quarter in and running at the bottom, no background of its own, the hero's line
  colour on a light and a dark screen); the reduced-motion scenario covers the page.
  `evenings.spec.ts`: the menu scenario starts at `#/evening` and finds no menu on the hero after
  Home. Each step red first (table below).
- **`web/src/App.tsx`.** `SectionMenu` renders on every view but the landing.
- **`web/src/landing.tsx`.** The hero's lines and dots moved into `Decoration`, used by the hero
  and by `PageBelow`, an empty `aria-hidden` box `h-svh` through which the page's fixed Aurora
  shows; there it carries `animation-play-state: paused` until `useSeen` (an
  `IntersectionObserver` at half the page) has seen it, so the lines draw in on arrival.
  `web/src/styles.css` ends as the hero left it.
- **Records.** Current decisions (Web app: one dated paragraph), `docs/development.md` (the
  landing route, the section menu, the menu and landing scenarios). swing-trade-1e committed and
  pushed #59 in this checkout meanwhile (HEAD 0ea53d6 to fb16633); no git index command from
  this session during it.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npm --prefix web test -- landing.spec.ts`, footer with items: before; after | 1; 0 | 4 failed, 4 passed; 8 passed |
| `… -g "footer opens"`: white before; light Aurora before; each after | 1; 1; 0; 0 | 2 failed (`rgba(0, 0, 0, 0)` for white); 2 failed (no second Aurora); 8 passed; 8 passed |
| `… landing.spec.ts evenings.spec.ts -g "TradeDSS hero\|empty white page\|again from the top"` before the menu and pages change; after | 1; 0 | 6 failed (a menu on the hero, the page's items); 8 passed |
| `… landing.spec.ts` before the pages' lines; after | 1; 0 | 2 failed (no lines on the pages); 8 passed |
| `… landing.spec.ts` before the white page went; after | 1; 0 | 2 failed (two pages below, one expected); 8 passed |
| `make UV=.tools/bootstrap/bin/uv check` (final tree, with these records) | 0 | `All checks passed!`, `182 files already formatted`, mypy 101 files, Prettier clean |
| `make UV=… web-test` (final tree) | 0 | 60 passed; no checked file changed during the run |
| `make UV=… web-build` (final tree) | 0 | built |
| `make UV=… LOAD_ENV=: test` | 0 | 1300 passed, 115 skipped |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; `--no-index --check` on the new entry; `make UV=… lint config-check` after these results | 0; 1; 0 | no output; no output; clean |

## Not done

- **Commit and push**: on the owner's ask.
- **No way from the landing to the evening by a click**: the menu and the footer's links are
  gone on the owner's ask; `#/evening` is reached by its address or from another view.
- **A test of the look** beyond the computed colours and play states: checked on screenshots,
  desktop and phone, dark.
- **The owner's real sets in a browser**: the screenshots came from a scratch Vite on port 15199
  without the API.
- `make compose-check`: no Compose change.
