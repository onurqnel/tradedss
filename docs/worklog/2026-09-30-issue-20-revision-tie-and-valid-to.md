# 2026-09-30: Issue #20: the full revision tie refused in `select_bars` and the membership `valid_to` edge pinned

## Work

- **Trigger and reading.** Issue #20 (M2-06, the first open work-order row) was worked as
  `/work-issue 20` in plan mode. Read, in the protocol's order: the root and calculation
  `CLAUDE.md`; the issue body (no comments); the ADR Deferred list, decimal-v1 and utc-v1, the
  "Pre-feed decision round" section that fixes both rules and the #19 section; the funnel row of
  the per-area table (design 02 and 03, `setups/README.md`, `tests/reference/README.md`); the last
  two worklog entries and the two the issue cites (2026-09-27 comparison edges, the decision
  round). `main` was at `2135a5c`, equal to `origin/main`, with a clean tree, and no hunk of
  `git diff ac8c04b HEAD` on `series.py` or `funnel.py` touched `_revision_order`,
  `_membership_at` or `valid_to`, so the issue's table, measured at `ac8c04b`, still described the
  code (#19 only moved the lines: the `_freeze` guard to 1006, the `valid_to` comparison to
  1156). No `.planning/` directory existed and the issue fits one session, so no
  planning-with-files plan; the approved plan is `~/.claude/plans/20-jiggly-duckling.md`,
  outside the repository. This entry is the record.
- **Owner decisions (2026-09-30, one `mattpocock-skills:grilling` round through
  `AskUserQuestion`, each the recommended option):**
  1. Every tied conflicting pair among the competing revisions is refused, whether or not a later
     revision inside the cutoff supersedes it (open point 1; R7 raises in all six orders). Since
     the `>` of the winner comparison then changes no computed value, R3 also pins that an exact
     copy never replaces the revision already selected.
  2. Open point 2 is not taken: one content hash with two interval ends and different receipt
     times stays decided by the order keys, R4 as the issue writes it.
  3. The seams as the issue names them: R1–R7 in `test_revision_selection.py` at `select_bars`
     and `select_daily_bars`, V1–V2 in `test_daily_funnel_boundaries.py` through
     `evaluate_daily` on S5-PIVOT.
  4. A short dated ADR section records the round.
- **Measured before writing code** (`uv run --frozen --offline python` on scratch scripts; the
  hash in the shell):
  - The tie at HEAD with the issue's key (`HAND`, `hand`, 1m, 2026-08-28T13:30Z, raw; every price
    50.30, volume 100, received 13:31:05Z, ready 13:32:00Z, cutoff 16:05Z), `a` ending 13:31Z and
    `b` 13:32Z: `bar_logical_key_text` is `HAND|hand|1m|2026-08-28T13:30:00.000000Z|raw`, both
    content hashes `1c4c6751…88a6`; `[a, b]` selects `a`, `[b, a]` selects `b`; the daily pair
    through `select_daily_bars` the same (`…|1d|…`); `[a, a]` equals `[a]`; a copy differing only
    in `raw_object_hash` or `provider_available_at` keeps the first-listed revision; `b` ready one
    microsecond later wins in both orders; the pair before its readiness, of feed `other`, or open
    gives `{}` (the open pair shares the hash `a8d8768e…2873`); with a third revision ready
    13:33:00Z (close 50.31) all six orders select it, with one ready 13:31:30Z the six orders give
    13:31, 13:31, 13:32, 13:32, 13:31, 13:32; through `aggregate_interval` the 30-minute bar
    exists with `a` first and is absent with `b` first, as the issue measured at `ac8c04b`.
  - The membership edge at HEAD through the boundaries harness on S5-PIVOT: a membership
    2026-01-01 to `as_of` gives stage 1 UNKNOWN `sector_membership_unknown` with `missing`
    `("sector_relative_strength_20", "sector_breadth_50")`, sector S with 0 members and an empty
    watchlist at `as_of`, and PASS, 1 member, watchlist `[("S5-PIVOT", "S")]` one microsecond
    earlier; with a successor T from `as_of`: PASS, S 0 / T 1 members, watchlist
    `[("S5-PIVOT", "T")]` at `as_of` and S 1 / T 0, `[("S5-PIVOT", "S")]` one microsecond earlier.
  - `printf … | sha256sum` over the hand document
    `{"close":"50.30","high":"50.30","is_closed":true,"low":"50.30","open":"50.30","volume":"100"}`
    is `1c4c67514c71c38b42b4ab3096dd327bc632b9007b74957001afeabd333c88a6`, the literal `TIE_HASH`.
  - Stdlib: `itertools.permutations` of three gives 6 orders; `dict.setdefault` returns the stored
    value on a repeat; a frozen slots dataclass is hashable (`BarKey` is one);
    `dataclasses.replace` on the frozen `BarRevision` keeps `content_hash`.
  - No module in `calculation/`, `replay/`, `reporting/` or `infrastructure/results.py` reads
    `raw_object_hash` or `provider_available_at` of a selected bar (`grep`; the replay loader only
    passes the archive hash into `parse_bar_file`).
  - `docs/design/02-data-model.md`: 161 lines, 14,331 characters before the edit, 163 and 14,825
    after it, inside the 250 / 15,000 cap.
  - Baseline `make LOAD_ENV=: test`: `805 passed, 103 skipped`. The session held 1,278–1,301
    threads, so `ulimit -u` was set from the measured count plus 500 before each heavy run.
