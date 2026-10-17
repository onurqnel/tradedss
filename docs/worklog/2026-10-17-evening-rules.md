# 2026-10-17: The evening pipeline and its rules panels at the top of the evening views

## Work

- **Trigger.** The owner's brief: the evening pipeline diagram as the first component, a
  closed rules panel per step under it, the text of steps 1–5 supplied, the setup and design
  07 checked first and C1–C4 asked. Mid-task the owner removed the next session's row (steps
  7, 8 and İnsan), the legend and the setup line ("bu parçayı çıkartalım").
- **Source check, listed to the owner.** Every number matched `setups/leader_reclaim_v1.json`
  and design 07 (03 where 07 defers). The rules differed in seven places: the VIX 16:15 time,
  Unverified in 07; ties by `instrument_id`, not the ticker; no definitions section for ADR%20
  and ATR%20; "para girişi" where 07 says "never as money flow"; the 60 s, 03's completion
  wait, while the setup expires at the next session's close; `base_reclaim_v1` called an
  earlier version; the market gate drawn before the leader step, #54 after it. The 300 million
  line matched.
- **Owner's answers.** C1 static text pinned to the definition hash; C2 "on top of UI right
  below navbar", read as the evening views (`#/`, `#/evening/<id>`), not History or a row's
  page; C3 the sources' wording, the step order kept; C4 steps 1–5 only.
- **Measured before writing code.** Chromium 153.0.8010.12 through the Playwright library, a
  bare page at 375 px: a closed `<details>`' content is not visible, not in `innerText` (only
  in `textContent`) and has no rows in the accessibility tree; `<details>` is a group named by
  its summary and `<summary>` no button; Enter opens a focused summary, Space toggles it.
- **Test first.** `web/tests/rules.spec.ts`: the pipeline first in `<main>`, its cards in
  order, the context card dashed, the setup's hash pinned, on a past evening too and on no
  other view; every panel closed on load, opened by a click, Enter or Space, its row ids in
  order; the screen check with every panel open. Red on both projects (4 failed, lines 34 and
  92), then green; after the owner's removal red again (2 failed at line 37, nine cards), then
  green.
- **`web/src/rules.tsx`.** Six step cards in an `<ol>`, the "›" in its own subgrid track from
  `lg` up so no card reaches past its box, two or three a row below; five native `<details>`
  panels with real tables (`th scope="col"`, a row header per row), `**word**` marking
  "elenir" and "geçmez" red and "bilinmiyor" amber; no heading, no new package. `data-rules`
  holds the setup and its definition hash off screen. `App.tsx` renders it first in `<main>`
  on the evening routes.
- **Screen check (`web/tests/screen.ts`).** Each digit word of `[data-rules]` is excused once,
  beside the page-size options, both read with the page's text in one `evaluate`. With two
  reads the full suite failed once on desktop in "no evening set yet": its History step waits
  for a text both views show, so the view changed between the reads. With one read that
  scenario passed 20 of 20 (`--repeat-each=10`).
- **The chevron.** It first turned with a transition; mid-turn its box grew past the summary
  and the cut check failed on desktop. It now flips without animation.
- **Mutants** on the final code, one string each, desktop project, restored byte for byte
  (`cmp`): the exemption removed (2 failed at `screen.ts:113`); the hash's last character
  changed (1 failed, `rules.spec.ts:76`); a "VIX 17" outside the rules (2 failed at
  `screen.ts:113`, the excuse holding once); step 5 dashed in place of step 4
  (`rules.spec.ts:58`); every panel open on load (`rules.spec.ts:115`). The same five failed
  the nine-card version.
- **Records and peers.** Current decisions (Web app): the two exceptions, the evening view's
  top, a new sentence; `web/CLAUDE.md`'s digit rule; the `labels.ts` header; one comment in
  `evenings.spec.ts`; `docs/development.md` (the scenarios, the exceptions, 36 passed); the
  per-area row. swing-trade-09 (the market gate) and swing-trade-8c (the row click) worked in
  this checkout; swing-trade-fd fast-forwarded it to `3840ad7` (#54) mid-task while my two
  files waited outside the tree.

## Verification (with exit codes)

Every `make` with `UV=.tools/bootstrap/bin/uv`.

| Command | Exit | Result |
|---|---|---|
| `playwright test tests/rules.spec.ts` (from `web/`) before the code | 1 | 4 failed: lines 34 and 92, both projects |
| `make web-check` on the first draft | 2 | Oxlint `react(jsx-key)` on the three pills |
| `tests/rules.spec.ts` with the code | 1 | 3 passed; the cut check failed on desktop (the turning chevron) |
| the same without the chevron's transition, `--repeat-each=5` | 0 | 20 passed |
| `make web-test` with two reads in `screen.ts` | 2 | 35 passed; "no evening set yet" failed on desktop (`screen.ts:106`) |
| `-g "no evening set yet" --repeat-each=10` with one read | 0 | 20 passed |
| five mutants on the nine-card version | 1 each | 2, 1, 2, 1 and 1 failed; restored, `cmp` clean |
| `tests/rules.spec.ts` after the owner's removal, before the change | 1 | 2 failed at line 37 (nine cards), 2 passed |
| the same after the change, `--repeat-each=3` | 0 | 12 passed |
| five mutants on the final version | 1 each | 2, 1, 2, 1 and 1 failed; restored, `cmp` clean |
| `make web-check` | 0 | tsc, Oxlint and Prettier clean |
| `make web-build` | 0 | `built` |
| `make web-test` | 0 | 36 passed |
| `make check` | 0 | `All checks passed!`, `159 files already formatted`, mypy 99 files |
| `make LOAD_ENV=: test` | 0 | 1255 passed, 114 skipped |
| `uv lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0 | `Resolved 34 packages` |
| `git diff --check`; trailing spaces in the three new files (`grep`) | 0; 1 | no output; none found |

## Not done

- **Commit and push**: on the owner's ask; the tree also holds the other sessions'
  uncommitted work of 2026-10-17.
- **A panel for step 6**: its text was not in the part of the source the owner supplied (C4).
- **History and a row's page**: no pipeline, my reading of "on top of UI"; one condition in
  `App.tsx` if the owner wants it on every view.
- **Points reported, left as they were**: ranking before the trend check is a design-07
  Assumption (item 5); the context panel's grey box leaves out base length (F13) and lists
  the 15-minute chart, which 07 holds as L-TF15; "ADIM n" is not the engine's stage n.
- **A past evening of another setup** (`base_reclaim_v1`, a later version) shows the same
  `leader_reclaim` v1 rules; its own setup reads in the evening's facts.
- **"no evening set yet"**: its History step still waits for a text both views show; the one
  read makes the screen check consistent, not the step stricter.
- **The owner's real sets in a browser**: not opened from this session.
- `make compose-check`: no Compose change.
