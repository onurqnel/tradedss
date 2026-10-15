# 2026-10-15: Issue #41: `report-v3`, the report of `canonical-output-v2` results

## Work

- **Read** (`/work-issue 41`): the root, `reporting/` and `replay/` `CLAUDE.md`; issue #41 (M3-08)
  and its three comments (the notes from #37, #38 and #40); `docs/current-decisions.md` (Deferred
  and the funnel, replay, CLI and reporting areas), the ADR `decimal-v1`, `utc-v1` and 2026-10-07
  sections; the reporting row of the design index with design 07; the two entries of 2026-10-15. A
  planning-with-files plan (`.planning/2026-10-15-issue-41/`) carried the issue through the session;
  its decisions and probes are carried here and into the ADR, and the plan was deleted.
- **Decision round** (one AskUserQuestion round, each the recommended option; ADR section
  "`report-v3` (2026-10-15, issue #41)"): D1 `report-v3` for a run recorded as
  `canonical-output-v2`, report-v2's document plus keys; D2 the market as its own section after the
  banner, its verdict only a market reason stage 5 recorded; D3 the proposed label texts, labels
  only where the issue lists them; D4 the builder seam with hand v2 results, case 9 a sha256 pin.
  One refinement in the code: each market leg carries its own `missing` names, where D1's sketch
  had one list for the section.
- **The four interim tests** of #36, #37 and #38
  (`test_a_v2_row_with_a_null_value_is_refused_naming_the_version`, its replay twin,
  `test_a_v2_row_context_block_changes_no_byte_of_either_report`,
  `test_the_reference_levels_beside_a_v2_event_change_no_byte_of_either_report`) seemed to clash
  with criterion 9 ("every existing `test_reporting.py` test passes unedited"), since they pin the
  interim behaviour this issue replaces. Each builds its record with `_record()`, the v1 contract
  version, and changes only the snapshot's; with the layout chosen from the recorded version, as
  the issue says, they stay green unedited and now pin that a run recorded as v1 shows no v2
  content and still refuses a null row value. Their docstrings' "until #41" is left unedited.
