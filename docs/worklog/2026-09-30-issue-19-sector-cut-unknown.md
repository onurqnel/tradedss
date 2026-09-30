# 2026-09-30: Issue #19: the stage-1 sector cut UNKNOWN (`sector_cut_unknown`) and migration 0007

## Work

- **Trigger and reading.** Issue #19 (M2-05) was worked as `/work-issue 19` in plan mode. Read,
  in the protocol's order: the root, calculation and reporting `CLAUDE.md`; the issue body (no
  comments); the ADR Deferred list, decimal-v1 and utc-v1, the #3, #10, #5 and #13 sections and
  the "Pre-feed decision round" section that fixes the rule; the funnel, storage, CLI and
  reporting rows of the per-area table (design 03, 01, 02, `setups/README.md`,
  `migrations/README.md`); the last two worklog entries. `main` was at `e2d0427`, equal to
  `origin/main`, with a clean tree, and `git diff --stat ac8c04b HEAD` over `src`, `tests`,
  `migrations`, `setups`, `schemas`, `fixtures` and `scripts` was empty, so the issue's table,
  measured at `ac8c04b`, still described the code. No `.planning/` directory existed and the
  issue fits one session, so no planning-with-files plan; the approved plan is
  `~/.claude/plans/19-crispy-harbor.md`, outside the repository. This entry is the record.
