# 2026-10-02: Issue #25: the value-level leader rule and one three-way cut

## Work

- **Trigger and reading.** Issue #25 (M2-10, the first open work-order row) was worked as
  `/work-issue 25` in plan mode. Read before the plan, in the protocol's order:
  - the root and calculation `CLAUDE.md`. The calculation file is the only directory file over the
    touched paths; `tests/` has none;
  - the issue body. It has no comments: `--comments` printed nothing, and `--json comments`
    counted 0;
  - the ADR Deferred list, decimal-v1 and utc-v1;
  - the per-area row "Daily funnel and versioned setups", in every column:
    - design 03 "Notation" to "The frozen setup" and "Evaluation output and ranking";
    - design 01 "Candidate snapshot and the intraday hand-off" and "Deterministic ranking";
    - the ADR sections #3 (with "Leader cut" and "Status precedence"), #10, Pre-feed, #19 and
      #20, and #5's setup-version bullet (decision 7, by a grep);
    - `src/swing/calculation/CLAUDE.md` and `setups/README.md`;
    - the reference tests the change touches: `test_daily_funnel.py`, the boundaries file's
      stage-2 and sector edges, and the robustness file's band and proxy cases.

    The issue has no "Design coverage" line. It cites design 03 line 56 (stage 2), which the
    reading above covers;
  - the last two worklog entries (#24 lines 1-400, #23 lines 1-250);
  - `src/swing/calculation/funnel.py` in full, `reasons.py`, `numeric.py`, the rule classes of
    `setup.py`, and the README paragraphs the issue names.

  `main` was at `e748e84`, equal to `origin/main`, with a clean tree. The issue fits one session,
  so there was no planning-with-files plan. The approved plan,
  `~/.claude/plans/zesty-stargazing-fairy.md`, is outside the repository; this entry is the record.
- **The names #24 landed under**, which the issue's Dependencies asks this entry to state:
  - the recorder `values, missing, record = _recorder(stock, context)`;
  - the builder `_evaluation(stage, stock, decided, values, thresholds, missing)`, taking the
    decided (status, reason) pair;
  - `_StageOutcome(evaluation, ranking_key)`.

  Ticket 00's SYN-A1 order pin is `test_syn_a1_records_its_values_in_insertion_order` (its
  `stage-2` case). Ticket 01's `LeaderRule.thresholds()` and `SectorRule.thresholds()` are in
  `setup.py`, and `funnel._threshold` no longer exists. Every context claim of the issue held on
  the tree under these names, and `grep -rn "import _" tests --include='*.py'` was empty.
- **Owner decisions (2026-10-02).** Two `mattpocock-skills:grilling` rounds went through
  `AskUserQuestion`, and each answer was the recommended option.
  1. **Open point 1: public.** `evaluate_leaders`, `LeaderValues` and `LeaderVerdict` are
     importable from `swing.calculation.funnel`, beside `evaluate_sectors` and `SectorValues`.
  2. **Open point 2: the negation is inherited unchanged.** The new rule keeps today's sort key
     `(-relative, instrument_id)` under the caller's context. Fixing all three keys is a separate
     item for the owner to schedule (Not done), and there is no ADR section.
  3. **Open point 3: the outcome only.** `_cut_status(position, unknown_ahead, cap)` returns a
     `StageStatus`. Each caller keeps its own count of `u` (`_could_outrank` on the sector side,
     every unknown member on the leader side) and its own reason codes.
  4. **Test seams.** L1 to L8 as the issue writes them, in the hand-built section of
     `test_daily_funnel.py`, plus three extras the owner chose:
     - L9, a quantize pin;
     - a stage-2 sweep in the dump;
     - two mutants of the shared cut.
  5. **Second round: contradictory input mirrors today.** The public rule can receive a known
     relative return with `sector_return_missing=True`, which `evaluate_daily` never produces.
     The flag sets `sector_proxy_missing` first, as the producer checks the sector return first
     today, so such a member is never PASS. The docstring says so. The plan check found this
     choice taken silently, and it went to the owner as its own question.
- **Plan check.** An independent read-only Plan agent checked the draft plan against the code and
  the issue and found nothing blocking. It confirmed:
  - the equivalence for every input `evaluate_daily` can produce, repeated ids included;
  - the cut's equivalence: it compared all positions, counts of `u` and caps from −3 to 11, and
    the only differences need `ahead < 0`, which a count cannot be;
  - L1 to L8 by hand.

  Folded into the plan before any code:
  - L9, which the owner chose in the round;
  - three targeted sweep variants, because the first offset grid could not reach a member in
    the band whose trend fails;
  - the README's current line numbers;
  - `replace(setup, leader=…)` for the floor variant, as boundaries `:606` and `test_replay.py`
    already do;
  - `LeaderVerdict` compared as an instance, not as a tuple alias;
  - the rule called outside the `numeric_localcontext` block;
  - the four hash-asserting test files named;
  - the #24 names in this entry;
  - decision 5 as its own question.
