# 2026-10-17: A border beam around the section menu

## Work

- **Trigger.** The owner pasted 21st.dev's integration prompt for Border Beam (a component,
  a three-card stagger demo with delays 0, −2 and −4, a shadcn button, `@radix-ui/react-slot`,
  `class-variance-authority`, `tw-animate-css` and colour tokens) and asked for delay 0.
- **Route.** The menu's and the table's route of the same day (current decisions, Web app):
  rebuilt, no registry URL was named, so no registry item, no `border-beam.tsx` and no package
  enter. Left out: the demo, the button and its two packages (the app has its own
  `button.tsx`), `tw-animate-css`, the unused colour tokens and the reveal-on-hover/press,
  press-scale and RTL props.
- **Measured before writing code.** Tailwind 4.3.3's `compile` keeps a top-level
  `@property --border-beam-angle` (`<angle>`, not inherited) and the `border-beam` keyframes,
  and adds a `--border-beam-angle: 0deg` fallback for browsers without `@property`. The paste
  had neither `@property` nor the `animate-border-beam` utility its span names; an unregistered
  custom property animates discretely (CSS spec, not measured here), so its beam would jump,
  not turn. In the build, Lightning CSS expands both mask shorthands and keeps
  `-webkit-mask-composite: xor` and `mask-composite: exclude` after them.
- **Rounds with the owner.** First on every Card in green (`--primary`) with no delay; then
  whitish with a 4 s `animation-delay`, which the owner found "not working": a CSS delay waits
  before the first lap only. Then the owner asked for delay 2 and for the beam on the section
  menu only, as it did not look good on the cards.
- **`web/src/styles.css`.** `@property`, the keyframes and a `border-beam` utility: a conic
  sweep from transparent to white at 80 % opacity at 10 % and back by 12 %, padded 1 px and
  clipped to that ring by the XOR mask. One 7 s cycle turns the angle to 360° by 71.43 %
  (5 s) and holds it for the last 2 s, so the comet rests 2 s before every lap.
- **`web/src/App.tsx`.** The menu's pill is `relative` and ends with an `aria-hidden` span
  carrying `border-beam` over its whole box (`rounded-[inherit]`, `pointer-events-none`,
  `motion-reduce:hidden`); the folded round button has none. `card.tsx` is back to the glass
  change alone.
- **The folded icon, a later ask.** The round button the menu folds into shows the pill's
  chart icon (`ChartNoAxesCombined`, in `--primary`) in place of the `Menu` hamburger, so
  the menu keeps one mark in both states.
- **Peers.** swing-trade-8f's web work ran beside this one; the two sessions announced their
  `web/src` edits and took turns on the browser suite.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make web-check`; `make web-build` (beam on the menu) | 0; 0 | clean; the bundle holds `@keyframes border-beam{71.43%,to{…360deg}}` and `animation: 7s linear infinite border-beam` |
| `make web-test` (beam on the menu) | 0 | 24 passed |
| `make LOAD_ENV=: test`; `uv lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0; 0 | 1249 passed, 114 skipped; lock current |
| `make web-check`; `make web-build`; `make web-test` after the folded icon | 0; 0; 0 | clean; `built`; 24 passed |
| `make check`; `git diff --check` after the records | 0; 0 | clean; no output |

## Not done

- **Commit and push**: on the owner's ask; the tree also holds the peers' uncommitted web
  changes.
- **A test of the beam or its pause**: none; the built CSS was read, and the browser suite's
  cut, overflow and digit checks run over the menu in both states.
- **The owner's real sets in a browser**: not opened from this session.
- `make compose-check`: no Compose file.
