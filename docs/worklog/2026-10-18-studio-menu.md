# 2026-10-18: The Studio navbar over every view

## Work

- The owner pasted Tailwind Plus Studio's root layout (an expanding navbar in a layout
  animation). Asked first: the evening and history views, an opaque sheet, no Contact pill or
  offices, a placeholder Watchlist tab. Later the same evening the owner changed it: the Aurora
  back as the sheet's ground (after a 70 % veil was tried), the strip and panel in the landing
  footer's glass, the footer at `#/evening`, and the landing under the menu too.
- `web/src/menu.tsx` (new) follows Studio's structure on the installed `motion` 14.1.0, so no
  package was added: four `layout` layers, the radius in `style`, the `isTransitioning` gate, a
  remount per view path, focus moved to the toggle and back, and `inert`/`aria-hidden` on the
  hidden header. Any link click closes the menu at once.
- Adapted from Studio:
  - The hover bleed is a clipped box shadow, and the toggle's pull sits on its row, since both
    were cut content to `tests/screen.ts`.
  - `main` is `w-full`: as a flex item with auto margins it overflowed the sheet on a phone.
  - A band paints only outside the round corners.
  - The floating header fades, since the glass would show it blurred.
  - The hero rises under the header (`-mt-23`) so it still fills the window.
- `web/src/App.tsx`: the folding pill is removed and every view sits under `MenuLayout`, with the
  footer at the evening's foot.
- `web/src/styles.css`: the dead border-beam CSS is removed.
- `web/src/rules.tsx`: the pipeline's caption is now `text-foreground`; white, it was invisible
  on the then white sheet.
- Tests:
  - The two pill tests became two menu tests.
  - "No evening set yet" opens the menu before History.
  - The landing hero test expects the menu.
  - "At once" is a count of in-page frames between the start and end heights, since a 200 ms
    window flaked under load.
- Measured before writing code, in Chromium:
  - A `w-screen` span widens its item, grid and panel (scrollWidth 1000/1300/1492 against client
    300/600/984); a `box-shadow` plus `clip-path` bleed leaves them equal.
  - `useReducedMotion` reads the setting once, on mount.
  - The layout animation takes about 0.6–0.7 s from the click.
- Red before green at each ask: the menu tests (4 failed), reduced motion (2), the Aurora (1),
  the transparent sheet (1), the footer (1) and the landing menu (2). Two mutants failed the frame
  counts: motion left on under reduced motion (9 mid frames) and a link close kept animated (7).

## Verification (with exit codes)

| Command | Exit | Result |
| --- | --- | --- |
| `make web-check` | 0 | tsc, oxlint, prettier |
| `make web-build` | 0 | built |
| `make web-test` | 2 | 68 passed; 2 failed: `landing.spec.ts:502` on both projects, the chat's type test expecting bold bot lines that `chat.tsx` draws at 400 (the chat session's open work, not this change) |
| `git diff --check` | 0 | clean |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Python lint, typecheck and config checks, then the web check, over the docs changes |

## Not done

- `landing.spec.ts:502` is left to the session working on the chat, because its test and
  `chat.tsx` disagree.
- The Watchlist tab is a placeholder by the owner's ask, with no page behind it.
- `make test` and `uv lock --check --offline` were not run: no Python changed.
- No commit: swing-trade-45 commits and pushes on the owner's ask.
