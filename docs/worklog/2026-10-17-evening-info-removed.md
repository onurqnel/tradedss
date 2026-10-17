# 2026-10-17: The evening information removed, the market gate on top of the funnel's card

## Work

- **Trigger.** The owner asked how to make the evening's information block (Set, İzlenecek
  seans, Günlük kesim, Altıncı aşama kesimi, Çalıştırma, Veri seti, Kurulum) readable, then asked
  for it removed: it meant nothing to them.
- **`web/src/views.tsx`.** `EveningReport` drops the "Akşam bilgisi" section and its `run`
  binding; the market gate sits alone in a plain `Card` in place of its `Joined` with that
  section. The row's Kaynaklar keeps the cutoffs and the run, data and setup references, and the
  history's cards keep İzlenecek seans and Günlük kesim (not part of the ask).
- **`web/tests/evenings.spec.ts`.** The first test asserts no "Akşam bilgisi" region and no run
  id on the evening view, the market gate as its card's only region, Aşamalar and Adaylar
  still in one card. Five checks that read "Set …" or "İzlenecek seans bilinmiyor" to see an
  evening load now wait for Adaylar or Piyasa kapısı; the unknown session stays checked on
  the row page.
- **Records.** `docs/current-decisions.md`: the joined-card clause and the "evening's facts keep
  the run, data and setup references" clause replaced by one dated line; `docs/development.md`:
  the evening's order; `web/CLAUDE.md`: the provenance rule names the row's Kaynaklar.
- **Peers.** swing-trade-15 asked me to wait for its final run after my first edits had already
  landed (about 16:54); I reverted them at 16:55:20, before its web-build and web-test, and it
  reran `make check` for a clean record. swing-trade-fa's new `select.tsx` and
  `@radix-ui/react-select` were in the tree for my runs; it held its edits until my web runs
  ended.
- **The gate over the chart.** The owner then asked for the market gate above the chart, with no
  separate cards: `MarketGate`, `Funnel` and `Candidates` are one `Joined`, gate first, and the
  `sonuc` anchor moved from Aşamalar to Piyasa kapısı, so the menu's Results opens the card at
  its top; the test checks the card's three sections in order and the gate on screen after
  Results. Red first: 1 section for 3; the gate at −198 px (desktop) and −314 px (mobile).
- **Centring tried, reverted.** The owner asked for the gate's verdict centred, then, on seeing
  it, for it left as it was: no centring is left in `views.tsx` or the test.
- **Measured before writing code.** The engine's cutoff session is the last one closed at
  `as_of` (`funnel.py:369`): this evening's 19:33Z cutoff fell before the 20:00Z close, so its
  watched session 2026-10-16 was already open, which the removed block showed only in raw form.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `160 files already formatted`, mypy 99 files, Prettier clean |
| `make UV=.tools/bootstrap/bin/uv web-build` | 0 | `built` |
| `make UV=.tools/bootstrap/bin/uv web-test` | 0 | 38 passed |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | 1255 passed, 114 skipped |
| `uv lock --check --offline` | 0 | no output |
| `git diff --check` | 0 | no output |
| `npx playwright test -g "newest evening shows its market gate\|Results and Stocks"` (from `web/`), the one card, before the code | 1 | first two attempts: `Port 15173 is already in use` (peers' runs); then 2 failed (`toHaveCount` 1 for 3), 2 passed |
| `npx playwright test -g "Results and Stocks"`, the gate on screen, before the code | 1 | 2 failed: −198 and −314 for `>= 0` |
| `make UV=.tools/bootstrap/bin/uv check`, after the code | 2 | Prettier: my `for` line, then only swing-trade-fa's in-progress screenshot line in `evenings.spec.ts` |
| `make UV=.tools/bootstrap/bin/uv check`; `… web-build`; `… web-test`; `uv lock --check --offline`; `git diff --check`, the one card | 0; 0; 0; 0; 0 | `162 files already formatted`, Prettier clean; `built`; 40 passed; no output; no output |
| `npx playwright test -g "past evenings list every set"`, the verdict centred, before the code | 1 | 2 failed: `text-align` `start` for `center` |
| `… web-test`, the verdict centred | 2 | 17 failed, 23 passed: all `[mobile]`, the cut check (`screen.ts:81`) on the rules panel and the Piyasa kapısı card |
| `npx playwright test -g "the newest evening shows its market gate" --project=mobile`, the centring taken out | 1 | the same five cut boxes: swing-trade-fa's `html { font-size: 112.5% }` and navbar edits, not the centring |
| Final tree, the centring reverted on the owner's ask: `… check`; `… web-build`; `… web-test`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 2; 0; 0; 0 | `162 files already formatted`, Prettier clean; `built`; 17 failed (all `[mobile]`, the cut check as above), 23 passed; 1255 passed, 114 skipped; no output; no output |

## Not done

- **A red run before the removal**: the test and the removal landed together, after the peer's
  run, so no run saw those assertions fail (the gate's move had its red run).
- **Readable times** (Istanbul and New York instead of raw ISO): proposed, not chosen; the
  owner asked for removal instead.
- **The history cards' İzlenecek seans and Günlük kesim**: not part of the ask.
- **`make web-test` green**: 17 mobile tests fail the cut check since swing-trade-fa's
  `font-size: 112.5%` and navbar edits (`web/src/styles.css`, `web/src/App.tsx`); that session
  ended before my report reached it, and the fix is not mine to choose.
- **Commit and push**: on the owner's ask, with the other uncommitted changes in the same files.
- `make web-check` alone and `make compose-check`: `make check` runs the first; no Compose
  file changed.
