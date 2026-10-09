# 2026-10-03: Issue #27: the stage-6 outcome triples declared once in `reclaim.py`

## Work

- **Trigger and reading.** Issue #27 (M2-12) is the first open work-order row. It ran as
  `/work-issue 27`, in plan mode. Read before the plan, though not in the skill's order: the
  issue, the calculation `CLAUDE.md` and the two worklog entries came before the per-area table
  and the ADR (Review 2, K7):
  - the root and calculation `CLAUDE.md`. No other directory file covers the touched paths:
    `src/swing/infrastructure/` and `tests/` have none;
  - the issue body. It has no comments: `--comments` printed nothing, and the header counts 0;
  - the ADR Deferred list, decimal-v1 and utc-v1;
  - the per-area rows "Stage 6, sessions and calendar" and "CLI, runs and result persistence", in
    every column:
    - the ADR sections #4, #12, #5, #6, #7, #13, Core contracts, #2 and #11;
    - design 03 "Stage 6" and "Sessions and bars", 02 "Tables and record groups", and 06
      "Acceptance criteria" and "CLI contract";
    - `docs/development.md` "The demo, replay and verify", `migrations/README.md` (only lines
      68-95 and one grep over `migrations/`; Review 2, K7), and `fixtures/demo/README.md`
      "Sessions" and "Thirty-minute closes on 2026-08-28";
    - the code and the tests the issue names;
  - the last two worklog entries: #26, and the boundaries comment after it.

  `main` was at `63207de`, equal to `origin/main`, and the tree was clean. The issue fits one
  session, so there was no planning-with-files plan. The approved plan,
  `~/.claude/plans/27-magical-bumblebee.md`, is outside the repository; this entry is the record.
  Every code claim in the issue, verified by its author at `dad6c8b`, holds at `63207de` with
  two moves: `ReclaimEvaluation` is at `types.py:580`, and the README bullet the issue cites is at
  `tests/reference/README.md:387-393` (lines 323-329 at `dad6c8b`). One sentence of its
  reproduction does not hold as measured (Review 2, K1): at HEAD its change fails four
  database-free tests, not only a `postgres` test or a demo run.
- **The finding.** This is finding E of the 2026-09-30 architecture review, as the issue states
  it. The stage-6 (state, status, reason) triples are spelled by hand in four places:
  - at the nine `_outcome` call sites in `reclaim.py`;
  - as the keys of `_FINALITY` in `finality.py`;
  - in the 0006 CHECK `reclaim_evaluation_finality`, as the final (state, reason) pairs;
  - in the hand sets `FINAL` and `OPEN` of `test_results_persistence.py`.

  The database-free tests there never read `reclaim.py`. They read the public `stage6_finality`
  (`_classified()` tries it over the whole vocabulary), the migration text, the enum members and
  the 0002 constructors `make_ingestion_attempt` and `make_extraction_run`.
  `test_reclaim.py` asserts outcome tuples and never calls `stage6_finality`. So an engine change
  that produces a new triple passed `test_results_persistence.py`, the only database-free reader
  of the finality table. The other database-free tests caught it only where a hand case asserts
  the changed outcome, as they do for the issue's own example (MUh below). A new triple on a path
  whose reason no test asserts passed them all and failed first at runtime, in `persist_run` or
  in the replay's finality map (Review 2, K1: WV).
- **Owner decisions (2026-10-03).** The issue's open points went to the owner in one
  `AskUserQuestion` round after `mattpocock-skills:grilling`. The finish line was a second
  question, asked while the plan check ran. The owner chose the recommended option every time:
  1. **Open point 1 (the reason-keyed alternative): decide it later, on its own.** The
     alternative is an outcome table in `reclaim.py` keyed by reason, with the status derived from
     the reason and finality re-keyed by reason. It is not in this issue. The ADR sentences of #5
     and #13 stay true as written.
  2. **Open point 2: leave the fixed missing names.** The declaration covers the eleven triples
     only. `MISSING_SESSION`, `MISSING_CORPORATE_ACTIONS` and their three sites are unchanged.
  3. **Open point 3: public, as `STAGE6_TRIPLES`,** beside the `RECLAIM_*` contract constants.
     Only the new test imports it. A private name was not viable, because no test imports one.
  4. **Seams: as planned.**
     - The new test sits right after
       `test_the_code_classifies_the_eleven_hand_triples_and_no_other`.
     - Red is the collection `ImportError`.
     - The existing tests stay unedited as pins.
     - The in-memory mutants below are the evidence.
     - No committed test covers the refusal, as the acceptance criteria say. The round also
       offered a test that monkeypatches the public `STAGE6_TRIPLES` ("Also pin the refusal"),
       and it was not chosen.
  5. **Finish line: stop before any commit.** The change stays uncommitted for the owner's
     built-in `/code-review`.

  CR5 from #24's review (`_outcome` lacks the "a pass misses nothing" half) was not offered. It
  would add calculation behaviour as side work, which the root rules forbid, and #24's entry calls
  it "an issue of its own if wanted".
- **Plan check.** An independent read-only Plan agent checked the draft plan against the issue
  and the code. It worked in memory only: `git status` stayed clean and no cache changed.
  - It found nothing that had to change.
  - It confirmed the planned frozenset equal to `set(_FINALITY)`, and as value strings equal to
    `FINAL | OPEN`.
  - mypy strict and ruff passed on the planned text, and the refusal rendered a `None` reason
    correctly.
  - `swing.cli.main(["--help"])` still exited 0.
  - It predicted the outcomes of MUh and of the five mutants in the table below (Review 2, K8).

  Folded in before any code:
  - two wording fixes: the test docstring's rationale for the type loop, and "stage 6 refuses" in
    the `finality.py` sentence, because the constant itself refuses nothing;
  - the diff and grep precision;
  - `ruff format` before `make check`;
  - the expected counts;
  - the wording of "Records" below.
