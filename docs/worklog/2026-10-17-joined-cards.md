# 2026-10-17: The evening's sections joined in pairs, without headings

## Work

- **Trigger.** The owner asked for "Akşam bilgisi" and "Piyasa kapısı" in one block, and
  "Sonuç" and "Adaylar" in another.
- **`web/src/views.tsx`.** `Section` gained a bare form, a `section` without a card of its own,
  and `Joined` is one card holding bare sections with a line between them. The evening view
  now reads: the evening's information with the market gate, the outcome with the candidates,
  then the stage counts, the instrument table and the report notes. `MarketGate` and
  `Candidates` render bare, since the evening view is their only caller. Each section keeps its
  heading and its region, so the scenarios that find a region by name are unchanged.
- **Test first.** The newest-evening scenario asserts that the card holding each pair's
  first region also holds the second. Red on both projects at line 55, then green.
- **Peers.** swing-trade-51 (glass, border beam, a hover colour) and swing-trade-fd (issue
  #54) worked in the same checkout. Both held their `web/src` edits and browser runs during
  this one. #54 will later replace the `Funnel` card.
- **No headings, on the owner's next asks.** First "Piyasa kapısı", then all of them: `Section`
  gained `untitled` (no `CardHeader`, its title as `aria-label`), set on the evening view's seven
  sections (Akşam bilgisi, Piyasa kapısı twice, Sonuç, Adaylar, Aşamalar, Stocks), so every
  region lookup holds; the row and history views keep theirs. The setup stage's label reads
  "Kurulum & Piyasa" (the owner typed "Kurulum & ]Piyasa", read as a stray key). The scenario
  expects no level-2 heading on the evening and the new label in six places. The red run
  before the code did not run (port 18001 held by swing-trade-fd's run from its worktree), so
  two mutants stand in: the Stocks section titled again fails at line 58 (one heading), the
  old label at line 74, on both projects; both files restored byte for byte (`cmp`).
- **Records.** `docs/development.md`: the evening view's order and its untitled sections, and
  swing-trade-51's menu names and thirteenth scenario on its ask; `docs/current-decisions.md`:
  one dated sentence after the table and pager, then the headings and the label.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `npx playwright test -g "newest evening shows"` (from `web/`) before the change | 1 | 2 failed at line 55 (the pair in separate cards) |
| `make web-check` with the change, before typing the pairs | 2 | `tsc`: `string \| undefined` at lines 53 and 54 |
| `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 24 passed |
| Without headings: `npx playwright test -g "newest evening shows\|candidate's detail"` before the code | 1 | not run: `127.0.0.1:18001` already in use (swing-trade-fd's run in its worktree) |
| Without headings: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`; 26 passed (swing-trade-51's thirteenth scenario included) |
| Mutants on `-g "newest evening shows"`: the Stocks section titled; the old setup label | 1; 1 | 2 failed at line 58 (`Expected: 0`, `Received: 1`); 2 failed at line 74 |
| Final tree: `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 0; 0; 1 | `All checks passed!`, `153 files already formatted`, mypy 98 files, Prettier clean; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output; no output |
| `make UV=.tools/bootstrap/bin/uv check`; `… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 0; 0; 1 | `All checks passed!`, `152 files already formatted`, mypy 98 files, Prettier clean; `1249 passed, 114 skipped`; `Resolved 34 packages`; no output; no output |

## Not done

- **Side by side on a wide screen**: the pairs are stacked inside each card; the owner asked
  for one block, not for columns.
- **Commit and push**: on the owner's ask, with the other uncommitted changes in the same files.
- `make compose-check`: no Compose file.
