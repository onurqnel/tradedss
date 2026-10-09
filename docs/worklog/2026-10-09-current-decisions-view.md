# 2026-10-09: Current-decisions view beside the dated ADR

## Work

- **Trigger.** On 2026-10-08 the owner asked whether every Markdown file should be deleted and
  rewritten from the code. The answer was a targeted change instead: the ADR's dated sections are
  the record and the design files the spec, so neither can be derived from the code, but the
  decisions in force had to be rebuilt by reading up to nine ADR sections per area and applying
  their "Replaced sentences" by hand. The owner asked for a plan,
  `~/.claude/plans/evet-lutfen-harmonic-spring.md`, outside the repository; this entry is the
  record. No issue exists for this work. Documents only: no code, schema, setup, migration,
  fixture, web, Makefile, CI or lock file changed.
- **Owner decisions** (AskUserQuestion, each the recommended option), recorded in the ADR section
  [Current-decisions view (2026-10-09)](../architecture-decisions.md#current-decisions-view-2026-10-09):
  - 2026-10-08: a separate `docs/current-decisions.md`, with the ADR kept as the record (this
    changes the 2026-09-24 "ADR shape" decision); decided rules not yet in code as
    "Pending (M3-xx)" lines; the work after #27's commit; at most 400 lines and 35,000
    characters.
  - 2026-10-09, with #27 still uncommitted: the edits in a detached git worktree of `e318c7f` in
    the session scratchpad, so #27's diff and the owner's review of it stayed clean, and the
    change applied to the main tree after #27's commits.
  - 2026-10-09, after the independent review: 450 lines, with the 35,000 characters kept.
- **Rules and standard.** Precedent: the [2026-09-24 refresh](2026-09-24-post-mvp-docs-refresh.md)
  (measure, owner round, row table, apply, independent review, cold-start probe). mattpocock
  `writing-for-agents` was loaded before any instruction file was edited. Record files (worklogs,
  reviews, meetings, the ADR's dated sections) were read as evidence and not edited.
- **Measured before editing** (main tree, `e318c7f` plus #27's then uncommitted files):

  | File | Lines / chars (`wc -m`) |
  |---|---|
  | `docs/architecture-decisions.md` | 2,300 / 163,732; standing head lines 1–189, 12,368 |
  | `docs/design/README.md` | 117 / 14,993 (15,019 at `c1b223e`) |
  | `CLAUDE.md` | 146 / 8,219 |
  | `.claude/skills/work-issue/SKILL.md` | 77 / 3,566 |

  A throwaway checker in the session scratchpad resolves every relative link and anchor of every
  tracked or untracked Markdown file (GitHub heading slugs, `-1` suffixes for repeated headings,
  HTML ids, reference definitions), outside fences and code spans, and splits guidance from record
  files. A liveness probe planted a missing file, a missing anchor, a missing same-file anchor and
  a bad reference definition: all four were caught and seven valid forms passed.
- **Cross-check of the plan.** A read-only agent compared the plan with the whole ADR, the
  per-area table and the work order. Taken:
  - The "below" references of all six standing sections, rewritten to ADR links.
  - Moving and shortening "Local infrastructure and agent tooling" would have removed the only
    text of the issue #9 settings decision from the tree, so its 2026-10-09 text stays in the
    ADR under its pointer.
  - A one-link ADR column in the per-area table would have lost each area's index of records, so
    the column stays and the table head sends readers to the view.
  - `[valid_from, valid_to)` is stated only in the Pre-feed section and is cited there.
  - "No entry, stop, exit or P&L is simulated" and "`leader_reclaim` is the main setup" are in
    force, not Pending; the gates' M3 rows follow design 07's Gates table.
  - The view restates ADR decisions only. Decisions recorded only in worklogs (#15, #17,
    #22–#26) stay there, and where the view and the ADR disagree, the ADR wins.
  - The ADR head's "records what the design fixes …" was rewritten too.
  - The quiz and probe expectations were corrected: `finality.py:27` at `e318c7f`, and the probe
    is graded on the hashed configuration, `make_run_record`'s refusal and asking the owner.
- **Applied.**
  - `docs/current-decisions.md` (new):
    - The four moved standing sections (Fixed by the design, Tool choices, Directory mapping,
      Deferred) and Type boundary, nearly verbatim, with their "below" references turned into
      ADR links. Local infrastructure and agent tooling, shortened.
    - Thirteen area sections named as the per-area table names them. Each rule cites the dated
      section that holds its current wording, and Pending (M3-xx) and Open lines mark what is not
      in code yet.
    - The plan's per-area "Records:" lines did not fit. The per-rule citations and the per-area
      table's ADR column replace them.
  - `docs/architecture-decisions.md`:
    - The head points to the view.
    - Five standing sections became one-line pointers under their headings, and Local
      infrastructure and agent tooling keeps its 2026-10-09 text under its pointer.
    - The new section "Current-decisions view (2026-10-09)".
    - The 30 dated sections are unchanged, compared byte for byte below.
  - Root `CLAUDE.md`:
    - "Read first" sends architecture reading to the view, dated in the ADR, and its Deferred link
      to the view.
    - "Working protocol": a change that adds a dated ADR section updates the view.
  - `/work-issue`:
    - Step 1.3 reads the view's Deferred list and the touched areas, then the ADR's `decimal-v1`
      and `utc-v1`.
    - Step 1.4 reads the per-area row as the table head says.
    - Step 6 carries a plan into the view too.
  - `docs/design/README.md`:
    - The head names the view.
    - The per-area paragraph reads the area's view section in place of the ADR column, which stays
      as the index of records.
    - Its six links to the moved sections point to the view.
  - Links in live files:
    - The 31 links to the moved standing anchors point to the view: design 01–06, the design
      index, `README.md`, `CLAUDE.md`, `fixtures/demo/README.md` and
      `src/swing/calculation/CLAUDE.md`.
    - The anchorless links were judged sentence by sentence. Design 01–06 "Target design, not
      implementation status — see …" and design 04's Deferred link point to the view.
      `development.md`'s "fixed decisions" points to the view and the ADR; its
      `decimal-v1`/`utc-v1` grammar link stays on the ADR, which holds the full text.
    - `README.md` lists both files.
- **Checks by fresh read-only agents.**
  - Supersession quiz, reading only the view: 8 of 10 exact at first. The view did not label
    `ffaaf7a9…ca61` as the `definition_hash`, did not name the market gate, and "the v2 report"
    read as `report-v2`. A repeat of those four questions after the rewording: 4 of 4.
  - Cold-start probe, starting from the worktree's root `CLAUDE.md` with "change the stage-6
    completion wait from 60 s to 90 s":
    - It read the view's Stage 6, Replay and Deferred sections in place of the ADR column, then
      ADR #13 and 10-07 and design 03 and 07.
    - It found the hashed configuration and `make_run_record`'s refusal, and that 10-07's 406-byte
      configuration and `run-record-v3` would move.
    - It stopped with one owner round before any code, which meets the plan's grading. It also
      made read-only `gh issue` queries.
  - Completeness review (the view against the whole ADR). B (a superseded rule stated as current):
    none. Fixed:
    - Five wrong facts: `RunConfiguration` holds only `snapshot_as_of`; the grade's input includes
      reason codes; `BASELINE_RESULT_HASH` is the current pin; `bar_revision` compares
      `interval_end`, `quality_status` and values; `check_scaffold.py` checks wildcard allows and
      the `--output` denies.
    - One Pending mix-up: the 30-minute reclaim is not pending.
    - Citations that pointed at a later section than the one holding the wording.
    - "Root `CLAUDE.md` under 150 lines" left the view: it describes the 2026-09-09 rewrite, not a
      standing rule.
    - Rules that 400 lines had dropped were added:
      - execution identity stays out of the result;
      - every stage for every member, and a zero denominator is UNKNOWN;
      - comparisons on the quantized values;
      - never by id;
      - dividends never gate;
      - which layer owns which invariant;
      - the grade's weight rule and its separate rendering;
      - record refusals, the cutoff order and the expired-setup refusal;
      - skips are not evidence, and the password guards;
      - the proxy limits and the report's outcome classes.

    That made 438 lines; the owner raised the limit to 450.
  - A second review of B–E. B: none again. Nine fixed:
    - the `|` refusal covers instrument ids and feeds only;
    - the grade's field set is still a decision needed;
    - only the closed rows up to M2-11 keep one line;
    - context is computed where a definition exists, and also beside each event (M3-05);
    - citations added: #14 for the generator, #3 and #10 for the sector thresholds, #5 for the
      finality table, #7 for `calendar_hash`.
- **Applied to the main tree.**
  - #27 was committed and pushed meanwhile (`d650ddf`, `bb3fa66`, `a98a9f3`, `c1b223e`).
  - Of the 15 changed paths, two had moved since `e318c7f`:
    - `docs/design/06-mvp-scope.md`: M2-12 closed;
    - `docs/design/README.md`: `test_results_persistence` added to the Stage 6 row.
    The #27 review session reported the same two paths, verified here.
  - The worktree's diff, with the new view added intent-to-add in the worktree's own index, went
    to the main tree with `git apply`: working tree only, both commits' lines kept.
  - The design index was at 15,019 characters at `c1b223e`; a shorter per-area paragraph brings
    it to 14,995.
- **Sizes after:**

  | File | Lines / chars (`wc -m`) |
  |---|---|
  | `docs/current-decisions.md` | 440 / 33,619 |
  | `docs/architecture-decisions.md` | 2,259 / 159,484 |
  | `docs/design/README.md` | 118 / 14,995 |
  | design 01–07 | at most 249 lines and 14,935 characters each |
  | `CLAUDE.md` | 147 / 8,340 |
  | `.claude/skills/work-issue/SKILL.md` | 77 / 3,645 |

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --short`; `git rev-parse --short HEAD`, before the first edit | 0; 0 | #27's five modified files and its untracked entry; `e318c7f` |
| checker liveness probe (synthetic files, four planted defects) | 0 | 4 of 4 caught, 7 valid forms passed |
| checker on the main tree at `e318c7f` with #27's files | 0 | guidance 309 links, record 152, 0 broken in each |
| `git worktree add --detach <scratchpad>/wt e318c7f` | 0 | detached at `e318c7f`, tree clean |
| checker on the worktree after the edits | 0 | guidance 368 links, 1 broken (the ADR's link to this entry, not yet written); record 151, 0 broken |
| `git rev-parse --short HEAD`, `origin/main` after #27's commits | 0; 0 | `c1b223e`, `c1b223e` |
| `git diff --name-only e318c7f HEAD` over the 15 paths | 0 | two paths moved: `docs/design/06-mvp-scope.md`, `docs/design/README.md` |
| checker on the main tree at `c1b223e` | 0 | guidance 309 links, record 153, 0 broken in each |
| `git apply --check -v <patch>` (15 files) | 0 | every file checks |
| `git apply <patch>`; `git diff --cached --quiet` | 0; 0 | applied to the working tree; index untouched; M2-12 still `closed`, `test_results_persistence` kept |
| ADR dated sections, `HEAD` against the working tree (python, string compare) | 0 | the 30 dated sections identical (151,364 characters); the Local infrastructure text kept verbatim |
| `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `197 files already formatted` (87 Python and 110 Markdown; 196 at `c1b223e`), mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, the web check clean |
| `make -C <repo> UV=… LOAD_ENV=: test` under `ulimit -u` (1,647 threads + 500) and `timeout 900` | 0 | `864 passed, 103 skipped in 29.68s` |
| `UV_CACHE_DIR=<repo>/.cache/uv .tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace error |
| `git diff --no-index --check /dev/null docs/current-decisions.md`; trailing-space grep | 1; 1 | exit 1 only because the sides differ, no whitespace line; no match |
| after this entry and its row: checker `--compare` against `c1b223e` | 0 | guidance 368 links, record 156, 0 broken in each, 0 new |
| `git status --porcelain -- docs/worklog docs/reviews docs/meetings` | 0 | only this entry, untracked |
| `git diff --check`; `git diff --no-index --check /dev/null` on the view and on this entry; trailing-space grep on both | 0; 1, 1; 1, 1 | no whitespace error; exit 1 only because the sides differ; no match |
| `make -C <repo> UV=… check`, again | 0 | `All checks passed!`, `198 files already formatted` (this entry is the 111th Markdown file), the mypy and config lines as above |

`uv` is not on this machine's `PATH`; each `make` used `.tools/bootstrap/bin/uv`.

## Not done

- **For the owner, not reconciled here.** Two recorded rules cannot both hold once
  `base_reclaim_v1` is approved, and the view states both as recorded:
  - #5 says "the owner approves a version in place" (`approved_by` lives in the setup file).
  - 2026-10-07 pins the `base_reclaim_v1` file sha256 at `1c08062f…9e81`.
- **A stale record sentence.** The 2026-09-14 "Plugin skills" section says `/work-issue` step 1
  "also names the `src/swing/reporting/` instruction file". Step 1 now reads the `CLAUDE.md` of
  every touched directory. Records are not edited.
- **Decisions recorded only in worklogs** (#15, #17, #22–#26) are not in the view, which restates
  the ADR only.
- **Details left to the records.** Examples: the error-text cut at 2,000 characters and the exact
  manifest field lists. The view cites the sections that hold them.
- **No permanent link check.** The checker stays in the scratchpad; adding it to `make check` is a
  separate ask.
- **Not run:** `make web-build`, `make web-test` and `make compose-check`, since no web or Compose
  file changed; the `postgres` suite (`SWING_REQUIRE_DATABASE=1`), since no code or migration
  changed.
- **`ponytail:` markers:** none added.
- **Commits, on the owner's ask (2026-10-09):** the guidance files, the view and the ADR as
  `8205ad2`, and this entry with its index row in the commit after it. No push and no GitHub edit.