- **Measured before writing code.** At `63207de`, before the first edit, with
  `uv run --frozen --offline python <probe>` (Python 3.14.7); plan mode ran the same read-only on
  `.venv/bin/python -B`:
  - **The hand sets.** Read from the test file with `ast` (never imported), `FINAL` has 6 rows and
    `OPEN` 5, so `len(FINAL | OPEN)` is 11, with no overlap.
  - **Enum identity.** `ReclaimState("lost") is ReclaimState.LOST`, `StageStatus("unknown") is
    StageStatus.UNKNOWN` and `ReasonCode("interval_pending") is ReasonCode.INTERVAL_PENDING` are
    all True.
  - **Membership.** A triple built from value strings is in a frozenset of member tuples, and so
    is a triple with a `None` reason.
  - **Plain strings.** The plain-string triple `("lost", "unknown", "interval_pending")` is in that
    frozenset too, because a `StrEnum` member equals its value string and hashes the same. The
    refusal therefore cannot tell a member from its value string, which is harmless because
    `_outcome` is typed. `isinstance("lost", ReclaimState)` is False, and `.value` on a plain
    string raises `AttributeError`, so the test's type loop names a member of the wrong type.
  - **Coverage at HEAD.** A scratch plugin wrapped `_outcome` and ran `test_reclaim.py` (62 items,
    `62 passed`). It recorded exactly the eleven triples, which is the claim of the third
    acceptance criterion. Each triple's distinct producing test items (node ids, so each
    parametrized case counts; a module fixture counts for the first test that uses it):

    | Triple | Test items |
    |---|---|
    | reclaimed / pass / None | 18 |
    | invalid / fail / base_broken | 2 |
    | invalid / fail / split_pending | 4 |
    | invalid / fail / split_unresolved | 3 |
    | expired / fail / session_ended | 23 |
    | invalid / fail / interval_missing | 9 |
    | wait_above / unknown / interval_pending | 2 |
    | above / unknown / interval_pending | 9 |
    | lost / unknown / interval_pending | 3 |
    | wait_above / unknown / session_unknown | 8 |
    | wait_above / unknown / corporate_actions_unknown | 3 |

  - **Baselines.**
    - `make LOAD_ENV=: test` gave `863 passed, 103 skipped`.
    - `--collect-only` counted 62 items in `test_reclaim.py` (the issue's "42 tests" are its 42
      functions) and 41 in `test_results_persistence.py` (16 database-free items from 6
      functions, and 25 `postgres`).
    - The two files alone gave `78 passed, 25 skipped`.
  - **MUh, the issue's thought experiment.** In memory at HEAD, the reason at `reclaim.py:350`
    (the issue's "around line 346") changed from `SESSION_ENDED` to `INTERVAL_PENDING`.
    - `test_results_persistence.py` still passed without a database: `16 passed, 25 skipped`.
    - `test_reclaim.py` gave `2 failed, 60 passed`, both on value asserts: `AssertionError` at
      `test_reclaim.py:259` in `test_syn_a2_breaks_out_once_and_expires_without_an_event`, and at
      `:893` in `test_the_first_breakout_alone_is_not_a_reclaim`.
- **Red, then green.**
  - **Red.** The import and the test were added while `git diff -- src/` was 0 lines. Collection
    failed with `ImportError: cannot import name 'STAGE6_TRIPLES' from 'swing.calculation.reclaim'`
    (`1 error`, exit 2). That is the issue's "Red today: the engine declares no set the test can
    import", and both hand criteria were red, because they live in the one test. The six existing
    database-free tests cannot run while the module fails to import. They were green at the
    baseline and again after green.
  - **Green.** The constant and the refusal went in. `ruff format` left both Python files
    unchanged. `test_results_persistence.py` gave `17 passed, 25 skipped`, and `test_reclaim.py`,
    unedited, gave `62 passed`. `ruff check` and mypy were clean.
- **Built.**
  - **`STAGE6_TRIPLES`** sits in `reclaim.py` (lines 75-91), after `RECLAIM_COMPLETION_WAIT`.
    - Its type is `Final[frozenset[tuple[ReclaimState, StageStatus, ReasonCode | None]]]`.
    - It holds the eleven member tuples, in `_FINALITY`'s row order.
    - Its docstring: "Every (state, status, reason) outcome stage 6 produces, as enum members;
      `_outcome` refuses any other (issue #27). Which of them are final is
      `swing.infrastructure.finality`'s decision." The engine lists its outcomes and classifies
      none of them.
    - It needs no import and does no I/O; nothing beyond building the constant runs at import.
  - **The refusal** is the first statement of `_outcome` (`reclaim.py:475-480`), before the
    unchanged "UNKNOWN requires a missing name" check:
    - `if (state, status, reason) not in STAGE6_TRIPLES:` raises
      `ContractError(f"stage 6 of {row.instrument_id} produced the undeclared outcome
      ({state.value}, {status.value}, {reason_text})")`;
    - `reason_text` is `None` for a missing reason, rendered as `stage6_finality` renders it;
    - the nine call sites, `_walk`, `_event`, `_split_reason` and the `MISSING_*` constants are
      unchanged, and `git diff` removes no line of `reclaim.py`;
    - the refusal is recorded here by reading. No committed test reaches it (the acceptance
      criteria), and MR below shows that.
  - **`test_the_engine_declares_the_eleven_hand_triples_and_no_other`** sits in
    `test_results_persistence.py`, right after
    `test_the_code_classifies_the_eleven_hand_triples_and_no_other`.
    - An `isinstance` loop over the members checks criterion 2.
    - The members, as value strings, must equal `FINAL | OPEN`: criterion 1.
    - The expected values are the hand sets, never derived from the engine or from `_FINALITY`.
    - With the classification test above it, the engine, the hand list and the finality table
      are pinned pairwise without importing `_FINALITY`.
    - The file gains lines only: the import, the test, and a module docstring paragraph saying
      what is now compared.
  - **`finality.py`** gains one module docstring paragraph. It says only what the issue allows:
    where the engine declares the triples (`swing.calculation.reclaim.STAGE6_TRIPLES`), and that
    the database-free tests of `test_results_persistence.py` pin both equal to the hand triples
    (Sp1 below). The diff is one added hunk inside the docstring. The table, `stage6_finality`
    and the imports are unchanged, and nothing in the module imports from `reclaim`.
  - **The `test_results_persistence.py` bullet** of `tests/reference/README.md` adds "and since
    #27 the stage-6 triples `reclaim.py` declares against the hand finality triples".
- **Why the table stays in `finality.py`.** Finality is the persistence layer's decision (ADR #5,
  kept by #13). The ADR and `finality.py:3-4` say that `finality.py` holds the exhaustive table
  of the eleven triples. Moving the list into the engine and re-keying finality by reason would
  make those sentences inaccurate, and would be equivalent to today's table only by coincidence;
  decision 1 leaves that alternative to be decided on its own. The engine now lists its outcomes
  and classifies none, and one test pins the two lists equal through the hand list.
- **Error-path shift, accepted** (the issue's own wording of the fact). With the refusal in the
  engine, an undeclared triple now fails inside `evaluate_reclaim`.
  - The demo maps the `ContractError` to `CommandError("the evaluation failed: …")` in
    `runs._evaluate` (`runs.py:354`), before `persist_run` runs.
  - The replay records `non_reproducible` with the problem text, in the
    `except (ContractError, NumericPolicyError, TimePolicyError)` branch of `replay/original.py`
    (`:354`), and writes its set. Before, it failed later at the finality map, and the
    `except BaseException` at `runs.py:519` discarded its output. The set it now writes has no
    `result.json`, replaces any set already at `--output`, and its report presents the refusal
    as "Data failure: the replay is non_reproducible; no result was produced and nothing was
    substituted." (Review 2, K10).

  None of the eleven declared triples triggers the refusal, so no observable behaviour changes
  today. The suite and the database pass differ from the baseline only by the new test.
- **The limit.** The refusal fires only on branches that a test or a run exercises. The equality
  test catches drift between the engine's declaration and `finality.py` through the hand list; it
  does not catch an untested new producer branch. MU below shows only that the equality test does
  not see a producer change (`test_results_persistence.py` stays green); its branch is tested and
  refuses. LU in Review 2 shows the limit itself: a new triple behind a branch no test reaches
  stays green in every file, before and after #27 (Review 2, K1).

  A second limit (Review 2, K11): the refusal checks the triple `_outcome` is given, not the
  evaluations `evaluate_reclaim` returns. An evaluation rebuilt later with `dataclasses.replace`,
  or built by a direct `ReclaimEvaluation(...)`, would escape it. Nothing in `src` does either
  today: `reclaim.py:483`, inside `_outcome`, is the only constructor call.

  A new outcome still needs the declaration, an owner finality decision as a `_FINALITY` entry and
  a hand row in `FINAL` or `OPEN`, and a new migration whenever the schema refuses its row with
  the finality decided (Review 2, K2: the migrated schema accepts 70 undeclared triples, 65 of
  them only as open rows and 5 only as final ones). For a new triple on a path the tests exercise,
  this issue turns the runtime-only failure into a database-free test failure (WV in Review 2); it
  does not reduce what a new outcome needs.
- **Mutants.** Every mutant ran in memory, never as a repository edit, through the import-hook
  plugin of the #25 and #26 reviews (copied into this session's scratchpad). Every anchor occurs
  exactly once, every run wrote its marker file, and no log holds a `SyntaxError`. Each mutant ran
  over the two files; the survivor then ran over the whole non-database suite.

  | Mutant | Change | `test_results_persistence.py` | `test_reclaim.py` |
  |---|---|---|---|
  | MD | the `(LOST, UNKNOWN, interval_pending)` triple dropped from the declaration | `1 failed, 16 passed, 25 skipped`: the new test | `3 failed, 59 passed`: both `lost-4-4` parameters of `test_delayed_or_absent_data_cannot_trigger` and `test_an_interval_that_has_not_ended_at_the_cutoff_yields_no_bar`, each on the refusal "(lost, unknown, interval_pending)" |
  | MA | a twelfth triple, `(EXPIRED, UNKNOWN, interval_pending)`, declared | `1 failed, 16 passed, 25 skipped`: the new test, without a database | `62 passed` |
  | MU | MUh on the tree: the EXPIRED site (line 367, 350 at HEAD) yields `INTERVAL_PENDING` | `17 passed, 25 skipped`: the stated limit | `21 failed, 34 passed, 7 errors`. All 28 carry the refusal "(expired, fail, interval_pending)", 23 for SYN-A2 and 5 for hand rows; the 7 errors are the users of the module-scoped `reclaim` fixture |
  | MUD | MU, with its triple also declared | `1 failed, 16 passed, 25 skipped`: the new test, where MUh passed | `2 failed, 60 passed`: MUh's two value asserts |
  | MR | the refusal disabled (`if False:`) | `17 passed, 25 skipped` | `62 passed`; the whole non-database suite gave `864 passed, 103 skipped` |

  MR survives, as the acceptance criteria accept. It is live: MU and MR together give MUh's
  `2 failed, 60 passed`, with no refusal text, so the refusal alone turns MU's two value failures
  into 28 refusals.
- **Review (`mattpocock-skills:code-review`).** A Standards reviewer and a Spec reviewer read
  `git diff HEAD` in parallel. Both were read-only and ran no pytest, make, uv or docker, because
  the database pass was running. The Spec reviewer could also run in-memory
  `.venv/bin/python -B` probes that write nothing.
  - The spec was the issue body and decisions 1 to 5.
  - The standards were the root and calculation `CLAUDE.md`, decimal-v1, utc-v1 and the skill's
    smell baseline.
  - `docs/agents/issue-tracker.md`, which the skill expects, does not exist. The tracker is
    GitHub through `gh`, as the work-issue protocol says.

  What they found:
  - **Spec:** no missing requirement and no faulty implementation. It confirmed:
    - nothing reachable today is undeclared: the loop-variable site sees only WAIT_ABOVE, ABOVE
      or LOST, and `_split_reason` returns only the two split codes;
    - the declared set equals the `_FINALITY` keys, in the same order;
    - `BASELINE_RESULT_HASH` is pinned without a database (`test_replay.py:409`).
  - **Standards:** no hard violation. Decimal-v1 and utc-v1 are untouched: the diff handles no
    `Decimal`, `datetime` or time text.

  | Finding | Axis | Action |
  |---|---|---|
  | Sp1: the `finality.py` paragraph also said "stage 6 refuses any other" and "This module does not import it". The issue lets that docstring say only "where the engine declares the triples and which test pins the two equal" | spec, scope | taken: the paragraph now says only those two things |
  | Sp2: the record needs the refusal's place and wording, the error-path references, the database pins seen only after the change, the command that ran the probe, and the issue's 42 tests against the 62 collected items | spec, record | taken: "Built", "Error-path shift", "Measured" and "Records" |
  | St1: Duplicated Code: the refusal's message shape repeats `stage6_finality`'s | standards, judgement | not taken: a shared formatter would edit `finality.py` beyond its docstring, which the acceptance criteria forbid |
  | St2: Duplicated Code: the test's value-string conversion repeats `_classified`'s | standards, judgement | not taken: the acceptance criteria keep `_classified` unchanged |
  | St3: Data Clumps: the triple type is written out in both `reclaim.py` and `finality.py` | standards, judgement | not taken: an alias would edit `finality.py` beyond its docstring |
  | St4: Speculative Generality: the `isinstance` loop checks at runtime what mypy enforces | standards, judgement | not taken: acceptance criterion 2 asks for the check in the test |
  | St5: weak Mysterious Name: `STAGE6_TRIPLES` names a shape, not "outcome" | standards, judgement | not taken: decision 3, the issue's suggested name |
  | St6: a src docstring that names a test file, which no other src docstring does | standards, judgement | not taken: the issue lets the `finality.py` docstring say which test pins the two equal |

  The Standards reviewer also noted that no public call reaches the refusal, so only an in-memory
  mutant can show it raising. MD and MU above are that evidence. After the fix, the root
  verification set and the database pass were repeated (the table below).
- **Post-review check (2026-10-03).** On the owner's ask, the building session wrote a review
  prompt for the next session (`~/.claude/plans/issue-27-review-prompt.md`), with ultracode on.
  Workflow `wf_62ada652-f7c` checked it with eight read-only agents and none failed: four checkers
  (the prompt's accuracy, this entry's accuracy, the prompt's completeness, its executability),
  each followed by an adversarial verifier. Of 43 findings, 34 were not refuted: 32 confirmed,
  plus PA5 with a placeholder verdict and PA6 with none (the workflow's log counts 33, PA5 in and
  PA6 out; Review 2, K6). Most concerned the prompt. Before the workflow, writing the prompt had
  found this entry's Not done count wrong
  (two database-free tests reading no migration text, where four do). The five surviving
  findings on this entry were taken, plus one completeness finding on its record:
  - "The finding" names the 0002 constructors among what the database-free tests read, and says
    that the 0006 CHECK spells the final (state, reason) pairs, not the eleven triples (two
    findings);
  - the coverage table counts test items (node ids), not test functions;
  - the second acceptance-check row lists what that pass ran, and says that the two removed-line
    counts were not repeated;
  - the last verification row's checks had not run after the entry's last edit. They were re-run
    after these edits. The entry's own count of lines naming the marker had risen from 3 to 4,
    because the corrected acceptance-check row names that grep. So the row was corrected, and the six were
    run again until a run matched it with no further edit;
  - decision 4 records the monkeypatch test the round offered (the completeness finding).

  A re-check of the rewritten prompt, workflow `wf_32b17029-e04` (four read-only agents, 26
  findings, 21 not refuted), ended at 19:58Z, after this entry's last edit. Its two findings on
  this entry, CC4 and CC13, are K5 and K6 of Review 2 (Review 2, K6).
- **Review 2 (2026-10-09, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-27-review-prompt.md` on this tree at `e318c7f`. Four docs-only commits
  had landed on `63207de` meanwhile, `git diff --stat 63207de e318c7f -- src tests migrations`
  prints nothing, and the prompt's three step-0 hashes held. An earlier run of the same prompt
  (2026-10-03) had stopped in part A without a report; its ten finder reports of the built-in
  `/code-review max` stood in for that review, and this session read them as lead. Ultracode was
  off, so no lens workflow ran. The lead rebuilt the scripts from the two earlier sessions'
  transcripts, ran them one at a time, and reproduced each finding; one read-only agent wrote the
  ADR-only model. HEAD ran in a detached worktree of `e318c7f`. The evidence, all before the
  fixes:
  - **The dump diff.** Every `evaluate_reclaim` call of the non-database suite, written as the
    canonical bytes of its snapshot document and a hash of the whole snapshot, or as the
    exception's type and text. HEAD (`863 passed, 103 skipped`) and the tree
    (`864 passed, 103 skipped`) both give 92 lines, 207,278 bytes, sha256 `34487aca…`; `cmp`
    exit 0. The calls come from `test_reclaim.py` (78), `test_replay.py` (12) and
    `test_revision_selection.py` (2): 85 documents, every one of the eleven triples among them,
    and 7 refused inputs. Under MU the dump differs (77 lines), so the harness sees a change.
  - **A differential run** of HEAD's `reclaim.py` beside the tree's in one process, over random
    stage-6 variants of the hand rows and the fixture rows: cutoffs around the completeness
    instant, holes, trailing gaps, a missing last bar, late minutes and corrections, splits
    pending, unresolved and learned late, no corporate-action source, shifted, cut and odd
    session lists, prints outside the session, and moved pivots, epsilons and boundaries.
    20,000 trials, then 6,000 under an ambient `decimal` precision of 3: 0 mismatches each, all
    eleven triples reached (the rarest, `lost/unknown/interval_pending`, 368 times) and none
    undeclared at HEAD. MU and MD as the tree side gave 602 and 113 mismatches of 6,000.
  - **Reachability.** `_walk` starts at WAIT_ABOVE and stops on `_TERMINAL`, so `_transition`
    sees only WAIT_ABOVE, ABOVE and LOST, and from them returns those three, RECLAIMED or
    INVALID. The pending site passes one of the three, the split site one of the two split
    codes, the `base_broken` and RECLAIMED sites pass `state` under an `is` guard, and the other
    five pass fixed triples. A probe of `_transition` over every state and every close at and
    beside the boundary, P − ε and P + ε (342 cases) derived exactly `STAGE6_TRIPLES`. An agent
    that read only ADR #4, #12, #6 and #13 and design 03 derived the same eleven triples, six
    final and five open, as the hand `FINAL` and `OPEN`.
  - **The error-path shift**, on both sides, with MU on the tree and MUh at HEAD, in memory and
    end to end from a demo set the unmutated tree made in a throwaway database (result hash
    `aafd5feb…eaca5`). On the tree, `runs._evaluate` raises `CommandError("the evaluation
    failed: stage 6 of SYN-A2 produced the undeclared outcome (expired, fail,
    interval_pending)")`, so `persist_run` is never reached, and `swing replay` exits 1 with a
    `non_reproducible` set of four files and no `result.json`. At HEAD, `persist_run` refuses at
    its finality map before any database use, and `swing replay` exits 1 with the finality
    message and leaves no output. Both controls replay `reproduced` (exit 0, five files).
    `swing_trade`'s counts, `artifacts/demo`, `artifacts/replay` and `.local/raw` (61 objects)
    were the same before and after.
  - **Mutants**, in memory through the import hook, each with its marker and no `SyntaxError`.
    The table above reproduces row for row; MU's 28 refusals split 23 SYN-A2 and 5 hand rows, and
    its 7 errors are the 7 users of the module-scoped `reclaim` fixture. Beyond it, over the two
    files and the suite: each of the eleven declared triples dropped, three added, one replaced,
    and five members of the wrong enum or plain strings each fail the new test (those that leave
    a reached triple undeclared also refuse in `test_reclaim.py`). Seven weakened refusals (on
    the state, the pair or the reason alone; moved after the UNKNOWN check; another message,
    error type or `None` rendering) each pass the suite (`864 passed, 103 skipped`) as MR does;
    paired through the hook's second pair with an undeclared triple at the EXPIRED site (MU's,
    `(expired, unknown, interval_pending)` or a `None` reason), each shows its change. The
    refusal moved after the UNKNOWN check is equivalent on reachable inputs, because every
    reachable triple is declared and every reachable UNKNOWN names a missing input. The new
    test's type loop alone catches a same-valued member of another `StrEnum`, and the
    `declared ⊆ FINAL | OPEN` half of its equality alone an extra declaration; both are in the
    test as written.
  - **The database:** `SWING_REQUIRE_DATABASE=1 make test` gave `967 passed`. A probe in a
    throwaway database with migrations 0001-0007 inserted all 666 vocabulary triples, each with
    and without a missing name, final and open: the schema accepts 81, the eleven declared (each
    only with its own finality) and 70 undeclared.
  - **The web and Compose checks** the building session did not run: `make web-build`,
    `make web-test` (`12 passed`) and `make compose-check` exit 0.

  | Finding | Action |
  |---|---|
  | K1: "The finding" said a new triple passed every database-free test before #27, "Trigger and reading" that every code claim of the issue holds, and "The limit" cited MU for an untested branch. At HEAD the issue's own example (MUh) fails four database-free tests: the two value asserts at `test_reclaim.py:259` and `:893`, the golden master at `test_replay.py:406` and `test_revision_selection.py:143`; and MU's branch is tested and refuses. WV (the EXPIRED site yields `(expired, fail, base_broken)` when the walk ends in WAIT_ABOVE, a path the tests run without asserting its reason) passes the suite at HEAD (`863 passed, 103 skipped`) and fails one test on the tree, on the refusal; LU (the same triple behind a branch no test reaches) passes both | taken: the three places say so; the building session's figures stand |
  | K2: "A new outcome still needs four things", one of them a migration, as the issue words it. Of the 70 undeclared triples the migrated schema accepts, 65 are accepted only as open rows, and 5 only as final ones (`invalid/unknown/` with `base_broken`, `interval_missing` or a split code, and `expired/unknown/session_ended`), because 0006's predicate ignores the status | taken: a migration is needed only when the schema refuses the row with the finality decided |
  | K11: the refusal checks the triple `_outcome` is given, not what `evaluate_reclaim` returns. WR (the WAIT_ABOVE expiry rebuilt with `replace` after `_outcome`) passes the suite on the tree (`864 passed, 103 skipped`) and at HEAD; MB (every expiry rebuilt so) gives MUh's four failures and no refusal | taken: "The limit" names it; no code change, because the issue places the refusal at `_outcome` |
  | K10: the error-path paragraph left out that the replay's set has no `result.json`, replaces any set at `--output`, and reports "Data failure" for an engine refusal | taken: one sentence |
  | K3: St1 to St6 were not under Not done | taken |
  | K4: the skill's `mattpocock-skills:tdd` call was not made, and this entry did not say so | taken: under Not done |
  | K5: the Verification header named `ulimit -u 1744` for every run; the last row's re-runs used 2100 at 1,247 threads | taken |
  | K6: "Of 43 findings, 33 survived" counted PA5's placeholder verdict and not PA6, which had none, and the re-check `wf_32b17029-e04` was unrecorded | taken |
  | K7: the reading ran in another order than the skill's, and `migrations/README.md` was read at lines 68-95 and through one grep | taken: "Trigger and reading" says so |
  | K8: "It predicted every mutant outcome below": the plan predicted six outcomes, not the MU+MR pairing | taken |
  | K9, K13: the bullet the issue names is 387-394 on the tree; `docs/design/README.md:64` is line 59 since `2c78c97` | taken |
  | K12: the first sentence of the `finality.py` paragraph can be read as comparing `STAGE6_TRIPLES` with itself, and repeats "eleven" | not taken: accurate as intended, and a `src` edit for wording only; under Not done |

  After the fixes, which touch this entry only (the `src` and `tests` diff hash stays
  `2b6fb019…`): the verification set as the table below records it. The owner left the choice of
  fixes and of part C to the reviewing session and chose part B.
- **Records.**
  - **ADR: no section.** The owner's five answers are issue-level choices inside the issue's own
    open points, as #26 recorded for its decisions. No decision the design leaves open is taken,
    no fixed decision or parameter changes, and no scope enters or leaves Deferred. Open point 1,
    if the owner takes it up later, will be a change with its own trigger.
  - **Unchanged:**
    - `BASELINE_RESULT_HASH` (`aafd5feb…eaca5`) and `canonical-output-v1`: the golden-master test
      is green, and `golden_master.py` and `result.py` are untouched;
    - `migrations/`, the ADR, `docs/design/`, `setups/`, `types.py` and `REASON_TEXT`;
    - every existing test and expected value. `git diff` removes no line from either test file:
      `test_reclaim.py` has no diff, and `test_results_persistence.py` only gains lines.
  - **The `postgres` pins** ran against the database after the change only (`967 passed`, twice).
    At HEAD's code they last ran in #26's Review 2 (`966 passed`); since then `63207de` has
    changed only a test comment.
  - **Scratch files:** the probe, the triples plugin, the mutant hook and the driver are not
    versioned. Their output above is the record.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as
`make -C /home/onur/git/swing-trade UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …`,
under `ulimit -u 1744` (the measured 1,244 threads plus 500) and `timeout`, except the last row's
re-runs, which ran under `ulimit -u 2100` at 1,247 measured threads (Review 2, K5). Review 2's
heavy runs each measured the thread count just before they started and ran under it plus 500.
Each exit code was captured from a redirected command. A `–` in the Exit column marks a status
the session did not capture. Every `uv run` warned that the shell's `VIRTUAL_ENV`, another
project's environment, does not match `.venv` and is ignored. Database output was read through
`grep -iv password`.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `ls .planning` | –; 2 | seven files; no planning directory |
| `gh issue view 27 --repo onurqnel/swing-trade`; `… --comments` | –; – | the body, header `comments: 0`; nothing printed |
| `git rev-parse HEAD origin/main`; `git status --porcelain` | –; – | both `63207de4822a6988698ed897281ace9965cacd03`; clean |
| plan mode, read-only: `.venv/bin/python -B -` with the probe | 0 | the values under "Measured before writing code" |
| Plan agent: an independent read-only check of the draft plan | completed | nothing to change; two wording fixes and the precision notes folded in |
| `uv run --frozen --offline python probe27.py` | 0 | Python 3.14.7; the values above |
| `uv run … pytest -q -p triples27 -p no:cacheprovider tests/reference/test_reclaim.py` | 0 | `62 passed in 2.33s`; eleven triples recorded |
| `uv run … pytest --collect-only -q` on `test_reclaim.py`; on `test_results_persistence.py` | 0; 0 | `62 tests collected`; `41 tests collected` |
| `uv run … pytest -q` on the two files | 0 | `78 passed, 25 skipped in 1.22s` |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `863 passed, 103 skipped in 31.76s` |
| MUh: `-p mutant_hook` over `test_reclaim.py`; over `test_results_persistence.py` | 1; 0 | `2 failed, 60 passed in 2.42s`; `16 passed, 25 skipped in 0.14s` |
| red: `uv run … pytest -q -p no:cacheprovider tests/reference/test_results_persistence.py`, with `git diff -- src/` at 0 lines | 2 | `ImportError: cannot import name 'STAGE6_TRIPLES' from 'swing.calculation.reclaim'`; `1 error in 0.20s` |
| green: `ruff format` on the two Python files; the persistence file; `test_reclaim.py`; `ruff check .`; `mypy` | 0; 0; 0; 0; 0 | `2 files left unchanged`; `17 passed, 25 skipped in 0.16s`; `62 passed in 2.40s`; `All checks passed!`; `Success: no issues found in 87 source files` |
| `run_mutants27.sh MD MA MU MUD MR` (each mutant over the two files) | 0 (driver); per file 1, 1; 1, 0; 0, 1; 1, 1; 0, 0 | the mutant table |
| `run_mutants27.sh suite MR` | 0 | `864 passed, 103 skipped in 57.69s` |
| MU and MR together over `test_reclaim.py` | 1 | `2 failed, 60 passed in 2.56s`, no refusal text |
| `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `All checks passed!`, `190 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `864 passed, 103 skipped in 57.09s`; `Resolved 34 packages in 0.80ms`; no output |
| `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count | 0; 0; 0 | `Exited (0) 2 hours ago`; `Healthy`; `0` |
| `SWING_REQUIRE_DATABASE=1 make … test` (in the background, during the review), `timeout 900`; the count | 0; 0 | `967 passed in 221.92s (0:03:41)`; `0` |
| the acceptance checks: `grep -rn 'import _' tests --include='*.py'`; the hunks of `git diff -U0 -- src/swing/infrastructure/finality.py`; `grep -nE '^(from\|import) '` on it; `git diff --exit-code --stat` on the nine untouched paths; the lines removed from the test file and from `reclaim.py`; `git diff HEAD \| grep -c 'ponytail:'` | 1; –; 0; 0; –; – | no match; one hunk, `@@ -12,0 +13,4 @@`, inside the docstring; four import lines, none naming `reclaim`; no output; `0` and `0`; `0` |
| review: `mattpocock-skills:code-review` (Standards and Spec reviewers, in parallel, read-only) | completed | the review table |
| reviewed tree (Sp1 taken): `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | the four check lines with `190 files already formatted`; `864 passed, 103 skipped in 56.72s`; `Resolved 34 packages in 0.67ms`; no output |
| reviewed tree: the `finality.py` hunk; the `reclaim` count in its imports; `git diff --exit-code --stat` on the nine untouched paths; the `import _` count; `git diff HEAD \| grep -c 'ponytail:'`; `git diff --stat` (the two removed-line counts were not repeated: only `finality.py` changed after the first pass) | –; –; 0; –; –; – | `@@ -12,0 +13,4 @@`; `0`; no output; `0`; `0`; `4 files changed, 52 insertions(+), 4 deletions(-)` |
| reviewed tree: the count; `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count | 0; 0; 0 | `0`; `967 passed in 231.26s (0:03:51)`; `0` |
| `docker compose … stop db`; `… ps -a db` | 0; 0 | `Stopped`; `Exited (0)`, the state it was found in |
| post-review: workflow `wf_62ada652-f7c` (eight agents, read-only on the repository); then `git status --porcelain` and `git diff HEAD \| sha256sum` | completed; –; – | 43 findings, 33 surviving verification by the workflow log's count (34 not refuted; Review 2, K6), five of them on this entry (all taken, above); the same six paths; `783c80b0…`, unchanged |
| after this entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over this entry and the five changed files; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 1; – | `All checks passed!`, `191 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no match; `0`; `4`, each this entry's own mention of the search or the marker |
| Review 2, step 0: `git rev-parse HEAD origin/main`; `git status --short`; `git diff HEAD \| sha256sum`; `git diff HEAD -- src tests \| sha256sum`; `sha256sum` on this entry | –; –; –; –; – | both `e318c7fb6d82cc27bde93b2c94e0271be04be317`; the six #27 paths; `9d9dae49…`, `2b6fb019…` and `0050fa84…`, each as the prompt gives it |
| Review 2: `gh issue view` on #27, #28 to #31, #34, #35, #38 and #40; their comment counts with `--json comments` | 0 (nine times); – | the bodies; no comment on any |
| Review 2: `git worktree add --detach <scratchpad>/wt-head HEAD` | 0 | `HEAD is now at e318c7f` |
| Review 2: the dump over the non-database suite at HEAD in the worktree, on the tree, and on the tree under MU, `timeout 900` each | 0; 0; 1 | `863 passed, 103 skipped in 33.14s`; `864 passed, 103 skipped in 29.22s`; `23 failed, 826 passed, 103 skipped, 15 errors in 24.65s` |
| Review 2: `cmp` of the HEAD and tree dumps; of the HEAD and MU dumps | 0; 1 | identical, 92 lines, 207,278 bytes, `34487aca…`; MU 77 lines, `6a96afff…` |
| Review 2: the differential harness with MU and with MD as the tree side (6,000 trials each); unmutated (20,000); 6,000 under precision 3; `timeout 900` each | 0; 0; 0; 0 | 602 and 113 mismatches; 0 mismatches in 42.2 s; 0 mismatches in 19.4 s, and no HEAD result changed by the context |
| Review 2: the `_transition` probe; the error-path probe in memory on the tree, the tree with MU, HEAD and HEAD with MUh | 0; 0; 0; 0; 0 | 342 cases, the derived set equal to `STAGE6_TRIPLES`; the shift as Review 2 describes it, both controls `aafd5feb…` |
| Review 2: the ADR-only model, one read-only agent | completed | eleven triples, six final and five open |
| Review 2: the measurement probe at HEAD and on the tree; the triples plugin over `test_reclaim.py` at HEAD and on the tree | 0; 0; 0; 0 | the same output twice, the values under "Measured before writing code"; `62 passed` each, with 18, 2, 4, 3, 23, 9, 2, 9, 3, 8 and 3 items |
| Review 2: `--collect-only` on the two files at HEAD and on the tree; the two files; the persistence file alone | 0 (eight times) | `62` and `41` (25 `postgres`) at HEAD, `62` and `42` on the tree; `78 passed, 25 skipped` and `79 passed, 25 skipped`; `16 passed, 25 skipped` and `17 passed, 25 skipped` |
| Review 2: red, the tree's `test_results_persistence.py` on HEAD's `src` in the worktree (`git diff -- src/` 0 lines there), then `git checkout` of the file | 2; 0 | `ImportError: cannot import name 'STAGE6_TRIPLES' from 'swing.calculation.reclaim'`; `1 error in 0.20s`; the worktree clean again |
| Review 2: `run_mutants.py` for 60 mutants over the two files; the HEAD twins MUh, WV, LU, WR and MB over them; twelve mutants over the suite; four HEAD twins over the suite; `timeout 900` each run | 0 (driver, four times); pytest 1 for each killed mutant, 0 for each survivor | as the Mutants bullet and the K1 and K11 rows of Review 2 give them: MUh `4 failed, 859 passed, 103 skipped` at HEAD; WV `863 passed, 103 skipped` at HEAD and `1 failed, 863 passed, 103 skipped` on the tree; WR `863 passed, 103 skipped` at HEAD and `864 passed, 103 skipped` on the tree |
| Review 2: the acceptance greps of the building session's row: `grep -rn 'import _' tests --include='*.py'`; the `finality.py` hunk; its import lines; `git diff --exit-code --stat` on the nine untouched paths; the removed-line counts; `git diff HEAD \| grep -c 'ponytail:'` | 1; –; 0; 0; –; 1 | no match; `@@ -12,0 +13,4 @@`; four, none naming `reclaim`; no output; `0` and `0`; `0` |
| Review 2: `docker compose -f compose.yaml -f compose.local.yaml ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_trade` counts of `schema_migration`, `calculation_run` and `swing_test_%` | 0; 0; 0, 0, 0 | `Exited (0) 5 days ago`; `Healthy`; `7\|7`, `2`, `0` |
| Review 2: `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the `swing_test_%` count | 0; – | `967 passed in 109.03s (0:01:49)`; `0` |
| Review 2: the throwaway-database demo through `make … test` with `PYTEST_ADDOPTS`, `timeout 600`; the four replays of its set (the tree, with MU, HEAD, with MUh), each into a new scratch `--output` with the scratch `--raw-dir`, `timeout 600`; the schema probe the same way as the demo; the `swing_test_%` listing after each | 0; 0, 1, 0, 1; 0; – | `1 passed`, `swing_test_92413_1` made and dropped, result hash `aafd5feb…`; `reproduced`, `non_reproducible` (four files), `reproduced`, the finality message and no output directory; `1 passed`, `swing_test_93884_2` made and dropped, 81 of 666 triples accepted; empty |
| Review 2: the `swing_trade` counts again; the `artifacts/demo` and `artifacts/replay` listings and the `.local/raw` count, before and after; `docker compose … stop db`; `… ps -a db` | 0, 0, 0; –; 0; – | unchanged; unchanged, 61 objects in 55 directories; `Stopped`; `Exited (0)` |
| Review 2: `git worktree remove --force <scratchpad>/wt-head`; `git worktree prune` | 0; 0 | the worktree gone |
| Review 2: `ss -ltn` filtered for 18001 and 15173, before and after; `make web-build`; `make web-test`; `make compose-check`, the plain forms with the database stopped | 1, 1; 0; 0; 0 | nothing listening; built; `12 passed (12.1s)`; no output. npm 12.2.0 warned that it does not support Node 20.20.2 |
| Review 2, before the fixes: `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the trailing-space grep over this entry and the five changed files | 0; 0; 0; 0; 1; 1 | `All checks passed!`, `195 files already formatted` (four Markdown files more than at `63207de`), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; `864 passed, 103 skipped in 29.83s`; `Resolved 34 packages in 2ms`; no output; nothing printed; no match |
| Review 2, after the fixes, which touch this entry only (the `src` and `tests` diff hash stays `2b6fb019…`): `make … check`, `timeout 900`; `make … LOAD_ENV=: test`, `timeout 600`; `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 0; 0; 1 | the four check lines with `195 files already formatted`; `864 passed, 103 skipped in 30.60s`; `Resolved 34 packages in 0.45ms`; no output; `0` |
| Review 2, after the fixes: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; the `swing_test_%` count; `SWING_REQUIRE_DATABASE=1 make … test` (in the background), `timeout 900`; the count; `docker compose … stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0; 0 | `Exited (0) 14 minutes ago`; `Healthy`; `0`; `967 passed in 118.86s (0:01:58)`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| Review 2, after this entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the trailing-space grep over this entry and the five changed files; `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 1; 0 | the four check lines with `195 files already formatted`; no output; nothing printed (the two sides differ); no match; `0`; `7`, each this entry's own mention of the search or the marker |
| (owner's ask, part B) the gate: `git diff -- tests/reference/golden_master.py`; `git status --porcelain`; the two diff hashes; `git fetch origin`; `git rev-parse HEAD origin/main`; `gh repo view --json visibility` | –; –; –; 0; –; 0 | no diff; the six #27 paths; `9d9dae49…` and `2b6fb019…`, as at step 0; nothing fetched; both `e318c7fb6d82cc27bde93b2c94e0271be04be317`; `PRIVATE` |
| (owner's ask) `git add` and `git commit -F` ×2: the code, its test and the README; this entry and its index row | –; 0; –; 0 | `d650ddf` (4 files, 52 insertions, 4 deletions); `bb3fa66` (2 files) |
| (owner's ask) `git push origin main`; `git rev-parse HEAD origin/main` | 0; – | `e318c7f..bb3fa66  main -> main`; both `bb3fa66048445ab1d611360a04e75a228325607c` |
| `gh run list --branch main`, until the run of `bb3fa66` was listed; `gh run watch 37946764262 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log`, the result lines | 0; 0; 0; 0 | run 37946764262 on `bb3fa66`; success; `completed success bb3fa66048445ab1d611360a04e75a228325607c`; `All checks passed!`, `195 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`, `864 passed, 103 skipped in 38.58s` |
| the closing comment: a grep for `passw`, `secret`, `token`, `api key`, `private`, local paths, the database port, `.env`, `scratchpad` and agent ids, before and after the corrections; an accuracy reader (one read-only subagent, no workflow) | 0; 0; completed | two hits each time, both `private` in the issue's sense (a private import, a private engine name); six precision items taken (the `_transition` probe's scope, the replay's discarded set, the mutant list, the non-database suite, decision 1's wording, the open points the decisions answer) plus its note on a direct constructor; its doubt about the CI run id refuted by `gh run view` above. The reader saved one scratch file, the issue body, in the session scratchpad; nothing reached the repository |
| (owner's ask) `gh issue close 27 --reason completed --comment …`; `gh issue view 27 --json state,stateReason,closedAt,comments`; the posted body against the checked draft | 0; 0; 0 | `Closed issue onurqnel/swing-trade#27`; `CLOSED COMPLETED 2026-10-09T14:54:51Z`, one comment (`issuecomment-6083390430`); equal |
| the M2-12 row of `docs/design/06-mvp-scope.md` set to `closed` (an editor edit), its Blocked-by cell `–` kept | – | M3-01 (#34) is the first open row |
| after this record's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry and `docs/design/06-mvp-scope.md` | 0; 0; 1 | `All checks passed!`, `195 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; no match |

## Not done

- **A committed test of the refusal.** None exists, because the acceptance criteria say the
  refusal is not tested directly: no test imports a private engine name. MR survives the whole
  non-database suite. The refusal's wording and place are recorded above, by reading.
- **CR5** (#24's review): `_outcome` still mirrors only the UNKNOWN half of the 0005 status
  CHECKs, not `reclaim_evaluation_complete` (a pass misses nothing). It is unreachable today and
  outside #27; #24's entry calls it "an issue of its own if wanted".
- **The reason-keyed alternative** (open point 1): open, to be decided on its own (decision 1),
  with the ADR question it raises: is moving the exhaustive list out of `finality.py` a parameter
  change of #5's decision, or a wording fix?
- **`tests/reference/README.md:232-235`** says that `test_results_persistence.py` is `postgres`
  "except the vocabulary and finality tests that read the migration text". The issue names only
  the bullet at 387-394 (387-393 at HEAD; Review 2, K9). The sentence was already imprecise: four
  of the six database-free tests read no migration text (the two finality-table tests, the
  classification test and the 0002 constructor test), and #27's test is a fifth.
- **`docs/design/README.md:59`** (line 64 at `63207de`; `2c78c97` moved it, Review 2, K13): the
  stage-6 row's test column does not name `test_results_persistence.py`. The column is not
  exhaustive, and `docs/design/` is outside the issue.
- **Review findings not taken, St1 to St6** (the Standards reviewer; Review 2, K3): St1 and St3,
  a shared message formatter and a type alias for the triple, would edit `finality.py` beyond its
  docstring; St2 would change `_classified`, which the acceptance criteria keep; St4 is acceptance
  criterion 2; St5 is decision 3; St6 is the docstring sentence the issue allows. The review table
  gives each in full.
- **Review 2's K12, the first sentence of the `finality.py` paragraph:** not reworded. It can be
  read as comparing `STAGE6_TRIPLES` with itself and repeats the count of line 4, but it is
  accurate as intended, and rewording it would reopen `src` for wording alone.
- **The work-issue skill's `mattpocock-skills:tdd` call** (step 3): not made. The test-first steps
  (red exit 2, green exit 0) were done by hand; the building session's transcript holds two Skill
  calls only, `mattpocock-skills:grilling` and `mattpocock-skills:code-review` (Review 2, K4).
- **`make web-build`, `make web-test`, `make compose-check`:** not run by the building session,
  because no web or Compose file changed. Review 2 ran them (the table above).
- **`docs/agents/issue-tracker.md`**, the setup file the code-review skill expects: not created.
  The tracker is GitHub through `gh`, as in #24 and #26.
- **Committed, pushed and closed on the owner's ask (part B of Review 2's prompt),** after the
  building session stopped before any commit (decision 5):
  - Two commits were pushed as `e318c7f..bb3fa66`, and CI run 37946764262 is green:
    - `d650ddf`, the code, its test and the README;
    - `bb3fa66`, this entry and its index row.
  - #27 is closed as completed with a summary comment, checked for accuracy and hygiene before
    posting.
  - The work-order row M2-12 reads closed in the commit that holds these lines. That commit's
    own push and CI run are not recorded here.
- **`ponytail:` markers:** none added.