- **Measured before writing code**, at `e748e84`, before the first edit.
  - **Leader counts and the quantize** (`uv run --frozen --offline python`, Python 3.14.7; plan
    mode ran the same read-only on `.venv/bin/python -B`):
    - `Decimal("0.20") × n` with `to_integral_value` under `ROUND_CEILING` and `ROUND_FLOOR`:
      n = 1 gives 0.20 → 1/0; 2 gives 0.40 → 1/0; 3 gives 0.60 → 1/0; 5 gives 1.00 → 1/1;
      6 gives 1.20 → 2/1; 9 gives 1.80 → 2/1; 11 gives 2.20 → 3/2;
    - `quantize_contract_value`: `10.000000004` → `10.00000000`; `10.00000001` and
      `9.99999999` unchanged; `0.050000001` and `0.050000004` → `0.05000000`.
  - **Baselines:** `make LOAD_ENV=: test` gives `833 passed, 103 skipped`, and
    `test_daily_funnel.py` collects 39 items.
  - **The dump at HEAD.** `dump_hook.py` is a scratch pytest plugin, loaded with
    `PYTHONPATH=<scratchpad> … pytest -q -p dump_hook -p no:cacheprovider tests`, with no
    `POSTGRES_*`.
    - **Patching.** At import it asserts that `swing.replay.original` is not yet imported, then
      replaces `swing.calculation.funnel.evaluate_daily`.
    - **What a line holds.** It writes one JSON line per call: a walk of every dataclass field of
      the snapshot (`Decimal` as `repr`, the run id and `created_at` as placeholders) plus
      `candidate_snapshot_hash`, or the exception type and text on a raise. Values and missing
      names keep their tuple order.
    - **The stage-2 sweep.** It runs 33 variants on the first call from `test_daily_funnel.py`
      (`test_the_cutoff_session_and_the_next_session_follow_the_session_list`):
      - V1: the total-return bar 30 sessions back dropped for A2, A3, A4, A6, A7, A9 and A10,
        so u = 7;
      - V2: A2's total-return gap plus A4's split-adjusted bar 150 sessions back;
      - V3: A4's split-adjusted cutoff bar;
      - a grid over SYN-A1 to A10: the total-return bar at 30 sessions back, and the
        split-adjusted bar at 0 and at 150.
    - **The result.**
      - 86 lines: 53 calls (5 of them raised) and 33 variants. 3,995 evaluations; 8,252,423
        bytes; sha256 `562eb397a807b48a…`. The suite still gave `833 passed, 103 skipped`.
      - The three targeted variants reach their paths. V1: A5 FAIL `trend_close_not_above_sma50`
        with missing `("leader_status",)`, and A1 UNKNOWN `leader_cut_unknown`. V2: A4 UNKNOWN
        `leader_cut_unknown` with `("leader_status", "sma_200")`. V3: A4 FAIL
        `leader_below_cut` with `("close", "sma_50", "sma_200")`.
      - Sixteen stage-2 (status, reason, missing) combinations are reached:
        - PASS;
        - FAIL `leader_below_cut` with nothing missing, with `sma_200`, and with the three trend
          names;
        - FAIL `trend_close_not_above_sma50` with nothing missing, with `leader_status`, and with
          `return_60, relative_return_60`;
        - FAIL `trend_sma50_not_above_sma200`;
        - UNKNOWN `bars_missing` with `return_60, relative_return_60`, with `sma_200`, and with
          the three trend names;
        - UNKNOWN `leader_cut_unknown` with `leader_status`, and with
          `leader_status, sma_200`;
        - UNKNOWN `sector_membership_unknown`;
        - UNKNOWN `sector_proxy_missing` with `sector_return_60, relative_return_60`, and with
          five names.
- **Red, then green in four steps.** The red run covered `test_daily_funnel.py` alone, because
  the robustness file imports this module and would fail to collect with it.
  - **Red.** The 14 new items, before any `src/` change (`git diff --stat -- src/` was empty):
    `ImportError: cannot import name 'LeaderValues' from 'swing.calculation.funnel'`, exit 2.
  - **Green, in vertical steps of `evaluate_leaders`.** The file ran after each step:
    - **A1:** the types, `_cut_status`, and only the count, rank and cut: `7 failed, 46 passed`.
      - Green: L1, L4, L5 and L8's PASS case.
      - L2, L3 and L7 raised `ContractError: a ranked value cannot be unknown`.
      - L6 raised `TypeError: … unexpected keyword argument 'sector_return_missing'`.
      - L8's two equalities and L9 failed their assertions.
    - **A2:** unknown relative returns, the flag and the band: `4 failed, 49 passed` (L7, L8 ×2,
      L9).
    - **A3:** the trend chain on raw values: `1 failed, 52 passed`. Only L9 failed: the
      unquantized close `10.000000004` passes the chain.
    - **A4:** the quantize and the docstrings: `53 passed`.
