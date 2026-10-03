# 2026-10-02: Issue #26: the value-level stage-5 verdict rule

## Work

- **Trigger and reading.** Issue #26 (M2-11, the first open work-order row). Its decision round
  ran first, on the owner's ask in chat, and the work then ran as `/work-issue 26` in plan mode.
  Read before the plan, in the protocol's order:
  - the root and calculation `CLAUDE.md`, the only directory file over the touched paths
    (`tests/` has none);
  - the issue body. It has no comments: `--comments` printed nothing, and the header counts 0;
  - the ADR Deferred list, decimal-v1 and utc-v1;
  - the per-area row "Daily funnel and versioned setups", in every column:
    - design 03 "Notation" to "The frozen setup" and "Evaluation output and ranking";
    - design 01 "Candidate snapshot and the intraday hand-off" and "Deterministic ranking";
    - the ADR sections #3 (with "Status precedence", "Split status" and "Cutoff and expiry"),
      #10, #5's decision 7 (by a grep), Pre-feed, #19 and #20;
    - `src/swing/calculation/CLAUDE.md`, `setups/README.md` and the setup file;
    - the stage-5 parts of `test_daily_funnel.py`, the boundaries file and the robustness file,
      and the README paragraphs the issue names.

    The issue has no "Design coverage" line;
  - the last two worklog entries in full: #25 in the decision round; #24 partly in the decision
    round (lines 1-60, 125-145, 405-470) and the rest in plan mode, before the plan.

  `main` was at `530c506`, equal to `origin/main`, with a clean tree. The issue fits one session,
  so there was no planning-with-files plan. The approved plan, `~/.claude/plans/26-zany-grove.md`,
  is outside the repository; this entry is the record.
- **Owner decisions (2026-10-02).** Three rounds went through `AskUserQuestion`: two
  `mattpocock-skills:grilling` rounds before the code, and one after the review. Each answer was
  the recommended option. The code and the tests cite them by these numbers.
  1. **Open point 1: `bars_missing` stays the last stage-5 unknown.** S6 pins today's order, so a
     missing pivot behind a missing expiry reports `next_session_unknown`; no reason code moves.
  2. **Open point 2: public.** `setup_verdict(prior, distance, *, feature_missing, split,
     next_session_known, setup)` is importable from `swing.calculation.funnel` and returns the
     `(StageStatus, ReasonCode | None)` pair `_status` decides.
  3. **Contradictory input, which the issue leaves open.** The public rule can receive two inputs
     `evaluate_daily` never produces, and a literal port of the body would give PASS for both:
     - a `SplitCheck` whose status and reason disagree (FAIL or UNKNOWN without a reason, PASS
       with one) raises `ContractError`;
     - an unknown distance with no feature recorded missing still counts as a missing feature:
       UNKNOWN `bars_missing`, last.

     Design 03: "Neither missing data nor an unvalidated LLM claim can produce a passing result".
     The docstring names both.
  4. **Scope.** #24's review item R1, the split FAIL gate through `evaluate_daily`, joins #26,
     as the pin the round offered: SYN-A1 with a 2-for-1 split on the next session is stage 5 FAIL
     `split_pending` with `split_resolved` 0 and is off the watchlist.
     The other offers stay open: R3's split counts recorded only with a corporate-action source,
     the builder's `funnel_evaluation_reason` check (#24 decision 4) and a stage 3/4 ticket. R3's
     order and stage-2 parts were not raised in the round and stay open with it. Open point 4 is
     no: the root rule changes an expected value only in its own change, and the issue forbids
     editing existing tests.
  5. **Second round, from the plan check: a fallback pin.** It runs through `evaluate_daily`,
     because the body's new flag line was otherwise pinned by no committed test.
  6. **Third round, after the review: the fallback pin's `missing` as a set.** The approved plan
     had the pin assert `("atr_249", "epsilon")` "in record order", without weighing issue #20's
     rule, which #22 makes binding: a multi-name `missing` is asserted only as a set, because no
     design or ADR text fixes its order. A post-review check found it ("Post-review checks"
     below). The pin now asserts `set(a1.missing) == {"atr_249", "epsilon"}`, and the stage-5
     multi-name order stays with R3, the owner's.

  Defaults the session stated in chat, without objection:
  - S7 and S8 pin decision 3;
  - R1 sits beside the no-source test;
  - `prior` is `Sequence[StageStatus]` with no length check;
  - the flag comes from what the six feature records appended;
  - the module docstring names the public rules. The issue's In scope assumes a list there, but
    the docstring named none of them, at `dad6c8b` either.
- **Plan check.** An independent read-only Plan agent checked the draft plan against the code and
  the issue. It loaded the planned functions in memory and found 0 differences from HEAD over 48
  fixture variants, the boundaries snapshot cut three ways and the missing benchmark. It
  confirmed S1 to S8 and R1 by hand, and that each named mutant dies only to its named test.

  Folded into the plan before any code:
  - the "before" dump taken after R1, which adds an `evaluate_daily` call;
  - #25's sweep kept and extended with `atr_window` 249 and the cutoff-bar variants, without which
    neither rewritten body line is visible to the dump. Its finding there became decision 5;
  - the README location the issue names;
  - R1's mypy assert and the sources of its values;
  - the additions-only, hash and scope checks;
  - the extra mutants, and the HEAD liveness of both pins before they exist.
