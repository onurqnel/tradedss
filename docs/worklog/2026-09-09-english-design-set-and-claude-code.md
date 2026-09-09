# 2026-09-09: English design set, Claude Code setup and README

## Work

- Replaced the Turkish design document with an English set of six files under
  `docs/design/` plus an index (`docs/design/README.md`). Every file fits one
  agent read (at most 250 lines and 15,000 characters), opens with its former
  section number and a "Read this for" line naming the issues that depend on
  it, links the ADR instead of restating `decimal-v1`, `utc-v1` and the minimum
  CI, and ends with a "Clarifications added in the English edition" section
  listing every precision the translation added. Cited sources keep their
  `accessed 2026-09-07` dates; Turkish `dd.mm.yyyy` dates and decimal commas
  became ISO dates and points. Mapping: status preamble + §1 → `01-architecture`;
  §2 → `02-data-model`; §3 → `03-funnel-and-reclaim`; §4 → `04-source-ingestion`;
  §5 + §7 → `05-technology-and-risks`; §9 + the open decisions → `06-mvp-scope`.
- Dropped, by the owner's decision: §6 (cost estimate; only the licence
  "Decision needed" items and the no-paid-service boundary moved to
  `06-mvp-scope.md`) and §8 (Codex operations plan; its durable agent rules
  moved to the root `CLAUDE.md`, the six priority numeric checks of §8.7 to
  `tests/reference/README.md`, the independent-evidence rule to
  `06-mvp-scope.md`). Also dropped: the day-by-day table, week estimates and the
  first-person framing. The Turkish original stays in git history
  (`git show 7f767f1:swingtrade-system-design.md`); the working-tree copy
  `docs/swingtrade-system-design.md` was deleted after the coverage check.
- Reviews: two read-only reviewers checked the result. The coverage critic
  walked all 545 Turkish lines against the English set and found no missing or
  altered number; its findings were applied: the TypeScript switching
  condition restored in the technology table, the inverted polarity of the
  historical-files row declared, the remaining week estimates removed, and
  the cost-table commentary that had leaked into the open decisions trimmed.
  The setup reviewer fetched the Claude Code permissions, settings and skills
  documentation: the `Bash(git diff *)` prefix form and the skill frontmatter
  are the documented syntax; `README.md` was trimmed to the 120-line cap; the
  `.env` deny rules now match at any depth; the last unlinked "section 7"
  reference in the ADR became a link. The bare per-stage effort ratings of
  the Turkish funnel table were dropped on the verifier's judgement and are
  declared in that file's clarifications.
- The method: a per-section audit of the Turkish document against the repo and
  the issue bodies (keep / condense / drop with an adversarial verifier per
  section; refuted drops were kept), then one writer per file group and the
  reviews recorded below. A binding Turkish → English glossary aligned the
  terms with the code and the issues (`consolidation`, `accumulation proxy`,
  `watchlist`, `closed bar`, `run manifest`, `information cutoff`, `session`).
- Recreated `README.md` in English (120 lines) from the Turkish version at
  `HEAD`: status table, commands with what each proves, ports, Playwright and
  Compose notes, tool overrides, layout. `devplan.md` was not recreated; its
  ordering table is the "Work order" table in `docs/design/06-mvp-scope.md`
  and GitHub issues #1–#8 remain the single work order.
- Claude Code only: every `AGENTS.md` became `CLAUDE.md` by `git mv` (root and
  the five directory files). The root file was rewritten in English (147
  lines, 148 after review) with every earlier rule kept in meaning plus the durable §8 rules and
  the working protocol. Added the committed `.claude/settings.json` (allow the
  repository's verification commands and read-only `git`/`gh` queries; deny
  reading `.env`, `.env.local`, `.envrc`, `secrets/`, `credentials/`, `*.pem`,
  `*.key`) and the project skill `.claude/skills/work-issue/SKILL.md`
  (`/work-issue N`: read order, measure first, test first with hand-computed
  values, verification with exit codes, worklog entry, Done / Not done report;
  `disable-model-invocation: true`). Removed `.codex/config.toml` (`git rm`);
  `.gitignore` now ignores `.claude/settings.local.json` and `.claude/*.local.*`
  instead of the `.codex` lines; `scripts/check_scaffold.py` parses
  `pyproject.toml`, `uv.lock` and `.claude/settings.json` and prints computed
  counts; `.env.example` no longer names a Codex token variable.