- **Built.**
  - `src/swing/calculation/series.py`: `select_bars` keeps one dictionary, `end_by_order`, from
    `(BarKey, order key)` to the first `interval_end` seen among the competing revisions; a
    revision whose entry holds another end raises `ContractError` "two revisions of `<key text>`
    tie on ready_at, received_at and content_hash but differ in interval_end: `<end>` and `<end>`"
    (both ends in canonical instant text) before the winner comparison, which is unchanged (`>`). The module and function docstrings state the rule;
    `_RevisionOrder` names the order tuple.
  - `src/swing/calculation/funnel.py`: the `_membership_at` docstring states the half-open range.
- **New tests** (hand values from the issue, re-derived here; the three refusals observed red
  first, the six pins green as controls):
  - `test_revision_selection.py`, section "the full tie" with the hand key, `TIE_HASH` and the
    helper `_tie_revision`: R1 `test_a_full_tie_of_two_revisions_that_differ_in_interval_end_is_refused`,
    R2 `test_an_exact_copy_of_a_revision_is_not_refused`,
    R3 `test_receipt_metadata_makes_no_conflict_and_never_replaces_the_selected_revision`,
    R4 `test_a_revision_ready_later_with_another_interval_end_is_selected_not_refused`,
    R5 `test_the_daily_tie_is_refused_through_select_daily_bars`,
    R6 `test_a_pair_that_never_competes_is_not_refused`,
    R7 `test_the_refusal_is_independent_of_list_order_and_of_a_third_revision` (both a winning
    and a losing third revision, all six orders each), and from the built-in review
    `test_revisions_of_different_logical_keys_never_tie` (a revision of another instrument,
    price basis or interval start with the same order keys and another end is a different
    bar: both selected, nothing refused; its mutant observed surviving before the test).
  - `test_daily_funnel_boundaries.py`: V1 `test_a_membership_ending_at_as_of_has_ended` (the
    two missing sector features asserted as a set, the names the fixture pins use), V2
    `test_a_successor_membership_starting_at_as_of_holds_the_sector_at_as_of`; the comment of the
    existing membership pin now points to them.
  - **Count:** 805 → 815 without a database (10 new items), 908 → 918 with one.
- **Red observed.** With the nine tests and no code change: `3 failed, 36 passed`, R1, R5 and R7
  each `Failed: DID NOT RAISE <class 'swing.calculation.contracts.ContractError'>`; R2, R3, R4,
  R6, V1 and V2 green. After the code: `39 passed`.