- **Measured before writing code**, at `530c506`, before the first edit (`uv run --frozen --offline
  python <probe>`, Python 3.14.7; plan mode ran the same read-only on `.venv/bin/python -B`):
  - `Decimal("0.03000001") > Decimal("0.03")` is True and `Decimal("0.03") > Decimal("0.03")` is
    False; `quantize_contract_value(Decimal("0.030000004"))` renders `0.03000000` and
    `Decimal("0.03000001")` is unchanged; `any(())` is False. The shipped `setup.setup` is
    `SetupRule(base_window=20, atr_window=20, epsilon_atr_multiple=0.1, max_pivot_distance=0.03)`.
  - Controls only, never the source of an expected value:
    - R1's input at HEAD: SYN-A1 stage 5 FAIL `split_pending`, the three split values
      `0.00000000`, `missing` `()`, watchlist `["SYN-A2"]`;
    - the fallback pin's input at HEAD: the dropped session is 2025-10-10, the universe and stages
      1 to 4 PASS, stage 5 UNKNOWN `bars_missing` with `("atr_249", "epsilon")`, watchlist
      `["SYN-A2"]`.
  - Baselines: `make LOAD_ENV=: test` gives `849 passed, 103 skipped`; `test_daily_funnel.py`
    collects 55 items; the six pin node ids (13 items) are green.
  - **HEAD mutants**, each over the non-database suite:
    - the control C0h (the body's distance `>` → `>=`) is killed (6 failed in the funnel files);
    - MR1h (the body's split FAIL merge dropped) and MFBh (the body's `bars_missing` fallback
      dropped) each survive the whole suite with `849 passed, 103 skipped`: #24's two gaps hold
      at `530c506`.
- **Pins first, then red and green.**
  - **The two `evaluate_daily` pins**, added before any `src/` change: green at HEAD (`2 passed`);
    ruff, the format check and mypy pass. MR1h and MFBh rerun: each is now killed by its own pin
    alone (`1 failed, 117 passed`).
  - **The "before" dump**, with `src/` at HEAD and the two pins in (below).
  - **Red.** S1 to S8 and the two imports, with `git diff -- src/` empty: `ImportError: cannot
    import name 'setup_verdict' from 'swing.calculation.funnel'`, exit 2. The run covered
    `test_daily_funnel.py` alone, because the robustness file imports it and would fail to
    collect too, as in #25.
  - **G1, a plain port without decision 3:** `4 failed, 63 passed`. S1 to S6 are green. The three
    S7 inputs fail with `DID NOT RAISE`, and S8 gets `(PASS, None)`.
  - **G2, the guard and `or quantized is None`:** `67 passed`.

  The acceptance criteria fix the S cases up front, so they were written together, as #25's were.
  The implementation then went in these two vertical steps.
- **Built.**
  - **`setup_verdict`** sits in `funnel.py` between `corporate_action_status` and
    `_evaluate_setup`:
    - it refuses an inconsistent split check first;
    - then it runs the checks in the order the issue fixes: a FAIL among the prior statuses, else
      an UNKNOWN one; the distance above `setup.setup.max_pivot_distance`, compared after
      `_optional_contract_value`; the split's FAIL or UNKNOWN reason; no next session; last, a
      missing feature or an unknown distance;
    - it returns `_status(fail, unknown)`.

    It reads no clock, file, database or network, computes no ratio and appends no missing name.
  - **`_evaluate_setup`** keeps extraction and recording in today's order:
    - it binds `statuses` once and appends `MISSING_PRIOR_STAGES` at the top, only when a prior
      stage is UNKNOWN and none is FAIL;
    - `missing_before_features = len(missing)` is taken before the six feature records, and
      `feature_missing = len(missing) > missing_before_features` after `pivot_distance`;
    - the split values and counts, `MISSING_EXPIRES_AT`, the thresholds and the frozen values are
      as before;
    - the pair comes from `setup_verdict(statuses, distance, feature_missing=…, split=check,
      next_session_known=next_session is not None, setup=context.setup)`.

    No `fail` or `unknown` local remains in the body.
  - **The module docstring** says that beside `evaluate_daily` the rules a stage applies to its
    inputs are public and testable without the engine: `evaluate_sectors`, `evaluate_leaders`,
    `corporate_action_status`, `setup_verdict` and `rank_candidates`.
  - **Tests**, all in `tests/reference/test_daily_funnel.py`:
    - beside the no-source test, R1
      (`test_a_split_pending_for_the_next_session_keeps_the_stock_off_the_watchlist`) and the
      fallback pin (`test_a_missing_stage_5_feature_alone_makes_stage_5_unknown_bars_missing`),
      which asserts its two missing names as a set (decision 6);
    - at the end of the file, after the split hand cases, S1 to S8: a section comment, the keyword
      helper `_verdict`, module constants for the base, and a docstring with the derivation for
      each case. Each line changes only what it names, relative to its own line's base; S6's
      last line is FAIL `close_too_far_below_pivot` only under that reading.

    That makes 12 pytest items (S7 has three parameters, so each input showed red on its own): the
    file goes from 55 to 67 items, and the suite from `849 passed, 103 skipped` to
    `861 passed, 103 skipped` (952 to 964 with the database). The plan had counted 10. Review 2
    (below) added two more `evaluate_daily` pins and sixteen asserted cases in S1 to S6: 14 items,
    69 in the file, `863 passed, 103 skipped`, 966 with the database.
  - **`tests/reference/README.md`:**
    - a "Since #26" sentence in the `test_daily_funnel.py` paragraph;
    - in the Comparison-edges sub-bullet of the boundaries file (the issue's wording), pivot
      distance 0.03 and the stage-5 precedence are also pinned on values alone, with 0.03000001
      failing;
    - the table row "Price-basis consistency on split and dividend examples" gains R1, because
      until now its "pending split" cases called `corporate_action_status` directly (#24's R1).

    The `_freeze` sentence stays. `docs/design/README.md` is unchanged: there is no new test file.
- **After the code.**
  - **The dump.** `dump_hook.py`, #25's scratch plugin, extended. #25's 33 stage-2 variants stay,
    and 31 stage-5 variants run on the same first `test_daily_funnel.py` call:
    - SYN-A1's split: none, pending on 2026-08-28, unresolved on 2026-08-27, or a split 220
      sessions back with the split-adjusted bar 221 back dropped (UNKNOWN `bars_missing` from the
      check); a source of None once;
    - × the next session kept or cut from the list;
    - × the shipped setup, `base_window` 250 or `atr_window` 249, each with the split-adjusted bar
      220 sessions back dropped;
    - plus the missing benchmark with a pending split.

    Before and after: 119 lines (55 calls, 64 variants, 5 raises), 12,329,013 bytes, sha256
    `4dcbd483403d7870…`, and 5,975 evaluations; `cmp` and `diff` exit 0.

    The stage-5 combinations reached include:
    - FAIL `prior_stage_failed` with nothing missing, with the six features, and with
      `split_resolved` and `expires_at`;
    - FAIL `close_too_far_below_pivot` with `prior_stages`;
    - FAIL `split_pending` with nothing missing, with `prior_stages` (the missing benchmark) and
      behind missing features; FAIL `split_unresolved` with nothing missing, behind missing
      features and with `expires_at`. A split pending for the next session needs a listed next
      session, so the variants without one report `next_session_unknown`;
    - UNKNOWN `bars_missing` from the flag alone (`atr_249, epsilon`), from the split check
      (`split_resolved`) and behind a missing pivot;
    - UNKNOWN `corporate_actions_unknown`;
    - UNKNOWN `next_session_unknown`, alone and over missing features;
    - UNKNOWN `prior_stage_unknown`, alone and as `('prior_stages', 'pivot', … 'pivot_distance')`;
    - PASS.
  - **The acceptance checks:**
    - the body grep (`sed` from `def _evaluate_setup` to `def _freeze`, then the four patterns)
      prints nothing;
    - `grep -rn 'import _' tests` prints nothing;
    - no `def` or `class` line is removed from `funnel.py`;
    - `test_daily_funnel.py` loses 0 lines;
    - the boundaries file, the robustness file and `golden_master.py` have no diff;
    - the six pin node ids are green at HEAD, after the body and on the reviewed tree, and every
      whole-suite run between includes them: the SYN-A1 order pin, the two boundaries order pins,
      the robustness pin, the 0.03 test and the golden master (`BASELINE_RESULT_HASH`
      `aafd5feb…eaca5`). The red run errors the SYN-A1 order pin with the rest of its file, by
      construction.
  - **Mutants on the tree**, the three funnel files first and survivors over the whole suite;
    anchors from the code as written, each asserted to occur once, with a marker, and no
    `SyntaxError`.

    | Mutant | Killed by |
    |---|---|
    | C0t: #25's cut `>` → `>=` (control) | 40 tests |
    | MAC: `setup_verdict`'s `quantized > …max_pivot_distance` → `>=` (the acceptance criteria's mutant) | 7 tests, among them `test_a_close_exactly_three_percent_below_the_pivot_qualifies` and S1, plus the two `valid_to` tests and the stage-5 unknown-order pin, all on S5-PIVOT at 0.03 |
    | MW: the body passes a PASS check whenever the real check FAILs | R1 alone |
    | MF: `feature_missing` forced False | the fallback pin alone |
    | MQ: the rule's quantize dropped | S1 alone (0.030000004) |
    | MO1: the feature fallback before the next-session check | S6 alone |
    | MO2: the split check before the distance | S3 alone |
    | MG: the guard dropped | S7, three items |
    | MN: `or quantized is None` dropped | S8 alone |
    | MP: `prior_stages` named under a prior FAIL too | `test_a_failed_prior_stage_is_reported_before_the_pivot_distance` (`missing == ()`) |
    | MPP: the `prior_stages` append moved after the features | none: it survives the whole suite (`861 passed, 103 skipped`); `test_daily_funnel.py` with the dump shows SYN-A1's and SYN-A2's `missing` reordered in 2 of 76 lines (variants `G-SYN-A1-sa0` and `G-SYN-A2-sa0`). Under Not done |

- **Review (`mattpocock-skills:code-review`).** A Standards reviewer and a Spec reviewer read
  `git diff HEAD` in parallel and read-only, with no pytest, make or uv runs, because the database
  pass was running; in-memory `.venv/bin/python -B` checks that write nothing were allowed. The
  spec was the issue body and decisions 1 to 5. The standards were the root and calculation
  `CLAUDE.md`, decimal-v1, utc-v1 and the skill's smell baseline.
  `docs/agents/issue-tracker.md`, which the skill expects, does not exist; the tracker is GitHub
  through `gh`, as the work-issue protocol says.
  - Spec found nothing wrong and no scope creep. In memory it found 22 fixture variants identical
    to HEAD's engine, and S1 to S8, R1 and the fallback pin passing.
  - Standards found no hard violation once this entry exists, with decimal-v1 and utc-v1 held.

  | Finding | Axis | Action |
  |---|---|---|
  | Std S1: the docstring said an unknown distance is an input `evaluate_daily` never produces; it produces one whenever the pivot or close is missing, always with the flag set | standards, fix | taken: "an unknown distance with no feature recorded missing" |
  | Std S2: the code and tests cite "#26 decision 1/3" and "owner decision 3/5", which resolve only to the plan until this entry exists | standards, hard until fixed | taken: this entry numbers decisions 1 to 5 the same way |
  | Std S3: Mysterious Name, `recorded` counts the missing names before the features | standards, judgement | taken: `missing_before_features` |
  | Std S4: Duplicated Code, the body's prior-stage condition restates the rule's precedence, and `next_session is None` feeds two lines | standards, judgement | not taken: the issue's In scope keeps the missing-name appends in the body |
  | Std S5: R1's `split_resolved` 0 lacked an independent source | standards, judgement | taken: the comment cites the flag unit, SYN-A6's hand-valued 1 in `test_setup_stage_and_frozen_setups`, decision 4 and #24's R1 |
  | Std S6: the S-section comment credited ADR "Status precedence" with the order, which the issue's In scope states | standards, judgement | taken: "on the order issue #26 states" |
  | Spec F1: no case puts an unknown distance behind another unknown; two mutants, the None trigger moved before the next-session check (MNX1) and before the prior check (MNX2), survived the whole suite (`861 passed, 103 skipped` each) | spec, partial | taken: one S6 assert, a missing pivot behind a missing expiry, open point 1's own example; MNX1 and MNX2 are now killed by S6 alone |
  | Spec F2: the plan counted 10 new items, the diff adds 12 | spec, count | recorded: Built gives 12 and why |
  | Outside the diff: the boundaries comment "issue #26 decides it" is now stale | both | not taken: the acceptance criteria keep that file unedited; under Not done |

  After the fixes:
  - ruff, the format check and mypy pass; the three funnel files give `128 passed`; the pins are
    green;
  - the thirteen tree mutants, rerun, give the same killers;
  - the dump is byte-identical to the "before" dump again;
  - the root verification set and the database run were repeated (the table below).
- **Post-review checks (2026-10-02).** The owner asked which Not done items can be done, then for a
  review prompt for another session. Three read-only workflows ran (Review 2 added the third to
  this record):
  - **`wf_2e038cc2-f1d`**, ten agents, none failed: one assessor per group of Not done items, then
    one adversarial verifier each. The result, with the verdicts, is saved at
    `~/.claude/plans/issue-26-not-done-feasibility.json`. Its R3 assessor found the fallback
    pin's ordered tuple (decision 6). Its verifier added that #26's own "Rules that bind" say
    "The recording order must not move", which MPP breaks while every pin #26 names stays green
    (under Not done).
  - **`wf_1b749069-3f4`**, an accuracy check and a completeness check of the review prompt. One
    finding concerned this entry: the tally line claimed `split_pending` with `expires_at`, which
    no variant reaches. That line is corrected above.
  - **`wf_afa25e2d-ade`**, two agents, none failed: an accuracy and a completeness re-check of the
    rewritten review prompt. One finding concerned this entry: decision 4 did not say that R3's
    order and stage-2 parts were never raised in the round. That sentence was this entry's last
    edit before Review 2.

  After decision 6:
  - ruff, mypy, the three funnel files (`128 passed`) and the pins are green;
  - MF is still killed by the fallback pin alone, with `ContractError: setup of SYN-A1 is PASS
    with a missing feature: atr_249, epsilon`, and the control C0t by 40;
  - the dump is byte-identical to the "before" dump;
  - the verification set and the database run were repeated (the table below).
- **Review 2 (2026-10-03, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-26-review-prompt.md`, in plan mode first; a read-only Plan agent checked
  its plan against the prompt. The building session's scratch files were gone, so the dump plugin
  and the mutant specs were recovered from that session's transcript, and the hook, the driver and
  the differential harness from the #25 review's. Ultracode was off: no lens workflow ran, and the
  lead reproduced each finding itself. The evidence, each before the fixes:
  - **The dump diff, rebuilt.** HEAD in a detached worktree with the two pins copied in
    (`851 passed, 103 skipped`) and the tree (`861 passed, 103 skipped`): both 119 lines,
    12,329,013 bytes, sha256 `4dcbd483…fdb64f79`, the building session's value; `cmp` exit 0; the
    tally above, with every stage-5 combination listed there.
  - **A differential run** of HEAD's funnel beside the tree's in one process (a scratch
    `diff26.py` loading the worktree's `funnel.py` as a second module): 800, then 3,000 random
    stage-5 variants over the fixture and the boundaries universe, 650 of them under an ambient
    `decimal` precision of 3: 0 mismatches of the full snapshot walk and hash. The variants mix
    splits (pending, unresolved, unverifiable, one-for-one, before the window, known late, without
    a ratio), no source, no next session, bar drops in the base and ATR windows, other
    `base_window`, `atr_window` and `max_pivot_distance` values, dropped memberships, proxy bars
    and the benchmark, and a zero pivot. Plain random variants never made the flag the only
    unknown: the control with the flag forced False showed 0 mismatches of 600. A third run of
    1,500 trials, 300 of them under precision 3, therefore put about half of its fixture variants
    on the wide-window recipe: 0 mismatches, 214 stage-5 `bars_missing` evaluations, and the same
    control then showed 96. Four other mutants as controls gave 40 to 223 mismatches of 600.
  - **An independent model** of stage 5, written by an agent from ADR "Status precedence", the
    issue's In scope and decisions 1 and 3, with no repository file read: 963,688 generated cases
    (the 81 prior tuples, 22 distances, the flag, all 111 status and reason pairs of a split check,
    the next session; six other maxima; an ambient precision of 3), 0 disagreements, refusals
    included (270,864 of the 791,208 cases over the shipped maximum).
  - **The public rule's edges.** NaN, an infinity, `1E+20` and wider raise `NumericPolicyError`
    exactly as `evaluate_leaders` does on the same value, and a float, int or str distance raises
    `AttributeError` as it does there. Zero, minus zero and negative distances pass. The ambient
    context changes nothing at precision 1, 3 or 6. A reason of the wrong kind passes the guard,
    which checks only that a reason is present (decision 3). `prior` is not length-checked (the
    stated default): an empty one adds no reason and can PASS. A one-shot iterator holding an
    UNKNOWN, plain `'fail'` or `'unknown'` strings in `prior` and a split check whose status is
    the plain string `'fail'` return PASS, because the rule scans `prior` twice and compares by
    identity (F-6).
  - **The entry's steps, rerun.** Red with the tree's test file on HEAD's `src` (`ImportError`,
    exit 2). G1 as the guard and the None trigger dropped together: the three S7 items and S8
    fail. With the two pins deselected, C0h is killed (`6 failed, 110 passed, 2 deselected`) and
    MR1h and MFBh survive HEAD's suite (`849 passed, 103 skipped, 2 deselected`); with the pins,
    each dies to its own pin alone (`1 failed, 117 passed`). The thirteen tree mutants have the
    killers of the table above. MPP moves 2 of 76 dump lines and also survives the 104 postgres
    tests. MNX1 and MNX2 survive (`128 passed`; `861 passed, 103 skipped`) on a scratch copy of
    the tree without F1's S6 assert.
  - **New mutants** (41 on the tree, 2 on HEAD; the three funnel files, survivors over the whole
    non-database suite; anchors asserted once, every marker present, no `SyntaxError`). 19 were
    killed. Of the 22 survivors, four change no result: the flag taken before the
    `pivot_distance` record and the flag counting every missing name are equal on every input,
    and the guard after the quantize and an early return on a prior FAIL differ only in what a
    non-finite distance meets. The other eighteen:
    - the call's `distance` passed as 0, its maximum doubled, and the distance hidden when anything
      is missing (F-1). At HEAD the whole distance check can be dropped
      (`849 passed, 103 skipped, 2 deselected`);
    - stage 4's status dropped from `statuses` (F-2), at HEAD too;
    - the maximum hard-coded as `Decimal("0.03")`, a zero distance treated as missing,
      `ROUND_FLOOR` and `ROUND_HALF_UP` in the rule's quantize, `abs()` on the distance (F-3);
    - a split FAIL yielding to a prior unknown, to a missing next session and to a missing
      feature, and the distance or a prior FAIL yielding to a missing next session (F-4);
    - three one-pair swaps of non-adjacent checks, and the missing names recorded twice (F-5).

    MPP and four of these survivors also ran over the postgres tests through `make` and survived
    (`104 passed, 860 deselected` each): the stage-4 drop, the distance passed as 0, the
    hard-coded maximum and the zero distance. Every adjacent pair of the five checks is pinned, so
    no permutation of them survives.
  - **The record against the building session's transcript.** The thread ranges, the `db` stop,
    the probe values, the red, G1 and G2 outputs, both dumps and every mutant line hold, as does
    the reading of #24's and #25's entries in full. Findings F-8 below came from this pass.
  - **The built-in `/code-review max`** returned before its lead phase, so the session acted as
    lead for its ten finders: no correctness bug, 17 deduplicated candidates. Ten fold into F-1 to
    F-8; seven are by design, already judged or outside the diff.

  The owner chose in three `AskUserQuestion` calls on 2026-10-03: the record fixes and the comment
  and doc wording, without the docstring sentence on `prior` and the fallback pin's own hash; the
  value asserts and the two engine pins, without the transitivity asserts and `sorted()`; part B;
  and for part C, C1 and four issue drafts (R3, #25's pins, the sort-key negation, the rule's
  inputs), without C3. For the drafts the owner answered that the recording order of `missing`
  becomes a contract, and that F-11 pins today's behaviour (an unranked member does not name
  `leader_rank`). Both answers shape the drafts only; the ADR section on the order is written with
  R3's issue.

  | Finding | Action |
  |---|---|
  | F-1: no test made `evaluate_daily` fail a stock on the pivot distance, so the call's `distance` and `setup` arguments were pinned on the passing side only; older than #26 | taken: `test_a_close_too_far_below_the_pivot_fails_stage_5_and_leaves_the_watchlist`, the fixture under `max_pivot_distance` 0.0045 (SYN-A1's 0.00400000 passes, SYN-A2's 0.00455789 fails). The zero-distance and doubled-maximum mutants and HEAD's twin now die to it alone; the third mutant still survives (Not done) |
  | F-2: no test failed a stock on stage 4 alone, so stage 4 could drop out of the stage-5 gate; older than #26 | taken: `test_a_failed_stage_4_alone_fails_stage_5_and_leaves_the_watchlist`, the fixture under accumulation `min_ratio` 0.60 (SYN-A1's 0.57007503 fails stage 4, SYN-A2's 0.61379808 passes). The mutant and HEAD's twin now die to it alone |
  | F-3: S1 to S8 left unpinned that the maximum is the setup's, a zero distance, the rounding mode, and stages 3 and 4 as prior positions | taken: five cases in S1 (the tie 0.030000005, 0.030000006, distance 0, and 0.04 and 0.05000001 under a maximum of 0.05) and three in S2 (stage 4 FAIL; stage 3 and stage 4 UNKNOWN, one assert in a loop). The hard-coded maximum now dies to the distance pin and S1, the zero distance and both rounding modes to S1 alone. A negative distance stays unpinned (Not done) |
  | F-4: README:131 said the cases pin "a known failure winning over every unknown", while five of the eleven failure-and-unknown pairs were pinned nowhere | taken: three cases in S3, two in S5, and one each in S2, S4 and S6 (a prior failure over a prior unknown, over an unknown split and over an unknown distance), so the sentence holds on values alone. The three split-FAIL mutants now die to S3 alone and the two missing-next-session mutants to S5 alone. Sixteen asserted cases in all with F-3's, in fifteen `assert` statements; thirteen were offered, the last three are of the same kind |
  | F-5: three order pairs hold only by transitivity, and the fallback pin's `set()` hides a repeated missing name | not taken: the owner left the group out; under Not done |
  | F-6: out-of-contract `prior` values fail open in the public rule | not taken as a docstring sentence; the hardening is a behaviour change and becomes a part C draft |
  | F-7: R1's comment cited the 2026-09-11 worklog and decision 4 for `split_resolved` 0, and neither held the value; the docstring and README:138-140 credited ADR "Status precedence" with the stage-5 order; S7 and S8 said "owner decision 3 of 2026-10-02", the form L11 uses for #25's; the fallback pin's variant keeps the shipped `definition_hash` | taken, except the hash: the comment cites SYN-A6's inline hand check, and decision 4 above now states the pin's values as the round offered them; the docstring and the README credit issue #26 with the order; S7 and S8 say "of issue #26" |
  | F-8: eight exit values in four rows were numbers the session never echoed; the last row listed the `--no-index` check as run after the last edit; the third workflow was unrecorded; Std S4's "not taken" was missing from Not done | taken: the eight cells read `–`, the last row is split in two, `wf_afa25e2d-ade` is recorded, and Not done lists Std S4 |
  | Seven further candidates: the flag's positional window (`bool(missing)` and a start of 0 are equal today), Std S4 with drift counts, a reason of the wrong kind passing the guard, the pairing checked in the rule and not in `SplitCheck`, the re-quantize (about 4 µs per member), the bar-drop filter typed again and a local `snapshot`, and the zero-pivot guard unpinned before and after | not taken: stated defaults, decision 3, already judged, style, or outside the diff |

  After the fixes: ruff, the format check and mypy pass; the three funnel files give `130 passed`
  and the six pins `13 passed`; `test_daily_funnel.py` collects 69. The mutants the table names
  die as it says, the control C0t fails 42, and MPP and the five survivors left unpinned (the
  three swaps, the names recorded twice, `abs()`) survive the fixed tree too
  (`863 passed, 103 skipped`). HEAD with the four pins copied in
  (`853 passed, 103 skipped`) and the tree (`863 passed, 103 skipped`) give the same dump again:
  121 lines (57 calls, 64 variants, 5 raises), 12,581,222 bytes, sha256 `c5ba23f2…0996c2e`, 6,095
  evaluations. The root verification set and the database run are in the table below. The
  built-in review's agents wrote 106 scratch files under the scratchpad's `review/` and the model
  writer one; nothing in the repository changed except by the fixes.
- **Records.**
  - **ADR:** no section. A behaviour-preserving refactor meets none of the three triggers.
    Decision 3 is the new function's contract on inputs `evaluate_daily` never produces, as #25's
    decision 5 was. Decision 5 is a test placement, and decision 6 keeps an existing test rule.
  - **Unchanged:**
    - `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and `canonical-output-v1`: the golden-master test
      is green, and `golden_master.py` and `contracts.py` are untouched;
    - every existing test and expected value;
    - `setups/`, `migrations/`, `schemas/`;
    - `src/swing/calculation/{features,reasons,types,setup}.py`;
    - `src/swing/reporting/`, `src/swing/infrastructure/`, `src/swing/replay/`.
  - **Scratch files:** the probe, the dump plugin, the mutant hook and driver and the tally are not
    versioned. Their output above is the record.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C /home/onur/git/swing-trade
UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …` under `ulimit -u` and `timeout`; the
`ulimit -u` value was the measured thread count plus 500, and the counts printed were 1,599 to
1,699 threads (1,238 to 1,239 after the post-review workflows ended). Database output was read
through `grep -iv password`. Every `uv run` warned that
the shell's `VIRTUAL_ENV`, another project's environment, does not match `.venv` and is ignored.
The mutant driver and the tally ran on the system `python3`, without a `swing` import. A `–` in
the Exit column marks a status the session did not capture. Review 2 checked each cell against
the building session's transcript and turned eight more into `–`: the command ran and printed
the result recorded, but its status was never echoed.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `ls -la .planning` | –; – | seven files; `No such file or directory` |
| `gh issue view 26 --repo onurqnel/swing-trade`; `… --comments` | –; – | the body, header `comments: 0`; nothing printed |
| `git status --porcelain`; `git rev-parse HEAD origin/main` | –; – | clean; both `530c50698a89e1b43059736cfb1a6a29e8c0f249` |
| plan mode, read-only: `.venv/bin/python -B -` with the arithmetic, R1 and fallback probe | 0 | the values under "Measured before writing code" |
| Plan agent: an independent read-only check of the draft plan | completed | nothing in the design; the evidence findings folded in, decision 5 from its finding 2 |
| `uv run --frozen --offline python <probe>` | 0 | Python 3.14.7; the values above |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `849 passed, 103 skipped in 32.32s` |
| `uv run … pytest --collect-only -q` on `test_daily_funnel.py`; the six pin node ids | 0; 0 | `55 tests collected`; `13 passed in 3.47s` |
| HEAD mutants C0h, MR1h, MFBh (`run_mutants.py`, `timeout 1800`) | 0 (driver); 1, 0, 0 (funnel files); 0, 0 (suite) | `6 failed, 110 passed`; `116 passed` twice; `849 passed, 103 skipped` twice |
| the two pins at HEAD; `ruff format --check`; `ruff check`; `mypy` | 0; 0; 0; 0 | `2 passed, 55 deselected`; `1 file already formatted`; `All checks passed!`; `Success: no issues found in 87 source files` |
| MR1h and MFBh rerun with the pins | 0 (driver); 1; 1 | `1 failed, 117 passed`, R1 and the fallback pin respectively |
| the "before" dump: `PYTHONPATH=<scratchpad> DUMP_OUT=… uv run … pytest -q -p dump_hook -p no:cacheprovider tests`, no `POSTGRES_*`, `timeout 900`; `sha256sum`; `tally.py` | 0; –; – | `851 passed, 103 skipped in 34.40s`; 119 lines, 12,329,013 bytes, `4dcbd483403d7870…`; 55 calls, 64 variants, 5 raised, 5,975 evaluations |
| red: `uv run … pytest -q -p no:cacheprovider tests/reference/test_daily_funnel.py`, with `git diff -- src/` at 0 lines | 2 | `ImportError: cannot import name 'setup_verdict' from 'swing.calculation.funnel'`; `1 error in 0.39s` |
| G1 and G2: the same file | 1; 0 | `4 failed, 63 passed in 1.06s`; `67 passed in 1.09s` |
| after the body: `ruff format` on the two files; `ruff check src tests`; `mypy`; the three funnel files; the six pins | 0; 0; 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `128 passed in 1.99s`; `13 passed in 2.38s` |
| the "after" dump, `timeout 900`; `cmp`; `diff` | 0; 0; 0 | `861 passed, 103 skipped in 33.66s`, 119 lines, 12,329,013 bytes, `4dcbd483403d7870…`; identical; empty |
| MPP's dump: `test_daily_funnel.py` with the dump plugin, unmutated and with MPP | 0; 0 | `67 passed` both; 2 of 76 lines differ (`G-SYN-A1-sa0`, `G-SYN-A2-sa0`) |
| the body grep; `grep -rn 'import _' tests --include='*.py'`; `git diff -U0 -- …funnel.py \| grep -E '^-(def\|class) '`; `git diff -U0 -- …test_daily_funnel.py \| grep -c '^-[^-]'`; `git diff --exit-code --stat` on the boundaries, robustness and golden-master files | 1; 1; 1; –; 0 | no match; no match; no match; `0`; no output |
| the eleven tree mutants (`run_mutants.py`, `timeout 3000`) | 0 (driver); pytest 1 for each killed, 0 and 0 for MPP | the table under "After the code" |
| first tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `188 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `861 passed, 103 skipped in 32.42s`; `Resolved 34 packages in 0.54ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count | 0; 0; 0 | `Exited (0) About an hour ago`; `Healthy`; `0` |
| first tree: `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count | 0; 0 | `964 passed in 120.20s`; `0` |
| review: `mattpocock-skills:code-review` (Standards and Spec reviewers, in parallel, read-only) | completed | the review table |
| F1's mutants MNX1 and MNX2 before the assert | 0 (driver); 0, 0 (funnel files); 0, 0 (suite) | `128 passed` twice; `861 passed, 103 skipped` twice |
| reviewed tree: `ruff format`; `ruff check src tests`; `mypy`; the three funnel files; the six pins | –; –; –; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `128 passed in 1.84s`; `13 passed in 2.21s` |
| reviewed tree: the thirteen mutants, rerun | 0 (driver); pytest 1 for each killed, 0 and 0 for MPP | the same killers; MNX1 and MNX2 killed by S6 |
| reviewed tree: the dump, `timeout 900`; `cmp`; `diff` against the "before" dump | 0; 0; 0 | `861 passed, 103 skipped in 33.18s`, 119 lines, 12,329,013 bytes; identical; empty |
| reviewed tree: `make … check`; `make … LOAD_ENV=: test`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines with `188 files already formatted`; `861 passed, 103 skipped in 30.14s`; `Resolved 34 packages in 0.45ms`; no output |
| reviewed tree: the count; `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count | –; 0; – | `0`; `964 passed in 118.92s`; `0` |
| `docker compose … stop db`; `… ps -a db` | 0; 0 | `Stopped`; `Exited (0)`, the state it was found in |
| post-review: workflows `wf_2e038cc2-f1d` (ten agents), `wf_1b749069-3f4` (two agents) and `wf_afa25e2d-ade` (two agents), read-only on the repository | completed | the findings under "Post-review checks"; the first two workflows' agents wrote scratch files only, under the scratchpad's `wf-feasibility/`; after the third the `git diff HEAD` hash was unchanged |
| decision 6: `ruff format` on the test file; `ruff check src tests`; `mypy`; the three funnel files; the six pins | 0; 0; 0; 0; 0 | `1 file left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `128 passed in 3.25s`; `13 passed in 2.12s` |
| decision 6: C0t and MF rerun (`run_mutants.py`) | 0 (driver); 1; 1 | `40 failed, 88 passed`; `1 failed, 127 passed`, the fallback pin, on `ContractError: setup of SYN-A1 is PASS with a missing feature: atr_249, epsilon` |
| final tree: the dump, `timeout 900`; `cmp` against the "before" dump | 0; 0 | `861 passed, 103 skipped in 29.89s`, 119 lines, 12,329,013 bytes; identical |
| final tree: `make … check`; `make … LOAD_ENV=: test`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines with `189 files already formatted`; `861 passed, 103 skipped in 30.88s`; `Resolved 34 packages in 0.58ms`; no output |
| final tree: `… ps -a db`; `… up -d --wait --wait-timeout 60 db`; the count; `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count; `… stop db`; `… ps -a db` | –; 0; –; 0; –; 0; – | `Exited (0) 59 minutes ago`; `Healthy`; `0`; `964 passed in 111.84s`; `0`; stopped; `Exited (0)`, the state it was found in |
| one edit before the building session's last (this entry at 359 lines): `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the five changed files; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; –; – | `All checks passed!`, `189 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no match; `0`; `2`, each the entry's own mention of the search or the marker |
| after the building session's last edit of this entry: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry; `grep -c 'ponytail:'` on this entry | 0; 0; 1; – | the same four check lines with `189 files already formatted`; no output; no match; `2`. The `git diff HEAD` hash was the one of the run above, so the four tracked files were unchanged |
| Review 2, step 0: `git rev-parse HEAD origin/main`; `git status --short`; `git diff HEAD \| sha256sum`; `sha256sum` on this entry | 0; 0; 0; 0 | both `530c50698a89e1b43059736cfb1a6a29e8c0f249`; the four modified files and this entry; `f1e866bb…`; `c1b5a426…`, each as the prompt gives it. From the first scratch run on, a script compared the two hashes, the status and `HEAD` before every recorded run, up to the fixes |
| Review 2: `gh issue view 26 --repo onurqnel/swing-trade`; `… --comments`; the same two for #27 | 0; 0; 0; 0 | both bodies; no comment on either |
| Review 2: `git worktree add --detach <scratchpad>/wt-head HEAD`; `uv sync --frozen --offline` in it; the two pins copied into its `test_daily_funnel.py` and run on HEAD's `src` | 0; 0; 0 | `HEAD is now at 530c506`; the worktree's own `.venv` from the repo's `UV_CACHE_DIR`; `2 passed, 55 deselected in 1.82s` |
| Review 2: the built-in `/code-review max` | completed | ten finders, the session as lead; 17 candidates after deduplication |
| Review 2: the HEAD dump in the worktree, `timeout 900`; the tree dump, `timeout 900`; `sha256sum` on both; `cmp`; `tally.py` | 0; 0; 0; 0; 0 | `851 passed, 103 skipped in 41.05s`; `861 passed, 103 skipped in 35.84s`; both 119 lines, 12,329,013 bytes, `4dcbd483403d7870…`; identical; 55 calls, 64 variants, 5 raised, 5,975 evaluations |
| Review 2: red, the tree's `test_daily_funnel.py` on HEAD's `src` in the worktree | 2 | `ImportError: cannot import name 'setup_verdict' from 'swing.calculation.funnel'`; `1 error in 0.37s` |
| Review 2: `run_mutants.py` for the HEAD set without the two pins, with them, G1 and the thirteen tree mutants, `timeout 1500` each | 0 (driver, four times); pytest 1 for each killed mutant, 0 for each survivor | C0h `6 failed, 110 passed, 2 deselected`; MR1h and MFBh `116 passed, 2 deselected` and `849 passed, 103 skipped, 2 deselected`, then `1 failed, 117 passed` each; G1 `4 failed, 124 passed` over the three files; the thirteen as the table under "After the code", MPP `128 passed` and `861 passed, 103 skipped` |
| Review 2: MNX1 and MNX2 on a scratch worktree of the tree without F1's S6 assert (`git worktree add`, `uv sync`, `run_mutants.py`) | 0; 0; 0 (driver); 0, 0 (funnel files); 0, 0 (suite) | `128 passed` twice; `861 passed, 103 skipped` twice |
| Review 2: MPP's dump, `test_daily_funnel.py` with the dump plugin, unmutated and with MPP | 0; 0 | `67 passed` both; 2 of 76 lines differ (`G-SYN-A1-sa0`, `G-SYN-A2-sa0`) |
| Review 2: `run_mutants.py` for 34 new mutants, `timeout 3000`; for 7 more and the 2 HEAD twins, `timeout 3000` each | 0 (driver, three times); pytest 1 for each killed mutant, 0 for each survivor | 19 killed, 22 survive the three funnel files (`128 passed`) and the suite (`861 passed, 103 skipped`); the HEAD twins `116 passed, 2 deselected` and `849 passed, 103 skipped, 2 deselected` |
| Review 2: `diff26.py`, 800 trials, `timeout 1800`; 3,000 trials with a new seed; its copy with the wide-window recipe (`diff26b.py`), 1,500 trials | 0; 0; 0 | `mismatches=0` three times (`raised=64`, `188`, `103`, the same on both sides), in 38.7 s, 132.1 s and 69.4 s |
| Review 2: the same two harnesses with a mutant as the tree side (five controls of 600 trials, one of 1,500 with the recipe); a mutant against the tree (two of 800, two of 1,500 with the recipe) | 0, six times; 0, four times | controls: 57, 55, 40, 223 and 0 mismatches of 600, then 96 of 1,500 for the one that showed 0; the two equivalence mutants 0 mismatches each time |
| Review 2: `model26.py` (the agent's model against `setup_verdict`); `edges26.py` | 0; 0 | `cases=963688 disagreements=0`; the edges above |
| Review 2: `uv run … pytest --collect-only -q` on `test_daily_funnel.py`; the three funnel files; the six pins | 0; 0; 0 | `67 tests collected`; `128 passed in 1.76s`; `13 passed in 3.63s` |
| Review 2: the five acceptance greps of the building session's row; `git diff --check`; the trailing-space grep over the five changed files; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry; `git diff --no-index --check /dev/null` on this entry | 1; 1; 1; 1; 0; 0; 1; 1; 0; 1 | no match three times; `0`; no output; no output; no match; `0`; `2`; nothing printed |
| Review 2: `make web-build`; `make web-test`; `make compose-check`, plain, from the repository root, with the Compose `db` stopped and nothing listening on 18001 or 15173 | 0; 0; 0 | `✓ built in 181ms`; `12 passed (13.8s)`; no output beyond the recipe line. npm 12.2.0 warns on every call that it does not support Node 20.20.2 |
| Review 2, the unfixed tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines with `189 files already formatted`; `861 passed, 103 skipped in 29.57s`; `Resolved 34 packages in 3ms`; no output |
| Review 2, the unfixed tree: `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count; `SWING_REQUIRE_DATABASE=1 make … test` (in a background script), `timeout 900` | 0; 0; 0; 0 | `Exited (0) 16 hours ago`; `Healthy`; `0`; `964 passed in 109.93s` |
| Review 2: five survivors over the postgres tests, `PYTEST_ADDOPTS="-m postgres -p mutant_hook …" SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900` each; the count; `… stop db`; `… ps -a db` | 0, five times; 0; 0; 0 | `104 passed, 860 deselected` each, every marker present; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| Review 2, after the fixes: `uv run … ruff format` on the two Python files; `… ruff check src tests`; `… mypy`; `… pytest` on the three funnel files; the six pins | 0; 0; 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `130 passed in 2.01s`; `13 passed in 2.16s`. A first `ruff check` exited 1 on one docstring line of 101 characters, re-wrapped before this run |
| Review 2, after the fixes: the four pins copied into the worktree and run on HEAD's `src`; the HEAD dump, `timeout 900`; the tree dump, `timeout 900`; `sha256sum` on both; `cmp`; `tally.py` | 0; 0; 0; 0; 0; 0 | `4 passed, 55 deselected in 1.78s`; `853 passed, 103 skipped in 32.47s`; `863 passed, 103 skipped in 30.06s`; both 121 lines, 12,581,222 bytes, `c5ba23f2d2c7c16d…`; identical; 57 calls, 64 variants, 5 raised, 6,095 evaluations |
| Review 2, after the fixes: `run_mutants.py` for the controls C0t, MAC, MW and MF, for thirteen survivors and two mutants only engine tests had killed, and for the 2 HEAD twins on HEAD's `src` with the pins | 0 (driver, four times); pytest 1 for each killed mutant, 0 and 0 for the one survivor | C0t `42 failed, 88 passed`; MAC 7; MW and MF `1 failed, 129 passed`; twelve of the thirteen killed as the Review 2 table says; the distance hidden when anything is missing `130 passed` and `863 passed, 103 skipped`; the prior checks swapped and the rule ignoring stage 4 now also killed by S2; the twins `1 failed, 117 passed, 2 deselected` each, by the new pins |
| Review 2, after the fixes: `run_mutants.py` for MPP and the five survivors left unpinned (the three swaps, the names recorded twice, `abs()`); a probe of the distance pin's variant with the session list cut at the cutoff, on the tree and on the mutant that hides the distance | 0 (driver, three times); 0 and 0 for each of the six; 0 | `130 passed` and `863 passed, 103 skipped` for each; the tree reports SYN-A2 FAIL `close_too_far_below_pivot`, the mutant UNKNOWN `next_session_unknown` |
| Review 2, after the fixes: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'`; `git diff --exit-code --stat` on the boundaries, robustness and golden-master files | 0; 0; 0; 0; 1; 0 | the four check lines with `189 files already formatted`; `863 passed, 103 skipped in 28.56s`; `Resolved 34 packages in 0.50ms`; no output; `0`; no output |
| Review 2, after the fixes: `… ps -a db`; `… up -d --wait --wait-timeout 60 db`; the count; `SWING_REQUIRE_DATABASE=1 make … test` (in a background script), `timeout 900`; the count; `… stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0; 0 | `Exited (0) 48 minutes ago`; `Healthy`; `0`; `966 passed in 116.03s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| Review 2: `git worktree remove --force` on each of the two scratch worktrees; `git worktree prune` after each; `git worktree list` | 0, 0; 0, 0; 0 | –; –; only the main checkout, at `530c506` |
| Review 2, the gate of part B: `git diff --exit-code --quiet -- tests/reference/golden_master.py`; `git status --porcelain`; `git fetch origin`; `git rev-parse HEAD origin/main` | 0; 0; 0; 0 | no diff; the five #26 files; nothing fetched; both `530c50698a89e1b43059736cfb1a6a29e8c0f249` |
| after this entry's last edit of Review 2, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the five changed files; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry; `uv run … pytest --collect-only -q` on `test_daily_funnel.py` | 0; 0; 1; 1; 1; 0; 0 | `All checks passed!`, `189 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no match; `0`; `6`, each the entry's own mention of the search or the marker; `69 tests collected` |
| (owner's ask, part B) `git fetch origin`; `git rev-parse HEAD origin/main`; `git add` and `git commit -F` ×2: the code, its tests and the README; this entry and its index row | 0; 0; 0; 0; 0; 0 | nothing fetched; both `530c50698a89e1b43059736cfb1a6a29e8c0f249`; `ae1e81e`; `15d6b6a` |
| (owner's ask) `git push origin main`; `git rev-parse HEAD origin/main` | 0; 0 | `530c506..15d6b6a  main -> main`; both `15d6b6a8f696abd46015a45f0a81966c82a12214` |
| `gh run list --branch main` (the run was listed at once); `gh run watch 37137428360 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log`, the result lines | 0; 0; 0; 0 | run 37137428360 on `15d6b6a`; `completed success 15d6b6a8f696abd46015a45f0a81966c82a12214`; `All checks passed!`, `189 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `863 passed, 103 skipped in 52.99s` |
| the closing comment: a grep for `passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad` and agent ids, before and after the corrections; an accuracy reader and a hygiene reader (two plain subagents in parallel, no workflow) | 1; 1; completed; completed | no hit, twice; one must-fix taken (the two pins close gaps older than this issue, the sixteen cases do not, and the owner chose while Review 2 added) and six precision items taken (the mutant counts, the non-database suite, the public rule's unchecked inputs, four omitted Not done items, who led the built-in review, when the web checks ran); no hygiene defect |
| (owner's ask) `gh issue close 26 --reason completed --comment …`; `gh issue view 26 --json state,stateReason,closedAt,comments`; the posted body against the checked draft | 0; 0; 0 | `Closed issue onurqnel/swing-trade#26`; `CLOSED COMPLETED 2026-10-03T16:47:35Z`, one comment; equal |
| the M2-11 row of `docs/design/06-mvp-scope.md` set to `closed` (an editor edit), its Blocked-by cell `#22, #24` kept | – | M2-12 (#27) is the first open row |
| after this record's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry and `docs/design/06-mvp-scope.md` | 0; 0; 1 | the four check lines with `189 files already formatted`; no output; no match |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`:** not run by the building session,
  because no web or Compose file changed. Review 2 ran them (the table above).
- **The order inside a multi-name stage-5 `missing`**, `prior_stages` first, is pinned by no
  committed test. MPP moves the append after the features and survives the whole suite, the
  postgres tests included (Review 2); only the dump and Review 2's differential walk see it. #26's
  own "Rules that bind" say "The recording order must not move", and the dump shows the order did
  not move. A committed pin would assert the order of a multi-name `missing`, which #22's binding
  rule leaves to a set until a design or ADR text fixes the order; decision 6 kept that rule. The
  order is #24's review item R3, which decision 4 left open for the owner to place, with R3's
  other parts: split counts recorded only with a corporate-action source, and the stage-2 missing
  name of a stock without a sector. On 2026-10-03 the owner chose an issue draft for R3 and
  answered that the recording order becomes a contract; the draft carries that, and this issue's
  change stays as it is.
- **Review 2's findings not taken:**
  - **F-5.** Three order pairs are pinned only by transitivity: a prior FAIL before a split FAIL,
    a prior unknown before a missing feature, an unknown split before a missing feature. Their
    one-pair swaps survive the suite. The fallback pin's `set()` also hides a repeated missing
    name. The owner left the group out.
  - **A distance failure behind a missing name, through the engine.** The mutant that hides the
    distance from the rule whenever anything is missing still survives the whole suite
    (`863 passed, 103 skipped`); the rule itself is pinned (S5). A probe shows that the distance
    pin's variant with the session list cut at the cutoff separates it: the tree reports FAIL
    `close_too_far_below_pivot`, the mutant UNKNOWN `next_session_unknown`. Not offered as a pin,
    so not added.
  - **A negative distance** (a close above the pivot) passes and is pinned by no test: the `abs()`
    mutant survives. It cannot occur through `evaluate_daily`, and the issue keeps the question
    out of scope.
  - **F-6.** The public rule returns PASS for a one-shot iterator holding an UNKNOWN and for
    plain `'fail'` or `'unknown'` strings in `prior`, and it does not check that four statuses
    arrived, so an empty `prior` can pass. The owner did not take the docstring sentence; the
    hardening is a behaviour change and is drafted as its own issue under part C.
  - **The fallback pin's variant** keeps the shipped `definition_hash` (the two new pins build
    theirs the same way). The owner did not take the rebuild through the document.
  - **Std S4 of the first review** (the body's prior-stage condition restates the rule's
    precedence, and `next_session is None` feeds two lines): not taken then, because the issue's
    In scope keeps the missing-name appends in the body. Review 2 adds that the body tests the
    statuses by equality and the rule by identity, which differ only for a value that is not a
    member.
  - **By design, style or outside the diff:** the flag's positional window between the two
    `len(missing)` reads (a stated default; `bool(missing)` and a start of 0 are equal today, and
    a nullable record added outside the window would raise instead of reporting UNKNOWN); a reason
    of the wrong kind passing the guard (decision 3 checks presence only); the pairing checked in
    the rule and not in `SplitCheck`; the re-quantize; the bar-drop filter typed again and a local
    `snapshot` in the pins; the zero-pivot guard, unpinned before and after.
- **Review 2's limits:** no lens workflow ran, because ultracode was off; the lead reproduced each
  finding without a second skeptic, and one agent then checked this entry's Review 2 figures
  against the logs (its seventeen points are corrected above or backed by a new run). The database
  pass covered MPP and four of the 22 survivors.
- **Other open placements, unchanged by #26:**
  - the builder's `funnel_evaluation_reason` check (#24 decision 4);
  - #25's F3 pins, F-9 to F-11 and K3: an issue draft, chosen on 2026-10-03 (part C);
  - the sort-key negation item: an issue draft, chosen on 2026-10-03 (part C);
  - the repeated-instrument-id refusal.
- **A stage 3/4 verdict ticket:** not drafted (decision 4; not chosen again on 2026-10-03).
- **The stale boundaries comment:** "Where `bars_missing` ranks among these is not pinned: issue
  #26 decides it" (`test_daily_funnel_boundaries.py:876-877`) stays as it is in #26. The
  acceptance criteria keep that file unedited, and S6 now pins the order. The owner chose its
  reword as a follow-up of its own after #26 closes (part C, C1).
- **`docs/agents/issue-tracker.md`,** the setup file the code-review skill expects: not created.
  The tracker is GitHub through `gh`, and adding the file is a tooling decision outside #26. The
  owner did not choose it on 2026-10-03.
- **Committed, pushed and closed on the owner's ask (part B of Review 2's prompt):**
  - Two commits were pushed as `530c506..15d6b6a`, and CI run 37137428360 is green:
    - `ae1e81e`, the code, its tests and the README;
    - `15d6b6a`, this entry and its index row.
  - #26 is closed as completed with a summary comment, checked for accuracy and hygiene before
    posting.
  - The work-order row M2-11 reads closed in the commit that holds these lines. That commit's
    own push and CI run are not recorded here.
- **Part C of the prompt**, chosen by the owner on 2026-10-03, is outside this entry: the reword
  of the stale boundaries comment has its own entry, and the four issue drafts are written
  outside the repository and filed only on the owner's ask.
- **The shell's `VIRTUAL_ENV`:** not changed. `uv` ignores it with a warning, and the shell profile
  is the owner's.
- **`ponytail:` markers:** none added. This entry's matches are its own mentions of the search.
