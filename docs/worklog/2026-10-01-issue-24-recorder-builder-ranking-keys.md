# 2026-10-01: Issue #24: the funnel value recorder, both evaluation invariants in the builder and every ranking key in `_StageOutcome`

## Work

- **Trigger and reading.** Issue #24 (M2-09, the first open work-order row) was worked as
  `/work-issue 24` in plan mode. Read before the plan, in the protocol's order:
  - the root and calculation `CLAUDE.md`, the only directory file over the touched paths;
  - the issue body. It has no comments: `--comments` printed nothing, and the header counts 0;
  - the ADR Deferred list, decimal-v1 and utc-v1;
  - from the per-area rows "Daily funnel and versioned setups" and "Contracts" (the latter for
    the `types.py` docstring), only the ADR sections #3 with its "Status precedence" bullet,
    #10, Pre-feed, #19 (which names `funnel.MISSING_SECTOR_SELECTION`) and #20;
  - the last two worklog entries (#22, #23);
  - the dependency text of #25 and #26, which build on this outcome.

  The two rows were not read in full before the code, so neither the root `CLAUDE.md` ("read the
  row of each area it touches") nor `docs/design/README.md` ("read its row, every column") was
  met. After the first edit, while the database suite and the first review ran, the session read:
  - design 03, lines 38-121 ("Initial universe" to "The frozen setup") and 184-202 ("Evaluation
    output and ranking"). Its sentence "Neither missing data nor an unvalidated LLM claim can
    produce a passing result" is the design rule the new PASS check mirrors;
  - `tests/reference/README.md`, lines 92-108 only, whose #22 sentence on the code-side control
    stays true;
  - design 01 and 02 by a headings grep only, and `setups/README.md` by a phrase grep only;
  - a search of every Markdown file outside `docs/worklog/` for the replaced names. It matches
    only ADR line 827, the #10 cleanup sentence naming `_append`, which the issue keeps
    untouched.

  The session never read the other cells: design 01 "Candidate snapshot and the intraday
  hand-off", "Deterministic ranking" and "Terminology"; design 02 "Bar identity and content
  hashes" and "Three kinds of time"; `setups/README.md`; the ADR sections Type boundary, Core
  contracts, #5, #12 and #14. Review 2 read each of them, design 03 and `tests/reference/README.md`
  in full, and found no conflict with the tree.

  None of this changed the code or the record. `main` was at `38f6d20`, equal to `origin/main`,
  with a clean tree. Every context claim of the issue held on the tree:
  - 23 `_append` sites and 7 direct `_result` sites. The AST count of `_result` calls is 8; the
    eighth is inside `_append`. That count ran after the first edit, on `git show HEAD:` content;
  - the three silent guards and `_known`'s three callers;
  - the bare `"split_resolved"` and `"expires_at"` literals;
  - no test reaches a funnel private name.

  The issue fits one session, so there was no planning-with-files plan. The approved plan,
  `~/.claude/plans/24-purring-torvalds.md`, is outside the repository; this entry is the record.
- **Owner decisions (2026-10-01).** Two `mattpocock-skills:grilling` rounds went through
  `AskUserQuestion`. Each answer was the recommended option.
  1. **Open point 1: keep the PASS check.** The builder keeps the PASS-with-missing
     `ContractError`, the code mirror of 0005's `funnel_evaluation_pass`. No path through
     `evaluate_daily` reaches it today.
  2. **Test seams.** No new test, as the issue says. The evidence is:
     - the issue's controls;
     - a scratch builder probe;
     - a scratch dump of every `evaluate_daily` result of the non-database suite, taken at HEAD
       and after the code and diffed.
  3. **Recorder shape:** the binder makes the lists, `values, missing, record = _recorder(stock,
     context)`. The alternative was for the stage to declare the lists and have the binder bind
     them. In `_evaluate_leaders` the no-sector branch needs lists of its own, and mypy rejects a
     second annotated declaration in one function (`no-redef`, probed in plan mode), so the group
     loop's lists would have gone unannotated or taken other names. (Review 2: one annotation and
     an unannotated rebinding pass `mypy --strict`.)
  4. **0005's third CHECK, `funnel_evaluation_reason`: docstring only.** The CHECK says a PASS
     has no reason and every other status has one.
     - The plan check raised it. Once the builder takes a decided pair, only the callers keep
       that rule.
     - The builder's docstring says the rule holds because `_status` decides the pair. Each of the
       eight calls passes `_status(...)` (AST count below).
     - A check in the builder is under Not done.
- **Plan check.** An independent read-only Plan agent checked the draft plan before any code and
  found nothing blocking. Decision 4 came from its finding 6. Its other evidence findings were
  folded into the plan before the code:
  - the split-FAIL dump variants;
  - a database baseline before the first edit;
  - a per-line classification of the `stock, context` grep;
  - a `continue` count scoped to the loop;
  - the `types.py` line length;
  - the plugin mechanics;
  - the contents of this entry.
- **Measured before writing code**, at `38f6d20`, before the first edit.
  - **Baselines.**
    - `make LOAD_ENV=: test`: `833 passed, 103 skipped`.
    - `SWING_REQUIRE_DATABASE=1 make test`: `936 passed`.
    - Collected items: boundaries 34, `test_daily_funnel.py` 39, robustness 27, `test_replay.py`
      53.
  - **The controls, all green at HEAD.** 25 items run without a database:
    - the 15 #22 pin items;
    - six listed pins of `test_daily_funnel.py`:
      - `test_universe_values_and_reasons`;
      - `test_leader_statuses_and_trend`;
      - `test_consolidation_values`;
      - `test_a_cutoff_before_readiness_is_a_valid_empty_result`;
      - `test_no_corporate_action_input_makes_stage_5_unknown`;
      - `test_every_value_carries_run_dataset_setup_and_cutoff_provenance`;
    - the robustness file's three single-name `missing` tests;
    - the golden-master test.

    Two items run against the database: `test_the_fixture_run_is_stored_whole_and_its_document_re_hashes`
    and `test_the_schema_holds_the_funnel_status_rules`.
  - **Probe (a): the builder at HEAD.** A scratch file run with `uv run --frozen --offline python`:
    - a PASS with `missing=["raw_close"]` builds without error and prints `pass None
      ('raw_close',)`. This is the gap the issue names;
    - an UNKNOWN with no missing name raises `swing.calculation.contracts.ContractError: universe of
      PROBE is UNKNOWN without a missing feature`.
  - **Probe (b): stdlib, Python 3.14.7.**
    - A closure appends to the very lists its factory returned, in call order.
    - A second bind gets fresh lists.
    - A PEP 695 `def _known[T](value: T | None) -> T` has `__type_params__ == (T,)`, returns its
      argument, and raises its text for None.
  - **Tools, read-only in plan mode** (`.venv/bin/mypy --strict --config-file /dev/null -c`;
    ruff 0.16.6 on stdin).
    - mypy 1.20.2 accepts the `Callable` type alias, a factory that returns a closure, and the
      triple assigned twice, unannotated, in one function.
    - It infers `_known` as `Decimal` and as `str`.
    - It rejects a second annotated declaration (`no-redef`).
  - **The dump at HEAD.** `dump_hook.py` is a scratch pytest plugin. It is loaded with
    `PYTHONPATH=<scratchpad> … pytest -p dump_hook -p no:cacheprovider tests`, with no
    `POSTGRES_*`.
    - **Patching.** At import it patches `swing.calculation.funnel.evaluate_daily`, after
      asserting that `swing.replay.original` is not yet imported.
    - **What a line holds.** It writes one JSON line per call, keyed by test node id:
      - every evaluation's stage, id, status and reason;
      - its values in order, each as name, `str(Decimal)`, unit and the five provenance
        equalities;
      - its thresholds, and its missing names in order;
      - the sectors, the stage counts, the watchlist, `beyond_limit` and
        `candidate_snapshot_hash`;
      - on a raise, the exception type and text.

      Run ids and clock times enter only as equalities.
    - **Three variants of the first watchlist stock.** That stock is SYN-A1, in
      `test_the_cutoff_session_and_the_next_session_follow_the_session_list`.
      - A 2:1 split effective on the next session: stage 5 FAIL `split_pending`.
      - The same split effective on the cutoff session: FAIL `split_unresolved`, with
        `splits_checked` 1.
      - Its split-adjusted cutoff bar dropped.

      The two split variants reach stage 5's split FAIL branch. The change restructures that
      branch, and no in-process test reaches it: split FAIL is tested only at
      `corporate_action_status` itself. The dropped bar reaches the multi-name `missing` lists of
      stages 3, 4 and 5. A first version without that variant showed stage 3 never UNKNOWN and
      stage 4's three-name block absent.
    - **Coverage.** 56 calls from 45 tests (5 raised, 3 variants), 2,195 evaluations.
      - Evaluations with at least two missing names: universe 18, stage 1 13, stage 2 4, stage 3
        1, stage 4 1, stage 5 3.
      - Stage 5's `split_resolved` appears as 1 (PASS), as 0 (both FAIL variants) and as missing
        (UNKNOWN).
      - One rewritten branch is absent: the stage-5 `bars_missing` fallback with no prior
        unknown. Its windows are stage 3's, so a missing stage-5 feature leaves stage 3 with a
        missing name: stage 3 is UNKNOWN or FAIL, and stage 5 reports `prior_stage_unknown` or
        `prior_stage_failed` (under a prior FAIL the fallback line runs, masked by the FAIL).
        The only change there is the binder line. Review 2 reaches the branch with a widened
        stage-5 window.
    - **The multi-name lists at HEAD match the issue's per-stage order:**
      - stage 3: `base_width_20`, `atr_5`, `atr_20`, `atr_ratio_5_20`, `volume_ratio_5_20`;
      - stage 4: the three names as a block;
      - stage 5: `prior_stages`, `pivot`, `invalidation_boundary`, `atr_20`, `epsilon`, `close`,
        `pivot_distance`, and `split_resolved` before `expires_at`;
      - stage 1: strength before breadth;
      - stage 2: `close`, `sma_50`, `sma_200`.
- **Nothing was observed red.** Every control is a pin of current behaviour, green before and after
  the code: 25 and 2 items before, the same 25 and 2 after each tree state. There is no red test,
  as the issue says. The red evidence is probe (a) at HEAD, where a PASS that names a missing
  feature builds. The TDD step (`mattpocock-skills:tdd`) ran at the seams of decision 2.
- **Built.** All in `src/swing/calculation/funnel.py`, plus one docstring in `types.py`.
  - **The recorder.** `type _Recorder` and `_recorder(stock, context)` replace `_result` and
    `_append`.
    - The binder returns a fresh value list, a fresh missing list and `record(name, value,
      unit)`.
    - `record` stamps provenance and quantizes once, or names a None value in `missing`.
    - `ComputedNumericResult(` now occurs once in `funnel.py`.
    - All 31 `record(...)` calls take exactly three positional arguments (AST). They are HEAD's 30
      recording sites plus the leaders' no-sector branch.
  - **The builder.** `_evaluation(stage, stock, decided, values, thresholds, missing)` takes the
    pair `_status` decided.
    - For UNKNOWN with no missing name it raises today's text.
    - For PASS with one it raises `"{stage} of {id} is PASS with a missing feature: {names}"`.
    - Its docstring names the two mirrored 0005 CHECKs, and says the third holds because `_status`
      decides the pair.
    - All eight calls pass `_status(...)` inline as the third argument (AST). That includes the two
      no-sector sites, which pass `_status(None, ReasonCode.SECTOR_MEMBERSHIP_UNKNOWN)`.
  - **Ranking keys.**
    - The universe and stage 1 return `_StageOutcome`. Each key is the value its stage's `record`
      returns: the quantized median, and the sector's relative strength.
    - The relative strength is already a quantized `SectorEvaluation` value, the one the loop used
      to read through `sector_by_name[stock.sector]`. Quantizing it again changes nothing, and the
      dump confirms it.
    - The loop binds the stage 1–4 evaluations once, as `prior`. It reads every key,
      `stock.sector` and the frozen `_SetupValues` through `_known`, which is now `def
      _known[T](value: T | None) -> T`, with its text and its three callers unchanged.
    - One `continue` is left in `evaluate_daily`: the stage-5 status guard.
  - **Stage 2.**
    - `return_name` and `relative_name` are named once, before the first loop. Before, the
      return name was bound after `thresholds`, and the relative name was spelled twice.
    - The no-sector branch binds its own triple and records `relative_name` as None. The missing
      text is the same, `relative_return_60`.
    - `leader_rank` and `leader_count` go through `record`.
  - **Stage 5.**
    - `split_resolved` is recorded at one site, from `resolved`. `resolved` stays None when the
      check is UNKNOWN, following the module's `epsilon_value` idiom.
    - The `unknown`/`fail` chain lines follow in today's order.
    - `MISSING_EXPIRES_AT` replaces the literal.
    - The stage still returns `(evaluation, frozen)`.
  - **Unchanged, by reading and by the dump:** the or-chains, the statement order, every
    computation, name, unit and threshold source, and the bare missing appends of stages 1 and 4,
    which are out of scope.
  - **`types.py`:** the `FunnelEvaluation` docstring adds "and a PASS status names nothing
    missing".
  - **Count:** no new test. The suite stays at `833 passed, 103 skipped`, and at `936 passed`
    with the database.
- **After the code, on the first tree and again on the reviewed tree:**
  - **Probe (a), after form:** 6 of 6 cases as expected.
    - PASS with a missing name raises `swing.calculation.contracts.ContractError: universe of PROBE
      is PASS with a missing feature: raw_close`.
    - UNKNOWN with no missing name raises the HEAD text, byte for byte.
    - PASS with none, UNKNOWN with a name, and FAIL with or without a name all build.
  - **The dump** of each tree is byte-identical to HEAD's: 56 lines, 1,332,712 bytes, the same
    sha256 (`573d1d67a6cb9143…`). `cmp` and `diff` exit 0.
- **Review (`mattpocock-skills:code-review`).** A Standards reviewer and a Spec reviewer read
  `git diff HEAD` of the first tree, in parallel and read-only.
  - The spec was the issue body and decisions 1–4.
  - The standards were the root and calculation `CLAUDE.md`, decimal-v1 and utc-v1, plus the
    skill's smell baseline.
  - `docs/agents/issue-tracker.md`, which the skill expects, does not exist. The tracker is GitHub
    through `gh`, as the work-issue protocol says.

  Spec found nothing missing, nothing out of scope and nothing wrong in substance. Standards found
  no hard violation.

  | Finding | Axis | Action |
  |---|---|---|
  | F1: the builder's docstring did not say why `funnel_evaluation_reason` still holds | spec | taken: one sentence |
  | F2: `return_name` moved above the first loop | spec, no effect | recorded here (Built, stage 2) |
  | F3: `grep "stock, context"` still matches the seven binder calls | spec, note | recorded here: the Verification grep row classifies each line, per decision 3 and the issue's direction "a recorder bound once per stage … to … `stock` and `context`" |
  | F4: the database run and `uv lock --check --offline` were not among the facts the reviewer was given | spec | both ran, before and after the review (the table below) |
  | S1: no test reaches the PASS-with-missing raise or the loop's `_known` calls ("Test first") | standards, soft | not taken: the issue says "No new test", and decision 2 set the seams. Neither path is reachable through `evaluate_daily`. Probe (a) shows the builder path. Under Not done |
  | S2: the two no-sector branches name their missing feature two ways (`missing.extend` and `record(…, None, …)`) | standards, judgement | not taken: the issue's In scope routes the leaders' no-sector branch through the recording path, and its Out of scope keeps stage 1's bare appends |
  | S3: `check.status` is tested four times, and `resolved` was the only nested conditional expression in `src/` | standards, judgement | partly taken: `resolved` uses the `epsilon_value = None` idiom. The status chain stays apart from the recording, because #26 moves exactly that chain into a rule |
  | S4: `_Record` reads like the codebase's `*Record` dataclasses | standards, judgement | taken: `_Recorder`, after the callable alias `Loader` |
  | S5: `_known`'s text "a ranked value cannot be unknown" now also guards `stock.sector` and the frozen values | standards, judgement | not taken: the issue fixes the text ("the text … is unchanged with its three existing callers working unedited") |
  | S6: stage 1 passed `sector.relative_strength` while the other stages pass `record`'s return | standards, judgement | taken: `strength = record(...)` is the key. The values were equal, and the dump stays byte-identical |
  | S7: the stage 1–4 tuple was spelled twice in adjacent statements | standards, judgement | taken: `prior` is bound once and `extend((*prior, stage_five))` follows |

  Suppressed by the Standards reviewer as owner decisions: `values`, `missing` and `stock`
  travelling together, and the inline `_status(...)` at all eight calls.
- **Review 2: the built-in `/code-review max` and a lens pass, on the owner's prompt.** It was
  read-only on the repository; every scratch file stayed in that session's scratchpad.
  - **The built-in `/code-review max`** read `git diff HEAD` and this entry's first version. Its
    agents compared HEAD's funnel with the tree's on more than 25,000 varied inputs and on every
    `evaluate_daily` call of the funnel, replay and reclaim tests: no difference. It left twelve
    candidates, CR1 to CR12, none a reachable correctness bug.
  - **The lead's own measurements,** apart from this session's harness:
    - the dump diff, rebuilt in a worktree of HEAD with a new plugin that walks every field of the
      snapshot. It covers the suite plus 917 variants: each instrument's bar dropped on each price
      basis at ten offsets, the target's membership or sector proxy removed, no next session, no
      corporate-action source, a split pending or unresolved, and two in-memory setups that reach
      the stage-5 fallback. HEAD and the tree give 970 lines, 20,191,469 bytes and sha256
      `a668d1ff…`; the 60,995 evaluations include both split FAILs, every multi-name block and the
      fallback;
    - line coverage of `funnel.py` through `sys.monitoring`: the suite never executes lines 725-726
      (stage 4's three-name block), 892 (the split FAIL gate), 900 (the fallback) or the two new
      raises. The variants reach all of them except the raises;
    - mutants through an import hook (module, anchor and replacement as three variables, a liveness
      marker, one run at a time). The controls are killed at both trees, 5 and 4 failed. M2 (the
      stored value unquantized), M8 (the universe key), M9 (the stage-1 key) and M11 (`as_of`) are
      killed. M1, M3 to M7, M10, M12, M13 and M14 survive the non-database suite and all 104
      database tests, and their HEAD twins H3, H4, H5, H7, H10 and H14 survive the suite. Each tree
      survivor but M1 changes the dump of `test_daily_funnel.py` while its 39 tests pass, and
      probe (a) kills M1;
    - probes: re-quantizing a quantized value is the identity (197,126 values, negatives and zeros
      included, also under an ambient `Context(prec=3)`; 81 stage-1 values and 13 watchlist keys
      equal their `SectorEvaluation` value), probe (a) gives 6 of 6, the tree's `_known(None)`
      raises its text, the AST counts of HEAD and the tree match the Work bullets, and
      `mypy --strict` checked decision 3's alternative.
  - **A lens workflow** (`wf_a67f02ae-5d7`): six lenses (equivalence, test strength, the ranking
    loop, contracts and #25/#26, docstrings, this record), then a reproduction skeptic and a
    by-design skeptic for each of their 17 findings and for CR1 to CR12. It was stopped with 56 of
    64 agents done and the completeness critic not started; the lead did that pass. The eight
    left were reproductions of six test gaps, which the lead's runs and the lens's own mutants
    (X1, HX1, X2) cover, of the Not done omission R1 to R3 now fill, and of a note for #25.
  - **The per-area cells the session never read** (Work, "Trigger and reading"), with design 03
    and `tests/reference/README.md` in full, read against the tree: no conflict. The ranking keys
    and their order (design 01, `setups/README.md`) are unchanged. `record` quantizes once under
    decimal-v1 and stamps the UTC `as_of` from `_Context` (design 02, ADR Core contracts), and it
    builds `ComputedNumericResult` from computed values only (ADR Type boundary). The new PASS
    check mirrors design 03 ("Neither missing data … can produce a passing result") and ADR #5 ("a
    pass carries no reason and misses nothing"). ADR #12 and #14 rule nothing the change touches.

  | # | Finding | Action |
  |---|---|---|
  | R1 | Stage 5's split FAIL gate (`funnel.py:891-892`) is reached by no test. Without it SYN-A1 with a 2:1 split pending for the next session passes stage 5 and reaches the watchlist (M14), and `split_resolved` on a split FAIL can read 1 or be named missing (M5, M6). HEAD is the same (H14, H5). `tests/reference/README.md` line 378 credits `test_daily_funnel.py` with "unresolved and pending split cases"; those call `corporate_action_status` directly | not taken: the issue says "No new test", and decision 2 set the seams. Under Not done, for the owner to place |
  | R2 | decimal-v1's eight-decimal comparisons, ranking keys and frozen pivot, boundary and epsilon rest on `return result.value`, which no test pins: M10 survives (SYN-A1's watchlist base width `0.0301204819…`, epsilon `0.170`), because `canonical_numeric_text` quantizes again. HEAD is the same (H10) | not taken, as R1 |
  | R3 | No test pins the order inside multi-name `missing` tuples (M3, M4, M12, M13; H3, H4), the stage-2 missing name of a stock without a sector (M7, H7), or that split counts are recorded only with a corporate-action source (the lens's X1 and HX1 record zeros in a blind run) | not taken, as R1 |
  | R4 | The reason given for the unreached fallback was incomplete: under the shipped windows stage 3 can be FAIL, not only UNKNOWN, and the fallback line then runs, masked by `prior_stage_failed` | taken: Work and Not done reworded; two variants now reach the fallback |
  | R5 | Decision 3's recorded reason: the alternative did not need a second annotated declaration. One annotation and an unannotated rebinding pass `mypy --strict`; a second annotation fails `no-redef` | taken: reworded; the decision stands |
  | R6 (CR8) | Eleven cells of the two per-area rows were never read and design 03 was read after the code, while this entry said the other columns were "read only after the code" | taken: the cells read in this review, no conflict; the reading bullet says what was read when; under Not done |
  | R7 | The row "reviewed tree: … `git status --porcelain` …" recorded `0` for a status the session never captured | taken: `–` |
  | R8 (CR9) | Precision: probe (b) ran a stand-in `_known`; the tally and AST scripts ran on `.venv/bin/python -B`; the HEAD AST count and the Markdown search had no row; stage 1 declares its unknown through its sector's status | taken: reworded, the preamble names the launcher, one row added, the tree's `_known(None)` probed |
  | CR1 | The builder accepts any decided pair, so 0005's `funnel_evaluation_reason` holds by convention | not taken: decision 4 |
  | CR2 | Three sort keys negate a `Decimal` under the caller's context | not taken: pre-existing, #25's open point 2 |
  | CR3 | `record` takes `Decimal \| None` at the six never-None sites, so mypy no longer rejects an Optional there | not taken: the issue's single recording path. #25's verdict position, None for an unknown member, must not reach `leader_rank` through `record` |
  | CR4 | No test reaches the two new raise paths | not taken: S1 |
  | CR5 | `reclaim._outcome` mirrors only the UNKNOWN half of 0005's reclaim CHECKs | not taken: #24's Out of scope names `reclaim._outcome`; under Not done |
  | CR6 | The two no-sector branches nest three calls over ten lines each | not taken: the issue's shape, laid out by ruff |
  | CR7 | Three `–` exit cells | not taken: the legend #22 and #23 adopted; R7 is the one cell that was wrong |
  | CR10 | = R5 | taken |
  | CR11 | The plan-mode probes ran `.venv/bin/mypy` and ruff, not `uv run` | not taken: the same binaries, named in the entry |
  | CR12 | A backslash before a pipe inside a code span in a table cell is dropped when GitHub renders it | not taken: the house form; the doubled backslash renders worse elsewhere |
  | – | Pre-existing, outside #24: the comment at `funnel.py:259-260`; the `FunnelEvaluation` sentence on what `missing` names; a repeated instrument id; the #25 and #26 texts that still name `_append`, `_result` and three `MISSING_*` constants | not taken; the close comment names the landed names |

  Review 2's agents wrote only into that session's scratchpad: 329 files from the built-in review
  and 6,419 from the workflow; nothing in the repository.
- **Records.**
  - **ADR:** no section. No open decision is taken, no fixed decision or parameter changes, and
    nothing moves on the Deferred list. Decisions 1–4 are recorded here.
  - **Unchanged:**
    - `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and `canonical-output-v1`. The golden-master test
      passes, and `git diff -- tests/reference/golden_master.py` is empty;
    - every test file and every expected value;
    - `src/swing/reporting/`, `src/swing/infrastructure/`, `migrations/`, `setups/` and the ADR.
  - **Files written by agents:** none. The Plan agent and the two reviewers worked read-only.
    Every file in the scratchpad is the session's own: the two ticket bodies, the probes, the
    plugin, the tally, the AST checks, the logs and the dumps.
  - **Scratch files:** the probes, the plugin, the tally and the AST checks are not versioned.
    Their output above is the record.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`; the scratch tally and AST scripts ran on `.venv/bin/python -B`,
the same environment (Python 3.14.7). `make` ran as `make -C /home/onur/git/swing-trade
UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …` under `ulimit -u` and `timeout`. The
`ulimit -u` value was the measured thread count plus 500; where it was printed, the count was
1,557 to 1,698 threads (Review 2: 1,261 to 1,714). Database output was read through
`grep -iv password`. Every `uv run` warned that the shell's `VIRTUAL_ENV`, another project's
environment, does not match `.venv` and is ignored. A `–` in the Exit column marks a status the
session did not capture.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `ls .planning` | 0; 2 | seven files; no `.planning` directory |
| `gh issue view 24 --repo onurqnel/swing-trade`; `… --comments` | 0; 0 | the body, header `comments: 0`; nothing printed |
| plan mode: `gh issue view 25` and `26`, `--json body --jq .body`, each redirected into a scratchpad file | 0; 0 | the two dependent tickets; these were plan mode's only writes outside the plan file |
| `git status --porcelain`; `git rev-parse HEAD origin/main` | 0; 0 | clean; both `38f6d20fdae812ab608a8449656bdac7b6a58744` |
| Plan mode, read-only: `.venv/bin/mypy --strict --cache-dir=/dev/null --config-file /dev/null --python-version 3.14 -c` on a stand-in of the design; ruff `check --no-cache --stdin-filename … -` on it; mypy on a duplicated annotated declaration | 0; 1; 1 | `Success: no issues found in 1 source file`, revealing `Decimal` and `str`; only the probe's own artefacts (F841 for an unused `fail`, F821 for `reveal_type` twice); `Name "values" already defined … [no-redef]` |
| Plan agent: an independent check of the draft plan | completed | nothing blocking; findings folded in, decision 4 from its finding 6 |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `833 passed, 103 skipped in 32.85s` |
| `uv run … pytest --collect-only -q` on boundaries, `test_daily_funnel.py`, robustness, `test_replay.py` | 0; 0; 0; 0 | `34`, `39`, `27`, `53 tests collected` |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count | 0; 0; 0 | `Exited (0) About an hour ago`; `Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (baseline, in the background), `timeout 900`; the count after it | 0; 0 | `936 passed in 120.13s`; `0` |
| the controls at HEAD: `uv run … pytest -v` on 18 node ids (25 items); `PYTEST_ADDOPTS=<two node ids> SWING_REQUIRE_DATABASE=1 make … test` | 0; 0 | `25 passed in 4.51s`; `2 passed in 3.10s` |
| probe (a) at HEAD; probe (b) (`uv run --frozen --offline python <scratch file>`) | 0; 0 | the outputs under "Measured before writing code" |
| the HEAD dump, first version (two variants), `timeout 600`; `tally.py` | 0; 0 | `833 passed, 103 skipped in 31.98s`, 55 calls; stage 3 never UNKNOWN, stage 4's block absent |
| the HEAD dump with the third variant, `timeout 600`; `tally.py` | 0; 0 | `833 passed, 103 skipped in 32.06s`, 56 lines, 1,332,712 bytes; the coverage above |
| first tree: `uv run … ruff format`; `… ruff check`; `… mypy`; `… pytest` on the four files | 0; 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `153 passed in 22.63s` |
| first tree: probe (a) after; the dump, `timeout 600`; `cmp`; `diff` against the HEAD dump | 0; 0; 0; 0 | `6 of 6 as expected`; `833 passed, 103 skipped in 31.15s`, 56 lines, 1,332,712 bytes; identical; empty |
| first tree: the controls (non-database; database) | 0; 0 | `25 passed in 3.86s`, the same items; `2 passed in 3.11s` |
| first tree: `ast_checks.py` | 0 | one `continue` in `evaluate_daily` (HEAD: two); 31 `record(...)` calls, all `(3, 0)` arguments; 8 `_evaluation(...)` calls, each with `_status(...)` third |
| after the first edit: `git show HEAD:…/funnel.py` with an inline `.venv/bin/python -B -c` AST count; the Markdown search for the replaced names | 0; – | `_append` 23, `_result` 8 (one inside `_append`), `continue` at 303 and 310; outside `docs/worklog/` only ADR line 827. The 0 is the call's exit, the count being its last command; a `cut` after the search hid the search's own status |
| first tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600` | 0; 0 | the five check lines with `186 files already formatted`; `833 passed, 103 skipped in 33.63s` |
| first tree: `SWING_REQUIRE_DATABASE=1 make … test` (background), `timeout 900`; the count | 0; 0 | `936 passed in 119.41s`; `0` |
| first tree: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --stat`; the golden-master diff | 0; 0; 0; – | `Resolved 34 packages in 0.76ms`; no output; `funnel.py` and `types.py` only; `0` lines |
| review: `mattpocock-skills:code-review` (Standards and Spec reviewers, in parallel) | completed | the review table |
| reviewed tree: `uv run … ruff format`; `… ruff check`; `… mypy`; `… pytest` on the four files | 0; 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `153 passed in 21.86s` |
| reviewed tree: probe (a); the dump, `timeout 600`; `cmp`; `diff`; `sha256sum` of both dumps | 0; 0; 0; 0; – | `6 of 6 as expected`; `833 passed, 103 skipped in 31.64s`, 56 lines, 1,332,712 bytes; identical; empty; `573d1d67a6cb9143…` twice |
| reviewed tree: `ast_checks.py` | 0 | one `continue` (line 304); 31 `record(...)` calls, all `(3, 0)`; 8 `_evaluation(...)` calls with `_status(...)` |
| reviewed tree: the controls (non-database; database) | 0; 0 | `25 passed in 3.69s`, the same items; `2 passed in 3.05s` |
| reviewed tree, on `funnel.py`: `grep -n '_append\|_result('`; `… "PASS and liquidity is not None"`; `… "frozen is None or stock.sector is None"`; `… 'sector_by_name\[stock.sector\]'` | 1; 1; 1; 1 | no match, four times |
| reviewed tree: `grep -c 'ComputedNumericResult('`; `grep -n '"expires_at"'`; `grep -n '"split_resolved"'`; `grep -n 'a ranked value cannot be unknown'`; `grep -n '^MISSING_[A-Z_]*: Final'` | 0; 0; 0; 0; 0 | `1`; lines 100 (the constant) and 1019 (the canonical key); line 888, the one recording site; line 1220; lines 94, 96, 98, 100 |
| reviewed tree: `grep -n 'stock, context'` | 0 | ten lines: the three stage calls (253, 290, 291) and the seven `_recorder` binds (360 universe, 531 stage 1, 579 and 614 stage 2, 662 stage 3, 714 stage 4, 845 stage 5); no recording call takes `stock, context` |
| reviewed tree: `grep -rn "import _" tests --include='*.py'` | 1 | no match |
| reviewed tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600` | 0; 0 | the five check lines with `186 files already formatted`; `833 passed, 103 skipped in 29.63s` |
| reviewed tree: the count; `SWING_REQUIRE_DATABASE=1 make … test` (background), `timeout 900`; the count after it | 0; 0; 0 | `0`; `936 passed in 109.97s`; `0` |
| reviewed tree: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --numstat`; the golden-master diff; `git status --porcelain`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 0; –; –; 1 (count 0) | `Resolved 34 packages in 0.43ms`; no output; `funnel.py` 145 added and 203 deleted, `types.py` 2 and 1; `0` lines; the two source files; no marker |
| the `swing_test_%` count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0 | `0`; `Stopped`; `Exited (0)`, the state it was found in |
| after the session's last edit of this entry, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the four changed files; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 0 | the five check lines with `187 files already formatted` (186 before this entry existed: ruff's count includes it); no output; nothing printed (the two sides differ); no match; `3`, each line the entry's own mention of the search or the marker |
| Review 2: the built-in `/code-review max` (a forked skill) | completed | CR1 to CR12; no reachable correctness bug |
| Review 2: `git worktree add --detach <scratchpad>/wt-head HEAD`; `uv --directory <worktree> sync --frozen --offline` | 0; 0 | `HEAD is now at 38f6d20`; the worktree's own `.venv` |
| Review 2: the dump plugin over `test_daily_funnel.py` alone (a dry run) | 0 | `39 passed in 10.77s`; 462 lines, 452 of them variants |
| Review 2: the suite with the dump plugin at HEAD (the worktree) and on the tree, `timeout 900` each; `cmp`; `diff`; `sha256sum`; `wc -lc` | 0; 0; 0; 0; 0; 0 | `833 passed, 103 skipped in 48.54s` and `in 48.60s`; identical; empty; `a668d1ff…` twice; 970 lines and 20,191,469 bytes each |
| Review 2: the fallback probe on the tree | 0 | SYN-A1 with `base_window` 250 and its split-adjusted bar 220 sessions back dropped: stages 0 to 4 PASS, stage 5 UNKNOWN `bars_missing`, missing `pivot`, `invalidation_boundary`, `pivot_distance`; the shipped setup, or no drop, gives PASS |
| Review 2: the identity probe; again after fixing its generator | 1; 0 | the probe's own random values left decimal-v1's range (`NumericPolicyError` from `quantize_contract_value`); 197,126 values with 0 differences by `as_tuple()`, 81 stage-1 values and 13 watchlist keys equal to their `SectorEvaluation` value |
| Review 2: probe (a) after form on the tree; its HEAD form in the worktree; `ast_checks.py` on the tree; an AST count of HEAD | 0; 0; 0; 0 | `6 of 6 as expected`; a PASS with a missing name builds at HEAD; one `continue` (304), 31 `record` calls `(3, 0)`, 8 `_evaluation` calls with `_status(...)`; `_append` 23, `_result` 8, `_evaluation` 8 |
| Review 2: the suite with the line-coverage plugin; again with the dump plugin; `cmp` of that dump with the tree's | 0; 0; 0 | `833 passed, 103 skipped in 31.30s`; the suite never executes lines 725-726, 892, 900 or the two new raises, the variants all of them but the raises; identical |
| Review 2: 22 mutants, each over the whole non-database suite under `flock` and `timeout 900` | 1 (6 killed); 0 (16 survived) | C0 5, HC0 4, M2 1, M8 2, M9 2 and M11 1 failed; M1, M3 to M7, M10, M12 to M14, H3 to H5, H7, H10 and H14 `833 passed, 103 skipped` |
| Review 2: `test_daily_funnel.py` with the dump plugin under each survivor except M1 and H7, against the unmutated tree or HEAD | 0 | `39 passed` every time; each survivor changes the dump, 2 to 398 of 462 lines; M14 puts SYN-A1 with a pending split on the watchlist |
| Review 2: probe (a) under M1 | 1 | `5 of 6 as expected`: the PASS with a missing name builds, so the probe kills M1 |
| Review 2: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count | 0; 0; 0 | `Exited (0) About an hour ago`; `Healthy`; `0` |
| Review 2: `SWING_REQUIRE_DATABASE=1 make … test` with `PYTEST_ADDOPTS="-m postgres -p mutant24 -p no:cacheprovider"`, for C0, M1 and the nine other tree survivors | 2; 0 (ten times) | C0 `5 failed, 99 passed, 832 deselected`; every survivor `104 passed, 832 deselected` |
| Review 2: the count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0 | `0`; `Stopped`; `Exited (0)` |
| Review 2: `mypy --strict --config-file /dev/null` on decision 3's alternative, with one annotation and with two | 0; 1 | `Success: no issues found in 1 source file`; `Name "values" already defined … [no-redef]` and the same for `missing` |
| Review 2: the tree's `_known(None)`; `git grep -n -e '_append' -e '_result(' -- '*.md' ':!docs/worklog/'` | 0; 0 | `ContractError: a ranked value cannot be unknown`; only `docs/architecture-decisions.md:827` |
| Review 2: the lens workflow `wf_a67f02ae-5d7` | stopped | 56 of 64 agents done: every lens and both skeptics of CR1 to CR12; eight reproductions of test gaps left, the critic not started |
| after Review 2's fixes: the suite with the dump plugin on the tree, `timeout 900`; `cmp`; `diff`; `sha256sum` against the HEAD dump | 0; 0; 0; 0 | `833 passed, 103 skipped in 90.11s`; identical; empty; `a668d1ff…` twice |
| after Review 2's fixes: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600` | 0; 0 | `All checks passed!`, `187 files already formatted`, `Success: no issues found in 87 source files`, the web check; `833 passed, 103 skipped in 56.10s` |
| after Review 2's fixes: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --exit-code -- tests/reference/golden_master.py`; `git diff --stat` | 0; 0; 0; 0 | `Resolved 34 packages in 0.91ms`; no output; no output; `docs/worklog.md`, `funnel.py` and `types.py` only |
| after Review 2's fixes: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; the count; `SWING_REQUIRE_DATABASE=1 make … test` (background), `timeout 900`; the count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0; 0 | `Exited (0) 35 minutes ago`; `Healthy`; `0`; `936 passed in 225.62s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| after Review 2's last edit of this entry, before the commits: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the four changed files | 0; 0; 1; 1 | `All checks passed!`, `187 files already formatted`, `Success: no issues found in 87 source files`; no output; nothing printed (the sides differ); no match |
| `git worktree remove --force <scratchpad>/wt-head`; `git worktree prune` | 0; 0 | the repository is the only worktree |
| `git fetch origin`; `git rev-parse HEAD origin/main` (before the commits) | 0; 0 | both `38f6d20fdae812ab608a8449656bdac7b6a58744` |
| (owner's ask) `git commit` ×2: the code (`funnel.py`, `types.py`); this entry and its index row | 0; 0 | `d05c1da`; `8199a86` |
| (owner's ask) `git push origin main` | 0 | `38f6d20..8199a86  main -> main` |
| `gh run list --branch main` (polled until the run appeared); `gh run watch 36938691509 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log`, the result lines | 0; 0; 0; 0 | run 36938691509 on `8199a86`; `completed success 8199a861315382d4005a3a232e76ede6d477ed6d`; `All checks passed!`, `187 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `833 passed, 103 skipped in 52.55s` |
| the closing comment: a scan for `passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad` and agent ids, before and after the corrections; an accuracy verifier and a hygiene verifier, two agents in parallel | 0; 0; completed; completed | no hit, twice; every count, commit and CI claim held, and its corrections were made before posting: `38f6d20` for "HEAD" three times, the HEAD twins stated per behaviour, "Review 2" and the fallback's dropped bar, "No ADR section" moved out of the owner decisions, "reachable", the fallback gap and CR5 added to Left open, and four optional wordings; clean |
| (owner's ask) `gh issue close 24 --reason completed --comment …`; `gh issue view 24 --json state,stateReason,closedAt,comments`; the posted body against the checked draft | 0; 0; 0 | `Closed issue onurqnel/swing-trade#24`; `CLOSED COMPLETED 2026-10-01T23:16:05Z`, the comment `issuecomment-5942519565`; equal |
| the M2-09 row of `docs/design/06-mvp-scope.md` set to `closed` (an editor edit), its Blocked-by cell `#22, #23` kept | – | M2-10 (#25) is the first open row |
| after this record's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry and `docs/design/06-mvp-scope.md` | 0; 0; 1 | the five check lines with `187 files already formatted`; no output; no match |

## Not done

- **S1: no test reaches the new raise paths.** These are the PASS-with-missing `ContractError` and
  the loop's `_known` calls.
  - The issue says "No new test", and decision 2 set the seams.
  - Neither path is reachable through `evaluate_daily`: every stage declares an unknown for each
    missing name it records (stage 1 through its sector's status, since `evaluate_sectors` passes
    a sector only when both its values are known), and a PASS implies a known key.
  - Probe (a) shows the builder path. Probe (b) showed the PEP 695 form raising its text on a
    stdlib stand-in; Review 2's probe shows the tree's `_known(None)` raising `ContractError: a
    ranked value cannot be unknown`.
- **The `funnel_evaluation_reason` check in the builder:** not added, by decision 4 (docstring
  only). Whether #25, #26 or an issue of its own adds it is the owner's call.
- **Behaviours of the rewritten paths that no repository test pins** (Review 2, R1 to R3). Each
  predates #24: the mutant's HEAD twin survives too. Not taken here, because the issue says "No new
  test" and decision 2 set the seams. Whether they become acceptance criteria of #26, which moves
  the stage-5 chain, or an issue of their own is the owner's call.
  - Stage 5's split FAIL gate (`funnel.py:891-892`): without it a stock with a pending split passes
    stage 5 and reaches the watchlist, and `split_resolved` on a split FAIL can read 1 or be named
    missing. `tests/reference/README.md` line 378 credits `test_daily_funnel.py` with "unresolved
    and pending split cases"; those call `corporate_action_status` directly.
  - decimal-v1's eight-decimal comparisons, ranking keys and frozen values: `record` could return
    the unquantized value with every test green.
  - The order inside multi-name `missing` tuples; the stage-2 missing name of a stock without a
    sector; split counts recorded only with a corporate-action source.
- **The stage-5 `bars_missing` fallback with no prior unknown:** no dump record of this session
  reaches it, and no repository test does. Under the shipped windows stage 3 is UNKNOWN or FAIL
  first, so stage 5 reports a prior unknown or failure. Only the binder line changed there. Review 2
  reaches the branch with two in-memory setups (stage-5 `base_window` 250 or `atr_window` 249, one
  split-adjusted bar dropped 220 sessions back), byte-identical at HEAD and on the tree.
- **The per-area rows before the code:** only their ADR cells were read (Work, "Trigger and
  reading"). Review 2 read the rest after the fact and found no conflict; the order the protocol
  asks for cannot be restored.
- **Review findings not taken:**
  - S2: the issue's In scope and Out of scope fix the two no-sector idioms.
  - S3's switch half: the status chain stays apart from the recording, for #26.
  - S5: the issue fixes `_known`'s text.
  - Review 2, with the reasons in its table: CR1, CR2, CR3, CR4, CR6, CR7, CR11, CR12 and four
    pre-existing items outside #24.
- **CR5, `reclaim._outcome`:** it mirrors only `reclaim_evaluation_unknown` (`reclaim.py:458-459`),
  not 0005's `reclaim_evaluation_complete`. It is unchanged from HEAD and unreachable today (the one
  PASS site passes `missing=()`), and #24's Out of scope names `reclaim._outcome`. An issue of its
  own if wanted.
- **Review 2's completeness critic and eight skeptic reproductions:** not run. The workflow was
  stopped so the verification runs could go one at a time. Six of the eight are test gaps that the
  lead's mutants, liveness runs and database pass and the lens's own mutants reproduce; one is the
  Not done omission this review's reading confirms, and one a note for #25. The lead did the
  completeness pass.
- **`make web-build`, `make web-test`, `make compose-check`:** not run, because no web or Compose
  file changed.
- **`docs/agents/issue-tracker.md`,** the setup file the code-review skill expects: not created.
  The tracker is GitHub through `gh`, and adding the file is a tooling decision outside #24.
- **Committed, pushed and closed on the owner's ask (part B of Review 2's prompt):**
  - Two commits were pushed as `38f6d20..8199a86`, and CI run 36938691509 is green:
    - `d05c1da`, the code;
    - `8199a86`, this entry and its index row.
  - #24 is closed as completed with a summary comment, checked for accuracy and hygiene before
    posting.
  - The work-order row M2-09 reads closed in the commit that holds these lines. That commit's
    own push and CI run are not recorded here.
- **The shell's `VIRTUAL_ENV`:** not changed. `uv` ignores it with a warning, and the shell profile
  is the owner's.
- **`ponytail:` markers:** none added. The tracked diff counts 0, and this entry's matches are its
  own mentions of the search.