- **Built.** All in `src/swing/calculation/funnel.py`.
  - **`LeaderValues`** (instrument id, relative return, close, SMA fast, SMA slow, each value
    `Decimal | None`, unquantized allowed) and **`LeaderVerdict`** (status, reason, position,
    count, `in_band`). Both follow `SectorValues`: `@final`, frozen, slots.
  - **`evaluate_leaders(values, setup, *, sector_return_missing=False)`** is today's group body
    without the recording:
    - relative returns are quantized into a dict keyed by id;
    - members are sorted by `(-_known(rel), id)` outside any `numeric_localcontext` (decision
      2);
    - `count` comes from `_leader_count` over all members, and `u` is the number of members
      minus the number with a known relative return;
    - the cut is `_cut_status`, and the trend chain runs on quantized values with `fail or …`;
    - the verdict is `_status(fail, unknown)`, one per input, in input order.
  - **`_cut_status`** sits beside `_status`. It returns FAIL above the cap, otherwise UNKNOWN when
    `position + unknown_ahead` exceeds the cap, otherwise PASS. `evaluate_sectors` maps its
    outcome to selected, `SECTOR_CUT_UNKNOWN` or `SECTOR_BEYOND_CAP`, and its docstring names the
    shared cut. `_could_outrank` and `ahead` are untouched.
  - **`_evaluate_leaders`** keeps its name and its no-sector branch. Per sector it:
    - computes the own return and the unquantized `own − sector_return` (inside
      `numeric_localcontext`), `_last_close` and the two `_sma`s as `LeaderValues`;
    - calls the rule after the loop;
    - records in today's order, zipped with `strict=True`: `return_60`, `sector_return_60`,
      `relative_return_60`; `leader_rank` when a position exists; `MISSING_LEADER_STATUS` when
      `in_band`; `leader_count`; `close`, `sma_50`, `sma_200`.

    The evaluation takes the verdict's pair, and the ranking key is `record`'s quantized relative
    return.
  - **`_optional_contract_value`** is a one-line optional-quantize helper beside `_optional_text`
    (`_quantized` until review finding S1).
  - **Tests**, in the hand-built section of `test_daily_funnel.py`, after the sector cases:
    - L1 to L9, with the helpers `_leader`, `_nine_members`, `_leads`, `_below`, `_band` and
      `_unranked` (`_nine` and `_unknown` until review finding S4);
    - the floor variant is `replace(setup, leader=replace(setup.leader, count_rounding=…))`;
    - expected values are hand arithmetic from the issue text, and the comments show it.

    These are 14 pytest items: L5 is 4 and L8 is 3. The file goes from 39 to 53 items, and the
    suite from `833 passed, 103 skipped` to `847 passed, 103 skipped` (936 to 950 with the
    database).
  - **`tests/reference/README.md`:** a "Since #25" sentence in the `test_daily_funnel.py`
    paragraph, and the value-level count edge and trend equalities in the "Comparison edges"
    sub-bullet of `test_daily_funnel_robustness.py` and `test_daily_funnel.py`.
    `docs/design/README.md` is unchanged, since there is no new test file.
- **After the code.**
  - **The dump,** again with the sweep: `847 passed, 103 skipped`; 86 lines, 8,252,423 bytes,
    sha256 `562eb397a807b48a…`, byte-identical to HEAD (`cmp` and `diff` exit 0). The values,
    missing names and their tuple order, reasons, thresholds, sectors, watchlist and snapshot
    hashes of every call and variant are unchanged.
  - **Mutants of the shared cut.** `mutant_hook.py` is a scratch import hook with the module,
    anchor and replacement in three variables and a liveness marker. Each mutant ran over the
    three funnel files (114 items):
    - **MA**, `if position > cap:` → `>=`: `36 failed, 78 passed`, marker present. The failures
      include L1 (`test_the_leader_count_is_strict_and_position_count_leads`) and #19's case B,
      where S-C sits at position 3, equal to the cap.
    - **MB**, `if position + unknown_ahead > cap:` → `>=`: `28 failed, 86 passed`, marker
      present. The failures include L1, case B and case F.

    Each side kills both mutants, so both callers reach the same code.
- **Review (`mattpocock-skills:code-review`).** A Standards reviewer and a Spec reviewer read
  `git diff HEAD` of the first tree, in parallel and read-only, with no pytest, make or uv runs
  because the database pass was running; an in-memory `.venv/bin/python -B` check that writes
  nothing was allowed.
  - The spec was the issue body and decisions 1 to 5.
  - The standards were the root and calculation `CLAUDE.md`, decimal-v1 and utc-v1, and the
    skill's smell baseline.
  - `docs/agents/issue-tracker.md`, which the skill expects, does not exist. The tracker is GitHub
    through `gh`, as the work-issue protocol says.

  Standards found no hard violation: decimal-v1 holds, utc-v1 is untouched, and the change does no
  I/O and keeps UNKNOWN. Spec found nothing missing in substance, no scope creep and nothing wrong.
  It ran L1 to L9 in memory, and it compared HEAD's funnel (loaded from `git show`) with the
  tree's over the fixture and seven variants, eight inputs in all: identical.

  | Finding | Axis | Action |
  |---|---|---|
  | S1: `_quantized` breaks the house `_optional_*` naming of helpers that pass None through, and `evaluate_sectors` writes the same quantize inline twice | standards, judgement | partly taken: renamed `_optional_contract_value`. `evaluate_sectors`' two inline lines lie outside the issue's change; under Not done |
  | S2: `returns` was looked up by instrument id, while `computed` was matched by position in the same strict zip | standards, judgement | taken: `returns` is a list in the same zip |
  | S3: the `LeaderVerdict` and `evaluate_leaders` docstrings opened without the house one-line summary | standards, judgement | taken |
  | S4: the trend test named "fails" holds a PASS row; `_unknown` does not say what sets it apart from `_band`; `_nine` names a count | standards, judgement | taken: `test_the_trend_chain_is_strict_on_values_alone`, `_unranked`, `_nine_members` |
  | S5: the README gave the issue's text as the source of the expected values, while the root `CLAUDE.md` takes numbers and rules from the design and the ADR | standards, soft | taken: "hand arithmetic from ADR "Leader cut" and "Status precedence" on the issue's cases" |
  | S6, F2: the worklog entry, its row and the database run were still to come | standards, spec | done: this entry, its row, and the database runs in the table below |
  | F1: the README said "L1 to L9 of the issue", but L9 is the owner's | spec | taken: "L1 to L8 of the issue and the owner's L9" |
  | F3: two producer behaviours that "stay as today" rest only on the scratch dump: `leader_status` for a member in the band whose trend fails, and the unknown order `leader_cut_unknown` before a trend `bars_missing` | spec, residual | not taken: no acceptance criterion asks for a committed pin, and the dump's V1 and V2 reach both, byte-identical. Under Not done, for the owner |
  | Outside the axis: a repeated instrument id in the public input overwrites the other in `relatives`, as in `evaluate_sectors` | standards, note | not taken: today's behaviour, kept on purpose (Built); under Not done |

  After the fixes, ruff, mypy and the funnel files are green. The dump of the reviewed tree is
  byte-identical to HEAD's, and both mutants are killed again with the same counts.
