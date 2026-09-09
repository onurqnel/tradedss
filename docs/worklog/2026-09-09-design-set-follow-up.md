# 2026-09-09: Design-set follow-up, issue bodies and commits

## Work

- Design-set corrections from the two reviews. `03-funnel-and-reclaim.md`:
  the Turkish per-stage effort labels are back in the table's last column
  (1 medium, 2 low–medium, 3 medium, 5 medium, 6 medium–high; stage 4 keeps
  "computation low, interpretation risk high") and the clarification that
  said they were dropped is removed. `05-technology-and-risks.md`: the
  Application alternative restores the Turkish condition ("only if team skill
  requires it AND equivalent independent numeric reference checks can be
  built; TypeScript is not the engine language (ADR)"); the Historical-files
  row now states the design's recommendation (compressed raw responses +
  Parquet, DuckDB for research) and that the MVP starts with the local raw
  archive plus PostgreSQL and defers it, with the swap declared in the
  clarifications; the reference to "the dropped section 6 table" in the
  Alpaca note is gone. The Timeline row already carried no week numbers, so
  it is unchanged. `06-mvp-scope.md`: the first open decision loses the
  cost-table commentary ("cost estimate stays in git history", "team-priced
  data is not bought before…") and keeps the licence decision, its default,
  the Massive terms citation; the
  acceptance paragraph is one sentence linking the root `CLAUDE.md` rule; the
  clarification now says the check list lives there. `README.md` (design
  index): row 8 reads "Agent operations plan (294–437)" and the
  independent-evidence rule points at the root `CLAUDE.md`. No `E`/`L`
  placeholders and no "section 7" phrase in the ADR remained to remove.
- Character budget: `05` sat two characters under the cap, so the additions
  were paid for by shortening the Data-budget State cell, the Timeline
  assumption, the Alpaca clarification, the "GB" clarification and the
  secretless-runner clause of risk 4, none of which lost a number, a citation
  or a marker. Sizes after the edits: 03 = 244 lines / 14,977 chars,
  05 = 163 / 14,988, 06 = 224 / 13,454; every design file at most 250 lines
  and under 15,000 characters.
- Owner decisions (asked and answered in this session):
  - Stage count: the design files keep six stages; #3 is corrected to
    "stages 1–5 of the six-stage funnel". Recorded as the dated bullet
    "Stage count (2026-09-09)" in the ADR section "English design set", in
    the 06 clarification and in 06's work-order title for #3.
  - Issue bodies #1–#8 rewritten with `gh issue edit --body-file` after the
    per-issue diff was printed: the read list now names `README.md`,
    `CLAUDE.md`, the per-issue table in `docs/design/README.md` and the
    directory `CLAUDE.md` files; "`swingtrade-system-design.md` section 9"
    and every `§N` became the mapped design file (§1→01, §2→02, §3→03,
    §4→04, §5→05, §8.7→`tests/reference/README.md`, §9→06); `AGENTS.md`
    became `CLAUDE.md`; `.codex/config.toml` became `.claude/settings.json`
    with the parsed-file list corrected; "GitHub Actions and Codex Cloud"
    became "GitHub Actions beyond the minimum CI and hosted agent
    automation"; "`devplan.md` for scope/status" was dropped from the
    docs-update bullets (status lives in the ADR and worklog, the ordering in
    06's work-order table), and #8's gap paragraphs point at 06's target
    layout instead of `devplan.md`. #3's title is now "[MVP P0] Implement
    the daily Python funnel (stages 1–5 of the six-stage funnel) and
    versioned setup". Existing comments were left alone; one new comment
    per issue records the 2026-09-09 working-tree state. Re-read after the
    edit: every body matches the local rewrite up to the final newline, zero
    stale tokens (`devplan`, `AGENTS`, `swingtrade-system-design`, `§`,
    `.codex`, `Codex`, `five-stage`), #1–#6 have two comments, #7–#8 one.
  - Commits: five topic commits (list below).
- The web build, browser suite and Compose check were run for the first time
  on this tree (results in the table). `make web-test` fails with
  `No tests found` because `web/tests/` does not exist (#8); that is the
  measured state, not a pass.
- Commits, rebuilt once after the first four-commit version: the owner asked
  for the rename split and the by-content split of the mixed files, so the
  local history was reset to `1b8f99e` and rebuilt as five commits, each
  with the Claude Fable 5.1 co-author line. Nothing had been pushed.
  1. `e4e494f` worklog split, the ADR and the five READMEs translated. Their
     intermediate versions reference the Turkish document by section number
     and describe the Codex tooling that exists at this commit (a translation
     of the Turkish "Altyapi ve Codex" section, not new content); the
     worklog index links `devplan.md`.
  2. `ffa5005` `swingtrade-system-design.md` removed and `docs/design/` added
     together; the ADR, the worklog index and the four READMEs switch to the
     design-file links; ADR "English design set" section.
  3. `34c7e80` pure renames `AGENTS.md` to `CLAUDE.md`, six files, content
     unchanged, so `git log --follow` works for all of them.
  4. `642c68b` the rewritten `CLAUDE.md` contents, `.claude/`,
     `.codex/config.toml` removed, `.gitignore`, `.env.example`,
     `scripts/check_scaffold.py`, ADR "Claude Code replaces Codex" section.
  5. `README.md`, `devplan.md` removed, the two 2026-09-09 worklog entries
     and their index rows: the commit that contains this entry.
  Pushed to `origin/main` on the owner's instruction after the rebuild.
  Remaining cross-commit gap: the design files link the root `CLAUDE.md`
  and `CLAUDE.md` links the design files, so between commits 2 and 3 one
  direction dangles whichever comes first; no intermediate design-file
  version was invented to hide that.
- `06-mvp-scope.md`: the "fees are Unverified / no team-use price" sentence
  is removed from the first open decision by the owner's decision; the
  licence decision, its default and the Massive citation remain.

## Verification (with exit codes)

`uv` and `npm` are not on `PATH`; every `make` line below ran as
`make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' <target>`.

| Command | Exit | Result |
|---|---|---|
| `make UV=… NPM=… web-build` | 0 | `tsc --noEmit && vite build`: 1824 modules, `✓ built in 274ms` |
| `make UV=… NPM=… web-test` | 2 | uvicorn started on 127.0.0.1:18001, then `Error: No tests found`; `web/tests/` absent (#8) |
| `make compose-check` | 0 | `docker compose --env-file .env.example config --quiet` (Compose 5.5.1 plugin) |
| `make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check` | 0 | same command with the local binary |
| `make UV=… NPM=… install` | 0 | `Checked 32 packages`; `npm ci` added 36 packages |
| `make UV=… NPM=… check` | 0 | Ruff `All checks passed!`, mypy `Success: no issues found in 21 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, and 1 JSON schema(s)`, web checks |
| `make UV=… test` | 0 | `111 passed in 0.11s` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors; untracked `docs/design/`, `docs/worklog/`, `.claude/` also grep-clean of trailing spaces |
| `wc -lm docs/design/*.md` | 0 | 03 = 244/14,977, 05 = 163/14,988, 06 = 224/13,454, others unchanged; all at most 250 lines and under 15,000 chars |
| Turkish-letter grep (the seven letters absent from English, both cases) over `docs/design/`, `CLAUDE.md`, `README.md`, the ADR, the worklog index and the 2026-09-09 entries | 1 (no match) | 0 hits |
| Relative-link check over every tracked and untracked `*.md` (scratchpad script, not committed; skips code notation such as `(Z\|+hh:mm\|-hh:mm)`) | 0 | 160 relative links, 0 missing, run again after this entry |
| `gh issue edit` ×8, `gh issue comment` ×8 | 0 each | bodies re-read and compared; #3 title confirmed |
| `git push origin main` (`1b8f99e..4f8a26d`, five commits) | 0 | fast-forward |
| GitHub Actions run 34414385337 for `4f8a26d` (`gh run watch --exit-status`) | 0 | job `make check` success: Install dependencies, Check, Test all success; pytest `111 passed in 0.15s` |
| Relative-link check at each rebuilt commit (temporary worktrees) | 0 / 1 / 1 / 1 | `e4e494f`: 39 links, 0 missing; `ffa5005`: 6 links from `docs/design/` to the root `CLAUDE.md`, which arrives at `34c7e80`; `34c7e80` and `642c68b`: the Turkish `README.md` and `devplan.md` still link the removed `swingtrade-system-design.md`, closed by the final commit; the final tree has 0 missing |

## Not done

- The CI run for the commit that records this push (the one after
  `4f8a26d`) is unrecorded, as with every worklog-only commit.
- The `make web-test` failure is #8's work; nothing was added under
  `web/tests/`.
