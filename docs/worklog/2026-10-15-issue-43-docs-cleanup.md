# 2026-10-15: Issue #43: the ADR, the worklog entries and the reviews leave the tree

## Work

- **Owner round** (2026-10-15): D1 the filing rows committed alone (`ed73a97`), the annotated tag
  `docs-archive-2026-10` on it, local; D2 the number check reads every docstring of the files an
  old README block named and only their new rows; D3 a former link goes to the current-decisions
  section holding the decision, a tag URL only for evidence; D4 one-off checks, red then green.
- **Measured before writing** (`ed73a97`): 162 Markdown files, 328,543 words; the view 450 lines,
  34,987 characters (`wc -m`; 35,020 bytes); `ast.get_docstring` covers module, class and method
  docstrings; `'*/CLAUDE.md'` reaches six files; ruff 0.16.6 formats Markdown; provenance reads
  only `git rev-parse --verify HEAD`, which a tag never moves.
- **Removed** with `git rm` (staged): the ADR, the four reviews and all 127 entries;
  `docs/worklog.md` keeps one pointer line.
- **`docs/current-decisions.md`** is the record: its header, the dated Docs line (500 lines, 40,000
  characters), both contracts with every parameter, 38 links to the tagged ADR, no Pending legend.
- **Rules and links** in root `CLAUDE.md` (tag sentence, O2, O4), the skill, two directory
  `CLAUDE.md`, `README.md`, the `setups/` and `migrations/` READMEs, `development.md`, design 01–07
  and the meeting file; the index's Decisions column and text row; design 02's corporate actions.
- **`tests/reference/README.md`**: one row per file plus the priority table, 745 → 99 lines.
- **Review** (step 5): Spec found nothing missing; Standards found three contract words lost (NaN
  refused, `TimePolicyError`, "independent"), restored, and six wording points, fixed.
- **Second round** (2026-10-15): the view's cap raised to 43,000 characters for the 2,665 the 38
  tag URLs took; the "last two entries" rule and the three design-index sentences kept.

## Verification (with exit codes)

| Command (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`, `UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the thread count measured inline + 1,000) | Exit | Result |
|---|---|---|
| `criteria.py` on `ed73a97`; after the change; `numcheck.py` on a copy without `0.0045` | 1; 0; 1 | 1–4, 7 and 8 fail, 5 and 6 pass; all eight pass, criterion 4 at 346 tokens, 0 missing; 1 missing |
| `linkcheck.py` (5); `wc -lm`, `wc -w` (6) | 0; 0 | 259 relative links, 0 unresolved, 0 anchors unresolved; the view 474 lines, 39,868 characters; 38,944 words in 31 files; design index 12,111 characters |
| after the review: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `120 files already formatted`, mypy, 7 payloads, prettier; `1118 passed, 113 skipped`; `Resolved 34 packages`; no output |
| after this entry's last edit: `criteria.py`; `make … check`; `git diff --check` | 0; 0; 0 | all eight pass; as above with `121 files`; no output |
| after the owner's commits `ed73a97`, `09920d0`, push and close: `git ls-remote origin`; CI for `09920d0`; `criteria.py` on it; `gh issue view 43`; M2-19 row | 0; 0; 0; 0 | `main` `09920d0`, tag on `ed73a97`; 38822754238 `success`; all eight pass; `CLOSED` `COMPLETED`, issuecomment-6204617097; `closed` |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`, `web-build`, `web-test`, `compose-check`**: no code,
  database, web app or Compose change.
- **Design 07** has 255 lines against the 250 cap (M2-20). No `ponytail:` marker added.
