# 2026-09-09: Claude Code setup audit, issue #9 and the work order

## Work

- Audited the repository's Claude Code setup for the development phase on
  Claude Code 2.1.266: root and directory `CLAUDE.md` files,
  `.claude/settings.json`, `.claude/skills/work-issue/SKILL.md`, the absent
  `.claude/agents/`, hooks, plugins (`claude plugin list`, the plugin caches
  under `~/.claude/plugins/`), MCP servers (`claude mcp list`, `~/.claude.json`,
  no `.mcp.json`), headless usage (repo-wide grep, `.git/hooks`, no pre-commit
  configuration), cloud routines (the routines API returns an empty list),
  `.github/workflows/ci.yml`, GitHub branch protection (none) and the last six
  CI runs (all green). Measured before writing: `uv` is not on `PATH` on this
  machine (`command -v uv` exit 1); `.tools/bootstrap/bin/uv --version` is
  0.12.10, so the Makefile override `UV=.tools/bootstrap/bin/uv` was used
  below. Nothing in the audit changed a source, test, migration or web file.
- Findings and proposals (P1 settings hygiene, P2 user-scope cleanup, P3
  read-only reviewer subagent, P4 commit-gate hook, P5 `CLAUDE.md` swaps, plus
  a not-recommended list) were written as GitHub issue
  [#9](https://github.com/onurqnel/swing-trade/issues/9) in the shape of
  #1–#8 on the owner's instruction (`gh issue create --body-file`), then pinned
  (`gh issue pin 9`) so it precedes #1. No proposal was applied; P3 and P4 are
  marked as ADR triggers and wait for the owner's decision in the issue.
- On the owner's instruction, the work order now names #9 first: root
  `CLAUDE.md` line 9, `README.md` line 10, `docs/worklog.md` line 8, the
  introduction of `docs/architecture-decisions.md`, the conventions sentence,
  the 06 description and a first row in the per-issue table of
  `docs/design/README.md`, and the "Read this for" sentence plus a first row in
  the work-order table of `docs/design/06-mvp-scope.md`. The many "#1–#8"
  phrases in the design files that describe MVP implementation scope ("no
  provider is called in #1–#8") stay as written; #9 changes no source file.
  Size caps hold: `CLAUDE.md` 145 lines, `README.md` 120 lines,
  `06-mvp-scope.md` 225 lines / 13,811 characters, design `README.md` 66 lines.
- No new ADR section: adding #9 to the work order is neither a decision the
  design leaves open, a changed fixed decision, nor a Deferred-list change.

## Verification (with exit codes)

Exit codes were read directly after each command (no pipes; zsh has no
`PIPESTATUS`). Override recorded with the command.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` | 0 | Ruff, format check, strict mypy, `check_scaffold.py`, tsc, Oxlint, Prettier |
| `make UV=.tools/bootstrap/bin/uv test` | 0 | `111 passed in 0.12s` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |
| Turkish-letter grep over the six edited files | 1 | no match |
| Relative-link check over the six edited files (Python, 88 links) | 1 | 2 flagged: the `(Z|+hh:mm|-hh:mm)` ISO 8601 notation in `README.md:53` and `architecture-decisions.md:248`, present at `HEAD` and outside the diff; not links |
| `gh issue create --repo onurqnel/swing-trade --body-file …` | 0 | issue #9 |
| `gh issue pin 9 --repo onurqnel/swing-trade` | 0 | pinned |
| `gh issue view 9 --json number,state,isPinned` | 0 | `state=OPEN pinned=true` |
| `gh run list --repo onurqnel/swing-trade --limit 6` | 0 | six `completed success` runs, latest 34415660585 |

Not run: `make web-build`, `make web-test`, `make compose-check`. No web or
Compose file changed.

## Not done

- None of P1–P5 is applied; the owner decides in #9. P2 concerns the owner's
  `~/.claude/settings.json`, outside the repository.
- Local pytest collection was not re-run before the edits; the audit relied on
  the 2026-09-09 worklog and CI run 34415660585, then `make test` above.
- The audit's inference that the `Read(.env)` deny rule also blocks a Bash
  `cat .env` rests on one denied compound command in the session; not measured
  in isolation.
- No commit and no push; the owner has not asked.