- **Owner decisions (2026-09-30, one `mattpocock-skills:grilling` round through
  `AskUserQuestion`, each the recommended option):**
  1. A member of a sector whose cut is undecided names `sector_selection` in `missing`
     (`funnel.MISSING_SECTOR_SELECTION`, beside `leader_status`).
  2. `selection_rank` of a selected sector an UNKNOWN sector could outrank stays `p`, the
     position among the sectors passing at the cutoff.
  3. 0007 replaces the `funnel_evaluation.reason_code` CHECK in one `ALTER TABLE … DROP
     CONSTRAINT …, ADD CONSTRAINT …` under the name PostgreSQL gave the unnamed 0005 column
     constraint, validating the stored rows as 0006 did.
  4. The test seams: `evaluate_sectors` (cases A–F, E as the existing test's new hand values),
     `evaluate_daily` on the fixture beside three proxy-only sectors (case G), the database-free
     vocabulary table plus one `postgres` row test, and the 0007 pins.
- **Measured before writing code** (`uv run --frozen --offline python` on scratch scripts;
  `make test` with `PYTEST_ADDOPTS` for the database probe, so `.env` stayed inside make):
  - Under `localcontext(prec=3)`, `Decimal("0.03000001") > Decimal("0.03")` is `True` and `==`
    is `False`, while `-Decimal("0.03000001")` is `-0.0300` and equals `-Decimal("0.03")`
    (assessment finding 15). The new comparison therefore compares and never negates.
  - The issue's cases at HEAD through `evaluate_sectors` under the shipped setup: A, C and
    D (`S-BZ`) gave `S-C pass, selected, rank 3`; B and D (`S-U`) the same, as they should;
    E gave S-A, S-B, S-D selected; F gave S-A and S-B selected. The red baseline.
  - On a throwaway database at 0006, `pg_constraint` of `funnel_evaluation` holds
    `funnel_evaluation_reason_code_check`, `funnel_evaluation_stage_check` and
    `funnel_evaluation_status_check` beside the four named constraints, all `validated=True`;
    inserting `('sector', 'unknown', 'sector_cut_unknown', ['sector_selection'])` is a
    `CheckViolation` whose primary message and `diag.constraint_name` name
    `funnel_evaluation_reason_code_check`; `schema_migration` reads `max(version) = 6`.
  - `docs/design/03-funnel-and-reclaim.md`: 243 lines, 14,508 characters (`wc -lm`) before the
    edit; 247 and 14,919 after it, inside the 250 / 15,000 cap of the design index.
  - Baseline `make LOAD_ENV=: test`: `798 passed, 102 skipped`. The session held 1,283
    threads, so `ulimit -u` was set from that count plus 250 (later runs 1,290–1,659).
  - `sha256sum migrations/0007_sector_cut_unknown.sql` once the SQL was final:
    `31a0af3b70406479660fb32b38a87a837f46d58113cfd3b142a01193bdd6b62e`, equal to the checksum
    `discover_migrations` reported.
- **Built.**
  - `src/swing/calculation/reasons.py`: `ReasonCode.SECTOR_CUT_UNKNOWN = "sector_cut_unknown"`.
  - `src/swing/calculation/funnel.py`: `evaluate_sectors` keeps the per-sector evaluation and
    the `qualified` order; for each passing sector at position `p` it counts the UNKNOWN
    sectors that `_could_outrank` it (`u`: RS20 unknown, greater, or equal with a smaller
    sector id; exact `Decimal` comparisons) and marks it selected with `selection_rank = p`
    when `p + u <= max_sectors`, UNKNOWN `SECTOR_CUT_UNKNOWN` when `p <= max_sectors < p + u`,
    FAIL `SECTOR_BEYOND_CAP` beyond; `_evaluate_membership` appends
    `MISSING_SECTOR_SELECTION` for a member of a cut-UNKNOWN sector, so the UNKNOWN names a
    missing input as the invariant demands; the docstring states the rule and that the rank is
    `p`.
  - `src/swing/reporting/templates.py`: "The sector qualifies, but a sector with unknown data
    could rank ahead of it, so the sector cut is undecided."
  - `migrations/0007_sector_cut_unknown.sql`: drops and re-adds
    `funnel_evaluation_reason_code_check` with the 30 codes of 0005 and `sector_cut_unknown`
    after `sector_beyond_cap`; `--` comments and plain literals only; `migrations/README.md`
    gains its sentence.
- **Changed expected values** (test-only hunks, each with its rationale):
  - `test_daily_funnel.py::test_sector_selection_caps_at_three_and_breaks_ties_by_sector_id`
    (case E): S-A alone selected at rank 1; S-B and S-D UNKNOWN `sector_cut_unknown`, not
    selected, rank None (S-H 0.04 and S-I unknown RS20 could outrank them: 2 + 2 and 3 + 2
    against the cap of 3, S-A only S-I: 1 + 1); S-E FAIL `sector_beyond_cap`, S-F to S-I and
    the S-J sub-case as before. Rationale: issue #19 and the ADR "Sector cut" bullet.
  - `test_results_persistence.py`: the 0005 funnel list of the vocabulary pin becomes the
    superseded one (`reasons - STAGE_6_ONLY - ADDED_BY_0007`), the hand count 17 becomes 18, and
    the `_statements` docstring's measured range reads 0001–0007. This hunk travels with 0007,
    which the table names.
- **New tests** (hand values from the issue, re-derived here; each observed red first):
  - `test_daily_funnel.py`: `test_an_unknown_sector_that_could_outrank_the_third_passing_sector_leaves_its_cut_unknown`
    (A, B, C, D-smaller-id, D-larger-id, with a `Cut` alias for the four-field outcome) and
    `test_unknown_sectors_take_the_slots_after_a_passing_sector_not_its_rank` (F).
  - `test_daily_funnel_robustness.py`:
    `test_a_sector_an_unknown_sector_could_outrank_leaves_its_members_unknown_at_the_cut` (G):
    the fixture beside `SYN-C`, `SYN-D`, `SYN-E` mapped to proxies without bars (UNKNOWN
    `sector_proxy_missing`, RS20 unknown): SYN-A UNKNOWN `sector_cut_unknown`, not selected,
    with RS20 0.01813104 and breadth 0.88888889 still carried; every SYN-A member stage 1
    UNKNOWN `sector_cut_unknown` with `missing == ("sector_selection",)`; SYN-A1 stage 5
    UNKNOWN `prior_stage_unknown` with `("prior_stages",)`; counts sector (0, 0, 9) and setup
    (0, 7, 2); empty watchlist. Control with two such sectors: SYN-A selected rank 1, watchlist
    `SYN-A1`, `SYN-A2`.
  - `test_results_persistence.py`:
    `test_0007_stores_the_stage_1_cut_unknown_row_the_0005_vocabulary_refuses` (`postgres`): at
    0006 the row is a `CheckViolation` naming the constraint, 0007 applies as the one applied
    outcome after 0006 `skipped`, the row is stored and reads back.
  - `test_migrations.py`: `(7, "sector_cut_unknown", SECTOR_CUT_UNKNOWN_CHECKSUM)`;
    `test_cli.py`: the last applied line reads `0007 sector_cut_unknown applied`; both in the
    migration's change, as 0003, 0005 and 0006 were.
  - **Count:** 798 → 805 without a database (7 new items), 900 → 908 with one.
- **Reds observed, in order.**
  1. Before the enum member: `test_daily_funnel.py` fails at collection,
     `AttributeError: type object 'ReasonCode' has no attribute 'SECTOR_CUT_UNKNOWN'`.
  2. With the member only, over the three test files selected by `-k "sector or reason_code or
     migration_vocabulary"`: `7 failed, 4 passed, 1 skipped`: the changed E
     (`['S-A', 'S-B', 'S-D'] == ['S-A']`), A, C, D-smaller-id and F (`(pass, None, True, 3) ==
     (unknown, …, False, None)`), `set(REASON_TEXT) == set(ReasonCode)` and the vocabulary pin
     (0005 lacks the code); B and D-larger-id green, as controls.
  3. G with the sector rule but without the member rule: `ContractError: sector of SYN-A1 is
     UNKNOWN without a missing feature`.
  4. The vocabulary table naming 0007 before the file existed: `Extra items in the left set:
     '0007_sector_cut_unknown.sql'`.
  5. The discovery pin with the file and no pin: `Left contains one more item: (7,
     'sector_cut_unknown', '31a0af3b…')`.
- **Mutants** (a scratch `-p mutant_hook` import hook, one string replaced at import, a marker
  file for liveness; over `test_daily_funnel.py`, `test_daily_funnel_robustness.py` and
  `test_daily_funnel_boundaries.py`, 81 items): the no-op control survived with the hook live;
  killed: counting every UNKNOWN sector (B, D-larger-id), `>=` for `>` (D-larger-id), no id
  tie-break (D-smaller-id), `<` for `<=` at the selection (B, C, D-larger-id, F, G), no missing
  name (G), `<` for `<=` at the cut (E, A, C, D-smaller-id), an unknown RS20 not counted (E, C,
  F, G). Re-run unchanged on the final code after the review edits.
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD`
  plus the untracked 0007 file; the issue body as the spec).

  | Finding | Axis | Action |
  |---|---|---|
  | worklog entry and index row missing, the ADR link dangling | both | this entry and its row |
  | the changed hand values sit in the same uncommitted diff as the code | both | the commit split below, on the owner's ask; the red run is item 2 above |
  | ADR intro says three open points, bullets reach "decision 4" | standards | intro now names the seams as decision 4 |
  | `cut: dict` holds decided evaluations | standards (judgement) | renamed `decided` |
  | the four-field outcome tuple spelled four times in the tests | standards (judgement) | `type Cut` alias |
  | the reason-code special case in `_evaluate_membership` | standards (judgement) | kept: a missing name on `SectorEvaluation` would add a canonical field |
  | doc edits beyond the issue's literal list (design 03 clarification line, three READMEs) | spec (scope) | kept: the design index asks every addition to be listed, the READMEs describe the rule; named here |
  | every hand value of A–G re-derived by the reviewer agrees with the rule | spec | none |

- **Records.**
  - ADR: "Stage-1 sector cut UNKNOWN (2026-09-30, issue #19)": the four decisions, the rule in
    code, 0007 and its checksum, the seams, the replaced sentences (the #3 "never consumes a
    slot" clause, the Pre-feed Status "not implemented" and "no issue is filed", the #5 storage
    bullet) and the changed expected values.
  - `docs/design/03-funnel-and-reclaim.md` (the stage-1 row, "Evaluation output and ranking",
    one clarification line), `docs/design/README.md` (the new section in the funnel and storage
    rows; the Pre-feed annotation), `setups/README.md` (the sector-selection bullet),
    `migrations/README.md` (0007), `tests/reference/README.md` (the funnel bullet and the
    storage clause), and this entry with its index row.
- **Planned commit split** (on the owner's ask, as #13): (1) the changed hand values of case E in
  `test_daily_funnel.py`; (2) `reasons.py`, `funnel.py`, `templates.py` with the new tests of
  `test_daily_funnel.py` and `test_daily_funnel_robustness.py`; (3) 0007, `migrations/README.md`,
  the pins in `test_migrations.py` and `test_cli.py`, and the `test_results_persistence.py`
  hunks; (4) the documents and this entry.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, `make` as `make -C <repo> UV=…` under `ulimit -u` (the measured
thread count plus 250) and `timeout`. Database output was read through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `gh issue view 19 --repo onurqnel/swing-trade`, then `--comments` | 0; 0; 0 | seven files; the body; no comment |
| `git log --oneline -8`; `git status --porcelain`; `git diff --stat ac8c04b HEAD -- src tests migrations setups schemas fixtures scripts` | 0; 0; 0 | `e2d0427` on top; clean; empty |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `db Exited (0) 3 days ago` |
| `uv run --frozen --offline python p1_decimal.py`; `… p2_sector_cases.py` | 0; 0 | the Decimal and the HEAD-table lines under "Measured" |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `798 passed, 102 skipped in 31.74s` |
| `docker compose … up -d --wait --wait-timeout 60 db`; `… ps db` | 0; 0 | `Healthy`; `Up 5 seconds (healthy)` |
| `PYTEST_ADDOPTS="… p3_pg_probe_test.py" SWING_REQUIRE_DATABASE=1 make … test`, `timeout 300` | 0 | `1 passed`; the constraint names and the `CheckViolation` text under "Measured" |
| red 1: `uv run … pytest tests/reference/test_daily_funnel.py -q` (no enum member) | 2 | `1 error`: `AttributeError … 'SECTOR_CUT_UNKNOWN'` |
| red 2: `uv run … pytest test_daily_funnel.py test_reporting.py test_results_persistence.py -q -k "sector or reason_code or migration_vocabulary"` | 1 | `7 failed, 4 passed, 1 skipped, 80 deselected` |
| after the sector rule and the sentence: `uv run … pytest` on `test_daily_funnel.py`, `test_reporting.py`, `test_daily_funnel_boundaries.py`, `test_daily_funnel_robustness.py` | 0 | `102 passed` |
| red 3: `uv run … pytest test_daily_funnel_robustness.py -k members_unknown_at_the_cut` | 1 | `ContractError: sector of SYN-A1 is UNKNOWN without a missing feature` |
| after the member rule: the four files plus `test_replay.py` | 0 | `156 passed` (the golden master held) |
| red 4: `uv run … pytest test_results_persistence.py -k "migration_vocabulary or finality_check"` (table names 0007, no file) | 1 | `1 failed, 1 passed`: `Extra items in the left set: '0007_sector_cut_unknown.sql'` |
| `sha256sum migrations/0007_sector_cut_unknown.sql` | 0 | `31a0af3b…6b62e` |
| red 5: `uv run … pytest test_results_persistence.py test_migrations.py test_cli.py -q` (file, no pin) | 1 | `1 failed, 68 passed, 40 skipped`: `Left contains one more item: (7, 'sector_cut_unknown', '31a0af3b…')` |
| `PYTEST_ADDOPTS="-q … test_results_persistence.py test_migrations.py test_cli.py" SWING_REQUIRE_DATABASE=1 make … test`, `timeout 600` | 0 | `109 passed` |
| `zsh run_mutants.sh` (the control and seven mutants), first run | 0 | control `SURVIVED 81 passed`, hook live; seven `KILLED` with the failing cases listed under "Mutants" |
| `make … check` (first) | 2 | Ruff `E501` on three new test lines |
| `make … check` (second) | 2 | Ruff `1 file would be reformatted` (the same lines) |
| `uv run … ruff format tests/reference/test_daily_funnel.py`; `make … check` (third) | 0; 2 | `1 file reformatted`; mypy: 4 errors, the list named `unknown` shadowed the per-sector `unknown: ReasonCode \| None` |
| after the rename to `undecided`: `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `181 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `805 passed, 103 skipped in 30.66s` |
| `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900` | 0 | `908 passed in 118.44s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.79ms` |
| `git diff --check`; `git diff --no-index --check /dev/null migrations/0007_sector_cut_unknown.sql`; trailing-space grep over 0007 and the six changed documents; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on 0007 | 0; 1; 1; 1 (count 0); 1 (count 0) | no whitespace error; nothing printed (the sides differ); no match; no marker |
| `check_links.py` (scratchpad) over the ADR, design 03, design README, `migrations/README.md`, `setups/README.md`, `tests/reference/README.md` | 0 | `144 relative links checked, 2 missing`: the utc-v1 non-link `Z\|+hh:mm\|-hh:mm` and this entry, not yet written |
| `code-review` standards and spec subagents | completed | the findings in the table above |
| after the review edits: `make … check` (first) | 2 | Ruff `1 file would be reformatted` (`funnel.py`, one call fits on one line) |
| after the format fix: `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` | 0; 0; 0 | the same five check lines; `805 passed, 103 skipped in 31.22s`; `908 passed in 111.07s` |
| `zsh run_mutants.sh` on the final code (anchors renamed) | 0 | control `SURVIVED`, seven `KILLED`, as before |
| after this entry and its row: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; trailing-space grep over this entry and `docs/worklog.md`; `check_links.py` over the seven documents and this entry | 0; 0; 1; 1; 0 | the same five check lines with `182 files already formatted` (the new entry counted, as on 2026-09-30 before); no whitespace error; nothing printed (the sides differ); no match; `213 relative links checked, 1 missing`, the utc-v1 non-link |
| `docker compose … stop db`; `… ps -a` | 0; 0 | `db Exited (0) Less than a second ago`, the state it was found in |
| (owner's ask, "finish the remaining") `docker compose … up -d --wait … db`; `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc` over `schema_migration`, the `funnel_evaluation` count, its `sector_cut_unknown` count and its `%reason%` constraint names | 0; 0 | `Healthy`; versions 1–6; `120` rows; `0`; `funnel_evaluation_reason`, `funnel_evaluation_reason_code_check` |
| (owner's ask) `make … db-upgrade` on the Compose database | not run | refused by the Claude Code auto-mode permission classifier ("Modify Shared Resources"); left to the owner, see Not done |
| (owner's ask) `make … web-build`; `make … compose-check` | not run | the batch was refused by the same classifier; left to the owner, see Not done |
| (owner's ask) `git fetch origin`; `git rev-list --left-right --count HEAD...origin/main` | 0; 0 | `0 0` before the commits |
| (owner's ask) `git commit` ×3 in the planned split: the case-E hand values alone (the file rebuilt from HEAD plus that hunk, then the full file restored); the engine, the reason code, the sentence and the new funnel tests; 0007 with its README sentence, the pins and the storage tests | 0; 0; 0 | `a074841`; `571cc99`; `30e8988` |
| (owner's ask) `git commit` (the records); `make … check` on the committed tree; `git push origin main`; `git rev-parse HEAD origin/main` | 0; 0; 0; 0 | `a657a99`; the same five check lines; `e2d0427..a657a99  main -> main`; both `a657a9965bc9ccb91ff606162a49950d06d24a71` |
| (owner's ask) `gh run watch 36761089434 --exit-status`; `gh run view … --json status,conclusion,headSha`; `… --log`, the result lines | 0; 0; 0 | `completed success` on `a657a99…`; `All checks passed!`, `182 files already formatted`, `Success: no issues found in 87 source files`, the `Validated …` line, Prettier clean, `805 passed, 103 skipped in 50.32s` |
| (owner's ask) `gh issue close 19 --reason completed --comment …`; `gh issue view 19 --json state,stateReason,closedAt` | 0; 0 | `Closed issue onurqnel/swing-trade#19`; `CLOSED COMPLETED 2026-09-30T18:49:32Z`; the work-order row M2-05 now reads `closed` |
| `docker compose … stop db`; `… ps -a` (again) | 0; 0 | `db Exited (0)`, the state it was found in |

## Not done

- **The owner's built-in `/code-review`** did not run before the commits: the owner asked to
  finish the remaining items and move to the next issue; the pushed range `e2d0427..a657a99` is
  reviewable as it stands. Committed on that ask in the planned split, `a074841` (the case-E
  hand values alone), `571cc99` (the engine and its tests), `30e8988` (0007 and its pins) and
  `a657a99` (the records), pushed with CI run 36761089434 green; #19 closed as completed and
  the M2-05 row closed in the commit that holds these lines, whose own push and CI run are not
  recorded here.
- **The `test_cli.py` pin's red was not observed separately**: with a database and no pin the
  last applied line would have read `0007 sector_cut_unknown applied` against the expected 0006
  line; the same fact was observed red as the discovery pin (red 5), and the pin ran green with
  the database.
- **0007 is not applied to the owner's Compose database.** The database is at 0006 with 120
  `funnel_evaluation` rows and none `sector_cut_unknown`, so `make db-upgrade` will apply it;
  the command was refused to the agent by the permission classifier and is the owner's one
  command. The throwaway-database runs show it applies on a database at 0006.
- **`make web-build`, `make web-test`, `make compose-check`:** not run. The first two of the
  three were refused to the agent by the same classifier when tried on the owner's ask; no web
  or Compose file changed.
- **The revision tie and the `valid_to` pin** (#20) are untouched, as are the out-of-scope items
  of the issue: breadth with bounds, the gap rule and the universe gate, the no-trade minute,
  stage-6 finality, a new contract version or result hash, and the three `-_known(...)` sort
  keys (finding 15), which still negate under the caller's context beside the new exact
  comparison.
- **Design 03 headroom:** 247 lines and 14,919 characters leave 3 lines and 81 characters under
  the design index's cap; the next addition to that file must remove text or move it.
- **The probe scripts and the mutant hook are not versioned**; they sit in the session
  scratchpad, and their output above is the record.
- **`ponytail:` markers:** none added.
