# 2026-09-10: Issue #9 decisions, settings hygiene (P1) and user-scope cleanup (P2)

## Work

- The owner decided issue #9 on 2026-09-10: P1 (project settings hygiene)
  and P2 (user-scope cleanup) accepted; P3 (reviewer subagent), P4
  (commit-gate hook) and P5 (`CLAUDE.md` swaps) rejected. Nothing leaves the
  Deferred list, so no ADR section was added; the ADR bullet under "Local
  infrastructure and agent tooling" that describes `.claude/settings.json`
  was updated to match the file. First, the 2026-09-09 audit changes were
  re-verified and committed (a706270) on the owner's instruction.
- Measured before writing: the connector tool prefixes in past transcripts
  under `~/.claude/projects/` are `mcp__claude_ai_Gmail`,
  `mcp__claude_ai_Google_Drive` and `mcp__claude_ai_Google_Calendar`; the
  Claude Code 2.1.266 binary contains the settings key
  `disableClaudeAiConnectors` (15 matches) and `enabledPlugins` (39);
  `scripts/check_scaffold.py` only requires `.claude/settings.json` to be a
  JSON object; the documentation (read by the `claude-code-guide` agent)
  confirms `mcp__<server>` denies every tool of a server, list-valued
  permission keys merge across scopes, `settings.local.json` is the per-project
  personal file, and does not document the precedence of `enabledPlugins`
  between user and project scope, so that was measured after the edit.
- P1, `.claude/settings.json`: allow `Bash(gh run view *)` and
  `Bash(gh run watch *)`; deny `Read(.env.development)`,
  `Read(.env.production)`, `Read(.env.test)`, `Read(.env.staging)` (the four
  ignored variants named in #9; a `Read(.env.*)` glob was not used because it
  would also deny the committed `.env.example`); deny the three connector
  servers by name; `enabledPlugins` set to `false` for `github`, `supabase`,
  `vercel`, `stripe`, `sentry` and `resend`. Beyond #9's wording, the
  documented project setting `disableClaudeAiConnectors: true` was added as
  the connector-layer switch behind the deny rules; the owner can strike it.
- P2, outside the repository: 31 allow rules and the two
  `additionalDirectories` entries moved from `~/.claude/settings.json` into
  `/home/onur/git/nova/.claude/settings.local.json` (ignored by nova's
  `.gitignore`, line 107). Moved: every rule naming `/home/onur/git/nova`, the
  eight rules #9 lists as leaking into this repository (`git add`,
  `git checkout`, `git reset`, `git rm`, `npm install`, `npm run`,
  `Read(//tmp/**)`, `Read(//home/onur/Downloads/**)`), and nova's stack rules
  (`npx supabase`, `npx vitest`, `npx tsc`, `npx eslint`, `npx next`,
  `nslookup nova-spatial.com`, `mcp__supabase__list_migrations`). 64 rules
  stay at user scope; the other keys of the user file are unchanged. Backups
  of the three files before the edit were kept in the session scratchpad only.
- Runtime evidence inside the session that made the change: right after the
  project file was written, the harness reported the `claude.ai Gmail` MCP
  server disconnected and its tools withdrawn, and after the user file was
  written it reported the additional working directory
  `/home/onur/git/nova/src/lib` removed.

## Verification (with exit codes)

Exit codes read directly after each command. `uv` is not on `PATH`
(`command -v uv` exit 1); override recorded with the command.

| Command | Exit | Result |
|---|---|---|
| `make UV=.tools/bootstrap/bin/uv check` (before the commit of the audit changes) | 0 | Ruff, format, strict mypy, `check_scaffold.py`, tsc, Oxlint, Prettier |
| `make UV=.tools/bootstrap/bin/uv test` (before the commit) | 0 | `111 passed in 0.05s` |
| `git diff --check` (before the commit) | 0 | no whitespace errors |
| `make UV=.tools/bootstrap/bin/uv check` (after P1) | 0 | `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, and 1 JSON schema(s).` |
| `make UV=.tools/bootstrap/bin/uv test` (after P1) | 0 | `111 passed in 0.06s` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 5ms` |
| `git diff --check` (after P1) | 0 | no whitespace errors |
| `python3 -c 'json.load(...)'` on `.claude/settings.json`, `~/.claude/settings.json`, nova `settings.local.json` | 0 | all three parse; user file keeps its other keys |
| `claude plugin list` before and after, parsed by scope and status | 0 | `github`, `supabase`, `vercel`, `stripe`, `sentry`, `resend`: user scope `enabled` before, `disabled` after; 24 entries both times |
| `claude mcp list` before | 0 | 11 servers: 3 claude.ai connectors, 7 plugin servers, `plugin:github:github` failing with HTTP 400 |
| `claude mcp list` after | 0 | 2 servers: `plugin:playwright:playwright` and `plugin:context7:context7`, both connected; no GitHub plugin server, no connector |
| `grep -c -a disableClaudeAiConnectors <claude 2.1.266 binary>` | 0 | 15 |
| `grep -rhoE 'mcp__claude_ai_[A-Za-z_]+__' ~/.claude/projects/` | 0 | `Gmail` 13431, `Google_Drive` 4, `Google_Calendar` 4 |
| `git -C /home/onur/git/nova check-ignore -v .claude/settings.local.json` | 0 | `.gitignore:107` |
| `git push origin main` | 0 | `ed938ed..8796ee1  main -> main` |
| `gh issue edit 9 --body-file …` | 0 | 9 boxes ticked (P1, P2, the evidence and definition-of-done items); the P3/P4/P5 boxes stay open |
| `gh issue comment 9 --body-file …` | 0 | closing comment with the worklog link |
| `gh issue close 9 --reason completed` | 0 | `state=CLOSED`, still pinned |
| `gh run watch 34490575664 --exit-status` | 0 | CI for 8796ee1: `Complete job`, conclusion success |

Not run: `make web-build`, `make web-test`, `make compose-check`. No web or
Compose file changed.

## Not done

- P3, P4 and P5 rejected by the owner on 2026-09-10; the Deferred list and
  `CLAUDE.md` are unchanged, no ADR section.
- The connector deny rules were not exercised by an attempted tool call; the
  evidence is the mid-session disconnect above and the tool roster of the
  next session, which the owner can confirm.
- The `enabledPlugins` project-over-user precedence is measured
  (`claude plugin list`), not documented.
- User-scope rules that name `/home/onur/git/website`, the generic `pnpm`,
  `node -e`, `echo "exit…"`, `git rev-list`, `git ls-tree`,
  `git check-ignore`, `getent hosts`, `kill <pid>` and `WebSearch` rules stay
  in `~/.claude/settings.json`; they are outside P2's "nova-specific" wording.
- The two `additionalDirectories` entries are redundant inside nova's own
  local file (they point into the nova checkout); moved as #9 wrote rather
  than dropped, so the owner decides.
- Issue #9's checkboxes, closing comment and close were done on the owner's
  explicit instruction of 2026-09-10, an exception to the skill's "never edit
  a GitHub issue body" step.
