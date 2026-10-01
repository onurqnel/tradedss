# 2026-10-01: Issue #22: the funnel's unpinned check orders and the value insertion order pinned

## Work

- **Trigger and reading.** Issue #22 (M2-07, the first open work-order row) was worked as
  `/work-issue 22`, then again in plan mode with Ultracode on the owner's second invocation.
  Read, in the protocol's order:
  - the root and calculation `CLAUDE.md`;
  - the issue body (no comments);
  - the ADR Deferred list, decimal-v1 and utc-v1;
  - the funnel row of the per-area table: design 03 and 01; the #3 section with its "Status
    precedence" bullet and the #10 section, read together; the Pre-feed, #19 and #20 sections;
    `setups/README.md`. The row's #5 section (setup version) was read only at the final audit,
    after the tests were written. It changes nothing here, because no setup changes, and its
    decision 1 states the two 0005 CHECKs the PASS control mirrors ("a pass carries no reason
    and misses nothing, an unknown names what is missing");
  - the last two worklog entries;
  - the three dependent tickets #23, #24 and #26, for what they expect of these pins.

  `main` was at `c96a429`, equal to `origin/main`, with a clean tree. Every context claim of the
  issue held on the tree: `_stage_cell` and the `funnel_evaluation` insert take the tuple order
  as it is, 0005 holds both missing-name CHECKs, and `grep "import _"` is empty. The issue fits
  one session, so there was no planning-with-files plan. The approved plan,
  `~/.claude/plans/expressive-bubbling-peacock.md`, is outside the repository; this entry is the
  record.
- **Owner decisions (2026-10-01, one `mattpocock-skills:grilling` round through
  `AskUserQuestion`, each the recommended option):**
  1. Open point 1: `bars_missing`'s position among the stage-5 unknowns stays unpinned. #26's
     own open point 1 (its S6 case) decides it. The pin covers `prior_stage_unknown` and
     `corporate_actions_unknown` before `next_session_unknown` only.
  2. The seams are as the issue directs:
     - the boundaries harness grows T-FLAT, S3-ALL and proxy PW for sector W;
     - U-BOTH sits in a second dict, `EXCLUDED`, merged into the bar lookup;
     - the three stage-5 unknowns run on S5-PIVOT with the session list cut to 200 entries;
     - SYN-B1 retyped goes in the robustness file;
     - the PASS control and the order pin go in `test_daily_funnel.py`.
  3. Scope extension: the SYN-A1 order pin also covers the universe and stage 1. #24 rewrites
     the recording of both stages and lists their order as "must not change", but the issue
     pinned stages 2–5 only.
- **Measured before writing code:**
  - **Hand values, independently.** Two read-only workflows (`wf_7d060df4-e6f`, 15 agents;
    `wf_739975f0-cd7`, 9 agents) re-derived every case from the code's rules and the inputs
    with plain `Decimal`, no `swing` import. A skeptic attacked each derivation, and a critic
    read the plan against the issue. No value of the issue was refuted.
    - Three derivation agents of the first run died on an API safeguard false positive; the
      recheck re-derived those cases.
    - A relaunch with a wrong `scriptPath` was stopped (`wvn4l89cz`) and its results were not
      used.
    - One agent wrote `issue22.txt` into the session scratchpad despite the read-only
      instruction; nothing in the repository changed.
  - **The same values under the project interpreter.** `uv run --frozen --offline python -`
    from stdin, stdlib `decimal` only, Python 3.14.7:
    - U-BOTH: `4.00000000`, `4000000.00000000`, `200.00000000`; the price and dollar-volume
      checks fail, the history check passes.
    - T-FLAT: dollar volume `30000000.00000000`, SMA50 `10.00000000`, leader count 1.
    - Sector W: RS20 `0.016963528413910093299406277` → `0.01696353`, breadth `0.00000000`;
      R60(PW) `0.05267779`.
    - S3-ALL: width `0.1230769230769230769230769231` → `0.12307692`, true range `12.00`, both
      ratios `1.00000000`; pivot `103.50000000`, close `97.50000000`, distance
      `0.05797101449275362318840579710` → `0.05797101`, epsilon `1.20000000`, dollar volume
      `97500000.00000000`.
    - SYN-B1: raw close `4.99000000`.
  - **Engine at HEAD**, an observation and never the source of an expected value: every case's
    outcome and values equal the issue's.
    - The grown module snapshot changes no base evaluation and no sector; the watchlist stays
      S5-PIVOT alone.
    - SYN-B1 retyped changes exactly one field of the canonical document,
      `/evaluations[13]/reason_code`.
    - The fixture snapshot has 60 evaluations: 32 PASS, 27 FAIL, 1 UNKNOWN (SYN-A8's universe).
  - **Facts the issue does not state, which the tests assert:**
    - S3-ALL's stage 1–4 outcomes: stages 1 and 2 are UNKNOWN `sector_membership_unknown`,
      stage 3 is FAIL `base_too_wide`, and stage 4 is UNKNOWN
      `accumulation_no_directional_volume` (the 21 direction closes of index 179..199 are all
      97.50).
    - Its stage-5 `missing` is `()`: a prior FAIL takes the branch that names no
      `prior_stages`, the rule #26 keeps.
  - **Harness safety.** Traced for all 13 existing boundaries tests: none changes outcome, and
    no module imports the boundaries file.
  - **Baseline at `c96a429`:** `make LOAD_ENV=: test` `815 passed, 103 skipped`; collected
    items: boundaries 27, `test_daily_funnel.py` 30, robustness 26.
- **No red phase.** Every case is a pin of current behaviour and was green at HEAD with no
  `src/` change, as the issue says. The red evidence is the mutants below: M1–M4, M6a, M6b and
  M7 survived the four-file mutant run (the three funnel files and `test_replay.py`) before the
  tests existed, and in that run M5 and M8 were killed only by the golden master.
- **Built** (tests and docs only; `git diff --stat -- src/` is empty).
  - Edited lines of `test_daily_funnel_boundaries.py` outside test functions, as the issue's
    In scope allows the harness to grow:
    - a module-docstring paragraph on the #22 pins;
    - the `CorporateActionRevision` import, for a parameter annotation;
    - the constant `PRIOR_STAGES` (stages 1–4);
    - `_pivot_only` takes any number of memberships (`*memberships`); its existing
      one-membership calls are unchanged;
    - `SERIES` gains PW (and the comment "the three proxies" becomes "four"), T-FLAT and
      S3-ALL;
    - `EXCLUDED = {"U-BOTH": …}`;
    - `ETFS` gains PW and `PROXIES` gains `W: PW`;
    - `_bars` reads `(SERIES | EXCLUDED)`;
    - the `snapshot` fixture gains the membership T-FLAT → W and evaluates
      `(*SERIES, *EXCLUDED)`.

    The issue's Out of scope word "fixture" is read as `fixtures/demo/`, which is untouched,
    since its In scope and direction add the membership to the module snapshot.
  - New tests in `test_daily_funnel_boundaries.py`, section "check order inside one stage
    (issue #22)". Each comment names it a pin of ADR "Status precedence" and shows its
    arithmetic:
    - `test_a_price_below_the_minimum_is_reported_before_the_dollar_volume` (U-BOTH);
    - `test_a_close_not_above_sma50_is_reported_before_the_sma_chain` (T-FLAT and sector W);
    - `test_a_too_wide_base_is_reported_before_both_ratio_failures` (S3-ALL, stage 3);
    - `test_a_failed_prior_stage_is_reported_before_the_pivot_distance` (S3-ALL, stage 5, with
      the stage 1–4 outcomes and `missing == ()`);
    - `test_stage_5_reports_prior_and_corporate_action_unknowns_before_the_next_session`, with
      ids `next-session-only`, `no-corporate-action-source` and `no-membership`. It asserts
      the stage 1–4 outcomes, and `missing` as a set.
  - In `test_daily_funnel_robustness.py`, under its own banner "check order in the universe
    (issue #22)": `test_an_excluded_instrument_type_is_reported_before_the_price` (SYN-B1 typed
    as an ETF).
  - In `test_daily_funnel.py`:
    - `test_a_pass_names_nothing_missing_and_an_unknown_names_something`, the code-side control
      of 0005's `funnel_evaluation_pass` and `funnel_evaluation_unknown`. It asserts first that
      all three statuses occur, so neither half is vacuous. Its comment names it a pin of ADR
      "Status precedence" and quotes the two clauses it checks.
    - `test_syn_a1_records_its_values_in_insertion_order`, with ids `universe` and `stage-1` to
      `stage-5`.
  - `tests/reference/README.md`: the `test_daily_funnel.py` paragraph, the robustness paragraph
    and the boundaries line of "Comparison edges" name the new pins.
  - **Count:** 15 new pytest items. Collected: boundaries 27 → 34, `test_daily_funnel.py`
    30 → 37, robustness 26 → 27. These are the pre-refactor controls for #23–#26.
- **Mutants.** A scratchpad import hook (`-p mutant_hook`) loads `swing.calculation.funnel`
  with one string replaced. Module, anchor and replacement are three environment variables,
  and a marker file shows the hook is live. Each run covers the three funnel files plus
  `tests/reference/test_replay.py` (the golden master), never the whole tree. "Swap" means only
  the named pair changes order.

  | Mutant | Before the tests | After |
  |---|---|---|
  | no-op control | SURVIVED, hook live, `136 passed` | SURVIVED, hook live, `151 passed` |
  | known-kill control: raw close `<` to `<=` | KILLED by the `raw-close-5` edge and the universe-member invariant | the same |
  | M1: price over type | SURVIVED | KILLED by `test_an_excluded_instrument_type_is_reported_before_the_price` |
  | M2: dollar volume over price | SURVIVED | KILLED by `test_a_price_below_the_minimum_is_reported_before_the_dollar_volume` |
  | M3: SMA chain over close | SURVIVED | KILLED by `test_a_close_not_above_sma50_is_reported_before_the_sma_chain` |
  | M4: ATR ratio over width | SURVIVED | KILLED by `test_a_too_wide_base_is_reported_before_both_ratio_failures` (the `after` run); in the `final` run after the review also by the prior-stage test, which asserts stage 3's reason |
  | M4b: volume ratio over width (added after the fix-landing check; its "before" ran on `HEAD`'s suite in a worktree) | SURVIVED | KILLED by `test_a_too_wide_base_is_reported_before_both_ratio_failures` and the prior-stage test |
  | M5: pivot distance over a prior FAIL | KILLED, but only by the golden master (SYN-A5's distance 0.03753754 moves the hash) | KILLED by `test_a_failed_prior_stage_is_reported_before_the_pivot_distance` and the golden master |
  | M6a: next session over a prior unknown | SURVIVED | KILLED by `[no-membership]` |
  | M6b: next session over unknown corporate actions | SURVIVED | KILLED by `[no-corporate-action-source]` |
  | M7: `_append` inserts at 0 | SURVIVED | KILLED by all six ids of the order pin |
  | M8: a PASS names a missing feature | KILLED, but only by the golden master | KILLED by the PASS control, the six order ids and the golden master |

  The issue's "not pinned anywhere" therefore holds for every order it lists, the width before
  both ratios included (M4 and M4b), except a failed prior stage before the pivot distance. The
  golden master already detected that one through SYN-A5, without naming it.
- **Review** (`mattpocock-skills:code-review` as workflow `wf_3184997e-52e`: a Standards and
  a Spec reviewer over `git diff HEAD` plus this entry, each finding checked by its own
  verifier; the issue body is the spec). Twelve findings, ten hold:

  | Finding | Axis | Verifier | Action |
  |---|---|---|---|
  | S1 (hard): this entry said the tests assert S3-ALL's stage-4 reason, but only the status was asserted | standards | holds | the prior-stage test asserts the stage 1–4 (status, reason) pairs, all hand-known; this entry names them |
  | F2: the stage-5 unknown cases asserted only the stage 1–4 statuses, so stage 1's `sector_membership_unknown` and the isolation claim stood in comments | spec | holds | the cases assert the stage 1–4 outcomes; the comment says the sessions and bars are the full list's and the outcomes are asserted |
  | S4: the stage 1–4 tuple was spelled twice in the new tests and compared once as a list, once as a tuple | standards | holds | one constant, `PRIOR_STAGES`, and tuples on both sides; the existing pivot-distance test keeps its own spelling unedited |
  | S5: the stage-5 test rewrote `_pivot_only`'s body because the helper took one membership | standards | holds | `_pivot_only(*memberships)`, used by the new test |
  | S7: the quote "a pass misses nothing" sat beside the 0005 CHECK name, but it comes from `migrations/README.md` | standards | holds | the comment names `migrations/README.md` |
  | S3: the order pin's comment gave the record order of the code under test as the source of its expected names | standards | holds (issue sanctions the derivation) | the comment cites the lists of #22's acceptance criteria and of #24's insertion-order list |
  | F1: the acceptance criteria say each test's comment names it a pin; only the section banner did for the five boundaries tests | spec | holds | each of the five comments starts with `A pin of "Status precedence", …` |
  | F3 and S2's README half: the README tied the stored `missing` rows to the value order | spec, standards | holds | the README says the value order holds with `missing` empty and a multi-name `missing` is asserted only as a set |
  | S6: `EXCLUDED` reads like the ETF type exclusion, and `SERIES`/`EXCLUDED` travel together twice | standards | holds, judgement | kept: the issue proposed the name and owner decision 2 took the seam |
  | F4: the prior-stage test pins stage 4 and an empty stage-5 `missing`, beyond the acceptance criteria | spec | holds, harmless | kept: both are hand-known, recorded above, and #26 keeps the rule |
  | S2's test-comment half: "a pin of the value and missing insertion order" with `missing` empty | standards | does not hold | none: the issue prescribes that wording |
  | S8: the docstring paragraph and the section comment repeat "green from the start" | standards | does not hold | none: the docstring qualifies the module's "before the engine ran" claim |

- **Final audit** (workflow `wf_a42f1ef2-60e`, max effort). Three auditors checked:
  - this entry's claims against the raw logs;
  - the issue's acceptance criteria and definition of done;
  - every expected literal of the eight new tests, re-derived by hand: none was wrong and none
    needed the engine.

  Each finding then went to its own verifier, which tried to refute it. Fifteen findings, twelve
  hold:

  | Finding | Auditor | Verifier | Action |
  |---|---|---|---|
  | claims F1, F2 and dod F1: the verification table showed only the run before the review; the runs after it (`check2`, `test2`, `run_mutants.py final`) had no row, and the `make check` row quoted `184 files` where the final tree prints 185 | claims, dod | holds | the first-run rows are labelled "before the review", and the rows after the review, of the killed attempt, of its cleanup and of the final tree follow |
  | claims F3: "the mutants survived before the tests existed" was false for M5 and M8 | claims | holds | reworded under "No red phase" |
  | claims F5: the step-6 `ponytail:` search did not cover this entry | claims | holds | the final row greps the entry too |
  | claims F6 and dod F7: the reading record left out the funnel row's #10 and #5 ADR sections | claims, dod | holds | #10 was read with #3 in step 1 and is named; #5 was read at the audit and is recorded as such |
  | dod F2: the thread-count range left out the final database run (1,598) | dod | holds | the preamble's ranges cover every run, `make` and mutant runs apart |
  | dod F4: the kept review findings S6 and F4 were not under Not done | dod | holds | listed there |
  | dod F5: the PASS control's comment did not name it a pin of "Status precedence" | dod | holds | the comment names the bullet and quotes it |
  | dod F8: the type-before-price pin sat under the robustness file's "missing data never aborts the run" banner | dod | holds | its own banner, "check order in the universe (issue #22)" |
  | literals F1: the docstring said every #22 test puts two or more failing checks on one stock, but the stage-5 cases are unknowns; the banner already said "failing (or unknown)", but neither text fit `next-session-only`, which has one unknown | literals | holds | both say "failing or unknown" and name the one-unknown baseline |
  | claims F4: no log supports the thread-count range | claims | refuted: every count is in the session transcript | none |
  | dod F3: the step-6 search missed the untracked files | dod | refuted: no untracked file existed when it ran | none; the entry is grepped anyway (claims F5) |
  | dod F6: nothing shows that step 3 called `mattpocock-skills:tdd` | dod | refuted: the session transcript holds the call | none |

  The audit edits change comments and the module docstring only. The code ASTs of the three test
  files equal the reviewed copies, so the `final` mutant run still covers them.
- **Fix-landing check** (workflow `wf_55ef9da2-8a5`, max effort). Three checkers looked at:
  - whether each audit fix landed;
  - every claim added after the audit, against the raw logs and the transcript;
  - the whole entry's consistency.

  Each finding went to its own refuting verifier. Fourteen findings, all hold, ten distinct
  fixes:

  | Finding | Checker | Action |
  |---|---|---|
  | landing R1, claims R3: the `make check` and on-entry whitespace rows labelled "final tree" ran before the last rows were written | landing, claims | relabelled; the closing row records both checks run after the entry's last edit |
  | landing R2, claims R2, consistency F2 (part): the `pgrep` row's exit 1 is `grep -v`'s | all three | the row names the pipeline and says what the 1 means |
  | claims R5, consistency F2: several `ps` and count exits and the `$(…)` checks were never captured | claims, consistency | marked `–`, with a legend in the table's preamble |
  | landing R3, claims R6: the preamble tied the thread range to `make` alone, but 1,721 was a mutant run | landing, claims | the preamble gives the `make` and the mutant ranges apart |
  | claims R1: the agent-written file list missed `gdc_unused`, written one level above the scratchpad | claims | listed under Records |
  | claims R4: "survived the suite" overstated a four-file run | claims | reworded under "No red phase" |
  | claims R7, consistency F1: the audit table said the banner read "failing"; it already read "failing (or unknown)" | claims, consistency | the Finding cell corrected |
  | consistency F3: "no text fixes the `missing` order" is contradicted by #24's "must not change" list | consistency | Not done and the stage-5 test's comment say no design or ADR text fixes it, while #24 lists it and checks it by reading |
  | consistency F4: the width before the volume ratio had no mutant | consistency | M4b added: SURVIVED on `HEAD`'s suite in a worktree, KILLED on the final tree |

- **Records.**
  - No ADR section: no decision is taken or changed and no scope enters or leaves Deferred.
    Owner decision 1 leaves the open point open, and decision 3 widens test scope only.
  - `BASELINE_RESULT_HASH`, `canonical-output-v1`, `src/`, the setup file, migrations,
    schemas, `fixtures/demo/` and the 06 work-order row are untouched.
  - Workflow agents wrote files despite their read-only instruction, all into the session
    scratchpad except one: `issue22.txt` in the first run; `i22.txt`, `t.out`, `t.txt` and
    `pytest.out` during the review; `audit_*.txt`, `f1_verify.log`, `f5_*.txt`,
    `f6_issue22.txt` and `verify_f4_*.txt` during the audit; and `gdc_unused` (0 bytes, an audit
    verifier's `git diff --check` redirected to `scratchpad/..`) in the session directory one
    level above the scratchpad. Nothing in the repository changed.
  - The first database run after the review was killed (exit 137) when the session's turn was
    interrupted. Its throwaway databases `swing_test_240685_19` and `swing_test_240685_29`
    survived, because the fixture's `finally` never ran. Both were dropped with the fixture's own
    `DROP DATABASE … WITH (FORCE)`, and the suite was rerun in the background (the table below).

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as
`make -C /home/onur/git/swing-trade UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …`
under `ulimit -u` and `timeout`, as did `python3 run_mutants.py`; the limit was the measured
thread count plus 500 (1,193 to 1,711 threads before a `make` run, 1,191 to 1,721 before a
mutant run).
Database output was read through `grep -iv password`. A `–` in the Exit column marks a status
the session did not capture: a value read through a pipe (`… | tail -1`, or `grep -iv
password` without `${pipestatus[1]}`) or a command substitution (`echo "…: $(…)"`); the
printed value is in the Result cell, and `$?` after a pipeline is its last command's.

| Command | Exit | Result |
|---|---|---|
| `git ls-files '*CLAUDE.md'`; `gh issue view 22 --repo onurqnel/swing-trade`, then `--comments`; `gh issue view` 23, 24, 26 | 0; 0; 0; 0 | seven files; the body; no comment; the three tickets |
| `git status --porcelain`; `git rev-parse HEAD origin/main` | 0; 0 | clean; both `c96a4295a4940f0b838cb70dd76ba10a48367ca1` |
| workflow `wf_7d060df4-e6f` (derive, refute, safety, engine probe); workflow `wf_739975f0-cd7` (recompute, challenge, critic) | completed; completed | 12 of 15 agents returned (3 failed on an API safeguard false positive); 9 of 9; no value refuted |
| `uv run --frozen --offline python -` (the hand probe, stdlib `decimal` only) | 0 | the values under "Measured before writing code" |
| `make … LOAD_ENV=: test` (baseline), `timeout 600` | 0 | `815 passed, 103 skipped in 30.62s` |
| `uv run --frozen --offline pytest --collect-only -q` on the three funnel files (before) | 0; 0; 0 | `27`, `30`, `26 tests collected` |
| `python3 run_mutants.py before` (eleven runs of `uv run … pytest -p mutant_hook` over four files) | 0 | the "Before" column of the mutant table |
| `uv run … pytest` on the 27 existing boundaries tests after the harness growth | 0 | `27 passed in 1.25s` |
| `uv run … pytest -k` on each new test as written | 0 each | `1 passed`; `1 passed`; `2 passed`; `3 passed`; `1 passed`; `7 passed` |
| `uv run … ruff format`; `… ruff check`; `… mypy` on the three test files | 0; 0; 0 | `1 file reformatted, 2 files left unchanged`; `All checks passed!`; `Success: no issues found in 3 source files` |
| `python3 run_mutants.py after` | 0 | the "After" column (M4 by the width test only): the no-op `151 passed` with the hook live, every mutant KILLED by its named test |
| `uv run … pytest --collect-only -q` on the three funnel files (after) | 0; 0; 0 | `34`, `37`, `27 tests collected` |
| before the review: `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `184 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| before the review: `make … LOAD_ENV=: test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `830 passed, 103 skipped in 28.72s` |
| before the review: `docker compose -f compose.yaml -f compose.local.yaml ps -a` | 0 | `db Exited (0) About an hour ago` |
| before the review: `docker compose … up -d --wait --wait-timeout 60 db`; `… ps db` | 0; – | `Healthy`; `Up 5 seconds (healthy)` |
| before the review: `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900` | 0 | `933 passed in 106.88s` |
| before the review: `docker exec swing-trade-db-1 psql -U swing -d swing_trade -Atc` (count of `swing_test_%` databases); `docker compose … stop db`; `… ps -a db` | 0; 0; – | `0`; `Stopped`; `Exited (0)`, the state it was found in |
| before the review: `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 1ms` |
| before the review: `git diff --check` | 0 | no whitespace error |
| before the review: `git diff -- tests/reference/golden_master.py \| wc -l`; `git diff --stat -- src/`; `grep -rn "import _" tests --include='*.py'` | –; –; 1 | `0`; empty; no match |
| before the review: `uv run … python check_test_bodies.py` (every test function at `HEAD`, decorators included, byte-identical in the tree) | 0 | 13, 26 and 21 existing functions, 0 changed; 5, 2 and 1 added |
| before the review: `git status --porcelain` (before this entry) | 0 | the three test files and `tests/reference/README.md` |
| before the review: `git diff HEAD \| grep -c 'ponytail:'` | 1 (count 0) | no marker |
| workflow `wf_3184997e-52e` (`code-review`: Standards and Spec reviewers, a verifier per finding) | completed | twelve findings, ten hold (the review table) |
| after the review: `uv run … ruff format`; `… ruff check`; `… mypy`; `… pytest` on the three test files | 0; 0; 0; 0 | `1 file reformatted, 2 files left unchanged`; `All checks passed!`; `Success: no issues found in 3 source files`; `98 passed in 2.86s` |
| after the last review edit: `uv run … ruff format`; `… ruff check`; `… mypy` on the three test files | 0; 0; 0 | `3 files left unchanged`; `All checks passed!`; `Success: no issues found in 3 source files` |
| after the review: `python3 run_mutants.py final` | 0 | no-op `151 passed` with the hook live; every mutant KILLED as in the "After" column; M4 `2 failed`, by the width test and the prior-stage test |
| after the review: `make … check`, `timeout 900` | 0 | the five check lines; `185 files already formatted` (184 before this entry existed) |
| after the review: `make … LOAD_ENV=: test`, `timeout 600` | 0 | `830 passed, 103 skipped in 31.12s` |
| after the review: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db` | –; 0 | `Exited (0) 15 minutes ago`; `Healthy` |
| after the review: `SWING_REQUIRE_DATABASE=1 make … test` (foreground) | 137 | killed when the session's turn was interrupted; no result line |
| `pgrep -af "pytest\|make -C <repo>" \| grep -v pgrep`; `docker compose … ps -a db`; `psql … -Atc` listing `swing_test_%` | 1 (`grep -v`'s, see Result); –; 0 | nothing printed: `grep -v pgrep` dropped the probe's own shell, the one line `pgrep` matched, so no orphaned process remained (`pgrep`'s own exit was not captured); `Up About a minute (healthy)`; `swing_test_240685_19`, `swing_test_240685_29` |
| `psql … -Atc 'DROP DATABASE "<name>" WITH (FORCE)'` for the two names; the `swing_test_%` count | 0; 0; – | `DROP DATABASE` twice; `0` |
| after the review: `SWING_REQUIRE_DATABASE=1 make … test` in the background, `timeout 900` | 0 | `933 passed in 122.52s` |
| the `swing_test_%` count; `docker compose … stop db`; `… ps -a db` | 0; 0; – | `0`; `Stopped`; `Exited (0)`, the state it was found in |
| after the review: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; the golden-master `wc -l`; `git diff --stat -- src/`; `grep "import _"`; `check_test_bodies.py`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; –; –; 1; 0; – | `Resolved 34 packages in 0.72ms`; no whitespace error; nothing printed (the sides differ); `0`; empty; no match; 0 changed, 5, 2 and 1 added; count 0 |
| workflow `wf_a42f1ef2-60e` (the final audit) | completed | fifteen findings, twelve hold (the audit table) |
| after the audit edits: `ast.dump` of the three test files against copies saved before them (module docstring aside) | 0 | code identical in all three; only the boundaries docstring changed |
| after the audit edits: `uv run … ruff format`; `… ruff check`; `… mypy`; `… pytest` on the three test files | 0; 0; 0; 0 | `3 files left unchanged`; `All checks passed!`; `Success: no issues found in 3 source files`; `98 passed in 1.90s` |
| after the audit fixes: `uv run … pytest --collect-only -q` on the three funnel files | 0; 0; 0 | `34`, `37`, `27 tests collected` |
| after the audit fixes, before the rows from here on were written: `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `185 files already formatted`, mypy `Success: no issues found in 87 source files`, the `Validated …` line, `All matched files use Prettier code style!` |
| after the audit fixes: `make … LOAD_ENV=: test` (the CI form), `timeout 600` | 0 | `830 passed, 103 skipped in 31.98s` |
| after the audit fixes, in the background: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900`; the `swing_test_%` count; `… stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0 | `Exited (0) 23 minutes ago`; `Healthy`; `933 passed in 117.40s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| after the audit fixes: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry (before the rows from the `make check` row on were written); the golden-master `wc -l`; `git diff --stat -- src/`; `grep "import _"`; `check_test_bodies.py`; `git status --porcelain`; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; –; –; 1; 0; 0; – | `Resolved 34 packages in 0.76ms`; no whitespace error; nothing printed (the sides differ); `0`; empty; no match; 0 changed, 5, 2 and 1 added; the three test files, `tests/reference/README.md`, `docs/worklog.md` and this entry; count 0 |
| after the audit fixes: `grep -c 'ponytail:'` on this entry, the only untracked file | 0 | `6`: every line is the entry's own mention of the search or the marker, this row included; no marker |
| workflow `wf_55ef9da2-8a5` (the fix-landing check) | completed | fourteen findings, all hold (the fix-landing table) |
| `git worktree add --detach <scratchpad>/wt-head HEAD` | 0 | `HEAD is now at c96a429 …`; a clean tree without the #22 tests |
| `MUTANT_REPO=<worktree> MUTANT_ONLY=no-op,known-kill,M4b python3 run_mutants.py m4b_head` (`HEAD`'s suite) | 0 | no-op `136 passed` with the hook live; known-kill KILLED; M4b SURVIVED, `136 passed` |
| `MUTANT_ONLY=no-op,known-kill,M4b python3 run_mutants.py m4b_final` (the final tree) | 0 | no-op `151 passed` with the hook live; known-kill KILLED; M4b KILLED, `2 failed`, by the width test and the prior-stage test |
| `git worktree remove --force <worktree>`; `git worktree prune`; `git worktree list` | 0; 0; – | only `/home/onur/git/swing-trade c96a429 [main]` |
| after the last comment edit: `uv run … ruff format`; `… ruff check`; `… mypy`; `… pytest` on the three test files; `ast.dump` against the reviewed copies (module docstring aside) | 0; 0; 0; 0; 0 | `3 files left unchanged`; `All checks passed!`; `Success: no issues found in 3 source files`; `98 passed in 2.99s`; code identical in all three |
| final tree, one background job: `uv run … pytest --collect-only -q` on the three funnel files | 0; 0; 0 | `34`, `37`, `27 tests collected` |
| final tree, the same job: `make … check`, `timeout 900` | 0 | Ruff `All checks passed!`, `185 files already formatted`, mypy `Success: no issues found in 87 source files`, the `Validated …` line, `All matched files use Prettier code style!` |
| final tree, the same job: `make … LOAD_ENV=: test` (the CI form), `timeout 600` | 0 | `830 passed, 103 skipped in 30.42s` |
| final tree, the same job: `docker compose … ps -a db`; `… up -d --wait --wait-timeout 60 db`; `SWING_REQUIRE_DATABASE=1 make … test`, `timeout 900`; the `swing_test_%` count; `… stop db`; `… ps -a db` | 0; 0; 0; 0; 0; 0 | `Exited (0) 32 minutes ago`; `Healthy`; `933 passed in 113.53s`; `0`; `Stopped`; `Exited (0)`, the state it was found in |
| final tree, the same job: `uv --directory <repo> lock --check --offline`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; `git diff -- tests/reference/golden_master.py`; `git diff --stat -- src/`; `grep -rn "import _" tests --include='*.py'`; `check_test_bodies.py`; `git status --porcelain`; `grep -c 'ponytail:'` on `git diff HEAD` | 0; 0; 1; 0; 0; 1; 0; 0; 1 | `Resolved 34 packages in 0.45ms`; no whitespace error; nothing printed (the sides differ); empty (0 lines); empty (0 bytes); no match; 0 changed, 5, 2 and 1 added; the three test files, `tests/reference/README.md`, `docs/worklog.md` and this entry; count `0` |
| after the entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over the six changed files; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 1; 0 | the five check lines with `185 files already formatted`; no whitespace error; nothing printed (the sides differ); no match; `8`, every line the entry's own mention of the search or the marker |
| `git fetch origin`; `git rev-parse HEAD origin/main` (before the commits) | 0; – | both `c96a4295a4940f0b838cb70dd76ba10a48367ca1` |
| (owner's ask) `git commit` ×2: the three test files and the README; this entry and its index row | 0; 0 | `aaf3fae`; `bec07f3` |
| (owner's ask) `git push origin main`; `git rev-parse HEAD origin/main` | 0; – | `c96a429..bec07f3  main -> main`; both `bec07f32d280f84f54bfd3701f6f8368c3f8b02b` |
| `gh run list --branch main`; `gh run watch 36886174835 --exit-status`; `gh run view … --json status,conclusion,headSha`; `gh run view … --log`, the result lines | 0; 0; 0; 0 | run 36886174835 on `bec07f3`; `completed success bec07f32…`; `All checks passed!`, `185 files already formatted`, `Success: no issues found in 87 source files`, the `Validated …` line, Prettier clean, `830 passed, 103 skipped in 51.71s` |
| workflow `wf_57b98b59-b72` (the closing comment checked for accuracy and hygiene before posting) | completed | one defect, found by both verifiers: the draft said all three review passes changed comments and the record only, while the review tightened the tests; corrected before posting |
| grep for `passw`, `secret`, `token`, `api key`, `private`, local paths and the database port over the comment | 1 | no match |
| (owner's ask) `gh issue close 22 --reason completed --comment …`; `gh issue view 22 --json state,stateReason,closedAt,comments` | 0; 0 | `Closed issue onurqnel/swing-trade#22`; `CLOSED COMPLETED 2026-10-01T15:47:00Z`, the comment `issuecomment-5935025755` |
| the M2-07 row of `docs/design/06-mvp-scope.md` set to `closed` (a `python3` edit) | 0 | M2-08 (#23) is the first open row |
| after this record's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; a trailing-space grep over this entry and `docs/design/06-mvp-scope.md`; `grep -c 'ponytail:'` on this entry | 0; 0; 1; 0 | the five check lines with `185 files already formatted`; no whitespace error; no match; `9`, every line the entry's own mention of the search or the marker |

## Not done

- **`bars_missing`'s stage-5 position** stays unpinned by owner decision 1. #26's open point 1
  decides it with its S6 case.
- **The order inside a multi-name `missing` tuple** is asserted as a set, under the boundaries
  file's #20 rule, which issue #22 makes binding. No design or ADR text fixes that order. #24's
  "must not change" list does state it: stage 1 without a sector has
  `sector_relative_strength_{rw}` then `sector_breadth_{bw}`, and stage 5 has `prior_stages`
  first and `split_resolved` before `expires_at`. No test pins it; #24 checks it by reading. The
  six order ids pin `values` order and an empty `missing`.
- **The threshold tuple order**, which the report also renders in tuple order, is not pinned
  here. The issue asks for `values` and `missing` only; #23 pins each rule's threshold list in
  its own reference case.
- **The split check's own `bars_missing` before the missing next session** (#26's S5) and
  **`prior_stage_unknown` before `corporate_actions_unknown`** are outside the issue's three
  cases and stay unpinned.
- **`make web-build`, `make web-test`, `make compose-check`:** not run, because no web or
  Compose file changed.
- **Two review findings kept as they are:**
  - S6, the name `EXCLUDED` (it reads like the ETF type exclusion) and `SERIES`/`EXCLUDED`
    merged in two places: the issue proposed the name and owner decision 2 took the seam.
  - F4, the prior-stage test also pins S3-ALL's stage-4 outcome and an empty stage-5 `missing`,
    beyond the acceptance criteria: both are hand-known, and #26 keeps the rule that a prior
    FAIL names no `prior_stages`.
- **The harness and probe scripts are not versioned.** They sit in the session scratchpad, and
  their output above is the record.
- **Committed, pushed and closed on the owner's ask** ("commit push and close 22",
  2026-10-01): `aaf3fae` (the tests and the README) and `bec07f3` (this entry and its index row)
  were pushed as `c96a429..bec07f3`, CI run 36886174835 green. #22 is closed as completed with a
  summary comment, and the work-order row M2-07 reads closed in the commit that holds these
  lines, whose own push and CI run are not recorded here. The next issue is M2-08 (#23).
- **The built-in `/code-review`** was not run: the work-issue protocol leaves the correctness
  review to the owner, who asked to commit, push and close without it.
- **`ponytail:` markers:** none added.
