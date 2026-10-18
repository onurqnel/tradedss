# 2026-10-18: The landing hero at the app's address, the newest evening at `#/evening`

## Work

- **Trigger and owner rounds.** The owner pasted 21st.dev's prompt for reuno-ui's Hero Section
  (StackPilot demo copy, a word-by-word reveal, SVG guide lines, corner and drifting dots, a
  pointer glow, a click ripple, keyframes without the classes using them, `tw-animate-css`) and
  asked for it as the main landing page over the default Aurora. AskUserQuestion: its own page at
  `#/` with the newest evening at `#/evening` (over a hero above the evening, which would undo
  the no-heading rule of 2026-10-17, or a `#/welcome` page), English copy, every effect. Asks
  during the work: the pointer glow removed; the title "Trade Decision Support System" alone, in
  bold, right on the first guide line; the second line reworded, then split so "Unknown stays
  unknown." stands alone; the guide lines, then every decoration, light bluish white for green.
  The owner also edited the second line in the file while the checks ran; its wording ("Gates
  gives verdicts and reasons.") is theirs.
- **Route.** As for the menu, the border beam and the table rows (2026-10-17): rebuilt, not
  copied. No registry URL was named, the item's 21st.dev page gives its licence as unknown and its
  registry JSON needs an API key, so no registry item, no package (`tw-animate-css` included) and
  none of the demo copy enter.
- **Measured before writing code.** Tailwind 4.3.3 `compile` over the app's `styles.css`: `@theme`
  keyframes are emitted once their `--animate-*` is used; `-translate-1/2` writes the `translate`
  property, which composes with a keyframe's `transform: scale`; `hover:` sits in
  `@media (hover: hover)`; `transform-fill`, `top-1/5`, `bg-current/30` and `via-current` as
  expected. Chromium (Playwright 1.63): a 1280-px line with the paste's 1000-unit dash stops at
  x = 1000 (a screenshot; a 1×1-pixel comparison had misread it), `pathLength="1"` with a dash of
  1 draws it whole and an offset of 0.5 half; a circle scaled twice at (80 %, 80 %) stays at
  (1024, 576) with `transform-box: fill-box` and jumps to (2048, 1152) without; a fixed 432-px box
  half past the right edge widens neither the page nor its parents (0, 0, 0); `uppercase` under
  `lang="tr"` writes "DECİSİON", under `lang="en"` "DECISION".
- **Test first.** New `web/tests/landing.spec.ts`, three scenarios on both projects: the hero at
  `/` (English capitals, the bold title ending on the first guide line, "Unknown stays unknown."
  alone on the headline's last row, no pipeline or results, Results to `#/evening?bolum=sonuc`, the
  icon and an unknown address back to the hero, the screen checks); the words rising in reading
  order from 1.6 s, no fixed element (no glow), a click's dot that goes; under reduced motion
  nothing animating and no dot. Each step went red first (table below), then green.
- **`web/src/landing.tsx`.** The hero as its own `<main lang="en">`: a `Words` helper (inline-block
  spans with a real space between them, a CSS delay each); the title placed at `top-1/5` and
  lifted by its own height so it ends on the first line; the headline centred with `my-auto` and
  balanced; the closing line; the decoration (six guide lines on a unit dash, five crossing dots
  with `fill-box`, four corner marks, four drifting dots, the closing line's rule and dots) in one
  `decoration` colour, `text-blue-300 dark:text-blue-100`, painted with `currentColor`; a click's
  dot is a span appended to `body` that removes itself on `animationend`, none under reduced
  motion. The paste's two side hairlines sat off screen (placed against the full-width box) and
  are left out.
- **`App.tsx`, `views.tsx`, `styles.css`.** `parseRoute`: `#/` and any unknown or undecodable
  address give the hero, `#/evening[/<id>[/row/<instrument>]]` the evening views as before; the
  menu's Results and Stocks at `#/evening?bolum=…`, the pill's icon home to the hero, the newest
  evening's paging base `#/evening`. `styles.css`: the paste's four keyframes (the line's dash
  running 1 to 0) and five `--animate-*`; the lines', dots' and drift's durations (2 s, 3 s, 4 s)
  are chosen, since the paste lacked their classes.
- **Existing specs.** 14 bare and 7 paging addresses or patterns in `evenings.spec.ts` and 2 in
  `rules.spec.ts` moved to `#/evening`; the menu scenario starts at the hero and checks the icon
  leads back to it.
- **Records and peers.** Current decisions (Web app: one dated paragraph; the evening pipeline's
  views at `#/evening`), `docs/development.md` (routes, menu, Browser tests) and the design
  README's Web app row. swing-trade-1e (#59) worked in this checkout: files announced, the browser
  ports taken in turns, exact-string edits in the shared docs.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npm --prefix web test -- landing.spec.ts` before the hero; after | 1; 0 | 6 failed; 6 passed |
| `… -g "nothing follows"` with the glow still in | 1 | 2 failed (one fixed element, none expected) |
| `… -g "opens on the TradeDSS hero"` before the title move | 1 | 2 failed |
| `… -g "opens on…\|rise one by one"` before the reword | 1 | 4 failed |
| `… landing.spec.ts` before the split | 1 | 2 failed: the last row "reason. Unknown stays unknown." (desktop), "stays unknown." (mobile) |
| `make web-test` while the owner edited the second line | 2 | 4 failed, the landing scenarios; the file's checksum changed during the run |
| `make check` (final tree, with these records) | 0 | `All checks passed!`, `181 files already formatted`, mypy 101 files, Prettier clean; `make config-check` 0 |
| `make web-test` (final tree) | 0 | 58 passed; no checked file changed during the runs |
| `make web-build` (final tree) | 0 | built; the bundle holds the keyframes, `transform-box:fill-box`, `text-wrap:balance`, `currentcolor 30%` |
| `make LOAD_ENV=: test` (before the later web-only edits) | 0 | 1300 passed, 115 skipped, the tree holding swing-trade-1e's #59 work |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; `--no-index --check` on the three new files | 0; 1 | no output; no output |

## Not done

- **Commit and push**: on the owner's ask; the tree also holds swing-trade-1e's uncommitted #59
  work.
- **"Gates gives verdicts and reasons."**: the owner's own wording, kept as written; "Gates give"
  may be meant.
- **The words' hover glow** keeps the app's green, and a click still leaves its dot: the owner
  removed the pointer glow only.
- **A test of the colours**: none; the light bluish white was checked on screenshots, dark and
  light, and in the built CSS.
- **The tab title** still reads "Swing Trade" (`web/index.html`): not asked.
- **The owner's real sets in a browser**: not opened from this session; the screenshots came from
  a scratch Vite on port 15199 without the API.
- **`web/CLAUDE.md`'s "Screen text is Turkish"**: unchanged; the English hero is recorded in the
  current decisions, as the English menu is.
- `make compose-check`: no Compose change.
