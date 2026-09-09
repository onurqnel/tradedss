# 2026-09-09: LLM watchlist-grade decision

## Work

- Owner question of 2026-09-08 to the owner's mentor: how much authority the
  LLM gets once the code-computed watchlist exists, with three roles in
  rising risk order (a per-stock rationale note; a flag on stocks with
  negative claims; the LLM as one of the ranking criteria). Mentor's answer
  of 2026-09-09: the final decision stays human for now; the system should
  rank and grade for the humans, who decide. The owner read the answer in
  this session (asked and answered) as a separate LLM grade column, not as a
  ranking input, and chose the deliverable: a dated ADR section plus matching
  design-doc edits, no reply drafted, no code, no commit.
- Repo survey before editing: the zero-weight rule lives once, undated, in
  the ADR "Fixed by the design" bullet and is echoed in 01, 04 and every
  `CLAUDE.md`; the three roles and the mentor exchange appeared nowhere in
  the tree or in git history; the design already stores LLM output as
  auditable proposal data on `extraction_run`, replays it from storage, and
  opens a ranking weight only through a versioned rule after measurement.
  So the fixed decision is unchanged and the new section takes the decision
  the design left open (first ADR trigger) and adds a Deferred item (third).
- `docs/architecture-decisions.md`: new section "LLM watchlist grade
  (2026-09-09)" with the decision, the origin (paraphrased, the mentor
  unnamed), the six inherited rules (input at `as_of`, the five
  prompt-injection controls and no tools, storage on an extraction run and
  replay from storage, missing shown as missing, rendered apart from the
  computed reasons with HTML escaping, weight only after time-ordered
  measurement as a separate dated decision), a **Decision needed** for the
  grade scale and fields, and the post-MVP status. One sentence appended to
  the fixed bullet; one Deferred bullet added.
- `docs/design/01-architecture.md`: grade paragraph under "The 'why here'
  explanation and social content" with the ADR anchor; the Text extractor
  row names the grade; the data-flow diagram gains the node
  `G["Tool-free LLM grade of the watchlist (post-MVP)"]` with the edges
  `W --> G` and `G --> W`, so the grade never reaches `K`, and the paragraph
  under it now counts three information-carrying edges. The
  "Clarifications added in the English edition" list is untouched: it is the
  translation record, the ADR link is the decision record.
- `docs/design/04-source-ingestion.md`: the "drafts only" bullet and the
  zero-weight sentence of the source catalogue name the grade.
  `docs/design/02-data-model.md`: the `extraction_run`/`claim` row states
  the grade is a claim keyed by `watchlist_row` with scale and fields as a
  **Decision needed**; no new table. `docs/design/README.md`: the 01 row of
  the files table. Root `CLAUDE.md`: one sentence under "Architecture and
  scope" (145 lines, under 150).
- A `#1–#8` at the start of a line in the new ADR section tripped
  markdownlint MD018 (read as a heading); reworded to "in issues #1–#8".

## Verification (with exit codes)

`uv` is not on `PATH`; the `make` lines ran as
`make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' <target>`.
Exit codes were captured by file redirect (zsh, no `PIPESTATUS`).

| Command | Exit | Result |
|---|---|---|
| `make UV=… NPM=… check` | 0 | Ruff and mypy `Success: no issues found in 21 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, and 1 JSON schema(s)`, web `tsc`, oxlint and Prettier clean; static only, says nothing about the prose |
| `make UV=… test` | 0 | `111 passed in 0.09s`; no test touches these files, run because the protocol lists it |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |
| `wc -lm docs/design/*.md CLAUDE.md` | 0 | 01 = 214 lines / 13,813 chars, 02 = 158 / 13,109, 04 = 189 / 13,964, README = 65 / 5,231, `CLAUDE.md` = 145 / 8,305; 03, 05, 06 unchanged; every design file at most 250 lines and under 15,000 chars |
| Turkish-letter grep over the six touched `.md` files | 1 (no match) | 0 hits |
| Relative-link and anchor check (scratchpad script over tracked `*.md`, not committed; GitHub anchor rule) | 0 | 166 relative links, 0 missing; `#llm-watchlist-grade-2026-09-09` resolves from 01 |
| `grep -rn "watchlist grade" docs CLAUDE.md` | 0 | the design-file, index and `CLAUDE.md` mentions all cite "ADR 2026-09-09" or the anchor; the ADR carries the one dated section |

Not run: `make web-build`, `make web-test`, `make compose-check`. No web or
Compose file changed.

## Not done

- No reply to the mentor was drafted; the owner declined that deliverable in
  this session.
- No code, schema field, fixture, migration or issue body/comment mentions
  the grade. The grade scale and field set stay a **Decision needed** until
  a real extraction run exists.
- The ranking-weight question (the owner's third role) stays open behind the
  Deferred extraction-quality measurement; nothing here decides it.
- Committed and pushed to `origin/main` on the owner's instruction as one
  commit (the commit that contains this entry); its CI run is unrecorded, as
  with every commit that carries its own worklog entry.
