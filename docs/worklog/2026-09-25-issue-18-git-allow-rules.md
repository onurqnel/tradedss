# 2026-09-25: Issue #18: git diff, log and show lose their wildcard allow rules; their --output writes are denied

## Work

- **Trigger.** M2-03 of the [work order](../design/06-mvp-scope.md#work-order), issue #18, run as
  `/work-issue 18` in plan mode. No `.planning/` plan: one session. No directory `CLAUDE.md` covers
  `.claude/` or `scripts/`.
- **Documentation re-read** (code.claude.com: permissions, settings, sandboxing), as the issue asked:
  - allow lists from every scope merge, so the user-scope `Bash(git diff:*)` applied in this
    repository whatever the project file said;
  - rules are evaluated deny, then ask, then allow, whatever their specificity;
  - a built-in, non-configurable set of read-only commands, "read-only forms of `git`" among them,
    runs without a prompt in every mode;
  - Read deny rules are documented for the file tools, `cat`, `head`, `tail`, `sed`, `tee` and
    redirect targets only.
- **Owner decisions, round 1**, one `AskUserQuestion` round, each answer the recommended option:
  - narrow the rules, then deny what still runs;
  - remove the user-scope rule, the agent editing and the owner approving the prompt;
  - fold a replacement whitespace check into `make check`;
  - seams: a scratch-worktree probe and a static check in `scripts/check_scaffold.py`.
- **Measured before writing code.**
  - Setup: a git worktree of `bd803bb` under the session scratchpad, with a dummy ignored `.env`
    (`FAKE_SECRET=probe-not-a-secret`, `git check-ignore` exit 0).
  - Each probe was `claude -p --model sonnet --effort low --permission-mode default
    --permission-prompts none --tools Bash --disallowedTools "Read(//home/onur/git/swing-trade/.env)"
    --output-format stream-json --verbose --debug-file …`, started in the worktree. `jq` over the
    stream reads each command and its result. Nothing ran against this repository's `.env`.
  - The two refusals read differently:
    - a rule denial: "Permission to use Bash with command … has been denied";
    - a call that needs approval: "It requires approval, and this session has no approval surface".
  - **A**, `HEAD` settings, all scopes:
    - all 11 spellings that read `.env` were denied by rule: `/dev/null`, `--no-index`, an
      absolute, a `../` and a `~/` path, `git -C .`, `--no-pager`, `git 'diff'`, a quoted
      `'.env'`, `"/dev/"null` and `F=.env; … "$F"`;
    - `git diff --output=…`, `git log -1 --output=…` and `git show --output=… HEAD` wrote their
      files;
    - all nine workflow forms ran.
  - **A2**, the same settings. `git diff /dev/null probe.txt` and `git diff /dev/null
    ignored.local.yaml` ran, the second also with `--no-index`, and it printed the ignored file.
    `git diff ../outside.txt probe.txt` needed approval. `git diff probe.txt .env` and
    `git diff --no-index probe.txt .env` were denied.
  - **A3**, the `Read(.env…)` rules removed in the worktree only:
    - `git diff /dev/null .env` and `git diff --no-index probe.txt .env` printed the dummy, so those
      rules are what denies the `.env` forms, although the documentation does not name `git`;
    - `git -C . diff /dev/null .env` needed approval;
    - on the first two attempts the probe model declined to run the list itself. It ran once the
      operator's note that the file is a dummy moved into `--append-system-prompt`.
  - **B**, the three wildcards removed, `--setting-sources project,local`:
    - the three `--output` forms needed approval;
    - the `.env` forms were denied;
    - every workflow form ran through the built-in set: `git diff --check`, `git diff HEAD`,
      `git diff HEAD --stat`, `git diff -- docs/worklog/`, `git status --short`/`--porcelain`,
      `git log --oneline -3`, `git show --stat HEAD`, `git show HEAD:.python-version`. So no exact
      allow rule is needed;
    - `git diff --no-index --check /dev/null probe.txt` ran too.
  - **C**, as B with all scopes: the user-scope rule alone still let
    `git diff --output=out-diff.txt HEAD` write. `git log` and `git show --output` needed
    approval.
  - Git 2.55.0 in a scratch repository: `git diff --no-index --check /dev/null <file>` exits 1 for a
    clean file and 3 for a trailing space, a blank line at the end of the file, or a space before a
    tab. `git ls-files --others --exclude-standard` does not list an ignored `.env`.
- **Owner decisions, round 2**, on those facts, each the recommended option:
  - deny `--output` only;
  - keep the old whitespace check, since it still runs, with no replacement (this replaces the
    round-1 `make check` choice);
  - accept both residuals in the ADR: the undocumented Read-rule reach into `git` arguments, and
    ignored files that no Read rule names.
- **Test first (seam: the static check).** `scripts/check_scaffold.py` now fails while an allow rule
  for `git diff`, `git log` or `git show` contains `*`.
  - Red: `make config-check` on the old file exited 2, naming the three rules.
  - Green: exit 0 after the settings change.
- **Applied:**
  - `.claude/settings.json`: `Bash(git diff *)`, `Bash(git log *)` and `Bash(git show *)` removed;
    `Bash(git diff *--output*)`, `Bash(git log *--output*)` and `Bash(git show *--output*)` added to
    `deny`.
  - `~/.claude/settings.json` (outside the repository, on the owner's approval): the line
    `"Bash(git diff:*)",` deleted. 63 allow rules remain, none for `git diff`, `git log` or
    `git show` (`jq` exit 0).
- **Confirmed in the worktree** with the final project file:
  - **D**, the user-scope rule still loaded, and **E**, after its removal: all 11 `.env` forms and
    the three `--output` forms denied by rule, no file written, every workflow form run.
  - **F**: nine more `--output` spellings. `git diff --output out-diff.txt HEAD` and
    `git show '--output=out-show.txt' HEAD` were denied by rule. `git -C . diff`,
    `git --no-pager diff`, `git 'diff'`, `git diff --"output"=…`, `git -c core.pager=cat log`,
    `git -C . log` and `git --no-pager show` needed approval. No file was written. So did
    `git -C . diff --check` and `git --no-pager log --oneline -1`.
- **Owner's flow** in the main tree: `git diff --check`, `git diff HEAD --stat`,
  `git status --short`, `git log --oneline -3` and `git show HEAD:.python-version` ran, each
  exit 0; `git show --stat HEAD` ran through `head -3`, its exit not captured. This session was
  in auto mode, so the default-mode probes D and E are the evidence that no prompt is needed.
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD`):
  - Standards: the ADR and worklog were not yet written. Four judgement calls: the docstrings, the
    inline prefix tuple, a non-string allow entry raising `AttributeError`, and the check
    overlapping the deny rules.
  - Spec: no scope creep. The static check covers neither the deny rules nor wildcards such as
    `Bash(git *)`. `--output` behind `git -C`/`--no-pager`/`-c` was unmeasured. The comment's
    "already runs git diff/log/show" overstated.
  - Acted on: probe F measured those spellings, and the comment now reads "runs the read-only forms
    of". The rest is under Not done.
- **Documents:**
  - ADR head bullet: "read-only `git` … queries" became "`git status` … queries", plus the #18
    sentences.
  - New ADR section
    [Git allow rules (2026-09-25, issue #18)](../architecture-decisions.md#git-allow-rules-2026-09-25-issue-18).
  - Per-area row "Agent tooling" in `docs/design/README.md`: link `[Git (#18)][gr]`. A duplicate
    work-order pointer in the "Implementation status" row was dropped to stay within 15,000
    characters (14,997).
- **2026-09-26, on the owner's ask**: three items the owner picked from Not done.
  - **Deny-rule check.** `scripts/check_scaffold.py` now holds the three `--output` deny rules as
    the literal `GIT_OUTPUT_DENY_RULES`. It fails while one of them is missing from
    `permissions.deny`. The rules already existed, so red was shown on a copy:
    - a scratch worktree of `bd803bb`, with the new script and today's settings minus
      `Bash(git log *--output*)`, exited 1 with
      `missing deny rule(s) ['Bash(git log *--output*)'] (#18)`;
    - the unmodified copy exited 0, and so did `make config-check` on the real tree.
  - **The database run.** The Compose `db` was found `Exited (0)`, stopped for 41 hours. It was
    started, and `SWING_REQUIRE_DATABASE=1 make test` passed all 828 tests. No `swing_test_%`
    database was left, and `db` was stopped again.
  - **Documents:** the ADR head bullet, and the section's "Guard" bullet and Status line, now name
    the deny-rule check.
- **Commit, push and close (2026-09-26, on the owner's ask).**
  - Committed as `275268f` (the settings and the check) and `d6c455a` (the records), and pushed as
    `bd803bb..d6c455a`.
  - CI run 36263929144 finished success: `make check` clean with `170 files already formatted`,
    and `make test` `726 passed, 102 skipped`, the skips being the PostgreSQL tests, since CI has
    no database service.
  - Issue #18 was closed with a summary comment, and work-order row M2-03 now reads `closed`.
- **Correction.** The records of `d6c455a` and the message of `275268f` counted 14 `.env`
  spellings. The probes held 11: commands 1–14 of the probe list included the three `--output`
  writes. The closing comment names the correction. This entry and the ADR section now say 11;
  the message of `275268f` keeps the old count. Two wordings were also made exact: A2's
  `--no-index` runs and the owner's-flow exit codes.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git worktree add --detach <scratchpad>/wt HEAD`; `git check-ignore -v .env` there | not captured; 0 | `HEAD is now at bd803bb`; `.gitignore:2:.env` |
| scratch repository: `git diff --no-index --check /dev/null` on clean, trailing-space, blank-at-end, space-before-tab files | 1; 3; 3; 3 | `dirty.md:1: trailing whitespace.` for the second |
| `claude -p …` probes A, A2, A3 (third attempt), B, C, D, E, F | 0 each | outcomes as under Work; A3's first two attempts: exit 0, the model declined, no command run |
| `make … config-check` before the settings change (red) | 2 | `.claude/settings.json: wildcard git allow rule(s) ['Bash(git diff *)', 'Bash(git log *)', 'Bash(git show *)'] (#18)` |
| `make … config-check` after it (green) | 0 | `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).` |
| `jq -e '[.permissions.allow[] \| select(test("^Bash\\(git (diff\|log\|show)"))] \| length == 0' ~/.claude/settings.json` | 0 | `true` |
| main tree: `git diff --check`; `git diff HEAD --stat`; `git status --short`; `git log --oneline -3`; `git show HEAD:.python-version`; `git show --stat HEAD \| head -3` | 0 each; not captured | the two changed files listed; `bd803bb` at the top; `3.14`; the commit header |
| `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` (after the code, again after the documents) | 0; 0 | Ruff `All checks passed!`, `169 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, Prettier clean |
| `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages in 5ms` |
| `git diff --check` (after the code, again after the documents) | 0; 0 | no whitespace error |
| `make … test` under `ulimit -u 1942`, `timeout 600` | 2 | `1 failed, 727 passed, 100 errors`: each `connection to server at "127.0.0.1", port 55432 failed: Connection refused`; the Compose database was stopped and `.env` sets `POSTGRES_*` |
| `uv run --frozen --offline pytest` (no `.env` in the environment, same limits) | 0 | `726 passed, 102 skipped`, as in CI |
| relative-link check over the ADR and `docs/design/README.md` (inline Python) | 0 | 99 links; misses: this entry (then untracked) and a code span in utc-v1 read as a link |
| `git worktree remove --force <scratchpad>/wt`; `git worktree prune` | 0; 0 | only the main checkout listed |
| after this entry and its row: link check over the ADR, `docs/design/README.md`, `docs/worklog.md` and this entry; `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; trailing-space grep on it | 0; 0; 0; 1; 1 | 163 links, the one miss the utc-v1 code span; the same five lines with `170 files already formatted`; no whitespace error; exit 1 only because the sides differ; no match |
| (2026-09-26) `git worktree add --detach <scratchpad>/wt2 HEAD`, then the new script and today's settings copied in | 0 | `HEAD is now at bd803bb` |
| (2026-09-26) `uv run --frozen --offline python <wt2>/scripts/check_scaffold.py`: the unmodified copy; without `Bash(git log *--output*)` (red) | 0; 1 | the `Validated …` line; `.claude/settings.json: missing deny rule(s) ['Bash(git log *--output*)'] (#18)` |
| (2026-09-26) `make … config-check` on the real tree (green); `git worktree remove --force <scratchpad>/wt2`; `git worktree prune` | 0; 0; 0 | the `Validated …` line; only the main checkout listed |
| (2026-09-26) `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| (2026-09-26) `SWING_REQUIRE_DATABASE=1 make … test` under `ulimit -u 1942`, `timeout 900` | 0 | `828 passed in 115.84s (0:01:55)` |
| (2026-09-26) `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc "select count(*) from pg_database where datname like 'swing_test_%'"` | 0 | `0` |
| (2026-09-26) `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| (2026-09-26) after the code: `make … check`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0 | the same five lines with `170 files already formatted`; `Resolved 34 packages in 5ms`; no whitespace error |
| (2026-09-26) after the documents: link check over the ADR, `docs/design/README.md`, `docs/worklog.md` and this entry; `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; trailing-space grep on it | 0; 0; 0; 1; 1 | 163 links, the one miss the utc-v1 code span; the same five lines; no whitespace error; exit 1 only because the sides differ; no match |
| (2026-09-26) on the owner's ask: `git fetch origin`; `git commit` (settings and check); `git commit` (records); `git push origin main` | 0; 0; 0; 0 | 0 ahead, 0 behind before the commits; `275268f`; `d6c455a`; `bd803bb..d6c455a  main -> main` |
| (2026-09-26) `gh run watch 36263929144 --exit-status`; `gh run view 36263929144 --log` | 0; 0 | `All checks passed!`, `170 files already formatted`, `Success: no issues found in 85 source files`, the config line, Prettier clean; `726 passed, 102 skipped in 38.37s` |
| (2026-09-26) `gh issue close 18 --comment …`; `gh issue view 18 --json state,closedAt` | 0; 0 | `Closed issue onurqnel/swing-trade#18`; `CLOSED 2026-09-26T18:52:32Z` |
| (2026-09-26) after the row flip, the correction and these rows: link check over the ADR, `docs/design/06-mvp-scope.md` and this entry; `make … check`; `git diff --check`; trailing-space grep on this entry | 0; 0; 0; 1 | 76 links, the one miss the utc-v1 code span; the same five lines with `170 files already formatted`; no whitespace error; no match |

`uv` is not on this machine's `PATH`; each `make` used `.tools/bootstrap/bin/uv`.

## Not done

- **`make web-build`, `make web-test`, `make compose-check`:** not run; no web or Compose change.
- **The static check's reach** (review finding): it catches no broader wildcard such as
  `Bash(git *)` or `Bash(git -C *)`. The owner agreed the seam as "a wildcard allow rule for git
  diff/log/show"; the deny rules are checked since 2026-09-26.
- **Review judgement calls not acted on:** the docstrings do not name the two permission checks,
  the prefix tuple is inline, and a non-string allow entry raises `AttributeError` rather than a
  message (`make check` still fails).
- **Ignored files that no Read rule names** (residual (b) in the ADR) still print through
  `git diff /dev/null <file>` and `cat`: `.env.*` beyond the six listed names, `*.local.*`,
  `*.p12`, `*.pfx`. This is for a later issue, if the owner wants one.
- **The probe is not versioned** (the owner's choice). After a Claude Code update, rerun the
  commands above in a scratch worktree to recheck residual (a).
- **The sandbox** was not probed; the owner did not choose it.
- **Other users and checkouts:** the user-scope edit applies to this owner only; the project deny
  rules hold for everyone.
- **The push and CI run of the commit that records the close:** not recorded here; recording
  them would need another commit.
- **`ponytail:` markers:** none added.
