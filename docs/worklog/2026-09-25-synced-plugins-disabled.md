# 2026-09-25: Synced plugins disabled and their MCP servers denied for the project

## Work

- **Trigger.** The follow-up the [2026-09-24 refresh](2026-09-24-post-mvp-docs-refresh.md) left
  to the owner: `/context` in a fresh interactive session, run by the owner on 2026-09-25. Against
  the [2026-09-14 context audit](2026-09-14-context-audit.md):

  | Category | 2026-09-14 | 2026-09-25 |
  |---|---|---|
  | Total at start | 27.4k | 31.8k |
  | Memory files (root `CLAUDE.md` and `MEMORY.md`) | 4.3k (3.1k + 1.2k) | 4.0k (no per-file split) |
  | Skills | 5.3k | 9.9k |
  | Custom agents | 662 | 678 |
  | MCP tools (deferred, names only, outside the total) | 1.4k | 56.6k |

  The growth came from fifteen plugins synced from claude.ai (`claude plugin list` shows them as
  `<name>@synced`, status `loaded`, not in the user-scope `enabledPlugins`). Their MCP servers
  reach Gmail, Google Drive and Google Calendar as `mcp__plugin_small-business_gmail__*` and
  similar names. The project denies the claude.ai connectors by server name
  (`mcp__claude_ai_Gmail`, `…_Google_Drive`, `…_Google_Calendar`; issue #9, P1), which does not
  cover these names. `engineering@synced` also declares a GitHub server, which root `CLAUDE.md`
  keeps out.
- **Owner decision, 2026-09-25:** disable the unrelated plugins in the project settings and add deny
  rules for the plugin MCP server names. Recorded in the ADR section
  [Synced plugins disabled (2026-09-25)](../architecture-decisions.md#synced-plugins-disabled-2026-09-25),
  with a sentence added to the head bullet on `.claude/settings.json`; the bullet's allow-list
  wording stays for #18 (now M2-03).
- **Documentation lookup** (a `claude-code-guide` agent over code.claude.com): the
  `syncClaudeAiPlugins` switch has user, local and managed scope only ("A repository can't turn it
  off for you"); MCP permission rules accept glob patterns such as
  `mcp__plugin_<plugin>_<server>__*`; `disableClaudeAiConnectors` applies only to the connectors
  Claude Code fetches itself, not to plugin servers.
- **Measured before editing**, in scratch projects under the session scratchpad:
  - Project `.claude/settings.json` with `"small-business@synced": false` and
    `"sales@synced": false`: `claude plugin list` shows both `disabled` and `finance@synced` still
    `loaded`. So the per-plugin switch reads project scope, although the documentation gives the
    sync switch none.
  - A headless `claude -p` session loads no synced plugin at all, with or without the switch
    (no `small-business`, `sales` or `finance` tool in the `init` event of `--output-format
    stream-json --verbose`), so a headless run cannot show their removal.
  - Deny `mcp__plugin_*_context7__*` removes both `context7` tools from a headless session's tool
    list (95 to 93): a mid-string glob matches plugin MCP tool names.
- **Applied**, `.claude/settings.json` only (32 lines added):
  - `enabledPlugins`: `claude-tag-data-viz`, `cowork-plugin-management`, `data`, `design`,
    `engineering`, `finance`, `investment-banking`, `legal`, `operations`, `pdf-viewer`,
    `product-management`, `productivity`, `sales`, `small-business` and `sp-global`, each
    `<name>@synced: false` (28 entries in all, every one `false`).
  - `permissions.deny`: `mcp__plugin_<name>_*` for the twelve that declare MCP servers (all but
    `claude-tag-data-viz`, `cowork-plugin-management` and `investment-banking`), plus
    `mcp__plugin_*_gmail__*`, `mcp__plugin_*_google*` and `mcp__plugin_*_github__*` for a plugin
    synced later (29 deny rules in all).
  - The plugins this repository uses stay enabled: `claude-security`, `code-review`, `context7`,
    `mattpocock-skills`, `planning-with-files`, `ponytail`.
- **Documents:** the ADR head sentence and dated section above; the "Agent tooling" row of the
  per-area table in `docs/design/README.md` lists the new section, with six ADR link labels
  shortened so the file stays within 15,000 characters (14,978).
- **Seen in the running session:** the settings change took effect live and disconnected 72 tools of
  `pdf-viewer` and `small-business` (Gmail 23, Google Drive 8, Shopify 38, PDF 3).
- **The owner's `/context` after the change**, a fresh interactive session: total 31.8k, MCP tools
  (deferred) 1.4k, only `mcp__plugin_context7_context7__query-docs` and `…__resolve-library-id`
  (56.6k before), and Skills still 9.9k, with every skill of the fifteen synced plugins listed. So
  the MCP side is closed, while the project-scope `"<name>@synced": false` does not keep the synced
  plugins' skills out of an interactive session, although `claude plugin list` shows them
  `disabled`; the documentation's scope for `syncClaudeAiPlugins` (user, local, managed) holds for
  the skills.
- **Local scope, on the owner's approval:** the git-ignored `.claude/settings.local.json` now holds
  `"syncClaudeAiPlugins": false` (this checkout, this user). The settings reference lists user,
  local and managed scope for it; the plugins page names user settings and says the switch takes
  effect at the next start, when already synced plugins move to `~/.claude/plugins/.trash/`.
  `claude plugin list` then lists no `@synced` plugin in the repository and still 15 outside it
  (`/tmp`). A `/context` after `/clear` in the running Remote Control session still showed 9.9k of
  skills: `/clear` keeps the process, and the switch applies at the next start.
- **The owner's `/context` in a restarted interactive session**, after the local switch: total
  31.3k; MCP tools (deferred) 1.4k, `context7` only; Skills 7.1k with no skill of the fifteen synced
  plugins; memory files `CLAUDE.md` 2.9k and `MEMORY.md` 1.1k (3.1k and 1.2k on 2026-09-14). The
  Skills line stays above 2026-09-14's 5.3k because of built-in skills added since (`dataviz`,
  `artifact-*`, `claude-api` and others) and nine "claude.ai sync" skills (`docs`, `docx`,
  `import-memory`, `learn`, `morning`, `pdf`, `pptx`, `skill-creator`, `xlsx`; about 2.1k).
- **Peer session:** `55f3440` (the other session, pushed before this work) placed #18 as M2-03 and
  #17 as M2-04 and added `docs/worklog/2026-09-25-issues-17-18-filed.md`; that new file is why
  Ruff's formatted-file count is 168 (85 Python files and 83 Markdown files).

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `claude plugin list` in a scratch project with two `@synced: false` entries | 0 | the two `disabled`, `finance@synced` `loaded` |
| `claude -p … --output-format stream-json --verbose` in a scratch project and a control, `init` event | 0; 0 | 95 tools each, no synced plugin tool in either |
| the same with deny `mcp__plugin_*_context7__*` | 0 | 93 tools, no `context7` tool |
| `jq -e '(.enabledPlugins\|to_entries\|all(.value==false)) and (.enabledPlugins\|length==28)' .claude/settings.json` | 0 | `true` |
| `claude plugin list` in the repository | 0 | all fifteen `@synced` plugins `disabled` |
| `claude -p … --output-format stream-json --verbose` in the repository, `init` event | 0 | 32 tools; `mcp__plugin_context7_context7__query-docs` and `…__resolve-library-id` present, no other plugin MCP tool |
| `make UV=.tools/bootstrap/bin/uv check` (with `-C` and an absolute `UV`) | 0 | Ruff `All checks passed!`, `168 files already formatted`, mypy `Success: no issues found in 85 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, Prettier clean |
| `git diff --check` | 0 | no whitespace error |
| `jq -e '.syncClaudeAiPlugins == false' .claude/settings.local.json`; `git status --short` | 0; 0 | `true`; the file is not listed (ignored by `.claude/*.local.*`) |
| `claude plugin list \| grep -c '@synced'` in the repository; in `/tmp` | 0; 0 | `0`; `15` |
| after this entry and its row: checker (scratchpad, as in the 2026-09-24 entry) | 0 | guidance 252 links, 0 errors; the record's 3 broken links are the links to this entry, untracked until committed; this entry's 3 links resolve |
| after this entry: `make … check`; `git diff --check`; trailing-space grep on this entry | 0; 0; 1 | the same five lines with `169 files already formatted`; no whitespace error; no match |

`uv` is not on this machine's `PATH`; each `make` used `.tools/bootstrap/bin/uv`.

## Not done

- **Other checkouts and users:** the local switch covers this owner's checkout only; elsewhere the
  synced plugins' skills still load, while the committed deny rules keep their MCP tools out.
- **The nine "claude.ai sync" skills** (about 2.1k tokens) still load; no documented switch for
  them was found.
- **A plugin synced later** is loaded until it is named here; only its Gmail, Google and GitHub
  servers are denied in advance.
- **`make test`, `uv lock --check`, `make web-build`, `make web-test`, `make compose-check`:** not
  run; only `.claude/settings.json` and documents changed, and `make check` parses the settings
  file.
- **`ponytail:` markers:** none added.
- **No GitHub edit.** On the owner's ask (2026-09-25) this entry, the settings change and the
  document edits were committed together and pushed.