- Docs sync: `docs/architecture-decisions.md` now sources the English set,
  links the design files instead of "section N", carries the dated decisions
  "Claude Code replaces Codex (2026-09-09)" and "English design set
  (2026-09-09)", and lists §7's post-MVP requirements (observability, cost
  guards, backup/restore, leased job locks, the human-review queue, the
  gap-risk field, extraction-quality measurement) under Deferred.
  `docs/worklog.md` links `README.md` and `design/06-mvp-scope.md`;
  `migrations/`, `setups/` and `fixtures/demo/` READMEs link the design files;
  `tests/reference/README.md` gained the six priority numeric checks with their
  owning issues.
- For the owner to review (the "Clarifications added" sections list all of
  them): the stage count (design line 456 says six stages, #3 is titled
  "five-stage funnel" and enumerates six daily rules; the English files number
  1–5 daily and 6 intraday); the invalidation boundary read as the 20-session
  base low (`min L`); equality at `P ± ε` kept inside the neutral band; the ATR
  warm-up rule (fewer than n true ranges → `UNKNOWN`); "at most the top three
  sectors" with the fewer-than-three behaviour; the identical-bytes wording of
  acceptance criterion 1 and the 13:00 early close in criterion 5 taken from
  #2 and #7.

## Verification (bootstrap `UV`/`NPM` overrides; `uv` is not on `PATH`)

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install` | 0 | `uv sync --frozen` with the recreated `README.md`; `npm ci` added 36 packages |
| `make UV=… NPM=… check` | 0 | Ruff `All checks passed!`, strict mypy `Success: no issues found in 21 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, and 1 JSON schema(s)`, `tsc`/Oxlint/Prettier |
| `make UV=… test` | 0 | `111 passed in 0.05s` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |
| `.tools/bootstrap/bin/uv run --frozen --offline python scripts/check_scaffold.py` | 0 | same `Validated …` line as above |
| `python3 -m json.tool .claude/settings.json` | 0 | parses |
| Relative-link check over every `*.md` (one-off script, not committed) | 0 | 159 relative links, none missing, after the Turkish original was deleted and this entry written |
| Turkish-letter grep (the seven letters absent from English) over the English set | 0 hits | no Turkish letters in `docs/design/`, `CLAUDE.md` files, `README.md`, the skill, the ADR, the worklog index and the synced READMEs |
| `wc -lm docs/design/*.md CLAUDE.md README.md` | — | every design file at most 245 lines and under 15,000 characters; `CLAUDE.md` 148 lines; `README.md` 120 lines |

Markdown, configuration and one script changed; the web build, browser tests
and Compose check were not rerun.

## Not done

- GitHub issue bodies #1–#8 still tell agents to read `README.md`, `devplan.md`
  and `swingtrade-system-design.md` "section N"; the six "Scaffold state as of
  `main` cde09ba" comments are also stale. They were not edited (outward-facing
  change, not requested). `docs/design/README.md` carries the section-to-file
  mapping so those pointers still resolve by hand.
- No commit and no push, by the owner's decision; everything is in the working
  tree for review. `README.md`, `devplan.md` and the design move are still
  unstaged, so `git log --follow` will not see the design document's history
  unless the delete and the new files are staged together.
- Hooks and custom subagents were not added (owner's "Standard" scope).
- The CI run for the last commit `1b8f99e` is still unrecorded (open since the
  previous entry); the uncommitted batch has not run in CI.
- `make web-build`, `make web-test` and `make compose-check` were not run.
