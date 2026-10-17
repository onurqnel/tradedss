# 2026-10-17: The cards and the section menu as liquid glass

## Work

- **Trigger.** The owner asked for the UI's boxes as liquid glass and more transparent.
- **Measured before writing code.** Tailwind 4.3.3's `compile` (`@tailwindcss/node`, from a
  scratch script) turns an `@utility glass` of `@apply` classes into one rule whose
  `box-shadow` composes the inset edge, the ring and the drop shadow, and whose
  `backdrop-filter` carries the blur and the saturation, with `-webkit-` beside it.
- **`web/src/styles.css`.** One `glass` utility: the card colour at 35 % (30 % dark), a
  white ring at 40 % (10 % dark), a 1 px bright top edge, `shadow-lg`, `backdrop-blur-xl` and
  `backdrop-saturate-150`, so the Aurora shows through blurred.
- **`web/src/components/ui/card.tsx`.** The Card's `bg-card ring-1 ring-foreground/10` gives
  way to `glass`; its header comment says so. Every view's card follows.
- **`web/src/App.tsx`.** The section menu's `surface` takes `glass` in place of its border,
  `bg-background/80`, shadow and small blur.
- **Peers.** Asked swing-trade-fd and swing-trade-8f before editing; swing-trade-fd confirmed
  the three files were free.
- **Row hover, a later ask.** The owner found the "Bütün enstrümanlar" rows' hover
  (`hover:bg-muted/50`, a neutral grey) out of place on the glass: in `web/src/views.tsx` it
  became the Aurora's indigo after swing-trade-8f handed the file back: first
  `hover:bg-indigo-500/5` and `dark:hover:bg-indigo-400/10`, then, the owner finding it too
  visible, `/3` and `/5`.
- **Records.** `docs/current-decisions.md`: the Web app paragraph gains the glass sentence,
  dated.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make web-check`; `make web-build` | 0; 0 | Prettier and Oxlint clean; `built`, the bundle holds `.glass` with its `@supports` colour-mix |
| `make web-test` (first run) | 2 | 1 failed, 23 passed: ENOENT on a trace under `web/test-results/` while swing-trade-8f's run used the same tree, no assertion |
| `make web-test` (rerun, alone) | 0 | 24 passed |
| `make check` | 0 | clean |
| `make LOAD_ENV=: test` | 0 | 1249 passed, 114 skipped |
| `uv lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0 | lock current |
| `git diff --check` | 0 | no output |
| `make web-check`; `make web-build`; `make web-test` after the row hover (`/3`, dark `/5`) | 0; 0; 0 | clean; the bundle holds `hover:bg-indigo-500/3`; 24 passed |
| `make LOAD_ENV=: test`; `make check`; `uv lock --check --offline` on that tree | 0; 0; 0 | 1249 passed, 114 skipped; clean; lock current |
| `make check`; `git diff --check` after the records | 0; 0 | clean; no output |

## Not done

- **Commit and push**: on the owner's ask; the tree also holds the peers' uncommitted web
  changes.
- **A test of the look**: none; the browser suite's cut, overflow and digit checks still run
  over every state, and the built CSS was read.
- **The owner's real sets in a browser**: not opened from this session.
- `make compose-check`: no Compose file.
