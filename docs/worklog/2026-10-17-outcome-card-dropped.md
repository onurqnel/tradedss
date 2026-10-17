# 2026-10-17: The outcome card dropped, the candidates in the funnel's card, the closed market gate in red

## Work

- **Trigger.** The owner asked to drop the evening's "Sonuç + Adaylar" card entirely (on an
  empty evening: "Geçerli boş sonuç: aday yok", its sentence, "Bu akşam izleme listesinde aday
  yok."), the remaining candidates shown in the chart's card. Then, in turn: "Kaldı" to read
  "Elenen", in the chart only, the table keeping "Kaldı"; the step list and the context line
  under the sankey removed, "Geçen Hisse Olmadı" in red when no stock passed, centred and larger;
  the closed gate's verdict in red; the reason's English sentence replaced by a green or red VIX
  sentence.
- **`web/src/views.tsx`, card.** The outcome section is gone from the evening view: its kind,
  sentence and notices. `Funnel` (sankey and the report-v2/v3 stage list) renders bare and
  joins `Candidates` in one card. `Candidates` renders nothing for no candidate. The `sonuc`
  anchor moved to Aşamalar, so the menu's Results opens that card. The history keeps each
  evening's outcome.
- **The sankey.** Its fail nodes read "Elenen"; `statusLabels.fail` stays "Kaldı" (table, row
  page, the report-v2/v3 stage list). The step list and the context line are no text on screen.
  The chart's `aria-hidden` box sits in a `<figure>` whose `aria-label` holds them, so a screen
  reader keeps the counts. An `sr-only` list would fail the screen check's cut rule, and
  `role="img"` fails Oxlint's `prefer-tag-over-role` and doubles the SVG's own img role. When
  the last step's served `passed` is 0, a centred `text-2xl` "Geçen Hisse Olmadı" sits under the
  chart, `text-destructive` on a light red box.
- **Market gate.** The reason's label is `text-destructive` for the two closing reasons
  (`market_index_not_above_ema`, `market_volatility_not_below_max`, `funnel.py:1129`), and the
  reason's report sentence is gone; `web/CLAUDE.md`'s rule names that exception. A VIX
  sentence cannot follow from the report: `market_verdict` returns one reason, index first, so
  with the index closing the gate no served field holds the VIX leg's verdict, and the page may
  not compare 15.50 with 17. The owner chose an issue, drafted in
  `~/.claude/plans/market-legs/issue-draft.md` (not filed), the sentence "VIX koşulu tutuyor /
  tutmuyor". A value in the legs' table wraps anywhere: in Geist Mono (swing-trade-3d's font)
  the table needed 344 px of a phone's 343.
- **Test first.** `web/tests/evenings.spec.ts`, each round red, then green:
  - no Sonuç region; Aşamalar and Adaylar in one card (sankey and report-v3); no Adaylar region
    on the market-closed and data-shortage evenings; Results opens Aşamalar;
  - "Elenen" only in the sankey's labels and its figure name;
  - no list and no "Bağlam" text in Aşamalar, the figure's name with every served count;
  - "Geçen Hisse Olmadı" shown on the two empty evenings, absent on the newest, in the Kaldı
    badge's computed colour, centred, larger than the body text;
  - the closed gate's verdict in that colour, an open gate's not; no "The market index"
    sentence in Piyasa kapısı.
- **Peers.** swing-trade-66 had left before any edit. swing-trade-3d (`rules.tsx`, then Geist
  Mono) joined mid-session. We split the files by message and took turns on Playwright's ports
  (my first rerun failed on 18001 in use). Its new `tests/font.spec.ts` fails in my last two
  full runs, before its font install. It measured the 1 px overflow and removed the Stocks
  link's `underline` in `views.tsx` on the owner's ask. swing-trade-1d started after it left.
- **Records.** `docs/current-decisions.md`: the joined-card sentence replaced, the Results
  target, the sankey's figure, red line and "Elenen"; `docs/development.md`: the evening's
  order, the market-closed and thirteenth scenarios.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv web-test`, the card dropped and "Elenen" everywhere, before the code | 2 | 12 failed, 24 passed |
| `make UV=.tools/bootstrap/bin/uv web-check`; `… web-test` | 0; 0 | clean; 36 passed |
| `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `… web-build`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0 | `All checks passed!`, `160 files already formatted`, mypy 99 files, Prettier clean; 1255 passed, 114 skipped; `built`; `Resolved 34 packages`; no output |
| `… web-test`, "Kaldı" back in the table, before the code | 2 | first attempt: `18001 is already used` (swing-trade-3d's run); rerun: 10 failed |
| `… web-test`, no step texts, the figure and the red line, before the code | 2 | 6 failed: the list count (line 88) and the figure name (lines 430, 480) |
| `… web-check` with `role="img"` | 2 | `jsx-a11y(prefer-tag-over-role)`; `web-test` 6 failed, strict mode: the div and the SVG both `img` |
| `… web-check`; `… web-test` with the figure | 0; 2 | clean; 36 passed, 2 failed: swing-trade-3d's `font.spec.ts` |
| `npx playwright test -g "past evenings"` (from `web/`), the larger "Geçen Hisse Olmadı", before the code | 1 | 2 failed: element not found |
| `… web-check`; `… web-test` | 0; 2 | clean; 36 passed, 2 failed: `font.spec.ts` as above |
| `… check`; `… LOAD_ENV=: test`; `… web-build`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0 | `All checks passed!`, `160 files already formatted`, mypy 99 files, Prettier clean; 1255 passed, 114 skipped; `built`; `Resolved 34 packages`; no output |
| `npx playwright test -g "newest evening shows\|past evenings"`, the red verdict, before the code | 1 | 2 failed at line 466 (colour), 2 passed |
| `… web-check`; `… web-test` | 0; 2 | clean; 37 passed, 1 failed: mobile cut check in Piyasa kapısı (`screen.ts:81`), after the Geist Mono install |
| `npx playwright test -g "past evenings"`, no reason sentence, before the code | 1 | 2 failed at line 432 |
| `… web-check`; `… web-test` with `wrap-anywhere` | 0; 0 | clean; 38 passed |
| Final tree, with swing-trade-fa's pagination move: `… check`; `… LOAD_ENV=: test`; `… web-build`; `… web-test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0 | Prettier clean; 1255 passed, 114 skipped; `built`; 38 passed; `Resolved 34 packages`; no output |
| `… check` again (the first ended at 16:54:30, when swing-trade-1d's edit of 16:54 to 16:55:20 may have been in the tree) | 0 | `All checks passed!`, `160 files already formatted`, mypy 99 files, Prettier clean |

## Not done

- **Outcome notices on screen**: the data shortage's notice and a replay's notice no longer
  show anywhere; the sankey's Bilinmiyor node carries the shortage. The owner asked for the
  card gone entirely.
- **The VIX sentence**: waits for the per-leg verdicts; the issue draft is the owner's to file.
- **Counts on a phone**: the sankey draws no labels below Tailwind's `sm`, so a phone now shows
  the flows without a number. The owner asked for the step texts removed.
- **`font.spec.ts` green**: swing-trade-3d's file and its install.
- **Commit and push**: on the owner's ask, with the other uncommitted changes in the same files.
- `make compose-check`: no Compose file changed.