- **Mutants** (a scratch `-p mutant_hook` import hook, one string replaced at import, a marker
  file for liveness; over `test_revision_selection.py` and `test_daily_funnel_boundaries.py`, 39
  items). The first run reported "2 errors" at collection for three mutants: a harness defect,
  the `module::old::new` spec separator swallowed the trailing colon of the three anchors that
  end in one, so the compiled line was invalid; the module, anchor and replacement became three
  variables, and a compile check under the project Python showed all six mutants compile. The
  second run: the no-op control SURVIVED with the hook live (`39 passed`); the known control
  (`session.close_at <= cutoff` to `<`) KILLED by the cutoff-session test; the 2026-09-27 survivor
  `order > _revision_order(current)` to `>=` KILLED by R3; the refusal disabled (`and False`)
  KILLED by R1, R5 and R7; the other survivor `as_of < m.valid_to` to `<=` KILLED by V1 and V2;
  the check keyed by `content_hash` instead of the order key (open point 2's rejected option)
  KILLED by R4.
- **Review** (`mattpocock-skills:code-review`, two read-only subagents over `git diff HEAD`; the
  issue body as the spec).

  | Finding | Axis | Action |
  |---|---|---|
  | the ADR said the six orders beside a losing third revision gave "four different selections"; they select `a` three times and `b` three times | both | corrected |
  | the ADR section (53 lines) repeated the rule, the seams and the mutants the worklog holds, against the short section of decision 4 | spec | trimmed to the four decisions, the replaced sentences and the status |
  | ADR decision 2 said "the later `ready_at` winning" where the greater order key wins | standards | corrected |
  | V1 asserted the `missing` tuple in the order the engine emits it, an order no text fixes (root "Tests and evidence") | standards (hard) | the assertion names the two sector features of the canonical document as a set, the names the fixture pins of `test_daily_funnel.py` use; the order is not asserted |
  | the module docstring of `test_revision_selection.py` called two sections "the last" | standards | the edges section is "the next", the tie section the last |
  | R3's comment credited decision 1 alone for the copy pin, which serves the mutant criterion | spec (minor) | the comment names the decision's stated consequence and the mutant the pin kills |
  | `timedelta(microseconds=1)` spelled twice beside `MICROSECOND`; `JANUARY_FIRST` defined mid-file; `ended` naming a sector beside the snapshot `ended`; `ends` naming the map | standards (judgement) | `MICROSECOND` reused; the constant moved to the top; `holding` and `other`; `end_by_order` |
  | the re-pin rule as a parenthetical splitting the golden-master sentence | standards (judgement) | its own sentence at the end of that bullet |
  | the three order keys spelled in the error text apart from `_revision_order`; `_tie_revision` beside `conftest.hand_bar_revision`; three explicit pair loops beside `permutations` | standards (judgement) | kept: a fourth key is out of scope, per-file builders are the norm, the pairs read as the issue lists them |
  | edits beyond the issue's literal list: the design index row and link, the design 02 clarification line | spec (scope) | kept: the index names every addition, the row replaces "wait for #20"; named here |
  | the worklog entry held placeholders at review time | both | this entry, completed after the review |
  | every hand value of R1–R7, V1 and V2 re-derived by the spec reviewer agrees with the issue and the decided points; `TIE_HASH` recomputed by the standards reviewer equals the literal | both | none |
  | **The built-in `/code-review` (high)**, run inline on the working tree on the owner's ask after the two-axis review: no correctness bug (the guard order-independent by construction, the hash without `interval_end`, the database comparing it, the replay mapping the error to `non_reproducible`, no downstream reader of the receipt metadata); five improvements below | built-in | |
  | no test pins that the guard is scoped per logical key; a mutant keying the map on the order tuple alone survives R1–R7 | built-in | the per-key test added; the mutant `m5-key-dropped` survived before it (`39 passed`) and is killed by it |
  | the error names the key but not the two conflicting ends | built-in | the text ends with both ends in canonical instant text; the key criterion is unchanged |
  | the `series.py` docstrings cite the Pre-feed section, while the every-pair decision lives in the #20 section | built-in | the docstrings cite the #20 section |
  | the map keeps one `(BarKey, order)` entry per competing revision; a narrower key or nesting under `by_start` would save memory | built-in | kept: the tuple holds a reference to the existing frozen key and one entry per competing revision either way; see Not done |
  | `_tie_revision` repeats `conftest.hand_bar_revision`, which pins one fixed key | built-in | kept, as for the standards reviewer's same finding; see Not done |

- **Records.**
  - ADR: "Revision tie refused and the membership `valid_to` pin (2026-09-30, issue #20)": the
    four decisions, the rule in code, the seams and mutants, open point 3 for #16's sub-issue
    (a) and the replaced sentences (the Pre-feed Status, the #19 "wait for #20").
  - `docs/design/02-data-model.md` (the `sector_membership` and `bar_revision` rows, one
    clarification line), `docs/design/README.md` (the funnel row's annotation and the `[t20]`
    link), `tests/reference/README.md` (the revision-selection bullet, the comparison-edges
    bullet's boundaries line and its closing sentence, and the re-pin rule at the golden-master
    clause the 2026-09-30 round could not write), and this entry with its index row.
  - Open point 3, for #16's sub-issue (a): backfilled history with simulated times gives
    overlapping downloads equal order keys, so equal content passes as a copy and a different
    `interval_end` is refused.
- **Commit split** (on the owner's ask of 2026-09-30, "do them accordingly", as #19):
  (1) `f5264a3`, V1, V2 and the `_membership_at` docstring, a test-only pin of current
  behaviour; (2) `759c0c5`, `series.py` with its tests and docstrings; (3) the documents and
  this entry.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, `make` as `make -C <repo> UV=…` under `ulimit -u` (the measured
thread count plus 500) and `timeout`. Database output was read through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `gh issue view 20 --repo onurqnel/swing-trade`, then `--comments` | 0; 0; 0 | seven files; the body; no comment |
| `git log --oneline -3`; `git status --porcelain`; `git rev-parse HEAD origin/main`; `git diff ac8c04b HEAD -- series.py funnel.py \| grep 'membership_at\|valid_to\|_revision_order'` | 0; 0; 0; 1 | `2135a5c` on top; clean; equal; no hunk on the two edges |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `db Exited (0) About an hour ago` |
| `uv run --frozen --offline python p1_tie.py`; `… p2_membership.py` | 0; 0 | the two blocks under "Measured" |
| `printf … \| sha256sum` (the closed and the open document); `python3` stdlib probes; `wc -lm` on design 02 | 0; 0; 0 | `1c4c6751…88a6`, `a8d8768e…2873`; 6 orders, the stored value, hashable; `161 14331` |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `805 passed, 103 skipped in 29.86s` |
| `uv run … ruff format` on the two test files; `… ruff check` on them | 0; 0 | `2 files reformatted`; `All checks passed!` |
| red: `uv run … pytest test_revision_selection.py test_daily_funnel_boundaries.py -q` (tests, no code) | 1 | `3 failed, 36 passed`: R1, R5, R7 `DID NOT RAISE` |
| after the code: `ruff format` (`2 files left unchanged`); `ruff check`; the same pytest | 0; 0; 0 | `39 passed in 1.41s` |
| `uv run … pytest` over `test_aggregation.py`, `test_daily_funnel.py`, `test_daily_funnel_robustness.py`, `test_reclaim.py`, `test_replay.py`, `test_fixture_reference_examples.py` | 0 | `206 passed in 22.13s` (the golden master held) |
| `zsh run_mutants.sh` (first run, `MUTANT_SPEC` with `::`) | 0 | no-op SURVIVED; three mutants `2 errors` at collection (`SyntaxError`), the harness defect under "Mutants" |
| `uv run … python debug_mutant.py mutants.txt` | 0 | all six mutants compile under the project Python |
| `zsh run_mutants.sh` (second run, three variables) | 0 | no-op `SURVIVED (exit 0, hook live) 39 passed`; the five others `KILLED` by the cases under "Mutants" |
| `python3 check_links.py` over design 02, the design index and the reference README (before the ADR section) | 1 | `74 relative links checked, 1 missing`: the `[t20]` anchor, not yet written |
| after the ADR section: `check_links.py` over the ADR and the three documents | 1 | `130 relative links checked, 2 missing`: the utc-v1 non-link `Z\|+hh:mm\|-hh:mm` and this entry, not yet written |
| `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `182 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.54ms` |
| `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'`; `git diff HEAD -- tests/reference/golden_master.py \| wc -l`; trailing-space grep over the eight changed files | 0; 1 (count 0); 0 (`0`); 1 | no whitespace error; no marker; the golden master unchanged; no match |
| `make … LOAD_ENV=: test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `814 passed, 103 skipped in 29.95s` |
| `docker compose … up -d --wait --wait-timeout 60 db`; `… ps db` | 0; 0 | `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900` | 0 | `917 passed in 116.02s` |
| `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc` (count of `swing_test_%` databases); `docker compose … stop db`; `… ps -a db` | 0; 0; 0 | `0`; `db Exited (0) Less than a second ago`, the state it was found in |
| `code-review` standards and spec subagents | completed | the findings in the table above |
| after the review: `python3 edit_review.py`; `python3 edit_review2.py`; `ruff format` on the three Python files; `ruff check src tests` | 1; 0; 0; 0 | the first script applied the ADR, the R3 comment, the docstring and `MICROSECOND` edits and stopped at `("S5-PIVOT", holds)`, which ruff had wrapped onto its own line; the second applied the rest; `1 file reformatted`; `All checks passed!` |
| between the two scripts: `uv run … pytest` (the two files); `zsh run_mutants.sh`; `make … check`; `make … LOAD_ENV=: test` | 0; 0; 0; 0 | `39 passed`; five mutants as before, m4 `2 errors, hook NOT-LIVE` because its anchor already named the not yet renamed map; the same five check lines; `814 passed, 103 skipped in 30.56s` |
| after both scripts: `uv run … pytest` (the two files); `zsh run_mutants.sh` (final code, the `end_by_order` anchor) | 0; 0 | `39 passed in 2.46s`; the no-op `SURVIVED (exit 0, hook live) 39 passed`, the five others `KILLED` by the same cases as in the second run |
| final tree: `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `183 files already formatted` (182 before this entry existed), mypy `Success: no issues found in 87 source files`, the `Validated …` line, `All matched files use Prettier code style!` |
| final tree: `make … LOAD_ENV=: test` (the CI form), `timeout 600` | 0 | `814 passed, 103 skipped in 28.57s` |
| final tree: `docker compose … up -d --wait --wait-timeout 60 db`; `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900`; the `swing_test_%` count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0; 0; 0 | `Healthy`; `917 passed in 116.85s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| final tree: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry; `git diff HEAD -- tests/reference/golden_master.py \| wc -l`; trailing-space grep over the ten changed files; `check_links.py` over the six documents; `wc -lm` on design 02; the ADR section's line count | 0; 0; 1; 1 (count 0); 0 (count 2, its own mentions); 0 (`0`); 1; 1; 0; 0 | `Resolved 34 packages in 0.52ms`; no whitespace error; nothing printed (the sides differ); no marker; the golden master unchanged; no match; `200 relative links checked, 1 missing`, the utc-v1 non-link `Z\|+hh:mm\|-hh:mm`; `163 14825`; 42 lines |
| grep for `passw`, `secret`, `token`, `api key`, `PRIVATE` over `git diff HEAD` and this entry | 0; 0 | one match each, both prose: a design 02 context line naming secret-scrubbed request metadata, and this entry's `grep -iv password`; no value |
| (owner's ask, "do them accordingly") built-in `/code-review high` on the working tree | completed | no correctness bug; the five findings in the table above |
| (owner's ask) `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `✓ built in 221ms`; `12 passed (12.1s)`; no output |
| `zsh run_m5.sh` (the key-scope mutant before the per-key test) | 0 | `m5-key-dropped: SURVIVED (exit 0, hook live) 39 passed` |
| `python3 edit_review3.py`; `ruff format` on `series.py` and the tie test file; `ruff check src tests`; `uv run … pytest` (the two files); `zsh run_mutants.sh` (seven mutants); the error-text probe | 0; 0 (`1 file reformatted`); 0; 0; 0; 0 | applied; `All checks passed!`; `40 passed in 1.37s`; the no-op `SURVIVED (hook live) 40 passed`, the six others `KILLED`, m5 by the per-key test; `two revisions of HAND\|hand\|1m\|2026-08-28T13:30:00.000000Z\|raw tie on ready_at, received_at and content_hash but differ in interval_end: 2026-08-28T13:31:00.000000Z and 2026-08-28T13:32:00.000000Z` |
| final tree after the built-in review: `make … check`, `timeout 900` | 0 | the same five check lines, `183 files already formatted` |
| final tree: `make … LOAD_ENV=: test` (the CI form), `timeout 600` | 0 | `815 passed, 103 skipped in 34.47s` |
| final tree: `docker compose … up -d --wait --wait-timeout 60 db`; `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900`; the `swing_test_%` count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0; 0; 0 | `Healthy`; `918 passed in 139.86s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| final tree: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff HEAD \| grep -c 'ponytail:'`; `git diff HEAD -- tests/reference/golden_master.py \| wc -l`; trailing-space grep over the ten changed files; `check_links.py` over the six documents; `wc -lm` on design 02 | 0; 0; 1; 1 (count 0); 0 (`0`); 1; 1; 0 | `Resolved 34 packages in 0.46ms`; no whitespace error; nothing printed (the sides differ); no marker; the golden master unchanged; no match; `200 relative links checked, 1 missing`, the utc-v1 non-link; `163 14825` |
| (owner's ask) `git commit` ×2 in the planned split: V1, V2 and the `_membership_at` docstring; `series.py` with its tests | 0; 0 | `f5264a3`; `759c0c5` |
| (owner's ask) `git commit` (the records); `git push origin main`; `git rev-parse HEAD origin/main` | 0; 0; 0 | `11d9f24`; `2135a5c..11d9f24  main -> main`; both `11d9f241d7cc2e314a8eb3246f05be2d6e71043a` |
| (owner's ask) `gh run watch 36778582078 --exit-status`; `gh run view … --json status,conclusion,headSha`; `… --log`, the result lines | 0; 0; 0 | `completed success` on `11d9f241…`; `All checks passed!`, `183 files already formatted`, `Success: no issues found in 87 source files`, the `Validated …` line, Prettier clean, `815 passed, 103 skipped in 51.25s` |
| (owner's ask) `gh issue close 20 --reason completed --comment …`; `gh issue view 20 --json state,stateReason,closedAt` | 0; 0 | `Closed issue onurqnel/swing-trade#20`; `CLOSED COMPLETED 2026-09-30T21:20:35Z` |
| `sed` on the M2-06 row of `docs/design/06-mvp-scope.md`; `grep -c '\| open \|'` on it | 0; 1 (count 0) | the row reads `closed`; no open row |
| after the row and this record: `make … check`; `git diff --check`; trailing-space grep on the two changed documents; `check_links.py` over them and the ADR | 0; 0; 1; 1 | the same five check lines; no whitespace error; no match; `1 missing`, the utc-v1 non-link |

## Not done

- **Committed, pushed and closed on the owner's ask ("do them accordingly"):** `f5264a3`,
  `759c0c5` and `11d9f24` were pushed as `2135a5c..11d9f24`, CI run 36778582078 green; #20 is
  closed as completed with a summary comment, and the work-order row M2-06 reads `closed` in
  the commit that holds these lines, whose own push and CI run are not recorded here. No
  work-order row is open, so the next issue is the owner's call.
- **Two built-in review findings kept as they are:** the tie map keys on `(BarKey, order)`, a
  reference to the existing frozen key and one entry per competing revision, which a narrower
  key would not reduce; `_tie_revision` stays a per-file builder beside
  `conftest.hand_bar_revision`, which pins one fixed key and takes no feed or timeframe, as the
  other reference files build their own bars.
- **Open point 2 stays open on purpose:** one content hash with two interval ends and different
  receipt times is decided by the order keys, so the engine stays more permissive than the
  database's re-delivery check on that pair; R4 pins that and the mutant keyed by content hash
  shows what taking the point would change.
- **The issue's out-of-scope items are untouched:** a fourth order key, the loader or the archive
  refusing the pair earlier, `series.py:61` (assessment finding 15), the three error texts that
  understate their check, and the sector cut.
- **The expiry guard of `_freeze` (`funnel.py:1006`) stays unpinned:** unreachable, as the issue
  and the 2026-09-27 entry say.
- **The first mutant run's three collection errors** were a harness defect, not a kill; the
  corrected run above is the evidence. **The harness and the probe scripts are not versioned;**
  they sit in the session scratchpad, and their output above is the record.
- **The 2026-09-27 entry's "Not done"** is not reworded; its two edges that needed words are now
  pinned, as `tests/reference/README.md` says.
- **`ponytail:` markers:** none added.
