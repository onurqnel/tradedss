# 2026-10-13: Issue #38: stop reference levels and the session VWAP beside each v2 reclaim event

## Work

- **Trigger.** M3-05 (#38), the first open work-order row; worked as `/work-issue 38`. Read first:
  the root `CLAUDE.md` and the `calculation`, `replay` and `reporting` directory files, the issue
  (no comments), `docs/current-decisions.md` (Deferred and the touched areas), the ADR `decimal-v1`,
  `utc-v1`, 2026-10-07, 2026-10-10 and #37 sections, the per-area table, design 07, the last two
  entries (#37 C4 and C8) with the main #37 entry, and the bodies of #41 and #42 for what they take
  from this issue (neither fixes the document shape). The issue's line references, written at
  `8c2b648`, have drifted: the ADR's "Stop reference levels" bullet is now
  `docs/architecture-decisions.md:2163-2167`, design 07's "Stop reference levels" `:158-167` and
  "Output and data contracts" `:169-181`, and at HEAD `SetupInstance` is `types.py:212-227`,
  `SignalEvent` `:566-600`, `signal_event_document` `result.py:40-73`, `_walk` `reclaim.py:275-372`,
  `_event` `:424-460`, the stage-5 freeze `funnel.py:1252-1263` and `_freeze` `:1272-1287`. No
  conflict between the issue and the design was found. One session, so no planning-with-files plan.
- **Owner decisions (2026-10-13, one AskUserQuestion round, the grilling skill loaded; each the
  recommended option).** (1) Open point 1: the issue's flat object, under the key
  `reference_levels` (the key name is the agent's): `session_low_to_signal`, `previous_session_low`
  and `session_vwap_to_signal`, each eight-decimal text or null, and one `missing` list, empty
  beside a known VWAP and `["session_vwap_to_signal"]` beside a null one; #37's per-entry
  `{value, unit, missing}` shape was the other option. (2) A dated ADR section for it, over the
  issue's default of none (the root trigger: a decision design 07 leaves open). (3) The seams: the
  engine and the document, plus the hand event key by `sha256sum` and a correction after the
  completeness instant that changes nothing. (4) The Compose database started for the database run
  and stopped after it.
- **Measured before writing code** (`UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv
  run --frozen --offline python <scratch>/probe38.py`, exit 0, under decimal-v1 through
  `numeric_localcontext`, `quantize_contract_value` and `canonical_numeric_text` with the existing
  `features.ratio`, the bar contract and `canonical_json_bytes`; no stage-5 or stage-6 code): W's
  typical price times volume per interval is 151200.00, 148790.00 and 454500.00, through the
  trigger 754490.00 over 15000 shares, 754490/15000 = 50.29933333333333333333333333 unquantized
  and 50.29933333 quantized, with interval 4 50.32814815; the three 30-minute bars (H, L, C, V)
  (50.40, 50.40, 50.40, 3000), (49.80, 49.10, 49.60, 3000) and (50.50, 50.50, 50.50, 9000) give
  754200.00 and 50.28000000; the session low through the trigger is 49.10000000, with interval 4
  48.00000000, for the trigger bar alone 50.50000000 and for intervals 2 and 3 alone 49.10000000;
  case 3 gives 49.00000000 (VWAP 50.29622222, interval 1 still closing at 50.40), case 4 a Σ V of 0,
  no VWAP and the low 49.10000000, case 5 49.05000000 (VWAP 50.29922222). `Decimal(0) /
  Decimal(0)` under `numeric_localcontext` raises a bare `InvalidOperation` (the context does not
  translate it) and `features.ratio(1, 0)` is None, so the VWAP goes through `ratio`. Case 7: ATR20
  (1.00 + 1.65) / 20 = 0.1325 and ε 0.01325000 with `d`'s low 49.35, 0.14 and 0.01400000 with the
  correction's 49.20; EMA50 2552/51 = 50.03921569; the band 50.98675 to 51.01325;
  `EMA_SESSIONS[298]` and `[299]` fall on 2026-07-26 and 2026-07-27, 14:30Z to 21:00Z.
  `make_bar_revision` accepts every minute row of the cases with open = close, and a volume of 0.
  `canonical_json_bytes` writes the object as `{"reference_levels":{"missing":
  ["session_vwap_to_signal"],"previous_session_low":"49.35000000","session_low_to_signal":
  "49.10000000","session_vwap_to_signal":null}}`. The hand instance's 326-byte key document hashes
  to `d337d563…a6a5` under `hashlib` and the shell's `sha256sum`. A defaulted field after the others
  in a frozen slots dataclass constructs and `replace`s.
- **The change.**
  - `src/swing/calculation/types.py`: `SetupInstance.previous_session_low: Decimal | None = None`,
    `d`'s split-adjusted low under the gates key; `ReferenceLevels`, the two lows and the VWAP (None
    without a traded share); `SignalEvent.reference_levels: ReferenceLevels | None = None`, outside
    the key. Every existing construction (`contracts.make_setup_instance`, the hand rows of
    `test_reclaim.py` and `test_reporting.py`) stays unedited.
  - `src/swing/calculation/funnel.py`: under the gates key a stage-5 PASS freezes
    `quantize_contract_value` of `d`'s split-adjusted low into `_SetupValues`, and `_freeze` puts it
    on the instance; no stage-5 value, missing name or snapshot byte changes; the module docstring.
  - `src/swing/calculation/reclaim.py`: `_evaluate_row` passes the row's selected minutes to
    `_walk`; at the trigger `_reference_levels` reads the walked intervals' minutes by their starts,
    as `aggregate_interval` does, and takes the lowest low and `sum((H + L + C) / 3 * V)` over
    `sum(V)` under one policy context through `features.ratio`, each quantized once, beside the
    instance's frozen low; an instance without one gets None; `_event` puts the levels on the draft,
    and `signal_event_key` hashes only the nine identity fields, so they stay outside the key. The
    module docstring.
  - `src/swing/calculation/result.py`: `signal_event_document` writes `reference_levels` only for
    an event that carries it (#37's idiom for the row block), so v1 bytes hold;
    `_reference_levels_document`; the module docstring names the constant below for v2's additions.
    `src/swing/calculation/contracts.py`: one clause of the `CANONICAL_OUTPUT_V2_CONTRACT_VERSION`
    docstring.
  - Tests (8 new items in `tests/reference/test_reclaim.py`): W and its helpers (`Minute`, `_flat`
    and `_minute`, on which `_hand_minutes` now builds; `_hand` with a snapshot and a run id, and
    `_v2_hand` over it on `_v2_snapshot`; `_levels`; `HAND_EVENT_KEY`); cases 1 and 2 in one test;
    case 3; case 5 with both pins; case 6 twice; case 4; case 8; case 7, with the setup-object pin,
    on test_daily_funnel's `_context_inputs` and `_leader_reclaim_definition`, imported as that
    module imports test_setup_definition's constants. The names are those after the review.
  - Docs: the module docstring of `test_reclaim.py` and its passage of `tests/reference/README.md`;
    the ADR section "The reference levels beside each v2 event (2026-10-13, issue #38)";
    `docs/current-decisions.md` (the setup bullet's M3-05 clause, the stage-6 Pending line as its
    rule, the reporting Pending line folded to one line and one link: 450 lines, 34,751
    characters); the Daily funnel, Stage 6 and Replay and verify rows of `docs/design/README.md`.
- **Red, then green** (`… uv run --frozen --offline python -m pytest -q -p no:cacheprovider
  tests/reference/test_reclaim.py -k <selector>`, each slice's tests before its code). Slice 1,
  cases 1 to 3, 5 and 6 at `evaluate_reclaim`: exit 1, `5 failed`, each `TypeError:
  SetupInstance.__init__() got an unexpected keyword argument 'previous_session_low'` (case 6,
  which pins the rule, fails on that field only), then `5 passed` and the file `67 passed`. Slice 2,
  cases 4 and 8 at `signal_event_document`: exit 1, `2 failed` (`KeyError: 'reference_levels'`; the
  object's bytes absent), then `2 passed` and the file `69 passed`. Slice 3, case 7 at
  `evaluate_daily`: exit 1, `1 failed`, the pivot, boundary and ε as derived and `'None' !=
  '49.35000000'` at the frozen low, then `1 passed`, with the funnel, replay, reporting and
  core-contract files `355 passed`.
- **Mutants** (`<scratch>/harness/mutant38.py`, a pytest plugin that loads one module with one
  anchor replaced at import time and writes a liveness marker; `sweep38.py` runs each over
  `test_reclaim.py`): 19 of 19 killed, each by failing tests with the marker written, and the
  control (the anchor replaced by itself) survives with `70 passed`. They take the low from the
  closes, skip interval 1, read the trigger alone or one interval past it, weight the closes, write
  0 for a null VWAP, leave the low or the VWAP unquantized, select the minutes at the raw cutoff
  instead of the completeness instant, hash the levels into the key, give levels to an instance
  without a low, never name the VWAP missing, swap the two lows, never write the object, freeze
  `d`'s raw or total-return low, freeze a low under v1, freeze it unquantized, or freeze the
  boundary.
- **Review** (`mattpocock-skills:code-review`, two read-only agents on `git diff HEAD`; spec the
  issue and the owner's four decisions; standards the root and `calculation` `CLAUDE.md`, the ADR
  `decimal-v1` and `utc-v1` sections and the skill's smell baseline). Spec: every case matches its
  hand values (the reviewer re-ran `sha256sum` over the key document), nothing beyond the issue,
  the invariants untouched; one partial gap, "The row's setup object and the watchlist are
  unchanged" had no test, so case 7 now pins v1's seven setup keys in the v2 snapshot document and
  neither `previous_session_low` nor 49.35000000 anywhere in it (green at once: the code kept the
  rule). Standards: the worklog (this entry, written after the review as `/work-issue` orders);
  the clipped stage-5 comment, the ragged module-docstring line and "provenance" for the computed
  values in the `SignalEvent` docstring, fixed; `read`, `priced`, `_w` and the test names spelling
  `_s_`, renamed (`to_signal`, `price_volume`, `_v2_hand`); the duplicated test helpers, folded
  (`_hand_minutes` built on `_minute`, `_v2_hand` on `_hand` with a snapshot and a run id): HEAD's
  helpers, imported from a detached worktree, and the tree's agree on 44 comparisons
  (`_hand_minutes` over four close lists, three receipt delays and three offsets; `_hand` at two
  cutoffs); the v2 content listed in two docstrings, now in `CANONICAL_OUTPUT_V2_CONTRACT_VERSION`
  only, which `result.py` names. Five points were not taken (Not done). The sweep after the
  changes, with the anchors following the renamed variables and two mutants for the new pin (the
  low recorded as a stage-5 value, the low written into the setup object): 21 of 21 killed, the
  two new ones each by case 7's pin, and the control survives with `70 passed`.
- **Review 2** (2026-10-13, the owner's review prompt; the built-in `/code-review max` read as
  lead: ten finder angles, 14 verifiers and a gap sweep). No value is wrong: the review confirmed
  one test gap and the wording points below, rated the second minute walk's coupling to
  `aggregate_interval` plausible but unreachable today, and refuted the VWAP's per-minute rounding
  (decimal-v1 prescribes 28 digits in the formula's written order), a case-7 gap the daily-funnel
  tests already pin, and three wording and style points. The lead's evidence, by the prompt's items:
  (1) a dump plugin over the non-database suite at a detached worktree of HEAD and on this tree,
  walking every `evaluate_daily` and `evaluate_reclaim` result field by field
  (`previous_session_low` and `reference_levels` only when set), hashing the canonical bytes of
  every document writer and sweeping dropped bars, proxies, splits, setup and market variants and
  a correction of `d`'s bar before and after the cutoff: 4,136 HEAD records, 0 differing and 0
  missing on the tree, the tree-only records (24) all from #38's tests, no shared document
  carrying `reference_levels`; in memory only the gated runs' `previous_session_low` differs (36
  calls, 409 variants), and all 802 frozen lows equal `d`'s split-adjusted bar as the daily cutoff
  selects it. (2) The fixture under design 07's setup through stage 6: SYN-A1 reclaims at the
  15:30–16:00Z close with 99.50000000, 99.20000000 and 100.03088889, each re-derived from the CSVs
  with plain `csv` and `decimal` (`d`'s split-adjusted low 99.20; the lowest of the 150 minute
  lows 99.50, at 13:49Z; 90,027,800.00 / (3 × 300,000) = 450139/4500); SYN-A2 (EXPIRED) and
  SYN-A4 (INVALID `interval_missing`, no minutes) carry none. (3) Probes, each against hand
  values: a seven-interval session with the trigger and the low in its last interval (48.90000000,
  VWAP 50.12055556), a 13-interval one with the trigger on the 13th, volume 0 in some intervals
  only (a VWAP over the rest, never null), rows stopped by `session_unknown`,
  `corporate_actions_unknown`, a split or a gap (no event, no value), and a correction ready
  exactly at the completeness instant (it counts; a microsecond later it does not). (4) decimal-v1
  at realistic sizes: on 300 random 390-minute sessions with eight-decimal prices from 10 to 1,000
  and volumes from 10^8 to 10^9, the per-minute form, `Σ((H+L+C)·V) / (3·Σ V)` and the exact
  quotient agree at eight decimals; on 40 constructed half-even ties the per-minute form is one
  quantum off the exact rounding 11 times, the factored form never; the owner kept the per-minute
  form. (5) No PASS reaches the freeze without `d`'s split-adjusted close; `levels[-1]` is `d`'s
  aligned slot. (6) Both report builders write the same `report.json` and `report.html` bytes with
  and without the levels, a null VWAP included. (7) The 21 mutants again all killed; the
  prompt's five (the low as a maximum, Σ V from 1, the frozen low taken from the pivot or the
  boundary, the trigger interval left out, a null VWAP written as 0) all killed; two survived
  the whole non-database suite, each failing only its scratch hand case: F, the low without the
  trigger interval (the review's), and G, a null VWAP when any minute is silent. (8) `make
  web-build`, `make web-test` and `make compose-check`, which the first pass left out. The entry's
  counts, probe values, red runs (the new tests at HEAD's `src`: 7 `TypeError`, 1
  `AttributeError`), sweeps, fold check and view size held; three of its lines did not (below).
- **Owner decisions of Review 2 (2026-10-13, one AskUserQuestion round):** apply T1 and T2 and
  the wording fixes R1 to R8; go ahead with the close-out; then C1 (the fixture end to end), C2 (a
  stored v2 run whose event carries the levels), C3 (the report ignores them), C6 (notes on #41
  and #42) and C7 (the Compose database for the database runs). Not taken: the flat minute range,
  the factored VWAP, C4 and C5.
- **Review 2's changes.** T1 and T2 in `test_reclaim.py`: W with interval 3's first minute as
  (50.50, 49.00, 50.50, 300) gives the session low 49.00000000 from the triggering interval
  itself and the VWAP 754,340.00 / 15,000 = 50.28933333; W with V 0 on interval 2 gives
  605,700.00 / 12,000 = 50.47500000 with nothing missing and the silent minutes' 49.10 still the
  low. Red as survivors (F and G pass the whole suite), then each new test fails under its mutant
  only. The ADR section's later-cutoff clause now reads "from that instant on" (R1: with the
  14:00Z minute corrected at 15:30Z, the same key carries 49.10 at a 15:05Z cutoff and 49.05 at
  15:45Z) and gives the fixture key's stability its reason, the key outside the document (R2);
  this entry's `_event` sentence (R3), its bare `python` row (R4) and its marker evidence (R5);
  the tests README passage split between W and the other walks (R6); the Daily funnel row names
  test_reclaim (R7); the `CandidateSnapshot` and `candidate_snapshot_document` docstrings name the
  low the snapshot document leaves out (R8; docstrings only, the `ast` without them equal). The
  counts are now 1034 passed and 103 skipped in the CI form and 1137 with the database.

## Verification (with exit codes)

Machine-local overrides as in the #37 entry (`make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv …`,
`UV_CACHE_DIR=<repo>/.cache/uv`, `ulimit -u` the measured thread count plus 1,000: 1,231 to 1,258).
The database output passed through `grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe38.py`; `printf '%s' <the key document> \| sha256sum` | 0; 0 | the values above; `d337d563…a6a5` |
| the red, then green runs above | 1, 1, 1; 0, 0, 0 | as listed |
| `.venv/bin/python <scratch>/harness/sweep38.py` | 0 | 19 of 19 killed; the control survived |
| `make … check` | 2; 0 | E501 on one line of case 7, wrapped; `All checks passed!`, `229 files already formatted`, `Success: no issues found in 88 source files`, `Validated 2 TOML file(s) …`, the web check |
| `make … LOAD_ENV=: test` | 0 | `1032 passed, 103 skipped in 41.62s` |
| `uv … lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 0.86ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 2 hours ago`; `Container swing-trade-db-1 Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted after | 0; 0 | `1135 passed in 133.07s (0:02:13)`, no skip; `0` |
| after the review's changes: `uv … run --frozen --offline python -m pytest -q -p no:cacheprovider tests/reference/test_reclaim.py` | 0 | `70 passed in 1.45s` |
| `git worktree add --detach <scratch>/wt38 HEAD`; `.venv/bin/python <scratch>/fold38.py <scratch>/wt38`; `git worktree remove --force <scratch>/wt38` | 0; 0; 0 | at `c1a3d83`; `equal: 44 comparisons`; removed |
| `sweep38.py` again (the control and 21 mutants) | 0 | 21 of 21 killed; the control survived |
| `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines and the web check; `1032 passed, 103 skipped in 40.75s`; `Resolved 34 packages in 0.79ms`; no output |
| `swing_test_%` counted; `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); counted after | 0; 0; 0 | `0`; `1135 passed in 132.43s (0:02:12)`, no skip; `0` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db`; `… ps -a db` | 0; 0 | `Container swing-trade-db-1 Stopped`; `Exited (0) Less than a second ago` |
| after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |
| Review 2 (threads 1,234 to 1,243): `git worktree add --detach <scratch>/wt-head HEAD`; `uv … sync --frozen --offline` in it | 0; 0 | at `c1a3d83` |
| Review 2: the dump plugin over the non-database suite at the worktree and on this tree; the comparison | 0; 0; 0 | `1024 passed, 103 skipped`; `1032 passed, 103 skipped`; 4,136 records, 0 differing, 0 missing |
| Review 2: the fixture, shape, decimal, report and pre-instant probes (`uv … run --frozen --offline python`); the CSV derivation (`python3 -I`, no `swing` import) | 0 each; 0 | the values above |
| Review 2: `probe38.py`; `fold38.py <scratch>/wt-head` | 0; 0 | the values above; `equal: 44 comparisons` |
| Review 2: this tree's `test_reclaim.py` against HEAD's `src`, in the worktree | 1 | `8 failed` (7 `TypeError`, 1 `AttributeError`) |
| Review 2: `sweep38.py`; the eight new mutants (`sweep38b.py`) | 0; 0 | 21 of 21 killed; 6 of 8 killed (F and G survived); the control survived each time |
| Review 2: the control, F and G over the non-database suite; each over the two scratch hand cases | 0, 0, 0; 0, 1, 1 | `1032 passed, 103 skipped` each; F and G each fail their own case only |
| Review 2: `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `built in 261ms`; `12 passed (11.6s)`; nothing printed |
| Review 2, T1 and T2 added: `test_reclaim.py` unmutated, under F, under G | 0; 1; 1 | `72 passed`; `1 failed` (T1); `1 failed` (T2) |
| Review 2: `make … check`; `make … LOAD_ENV=: test`; `uv … lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines (`230 files already formatted`: ruff's format check counts the Markdown files, this entry among them) and the web check; `1034 passed, 103 skipped in 41.75s`; `Resolved 34 packages in 0.41ms`; no output |
| Review 2: `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; `swing_test_%` counted | 0; 0; 0 | `Exited (0) 3 hours ago`; `Container swing-trade-db-1 Healthy`; `0` |
| Review 2: `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`, `timeout 1200`); `swing_test_%` counted after | 0; 0 | `1137 passed in 132.73s (0:02:12)`, no skip; `0` |
| Review 2, after the changes: `sweep38.py`; `sweep38b.py`; the tree dump and the comparison | 0; 0; 0; 0 | 21 of 21 killed; 8 of 8 killed; `1034 passed, 103 skipped`; 0 differing, 0 missing, the tree-only records (27) all from #38's tests |
| Review 2, after this entry's last edit: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | the four check lines and the web check; no output; nothing printed |
| part B: `git fetch origin`; `git rev-parse HEAD origin/main`; `git commit` (the code, tests and their docs, 7 files: 9d900fa); `git commit` (the records, 5 files: 04a8d3b) | 0; 0; 0; 0 | both `c1a3d83`; `git status --porcelain` empty after the two commits |
| part B: `gh repo view --json visibility`; `git push origin main`; `gh run watch 38467255938 --exit-status` (twice); `gh run view 38467255938 --json status,conclusion,headSha` (twice); `gh run view 38467255938 --log` (three times) | 0; 0; 1, 0; 0, 0; 1, 1, 0 | `PRIVATE`; `c1a3d83..04a8d3b`; the first watch stopped on the API's `HTTP 502`, the second ended green; `in_progress`, then `completed`, `success`, `04a8d3b…`; two log fetches hit the same 502, the third gave `All checks passed!`, `230 files already formatted`, `Success: no issues found in 88 source files` and `1034 passed, 103 skipped in 53.18s` |
| part B: the closing comment checked against this entry and the hygiene grep; `gh repo view --json visibility`; `gh issue close 38 --reason completed --comment …`; `gh issue view 38 --json state,stateReason,closedAt,comments` | 1; 0; 0; 0 | the grep found nothing; `PRIVATE`; `Closed issue onurqnel/swing-trade#38`; `CLOSED`, `COMPLETED`, `2026-10-13T21:03:59Z`, comment `issuecomment-6155159865` |
| part B: the work-order row M3-05 in `docs/design/06-mvp-scope.md` set to `closed`, blocked by `–` | – | 14,517 characters, within 15,000; the next open row is M3-06 (#39) |
| part B, after this entry's last edit: `make … check`; `git diff --check` | 0; 0 | the four check lines and the web check; no output |

## Not done

- **This record's own commit, push and CI** (`Record the push, CI run and close of issue #38`):
  made after this entry's last edit, so the next entry or the session report names its run.
- **The report of the values** (#41: labels, the "approximate" VWAP wording) and **the replay of a
  v2 run** (#39, #42): out of scope. `reporting/model.py`'s `_event_cell` reads the event's named
  fields only, so `report-v2` does not show the object (read in the code, not rendered).
- **Review points not taken**, each a judgement call:
  - The bar lineage of the walked intervals beside the levels: the issue asks for the values only;
    the run's manifest pins the dataset and replay recomputes them, and the observation rows carry
    no lineage either.
  - The low and Σ V from the walked 30-minute bars, or one minute walk shared with
    `aggregate_interval`: the values are equal by construction, and sharing the walk would rework
    `aggregate_interval` (#28's file) without a change of behaviour; the mutants over the walked
    intervals pin the minutes read.
  - The parameter clump of `_walk`: a private function with one caller, where a bundle type would
    be a new abstraction for one call.
  - `_known`'s error text at the freeze ("a ranked value cannot be unknown"): it cannot fire on a
    PASS, and that row is ranked next, as at `_row_context`'s use.
  - The values switched on by the frozen low rather than the snapshot's contract version: the
    issue's direction; `evaluate_daily` sets both from the gates key, and #37's version-blind
    writer was refuted in its Review 2 on the same ground.
- **Review 2 points not taken** (the owner's round):
  - The flat minute range from the open to the trigger's end in `_reference_levels`: the same
    behaviour over 412 engine runs and four lines shorter, a refactor without a defect.
  - The factored VWAP `Σ((H+L+C)·V) / (3·Σ V)`, exact at half-even ties where the per-minute form
    can sit one quantum off: a change of the numeric contract, while the per-minute form is
    design 07's written order under decimal-v1's 28 digits.
  - C4 (the early-close and last-interval shapes, probed only) and C5 (a) to (c).
  - The second minute walk raises a bare `KeyError` if the open no-trade-minute decision ever lets
    `aggregate_interval` skip an absent minute; unreachable today, because a walked bar exists only
    when every one of its minutes does, so the change that settles that decision has to cover
    `_reference_levels` too.
  - Style: case 7 through `_hand`, the rule repeated in three docstrings, and the older test's
    inline `after_close` minute, which `_minute` now builds alike.
  - `setups/README.md`'s `gates` bullet names neither the frozen low nor the event object; the
    file is outside this change's files.
- **`ponytail:` markers**: none added (`git diff HEAD | grep '^+.*ponytail:'` exit 1; the one
  untracked file, this entry, names the marker only in this line).