- **Review 2 (2026-10-02, the owner's review prompt).** The built-in `/code-review max` over the
  working tree, a lens workflow (`wf_7f87b766-021`: eight lenses, a dedup, a reproduction skeptic
  and a by-design skeptic per candidate, a completeness critic; 52 agents, none failed) and the
  lead's own evidence, each before the fixes:
  - **The dump diff, rebuilt.** HEAD in a detached worktree (`833 passed, 103 skipped`) and the
    tree (`847 passed, 103 skipped`): both 86 lines, 8,252,423 bytes, sha256 `562eb397…`, `cmp`
    exit 0, and identical to the building session's dump.
  - **A differential run** of HEAD's funnel against the tree's in one process (a scratch
    `diff_harness.py` loading the worktree's `funnel.py` as a second module): 550, then 3,000
    random variants over the fixture (several members of one sector unknown at once, dropped
    proxy and benchmark bars, members without a sector, a one-member sector) and over the
    boundaries universe (random memberships and bar drops), 600 of them under an ambient `decimal`
    context of precision 3: 0 mismatches of the full snapshot walk and hash. The equivalence lens
    added 724 trials (share 0, 0.5 and 1 under ceil and floor, every known/unknown mask of one to
    five members, repeated instruments, ambient precision 1, 3 and 6, the wide-value raise paths):
    0 mismatches, equal exception texts.
  - **An independent model** of stage 2, written by an agent from the ADR "Leader cut", "Status
    precedence" and decimal-v1 bullets and the issue's field definitions, without reading the
    code: 3,340 generated cases under each of two seeds (n 0 to 12; ties, nine decimals,
    negatives and None; both flags; ceil and floor; close and SMA values around each equality),
    0 disagreements on every verdict field. Under an ambient precision of 3 the model and the rule
    differ on 466 of 3,340 cases, every one a permutation of positions among the known members
    (decision 2, the numbers for its separate item).
  - **The public rule's edges.** An empty input gives `()`; every relative return unknown gives
    `bars_missing` (or `sector_proxy_missing` under the flag) with the count over all members;
    floor with fewer than five members gives count 0 and every ranked member FAIL
    `leader_below_cut`; NaN, an infinity, `1E+20` and wider raise `NumericPolicyError` exactly as
    `evaluate_sectors` does on the same input; nothing produces a pass from a missing value.
  - **Mutants** (an import hook with one or two anchors; the three funnel files, 114 items;
    survivors over the whole suite): the control (`>` to `>=`) killed by 36; the quantize removed
    from the relatives, and from the trend values, each killed by L9 alone; the cut checked after
    the trend chain, killed by L7 and `test_leader_statuses_and_trend`; `BARS_MISSING` overriding
    the proxy reason, killed by L6 and the proxy robustness case; `count` over the known members
    only, killed by L6 alone; `MISSING_LEADER_STATUS` appended after the trend records, and named
    only for an UNKNOWN member, each surviving the whole suite (F3's two halves confirmed); the
    band's reason overriding `sector_proxy_missing`, and the flag dropped for a known relative
    return, each surviving the whole suite (decision 5 unpinned); `in_band` cleared on a trend
    failure, killed by L7.

  21 candidates (14 from `/code-review`, 16 lens findings, merged): 8 survived both skeptics, 12
  were reproduced but by design or already judged, 1 was refuted. No code defect. The owner chose
  in one round: the record and document fixes F-1 and F-4 to F-8, the pins F-2 and F-3 added now,
  F-9 to F-11 placed under Not done, and no style item.

  | Finding | Action |
  |---|---|
  | F-1: Built named `_quantized`, `_nine` and `_unknown`, which S1 and S4 renamed | taken: the landed names, the pre-review names in parentheses |
  | F-2: L2's "since every member counts" rested on L6's zero-known case: the count-over-known mutant survived L1 to L5 and L7 to L9 (ceil(0.20 × 8) = ceil(0.20 × 7) = 2) | taken: L10, six members with M-2 and M-3 unknown, count 2 over all six against 1 over the four known; the mutant is now killed by L6 and L10 |
  | F-3: decision 5 had no committed pin: the two mutants survived the whole suite | taken: L11, L2's members under `sector_return_missing=True`; both mutants are now killed by L11 |
  | F-4: the `evaluate_leaders` docstring said every value is compared at the contract quantum, while the ranking key negates under the caller's context | taken: the comparisons are exact on the eight-decimal values; the key's negation is named with decision 2 |
  | F-5: the README sentence and the test preamble gave the two ADR bullets as the source of every expected value; L7 and L8 rest on design 03's strict chain, L9 on decimal-v1 | taken: both name design 03 stage 2 and decimal-v1 |
  | F-6: the review paragraph said "no test runs" while the Spec reviewer ran L1 to L9 in memory, and "eight variants" were seven (eight inputs) | taken: reworded |
  | F-7: #24 and #23 were read in part (lines 1-400 of 470, 1-250 of 464) | taken: the tails read, no conflict; a Not done item |
  | F-8: the 1,185 thread count and the lost first database run's `950 passed in 114.76s` rest on the session output alone | taken: said so in the Verification preamble and in the row |
  | F-9: floor with fewer than five members (count 0) is unpinned; F-10: an unknown close or SMA fast with a known SMA slow is unpinned at the value level; F-11: an unranked member's ordered missing names rest on the dump (`"relative_return_60" in a2.missing`) | not taken: for the owner to place, under Not done |
  | K3: the ranking key's quantum (an unquantized key survives the funnel files and the snapshot hash) | not taken: #24's open placement "eight-decimal keys", under Not done |
  | K4 (CR1): a repeated instrument id collapses to the last copy and counts as unknown | not taken: already judged; one new owner item under Not done |
  | K8 (CR3): the decision-5 parenthetical names only the never-PASS half | not taken: the precedence sentence implies the rest; the owner chose no change |
  | K9 (CR5): the `sector_return_missing` flag re-encodes a fact the inputs could carry | refuted: the issue's own signature, the mirror of `SectorValues.benchmark_missing`; L6 pins it |
  | K16 to K21 (CR9 to CR14): `evaluate_sectors`' two inline quantizes (S1's second half), the `returns` list, one verdict builder, the preamble, one member ladder, three prose statements of the cut | not taken: style; the owner chose none |

  After the fixes: ruff, mypy and the funnel files green (`55 passed`); the four mutants rerun
  (the control 38 failed; the other three killed as the table says); the dump byte-identical again
  (`849 passed, 103 skipped`); the root verification set and the database run in the table below.
  The built-in review's agents and the workflow's wrote scratch files only (189 under the
  scratchpad's `agents/` and about fifty at its root); nothing in the repository changed except by
  the fixes.
- **Records.**
  - **ADR:** no section. A behaviour-preserving refactor meets none of the three triggers, and
    decision 2 kept the negation out.
  - **Unchanged:**
    - `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and `canonical-output-v1`;
      `tests/reference/golden_master.py` is untouched;
    - every existing test, expected value and public name;
    - `setups/`, `migrations/`, `schemas/`;
    - `src/swing/calculation/{features,reasons,types,setup}.py`;
    - `src/swing/reporting/`, `src/swing/infrastructure/`, `src/swing/replay/`.
  - **Scratch files:** the probes, the two plugins and the tally are not versioned. Their output
    above is the record.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C /home/onur/git/swing-trade
UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …` under `ulimit -u` and `timeout`; the
`ulimit -u` value was the measured thread count plus 500, and the count was 1,185 to 1,206
threads where it was printed (1,198 and 1,206 in saved logs, 1,185 in the session output only);
Review 2's runs saw 1,218 to 1,640 threads, with the count plus 800 for its verification
script. Database output was read through `grep -iv password`. Every `uv run` warned that the
shell's `VIRTUAL_ENV`, another project's environment, does not match `.venv` and is ignored. A `–`
in the Exit column marks a status the session did not capture.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `ls -la .planning` | 0; 2 | seven files; no `.planning` directory |
| `gh issue view 25 --repo onurqnel/swing-trade` (redirected); `… --comments`; `… --json comments --jq '.comments \| length'` | 0; 0; 0 | the body; nothing printed; `0` |
| `git rev-parse HEAD origin/main`; `git status --porcelain` | 0; 0 | both `e748e8484b74a6a0656a4df76cbc323114f10da2`; clean |
| plan mode, read-only: `.venv/bin/python -B -c` with the count and quantize probe | 0 | the values under "Measured before writing code" |
| plan mode, read-only: `.venv/bin/mypy --strict --cache-dir=/dev/null --config-file /dev/null -c` on a test helper taking `**changes` | 1 | `Argument 2 to "replace" of "LeaderValues" has incompatible type "**dict[str, Decimal \| None]"; expected "str"`, so the helpers build members explicitly |
| Plan agent: an independent read-only check of the draft plan | completed | nothing blocking; findings folded in |
| `uv run --frozen --offline python <probe>` | 0 | Python 3.14.7; the counts and quantize values above |
| `make … LOAD_ENV=: test` (baseline), `timeout 600`; `uv run … pytest --collect-only -q` on `test_daily_funnel.py` | 0; 0 | `833 passed, 103 skipped in 30.93s`; `39 tests collected` |
| the HEAD dump: `PYTHONPATH=<scratchpad> DUMP_OUT=… uv run … pytest -q -p dump_hook -p no:cacheprovider tests`, `timeout 900`; `sha256sum`; `tally.py` | 0; 0; 0 | `833 passed, 103 skipped in 30.00s`, 86 lines, 8,252,423 bytes; `562eb397a807b48a…`; 53 calls, 33 variants, 5 raised, 3,995 evaluations, the sixteen stage-2 combinations |
| red: `uv run … pytest -q -p no:cacheprovider tests/reference/test_daily_funnel.py`, with `git diff --stat -- src/` empty | 2 | `ImportError: cannot import name 'LeaderValues' from 'swing.calculation.funnel'`; `1 error in 0.33s` |
| steps A1, A2 and A3: the same file | 1; 1; 1 | `7 failed, 46 passed`; `4 failed, 49 passed`; `1 failed, 52 passed` |
| step A4: `uv run … ruff format` on the two files; the same file | 0; 0 | `1 file reformatted, 1 file left unchanged`; `53 passed in 1.07s` |
| slice B: `uv run … ruff format`; `… ruff check src tests`; `… mypy` | 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files` |
| slice B: the dump, `timeout 900`; `cmp`; `diff`; `sha256sum` | 0; 0; 0; 0 | `847 passed, 103 skipped in 32.27s`, 86 lines, 8,252,423 bytes; identical; empty; `562eb397a807b48a…` for both |
| first tree: mutants MA and MB, each `uv run … pytest -q -p mutant_hook -p no:cacheprovider --tb=no -rf` on the three funnel files, `timeout 600` | 1; 1 | `36 failed, 78 passed`; `28 failed, 86 passed`. Both markers are present; L1 and #19 case B fail under both, and case F under MB |
| first tree: the acceptance greps, `grep -n 'position + ahead <=\|position > count - unknown_count' src/swing/calculation/funnel.py` and `grep -rn "import _" tests --include='*.py'` | 1; 1 | no match; no match |
| first tree: `git diff --check`; `git diff --exit-code --stat -- tests/reference/golden_master.py`; `git diff --stat` | 0; 0; 0 | no output; no output; `funnel.py`, `README.md` and `test_daily_funnel.py` only |
| first tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline` | 0; 0; 0 | `All checks passed!`, `187 files already formatted`, `Success: no issues found in 87 source files`, the web check; `847 passed, 103 skipped in 31.11s`; `Resolved 34 packages in 6ms` |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count | 0; 0; 0 | `Exited (0) 18 hours ago`; `Healthy`; `0` |
| first tree: `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count | –; 0 | `950 passed in 114.76s`; `0`. The exit was lost: in zsh `status` is read-only, and `status=$?` aborted the script after the run; the `950 passed` line was seen in the session output, and no log of this run was saved |
| first tree, again: `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count | 0; 0 | `950 passed in 107.36s`; `0` |
| review: `mattpocock-skills:code-review` (Standards and Spec reviewers, in parallel, read-only) | completed | the review table |
| reviewed tree: `uv run … ruff format`; `… ruff check src tests`; `… mypy`; `… pytest` on the three funnel files | 0; 0; 0; 0 | `1 file reformatted, 1 file left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `114 passed in 1.78s` |
| reviewed tree: the dump, `timeout 900`; `cmp`; `diff`; `sha256sum` | 0; 0; 0; 0 | `847 passed, 103 skipped in 32.61s`, 86 lines, 8,252,423 bytes; identical; empty; `562eb397a807b48a…` |
| reviewed tree: mutants MA and MB, as before | 1; 1 | `36 failed, 78 passed`; `28 failed, 86 passed`; markers present, the same killers |
| reviewed tree: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline` | 0; 0; 0 | `All checks passed!`, `188 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, the web check; `847 passed, 103 skipped in 29.32s`; `Resolved 34 packages in 0.49ms` |
| reviewed tree: the count; `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900`; the count | 0; 0; 0 | `0`; `950 passed in 111.45s`; `0` |
| reviewed tree: the two acceptance greps; `git diff --check`; the golden-master diff; `git diff HEAD \| grep -c 'ponytail:'` | 1; 1; 0; 0; 1 (count 0) | no match; no match; no output; no output; no marker |
| `docker compose … stop db`; `… ps -a db` | 0; 0 | `Stopped`; `Exited (0)`, the state it was found in |
| after this entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the five changed files; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 0 | `All checks passed!`, `188 files already formatted`, `Success: no issues found in 87 source files`, the web check; no output; nothing printed (the two sides differ); no match; `3`, each the entry's own mention of the search or the marker |
| Review 2: `git worktree add --detach <scratchpad>/wt-head HEAD`; `uv sync --frozen --offline` in it | 0; 0 | `HEAD is now at e748e84`; the worktree's own `.venv` from the repo's `UV_CACHE_DIR` |
| Review 2: the built-in `/code-review max` | completed | 14 candidates, CR1 to CR14 |
| Review 2: the HEAD dump in the worktree, `timeout 900`; the tree dump, `timeout 900`; `cmp`; `cmp` against the building session's dump | 0; 0; 0; 0 | `833 passed, 103 skipped in 37.29s`; `847 passed, 103 skipped in 36.08s`; both 86 lines, 8,252,423 bytes, `562eb397…`; identical; identical |
| Review 2: `diff_harness.py` (550 trials), `timeout 1800`; again with 3,000 trials and a new seed | 0; 0 | `mismatches=0 raised=0` both times, in 37.9 s and 180.7 s |
| Review 2: `edges.py` | 0 | the edges above |
| Review 2: `run_mutants.py` (the control and ten mutants over the three funnel files, survivors over the suite), `timeout 1800` | 0 (driver); pytest 1 for each killed mutant, 0 for each survivor | the mutant outcomes above; every marker present, no `SyntaxError` |
| Review 2: workflow `wf_7f87b766-021` (eight lenses, a dedup, 42 skeptics, a critic) | completed | 52 of 52 agents; 8 survivors, 12 by design, 1 refuted |
| Review 2, after the fixes: `uv run … ruff format` on the two Python files; `… ruff check src tests`; `… mypy`; `… pytest` on `test_daily_funnel.py`; `… pytest --collect-only` on it | 0; 0; 0; 0; 0 | `2 files left unchanged`; `All checks passed!`; `Success: no issues found in 87 source files`; `55 passed in 1.03s`; `55 tests collected` |
| Review 2, after the fixes: `run_mutants.py` for the control, M4, M8 and M9 | 0 (driver); 1; 1; 1; 1 | `38 failed, 78 passed`; `2 failed, 114 passed` (L6 and L10); `1 failed, 115 passed` (L11); `1 failed, 115 passed` (L11); markers present |
| Review 2, after the fixes: the tree dump, `timeout 900`; `cmp` against HEAD's | 0; 0 | `849 passed, 103 skipped in 33.39s`, 86 lines, 8,252,423 bytes, `562eb397…`; identical |
| Review 2, after the fixes: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `188 files already formatted`, `Success: no issues found in 87 source files`, the web check; `849 passed, 103 skipped in 31.08s`; `Resolved 34 packages in 0.51ms`; no output |
| Review 2, after the fixes: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count; `SWING_REQUIRE_DATABASE=1 make … test` (in a background script), `timeout 900`; the count; `… stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0; 0 | `Exited (0) 3 hours ago`; `Healthy`; `0`; `952 passed in 113.41s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| Review 2: `git worktree remove --force <scratchpad>/wt-head`; `git worktree prune`; `git worktree list` | 0; 0; 0 | –; –; only `/home/onur/git/swing-trade e748e84 [main]` |
| Review 2: `git diff -- tests/reference/golden_master.py`; `git status --porcelain`; `git fetch origin`; `git rev-parse HEAD origin/main` | 0; 0; 0; 0 | empty; the five #25 files; up to date; both `e748e8484b74a6a0656a4df76cbc323114f10da2` |
| after this entry's last edit of Review 2, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the five changed files; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 0 | `All checks passed!`, `188 files already formatted`, `Success: no issues found in 87 source files`, the web check; no output; nothing printed (the two sides differ); no match; `4`, each the entry's own mention of the search or the marker |
| (owner's ask, part B) `git add` and `git commit -F` ×2: the code, its tests and the README; this entry and its index row | 0; 0; 0; 0 | `4f63aad`; `1b9e2bb` |
| (owner's ask) `git push origin main`; `git rev-parse HEAD origin/main` | 0; 0 | `e748e84..1b9e2bb  main -> main`; both `1b9e2bbdf8ab6fe445fadab4e6e72e4bd75080cb` |
| `gh run list --branch main` (polled twice until the run appeared); `gh run watch 37060784904 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log`, the result lines | 0; 0; 0; 0 | run 37060784904 on `1b9e2bb`; `completed success 1b9e2bbdf8ab6fe445fadab4e6e72e4bd75080cb`; `All checks passed!`, `188 files already formatted`, `Success: no issues found in 87 source files`, `Found 0 warnings and 0 errors.`, `849 passed, 103 skipped in 29.53s` |
| the closing comment: a grep for `passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad` and agent ids, before and after the corrections; an accuracy verifier and a hygiene verifier (workflow `wf_89aef1c0-6dd`, two agents in parallel) | 1; 1; completed; completed | no hit, twice; one must-fix taken (L10's mutant had been killed by L6 alone, not a suite survivor) and three precision items taken (the model's sources and two seeds, the control's 38 of 116 after L10 and L11, the sweep's three targeted variants and the grid); no hygiene defect |
| (owner's ask) `gh issue close 25 --reason completed --comment …`; `gh issue view 25 --json state,stateReason,closedAt,comments`; the posted body against the checked draft | 0; 0; 0 | `Closed issue onurqnel/swing-trade#25`; `CLOSED COMPLETED 2026-10-02T20:33:01Z`, one comment; equal |
| the M2-10 row of `docs/design/06-mvp-scope.md` set to `closed` (an editor edit), its Blocked-by cell `#24` kept | – | M2-11 (#26) is the first open row |
| after this record's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry and `docs/design/06-mvp-scope.md` | 0; 0; 1 | the five check lines with `188 files already formatted`; no output; no match |

## Not done

- **`make web-build`, `make web-test`, `make compose-check`:** not run, because no web or Compose
  file changed.
- **The sort-key negation** (decision 2). `evaluate_leaders` (before it, `_evaluate_leaders`),
  `evaluate_sectors` and `rank_candidates` each negate a `Decimal` under the caller's context. At
  a global precision of 3 the negation can round, while a `Decimal` comparison never does. Fixing
  all three keys is one separate item for the owner to schedule; #25 inherits the keys unchanged.
- **F3, two committed pins of the producer**, offered for the owner to place as acceptance
  criteria of #26 or as an issue of their own. No acceptance criterion of #25 asks for them, and
  the dump reaches both, byte-identical:
  - `leader_status` named for a member in the band whose trend chain fails (V1: SYN-A5 FAIL
    `trend_close_not_above_sma50`, missing `("leader_status",)`). L7 pins the verdict's `in_band`,
    and the robustness case pins only the UNKNOWN member;
  - the unknown order `leader_cut_unknown` before a trend `bars_missing` (V2: SYN-A4 UNKNOWN
    `leader_cut_unknown`, missing `("leader_status", "sma_200")`).

  Review 2's mutants confirm both: `MISSING_LEADER_STATUS` appended after the trend records, and
  named only for an UNKNOWN member, each survive the whole suite.
- **Pins for the owner to place (Review 2),** each a value-level or pre-existing gap outside the
  seams decision 4 fixed; no result is wrong:
  - F-9: a leader rule naming `floor` with fewer than five members gives count 0 and every ranked
    member FAIL `leader_below_cut` (ADR "Leader cut"; measured above for n = 1, 2, 3). Unpinned:
    `count = max(1, …)` survives the three funnel files. The pin:
    `evaluate_leaders([_leader("M-1", "0.01")], floor) == (_below(1, 0),)`, its own assertion
    beside L5 (L5 indexes `verdicts[count - 1]`);
  - F-10: an unknown close or SMA fast with a known SMA slow is UNKNOWN `bars_missing` at the
    value level; `if sma_slow is None:` alone survives the three funnel files, because L7 varies
    only SMA slow and `_leader` takes `close` and `sma_fast` as `str`. Producer-equivalent (a
    known SMA slow implies the shorter windows). The pin: two L7 assertions with `close=None` and
    with `sma_fast=None`;
  - F-11 (pre-existing): an unranked member's ordered missing names,
    `("return_60", "relative_return_60")`, rest on the dump; recording `leader_rank` as missing
    for it survives the three funnel files, since `test_daily_funnel_robustness.py:118` checks
    `"relative_return_60" in a2.missing`. The pin: `a2.missing == ("return_60",
    "relative_return_60")` there, outside #25's "green unedited" tests;
  - K3 (pre-existing, #24's R2 "eight-decimal keys"): the stage-2 ranking key's quantum. An
    unquantized key (`item.relative_return` instead of `record`'s value) survives the three funnel
    files and leaves `candidate_snapshot_hash` unchanged, because every committed assertion on a
    watchlist key goes through `canonical_numeric_text`. One item over all four keys.
- **Repeated instrument ids**, today's behaviour kept on purpose.
  - Through `evaluate_daily`, a repeated id inside one sector group counts as an unknown member,
    and both copies share one position, as before #25.
  - In the public input, the last value wins, as in `evaluate_sectors`.
  - #24's Review 2 already listed a repeated instrument id as pre-existing. A refusal would change
    `evaluate_daily`'s behaviour and is outside #25.
  - Review 2 (K4): `parse_instrument_file` accepts a duplicated instrument row while the bar
    parser refuses a duplicate logical key, and a second SYN-A1 row in the fixture flips SYN-A2
    to UNKNOWN `leader_cut_unknown`, identically at HEAD and on the tree. A refusal at the input
    boundary is an issue of its own, if the owner wants one.
- **S1's second half:** `evaluate_sectors` keeps its two inline optional quantizes, because using
  `_optional_contract_value` there would touch lines outside the issue's change. Review 2 (K16)
  reproduced the equivalence; the owner chose no change.
- **Review 2's style items** (K17 to K21: the `returns` list and its zip operand, one verdict
  builder, the comment preamble, one member ladder, the three prose statements of the cut): not
  taken; the owner chose none.
- **#24's open placements:** the `funnel_evaluation_reason` check in the builder (#24 decision 4)
  and the pre-existing test gaps R1 to R3. The owner did not place them in #25, so they remain
  open.
- **The `_evaluation` docstring:** unchanged. It says the builder takes the pair `_status`
  decided. Seven calls pass `_status(...)` inline, and the leader call passes the verdict's pair,
  which `evaluate_leaders` decides through `_status`.
- **The first database run's exit code:** lost to zsh's read-only `status`, so the run was
  repeated (the table above).
- **The tails of the two prior entries:** #24 lines 401-470 and #23 lines 251-464 were not read
  before the plan (the "Trigger and reading" bullet names the ranges read), against the root
  `CLAUDE.md` rule to read the last two entries. Review 2 read them: #24's tail repeats R1 to R3,
  the builder check and the note for #25 that its review table and line 278 already carry; #23's
  tail holds its own reviews, Verification and Not done, with nothing for #25. No conflict, and
  the protocol's order cannot be restored.
- **`docs/agents/issue-tracker.md`,** the setup file the code-review skill expects: not created.
  The tracker is GitHub through `gh`, and adding the file is a tooling decision outside #25.
- **Committed, pushed and closed on the owner's ask (part B of Review 2's prompt):**
  - Two commits were pushed as `e748e84..1b9e2bb`, and CI run 37060784904 is green:
    - `4f63aad`, the code, its tests and the README;
    - `1b9e2bb`, this entry and its index row.
  - #25 is closed as completed with a summary comment, checked for accuracy and hygiene before
    posting.
  - The work-order row M2-10 reads closed in the commit that holds these lines. That commit's
    own push and CI run are not recorded here.
- **The shell's `VIRTUAL_ENV`:** not changed. `uv` ignores it with a warning, and the shell profile
  is the owner's.
- **`ponytail:` markers:** none added. `git diff HEAD` counts 0. This entry's own matches are its
  mentions of the search.