- **Measured before writing code** (`uv run --frozen --offline python`, tree `8777def`, clean):
  - the one escaping builder: `_text("<script>alert(1)</script> \"q\" 's' &")` gives
    `&lt;script&gt;alert(1)&lt;/script&gt; &quot;q&quot; &#x27;s&#x27; &amp;`, and `_cells_markup`
    of a `ValueCell` named `<script>` gives `<div>&lt;script&gt; = 1.00000000 ratio</div>`;
  - `date(2026, 7, 16).isoformat()` is `2026-07-16`, and a tz-aware `datetime` is an instance of
    `date` (behind the review's instant guard below);
  - the issue's hand numbers, half-even to eight decimals: 5102/51 = 100.03921569, 4/345 =
    0.01159420, 10/339 = 0.02949853, 16/65 = 0.24615385 (case 6's base width), 40400/400 =
    101.00000000;
  - case 9's fixed-input v1 report (the scratch script `case9_measure.py`: `test_replay`'s archive,
    `_record` and run `run-original` at `STARTED_AT`, the shipped setup and a hand `Provenance`,
    its result hash `BASELINE_RESULT_HASH`): `report.json` 77,446 bytes, sha256
    `6fd7ec83eac5dff2a3f56f7cf28a58574d55c98ecb92321bf715e849064064c0`; `report.html` 79,233 bytes,
    sha256 `61608168ac512380a75a40326f4131bef3d6aa0c7aa857ce566f935e80b7a336`. The same script on the
    tree after the change, twice (after the first green and after the review round), printed the
    same two hashes, and `cmp` found both files byte-equal to the first run's.
- **Test first** (`tests/reference/test_reporting.py`, at `build_original_report` /
  `build_replay_report` to `report_json_bytes` / `report_html_bytes`, on hand v2 results with a v2
  record). Case 9 first, green on the untouched `src/` (`30 passed`). Then one slice per case, each
  observed red before its code: 1 (`'report-v2' == 'report-v3'`), 2, 3, 4 (`IndexError`), 6, 5 (the
  #36 refusal), 7 (`KeyError: 'reference_levels'`). Cases 8 and 10 were green on their first run,
  since the replay builder shares `_result_parts` and the labels already existed, so their red was
  observed on the untouched code: a `git worktree` of `8777def` with the new test file copied in,
  run with `PYTHONPATH=<worktree>/src` (`swing.reporting.model.__file__` printed from the
  worktree): `10 failed, 30 passed`, the ten being cases 1 to 8 and 10 (case 7 parametrized twice),
  the thirty the 29 existing tests and case 9. The final file there: `11 failed, 30 passed`, the
  eleventh the review's instant guard. Two of the agent's own assertions were wrong, not the code:
  `volatility_close =` matched inside `max_volatility_close =`, and a list assumed the insertion
  order of the canonical JSON's sorted `stage_counts` object; both were tightened.
- **Expected values** are hand ones: the issue's numbers and derivations (written into each test's
  docstring), the owner's label texts typed in the test, the engine's names and reason sentences
  read from the issue and `templates.py`'s existing sentences typed again. Case 8 compares the
  replay with the original and with case 1's typed market section and case 7's typed levels. The
  two sha256 literals of case 9 are regression pins measured from the reporting code before #41,
  under the golden master's rule (review round below).
- **Code** (`src/swing/reporting/` only): `model.py` picks the layout from the run's recorded
  contract version (`_report_version`), builds `MarketSection` and its two `MarketLeg`s from the
  first stage-5 evaluation's values, threshold and `missing` names and the recorded market reason
  (the engine's names as constants, since `reporting/CLAUDE.md` forbids importing `funnel`), labels
  the context stage cells, thresholds, stage counts and sector rows, keeps a v3 row's null values
  as missing names (`ranking_missing`), and maps the #37 block (`ContextBlock`) and the #38 levels
  (`LevelsCell`); `computed_text` also writes a session date as ISO text and refuses an instant.
  `render.py` writes report-v3's keys only in a report-v3 or where a label is set, so a report-v2
  keeps its bytes; the HTML gains the market section after the banner, the labels (a label every
  cell of a column carries heads it, another follows its cell), the block's table and the levels.
  `templates.py` holds the new fixed texts; `artifacts.py`'s docstring names report-v3.
- **Review** (step 5, the two-axis review with the issue as its spec): Standards found the missing
  worklog (this entry), the engine-produced pins without the re-pin rule, a `datetime` accepted by
  `computed_text`, and smells; Spec found every criterion implemented and tested, the untested null
  `base_width` path and sector-row HTML header, an imprecise market sentence, relation-heavy case
  8, and doc wording. A second AskUserQuestion round, each the recommended option: R1 the sentence
  becomes "No stage-5 evaluation records a market reason: a passing market records none, and a
  reason that takes precedence in stage 5 can hide one." (a later known failure, such as a split's,
  also hides a market `bars_missing`); R2 the two report pins follow the golden master's rule.
  Acted on: R1 (test red, then green), the instant refused (`test_an_instant_in_a_context_block_is_refused_never_written_as_a_date`,
  red, then green), the `ComputedText` docstring, one `_optional_key` helper for the optional keys,
  the names `_labelled`, `_cell_markup` and `_value_or_missing`, `_thresholds` without an unused
  default, the null `base_width` and the sector-row header asserted, case 8 against typed values,
  and the docs' "only where it applies" wording (the ADR section and `development.md`).
- **Docs**: the dated ADR section "`report-v3` (2026-10-15, issue #41)"; `docs/current-decisions.md`
  (the reporting versions, the artifact contracts and the link, the M3-08 Pending line removed; 450
  lines and 34,989 characters, within the view's 450 and 35,000); the reporting row of the design
  index (design 07's "Market gate" and "Stop reference levels", the ADR link); the `report.json`
  row of `docs/development.md`; the `test_reporting.py` passage of `tests/reference/README.md`.
- **Review 2** (the owner's correctness review of 2026-10-15, read as lead): the tree's five hashes
  held before and after the session's restart. Every report the non-database suite renders at
  `8777def` and on the tree was dumped through `report_json_bytes` and `report_html_bytes` (85 common
  renders, 0 differing, the 35 extra from this issue's tests), and the database suite's too (151
  common; the only structural differences the eight report-v3 renders of #39's C1 run and of the
  run-defaults version test's switch definition; 40 renders of 13 CLI tests differ only by minted
  run ids, the wall clock, the dirty flag and a temp path, shown byte by byte with those masked); the
  #40 C1 run adds only `universe.index_ids` and stays v1. Case 9's script printed the two pins on
  both trees and `cmp` found the files equal; the final test file on a worktree of `8777def` gave
  `11 failed, 30 passed` again. #39's C1 run was kept and read: `report-v3`, the market section
  first with 75.90000000 above 73.45000000 and 16.99000000 below 17.00000000, the labels only where
  the issue lists them, SYN-A1's event with 99.50000000, 99.20000000 and 100.03088889, the replay
  the same. Ten hand evaluations probed the verdict rule (the first-row read of the values and the
  any-row read of the reason agree for every engine result, and the any-row read is needed), then
  the escaping of hostile names, the key set and its order, `_el`'s constant tags, `_STYLE`, and
  decimal-v1 and utc-v1 at the new reads: 26 checks. 42 in-memory mutants over this file: a control
  and 35 more killed, 6 survived; five were test gaps and five tests now kill them (the volatility
  reason, `bars_missing` naming no market value, a reason on a later stage-5 row alone, a missing
  index leg, the EMA reference by name); the sixth, the last stage-5 row read instead of the first,
  is equivalent for every engine result. The built-in `/code-review max`: its fork returned before
  its lead phase and the session limit cut its ten finders; after the reset the ten angles were
  re-run from their prompts and their 35 candidates verified serially: no reachable wrong output;
  three finders and the lead's own probe converge on a v2 stage-5 row naming no market value, which
  renders two empty legs (hand inputs only: the loader, the engine and the replay's compatibility
  check exclude it); the rest are cleanups and design points. Taken (one AskUserQuestion round,
  each the recommended option): the five tests; two stale comments in `model.py` corrected (stage 5
  runs for every universe member; a later known failure also hides a market reason); one ADR
  sentence and the README's clause naming the two pins as renderer-produced regression pins the
  root rule does not cover, like the baseline hash. Not taken: a `ContractError` for that stage-5
  row, the rename of the cell-level `context` label key, the finders' simplifications and the test
  module's duplications (part C or later). `make web-build`, `make web-test` and
  `make compose-check` ran (below).

## Verification (with exit codes)

Machine-local overrides as in the #40 entries (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the thread count measured inline plus 1,000). The
database output passed through `grep -iv password`, and `swing_test_%` was counted around each
database run.

| Command | Exit | Result |
|---|---|---|
| the probes above (`uv run --frozen --offline python -`) | 0 | the values listed under "Measured before writing code" |
| `case9_measure.py` before any change (`PYTHONPATH=tests/reference`, piped through `grep -v VIRTUAL_ENV`) | – | the two hashes above; the script's last line printed, its own exit not captured (the pipe's `grep` returned 0) |
| `pytest tests/reference/test_reporting.py` after case 9, before any `src/` change | 0 | `30 passed` |
| each slice's case alone, before its code (cases 1 to 7) | 1 | one failure each (case 7 two), the message as listed under "Test first" |
| the file after each slice | 0 | `31 passed` to `40 passed` |
| the new file on a `git worktree` of `8777def` (`PYTHONPATH=<worktree>/src`), then the final file | 1; 1 | `10 failed, 30 passed in 1.46s`; `11 failed, 30 passed in 1.35s` |
| `ruff check` on the change, `mypy` | 1, 0; 0 | one E501 in a comment, then `All checks passed!`; `Success: no issues found in 88 source files` |
| `make … check` (pass 1) | 2; 0 | an E501 in `render.py`'s re-wrapped docstring; then `All checks passed!`, `240 files already formatted`, mypy and the web check |
| `make … LOAD_ENV=: test` (pass 1) | 0 | `1097 passed, 112 skipped in 50.37s` (1,086 before, plus eleven) |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `swing_test_%` | 0; 0 | `Healthy` (the database was stopped, as C1's entry left it); 0 |
| `SWING_REQUIRE_DATABASE=1 make … test` (pass 1, `run_in_background`, `timeout 1500`) | 0 | `1209 passed in 175.14s (0:02:55)`, no skip (1,198 before); `swing_test_%` 0 after |
| `uv … lock --check --offline`; `git diff --check` (pass 1) | 0; 0 | `Resolved 34 packages`; no output |
| the review round's two tests before their code; the file after | 1; 0 | `2 failed, 39 passed`; `41 passed`, and `41 passed` after the clean-ups and the strengthened cases |
| `make … check` (pass 2) | 2; 0 | an E501 in case 1's new expected text, shortened; then `All checks passed!`, `240 files already formatted`, mypy and the web check |
| `case9_measure.py` on the final tree; `cmp` of both files with the first run's | 0; 0 | the same two hashes (`result hash is the golden master: True`); no output |
| `make … LOAD_ENV=: test` (pass 2, `run_in_background`) | 0 | `1098 passed, 112 skipped in 53.13s` (pass 1 plus the instant guard) |
| `swing_test_%`; `SWING_REQUIRE_DATABASE=1 make … test` (pass 2, `run_in_background`, `timeout 1500`); `swing_test_%` | 0; 0; 0 | 0; `1210 passed in 178.14s (0:02:58)`, no skip; 0 |
| `docker compose … stop db`; `… ps -a db` | 0; 0 | `Stopped`; `Exited (0) Less than a second ago` |
| `git worktree remove --force` of the `8777def` worktree; `git worktree prune`; `git worktree list` | 0; –; – | removed; the main tree alone (exits not captured) |
| after the plan's deletion and this entry's last edit: `make … check`; `uv … lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 0; 1 | `All checks passed!`, `241 files already formatted` (this entry the 241st), `Success: no issues found in 88 source files` and the web check; `Resolved 34 packages`; no output; nothing printed |
| the review (the owner's prompt, the same day): the dump of every rendered report over the non-database suite on a `git worktree` of `8777def` (`PYTHONPATH=<worktree>/src`, the plugin's header naming the worktree's `swing`) and on the tree; the comparison | 0; 0; 0 | `1086 passed, 112 skipped`; `1098 passed, 112 skipped`; 85 common renders, 0 differing, 35 tree-only from this issue's tests |
| the same with the database (`SWING_REQUIRE_DATABASE=1 make … test`, the worktree's tests and `src` through `PYTEST_ADDOPTS` and `PYTHONPATH`, `.env` inside make); `swing_test_%` after each; the comparison | 0; 0; 0; 0; 1 | `1198 passed`; `1210 passed`; 0; 0; 151 common, 8 expected report-v3 renders, 40 differing (the next row), 35 tree-only |
| the 13 differing CLI tests' report bytes on both trees (`test_cli_demo.py`, `test_mvp_acceptance.py`); `swing_test_%` after each; the masked comparison | 0; 0; 0; 0; 1 | `35 passed` twice; 0; 0; 54 files: 10 identical, 4 differ by minted run ids alone, 36 by the clock, the dirty flag and a temp path alone, 4 the gated run's report-v3 |
| `case9_measure.py` on the tree and on the worktree (`PYTHONPATH=<worktree>/src:<worktree>/tests/reference`); `cmp` of each pair | 0; 0; 0; 0 | the same two hashes and lengths on both; no output |
| the final test file on the worktree (`swing.reporting.model` loaded from it) | 1 | `11 failed, 30 passed in 1.68s` |
| #39's C1 test alone with `--basetemp` kept (`SWING_REQUIRE_DATABASE=1 make … test`); `swing_test_%` | 0; 0 | `1 passed, 30 deselected in 4.81s`; 0 |
| the probes of items 3 to 5 (`uv run --frozen --offline python`) | 0 | 26 ok |
| the 42 mutants over this file, four at a time; the six survivors against the file with the five new tests | 0; 0 | 36 killed, 6 survived; M6, M20, M21, M22 and M30 killed (`1 failed, 45 passed` each), M8 `46 passed` |
| `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `built in 312ms`; `12 passed (12.3s)`; the command line alone |
| after the review's edits: `pytest tests/reference/test_reporting.py`; `make … check`; `make … LOAD_ENV=: test`; `swing_test_%`; `SWING_REQUIRE_DATABASE=1 make … test`; `swing_test_%`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0; 0; 0; 0 | `46 passed`; `All checks passed!`, `241 files already formatted`, mypy and the web check; `1103 passed, 112 skipped in 50.27s`; 0; `1215 passed in 170.54s (0:02:50)`; 0; `Resolved 34 packages`; no output |
| after this entry's Review 2 edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `241 files already formatted`, mypy and the web check; no output; nothing printed |
| `git add` (7 files) and `git commit` "Add report-v3, the report of canonical-output-v2 results (issue #41)"; `git add` (5 files) and `git commit` "Record issue #41: …"; `git status --porcelain` | 0; 0; 0 | `cb12862`; `f54b7e1`; empty |
| `gh repo view --json visibility`; `git push origin main` | 0; 0 | `PRIVATE`; `8777def..f54b7e1 main -> main` |
| `gh run list --branch main --commit f54b7e1…`; `gh run watch 38777347093 --exit-status`; `gh run view 38777347093 --json status,conclusion,headSha`; `gh run view 38777347093 --log` | 0; 0; 0; 0 | the run on the first try; `✓ Complete job`; `completed`, `success`, `f54b7e1`; `All checks passed!`, `241 files already formatted`, `Success: no issues found in 88 source files`, `1103 passed, 112 skipped in 90.27s (0:01:30)` |
| the closing comment's fact check (a read-only agent against this entry, the logs and the code); the hygiene grep on the draft; `gh issue close 41 --reason completed --comment …`; `gh issue view 41 --json state,stateReason,closedAt,comments`; the posted body against the draft | –; 1; 0; 0; 0 | 0 wrong, 1 unsupported and 5 imprecise phrases, each reworded before posting; nothing found; `Closed issue`; `CLOSED`, `COMPLETED`, `2026-10-15T17:38:21Z`, 4 comments, the last `issuecomment-6198383210`; equal with trailing newlines stripped |
| `docs/design/06-mvp-scope.md`: M3-08 `open` → `closed`, blocked-by `–`; `wc -m` | 0; 0 | the row; 14,504 characters |
| after this entry's close-out edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `241 files already formatted`, mypy and the web check; no output; nothing printed |

## Not done

- **The follow-ups C1 and C5**: pending at this entry's close-out, each with its own entry,
  commit and CI run.
- **`ponytail:` markers**: none added (`git diff HEAD` searched again after the review's edits: 0 lines).
- **D4's engine-to-report case** (test_replay's case-7 `leader_reclaim` run rendered) and **D3's
  labels on the row's sector relative strength, base width and median dollar volume**: not chosen
  in the decision round. #42 builds the first `leader_reclaim` run through `swing demo`, the first
  report-v3 end to end.
- **Review smells left as judgement calls**: the `v3` flag passed to four builders (two versions
  only, so no layout object); `Report.version` a `str` like `REPORT_VERSION` before it;
  `_value_or_missing` naming a null row value from its field, the same literal as the model's
  `ranking_missing`; `_market_section` reading the values through `_stage_cell`, the one cell
  conversion. The Spec note that case 6's v1 check pairs a v2 snapshot with a v1 record (a pairing
  replay refuses) stands as written: case 9 pins a real v1 run. The second review's finders added
  simplifications (the levels markup, `_page`'s appends, the derivable fields of `LevelsCell` and
  `ContextBlock`, the market closures, `Report.version` as a property, one helper for the missing
  names) and the test module's duplications; the owner left them, with a `ContractError` for a v2
  stage-5 row naming no market value and the rename of the cell-level `context` label key, for
  part C or later.
- **The interim tests' docstrings** ("until #41"): left unedited, as criterion 9 asks; the
  review's round did not choose their rewording (C6).
- **Part C items not chosen in the review's round**: labels on the row's context values (C2), the
  smells above (C3), the design index at 16,075 characters (C4), the docstrings (C6) and the test
  module's reuse; chosen: the real report-v3 pinned (C1) and the note for #42 (C5).
