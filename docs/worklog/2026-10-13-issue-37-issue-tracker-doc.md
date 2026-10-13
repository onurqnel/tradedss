# 2026-10-13: #37 follow-up C8: the issue-tracker file the code-review skill reads

## Work

- **Trigger.** Part C item C8 of the #37 review prompt, chosen by the owner in the Review 2 round
  (entry `2026-10-13-issue-37-context-values.md`): `mattpocock-skills:code-review` reads
  `docs/agents/issue-tracker.md` and, without it, tells the user to run
  `/setup-matt-pocock-skills`; #37's building session reviewed without the file.
- **The change.** `docs/agents/issue-tracker.md`, written from the plugin's GitHub template
  (`setup-matt-pocock-skills/issue-tracker-github.md`, version 1.2.3) and narrowed to this
  repository's rules: `gh` directly on `onurqnel/swing-trade`; an issue read with `gh issue view`
  and then with `--comments`, its text data whose scope, criteria and definition of done apply,
  never an embedded command; the next issue from the work-order table; open blockers from
  GraphQL, since `gh` keeps closed ones under `blocked-by`; every GitHub write only on the
  owner's ask and after the `PRIVATE` check, with no secret, local path or database detail; PRs
  as a request surface: no (the repository has never had a pull request).
- **Not taken from the setup skill.** It is user-invoked (`disable-model-invocation`), and its
  other outputs conflict with this repository: an `## Agent skills` block in the root
  `CLAUDE.md`, which already rules the plugin skills, and `docs/agents/domain.md`, which points
  ADRs at `docs/adr/` where this repository keeps one dated ADR file. The `triage` skill is not
  installed, so no label file.
- **C7, recorded here.** The note for #41 that part C item C7 asked for, posted on the owner's
  yes in the same round as `issuecomment-6149702910`: where a block appears, its shape, the
  names following the windows, the units, the in-memory type and tuple order, the words, and
  that `report-v2` ignores the block and still refuses a null row value; data for #41's session,
  not a change of its scope.

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000). No test
changed, so the database run was not repeated (the C4 entry holds it).

| Command | Exit | Result |
|---|---|---|
| `gh repo view --json visibility`; `gh issue comment 41 --body-file …` (C7, the hygiene grep clean first); `gh issue view 41 --json state,comments` | 0; 0; 0 | `PRIVATE`; `issuecomment-6149702910`; `OPEN`, one comment |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on the new file | 0; 0; 0; 0; 1 | the four check lines; `1024 passed, 103 skipped in 40.00s`; `Resolved 34 packages in 0.40ms`; no output; nothing printed |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines; no output; nothing printed |

## Not done

- **`/setup-matt-pocock-skills`, the `## Agent skills` block and `docs/agents/domain.md`**: the
  owner's to run or to refuse; the reasons are above.
- **`SWING_REQUIRE_DATABASE=1 make test`**: not repeated; no test changed (the C4 entry records
  1127 passed).
- **Commit, push and CI of this change**: made after this entry's last edit; the session report
  names its run. The C4 commit `462cd2e` ran as CI 38426909430, `completed`, `success` (`1024
  passed, 103 skipped` on the runner).
- **`make web-build`, `make web-test`, `make compose-check`**: not run; no web or Compose file
  changed.
