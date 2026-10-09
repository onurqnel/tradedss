# 2026-10-09: Issue #34: the design-07 EMA, a fixed leader count and the `C > EMA` trend leg

## Work

- **Trigger.** M3-01 (#34), the first open work-order row once #27 closed; worked in prose
  under `/work-issue` from the next-session prompt (plan
  `~/.claude/plans/run-claude-plans-next-session-leader-rec-fizzy-token.md`, approved in plan
  mode). Read first: the three `CLAUDE.md` files the change touches, the issue (no comments),
  `docs/current-decisions.md`, the ADR `decimal-v1` and `utc-v1` sections, the "Daily funnel and
  versioned setups" and "Storage" rows of the per-area table, design 07, the 2026-10-07 ADR
  section, the last two entries. Nothing was edited before the peer session's current-decisions
  change had landed (`8205ad2`, `4130d37`; owner decision 3 below).
- **Owner decisions (2026-10-09, one AskUserQuestion round, the grilling skill loaded; each
  the recommended option).** (1) The issue's open points: keys `count` and `ema_window`, the
  recorded value `ema_<n>` (mirrors `sma_<n>`), a schema `oneOf` of the two leader shapes; the
  reason code `trend_close_not_above_ema` with the sentence "The close is not above its
  exponential moving average."; the count form reports its count as the threshold `max_leaders`
  (unit `count`, the integer as a Decimal as `min_history_sessions` is reported). The names are
  output vocabulary, recorded here; no dated ADR section (the issue's DoD default: the work
  implements the 2026-10-07 "EMA" bullet and the replaced "Leader cut" sentence). (2) The seams:
  `features.exponential_moving_average(closes, length)` beside the SMA with the module constant
  `EMA_WINDOW_FACTOR = 5` (fewer than `5n` closes → None, more → `ValueError`, as
  `accumulation_ratio` treats a malformed window); a second frozen dataclass
  `setup.LeaderCountRule(return_window, count, ema_window)` with `SetupDefinition.leader` a
  union and `LeaderRule` untouched; `funnel.LeaderValues.ema`, the SMA values optional too;
  migration `0008_trend_close_not_above_ema.sql`; E4 and T2 through `evaluate_daily` on a
  300-session hand series under a count-form definition built from the shipped document (the
  nullable-field alternative declined). (3) No #34 edit before the peer session's docs change was
  committed. (4) The #16 re-scope draft first (its own entry).
- **Measured before writing code** (`uv run --frozen --offline python`, exit 0, in plan mode and
  again before the first test): under decimal-v1 `Decimal(5104) / 51` renders
  `100.0784313725490196078431373` and quantizes to `100.07843137`; `Decimal(5096) / 51` renders
  `99.92156862745098039215686275` and quantizes to `99.92156863`; `Decimal("100.009990234375")`
  quantizes to `100.00999023`, while quantizing after each of E2's ten steps ends at
  `100.00999024`; `12 − 1/4096` renders `11.999755859375`; `(49/51)^200` ≈ `3.35e-4`; the hand
  recursion over 300 closes (50 at 200, 250 at 100) would give `100.00453394`, the value a
  window bug would show, against `100.00000000` over the last 250.
- **The change.**
  - `src/swing/calculation/features.py`: `EMA_WINDOW_FACTOR` and `exponential_moving_average`
    (the SMA of the first `n` seeds it, each later close applies
    `E = (2·C + (n−1)·E) / (n+1)` under one `numeric_localcontext`, unquantized); the module
    docstring names the EMA among the definitions no library default replaces.
  - `src/swing/calculation/setup.py`: `LeaderCountRule` with `thresholds()` → `max_leaders`;
    `SetupDefinition.leader: LeaderRule | LeaderCountRule`; `_LEADER_COUNT_KEYS`,
    `_LEADER_FORMS` and `_leader_keys` (a section naming keys of both forms is refused naming
    them; otherwise the count form when `count` or `ema_window` is present, else the share form,
    so `_require_keys` names every missing or unknown field); the fast-before-slow check skips
    the absent SMA pair; `count_rounding` is required by the share form only; the `leader=`
    argument is built per form. A share-form document builds the same canonical dict as before,
    so `definition_hash` `ffaaf7a9…ca61` holds unedited.
  - `schemas/setup.schema.json`: `definition.leader` is a `oneOf` of the six-key share shape and
    the four-key count shape (`count` and `ema_window` as `$defs/window`), each
    `additionalProperties: false`; `$id` unchanged.
  - `src/swing/calculation/funnel.py`: `LeaderValues.ema` (and the two SMA values) default to
    None; `evaluate_leaders` takes `count` from the rule's form and dispatches the trend block on
    it (count form: `close <= ema` → `TREND_CLOSE_NOT_ABOVE_EMA`, an unknown close or EMA →
    `BARS_MISSING`, after the cut and its unknowns); `_evaluate_leaders` computes and records
    `ema_<n>` for the count form and the two `sma_<n>` for the share form, after `close`;
    `_ema(series, length)` reads `window(series, 5 × length)`.
  - `src/swing/calculation/reasons.py` and `src/swing/reporting/templates.py`: the code and its
    sentence. `migrations/0008_trend_close_not_above_ema.sql` (46 lines): the header comment and
    one `ALTER TABLE funnel_evaluation DROP CONSTRAINT …, ADD CONSTRAINT
    funnel_evaluation_reason_code_check CHECK (reason_code IN (…))` with 32 literals in enum
    order, in 0007's shape; `sha256sum` `68dad8cb…b23e`.
  - Tests (20 new items without a database and 21 with it: 864 → 884 passed and 103 → 104
    skipped in the CI form, 967 → 988 with the database): `test_daily_features.py` E1–E3 and the exact-window contract;
    `test_setup_definition.py` the count form built from the shipped document (B) and eight
    refusals (the issue's six and the two text cases the review below added), each refused by the
    schema with one message for the whole section and by the builder by name, plus one
    `isinstance` narrowing for mypy; `test_daily_funnel.py` L1–L4, T1 (three cases) and T2 on values alone under a
    count-form definition, and E4 and T2 through `evaluate_daily` on the 300-session hand series
    (the block comment derives every value); `test_results_persistence.py` `ADDED_BY_0008`, the
    0008 entry, 19 lists in six files, the 0007 database test narrowed to `outcomes[5:7]`, and the
    0008 database test (V: the stage-2 row refused at 0007 naming
    `funnel_evaluation_reason_code_check`, stored after 0008); `test_migrations.py` the 0008 pin;
    `test_cli.py:147` the last applied file. `test_reporting.py`'s existing loop asserts the
    sentence rule for every code.
  - Docs: `setups/README.md` (the two forms, `max_leaders`, the count form's rule, the SMA pair
    as the share form's), `schemas/README.md`, `migrations/README.md` (the 0008 sentence),
    `tests/reference/README.md` (the new cases in four bullets), `docs/current-decisions.md`
    (the two "Pending (M3-01)" lines folded into "Price bases" and "Leader cut", the
    `leader_reclaim` bullet's M3-01 item now "in code since #34", 0008 beside 0007 under
    "Results"; 441 lines, 33,736 characters). The `funnel.py` and `setup.py` docstrings name
    both forms.
- **Red before green, five vertical slices** (each test run
  `uv run --frozen --offline pytest <files> -q -p no:cacheprovider` under `timeout 300` and
  `ulimit -u 2569`): (1) features: `ImportError … EMA_WINDOW_FACTOR` at collection, then
  `14 passed`; (2) the vocabulary expectations: `assert set(expected) <= set(names)` failed on
  the missing 0008 file, then with the code, the sentence and the file `39 passed, 26 skipped`
  over the persistence and reporting files; (3) `test_migrations.py`: "Left contains one more
  item: (8, 'trend_close_not_above_ema', '68dad8cb…')", then with the pin `41 passed, 11
  skipped`; (4) setup: `ImportError … LeaderCountRule`, then with the builder and the schema
  `159 passed` over the setup and funnel files; (5) funnel: `TypeError: LeaderValues.__init__()
  got an unexpected keyword argument 'ema'` (8) and `AttributeError: 'LeaderCountRule' object
  has no attribute 'sma_fast'` (1), then `182 passed` over the funnel, setup and feature files.
  The database half of V (the 0008 test) and `test_cli.py`'s pin were never observed red before
  the code: their first run was the verification set below (Review 2 observed both red against
  HEAD's migrations).
- **Hand values.** E1: seed 11, `E_k = 12 − 2^−k`, `E_12 = 11.999755859375` → `11.99975586`.
  E2: the seed holds through two flat steps, then `100.01 − 0.01/2^10 = 100.009990234375` →
  `100.00999023` (per-step quantizing: `100.00999024`). E3: seed `124.5 = 149 − 24.5`, the lag
  `(n−1)/2` holds at every step, `349 − 24.5 = 324.5`. T1: `(2·102 + 49·100)/51 = 5104/51` →
  `100.07843137` (PASS), `5096/51` → `99.92156863` (FAIL), 250 flat closes → `100.00000000` =
  the close (FAIL, strict). E4: the last 250 closes at 100.00 → `100.00000000`; a window over all
  300 would give `100.00453394`. L1: 0.30, 0.20, 0.10 lead at positions 1–3, 0.05 … −0.10 fail
  `leader_below_cut`, count 3 (v1's share: `ceil(0.20 × 7) = 2`). L2: with 0.20 unknown, 0.30 at
  1 (1 + 1 ≤ 3) and 0.10 at 2 (2 + 1 ≤ 3) lead, 0.05 at 3 is in the band (3 ≤ 3 < 4), 0.00 … −0.10
  at 4–6 fail, the unknown member is `bars_missing` unranked. L3: two members, positions 1 and 2
  ≤ 3. L4: the position-2 member at 98.00 under `99.92156863` fails on the new code and keeps
  position 2; position 4 stays `leader_below_cut`, also with the failing values (the cut first).
- **Review against the issue** (`mattpocock-skills:code-review`, two read-only subagents, the
  issue body as the spec, the root and calculation `CLAUDE.md` and decimal-v1/utc-v1 as the
  standards): Standards: no decimal-v1 or utc-v1 breach; one hard
  item, this entry (then unwritten) holding the decisions and the measurements; one judgement
  call kept (`LeaderValues`' trend values default to None, which fails safe to UNKNOWN
  `bars_missing`, as decision 2 chose). Taken: the builder decided the form three times, so a
  count written as text (reachable only by a document built in code; the schema refuses it)
  was refused as "leader.count_rounding is required"; now `_leader_keys` decides once,
  `count` and `ema_window` are read as integers by name ("leader.count must be an integer …"),
  with a red case per key; `_LEADER_FORMS` is derived from the two key tuples. Spec: no missing
  requirement, every hand value re-derived by the reviewer matched; taken: the four mixed-form
  matches pinned the message's fixed tail (which names every key), now its named fields; the
  share form's "no EMA value" invariant asserted at the cited test; T1's two series through the
  feature too. Two notes: the `docs/current-decisions.md` edits go beyond the issue's four READMEs
  (the plan's own record step, under the view's "Pending" rule), and the `length < 1` guard the
  engine cannot reach is kept (a window of 0 would otherwise raise a trapped `DivisionByZero`,
  not a named error). The suggestions not taken are under Not done.
- **Records.** No ADR section (above). `docs/design/06-mvp-scope.md`'s M3-01 row stays `open`
  until the owner closes #34. This entry and its row.
- **Review 2 (2026-10-09, the owner's review prompt).** Another session ran
  `~/.claude/plans/issue-34-review-prompt.md` on this tree at `4130d37`; the prompt's step-0
  hashes held and held again before every recorded run. It ran the built-in `/code-review max`
  (15 findings) and read it as lead, a read-only plan check against the prompt, and its own
  evidence, one heavy run at a time, HEAD in a detached worktree. All before the fixes:
  - **Dump diff.** Every `evaluate_daily` call of the non-database suite (a walk of every
    snapshot field), the #25 and #26 variants, and a new stage-2 sweep on the first call of each
    of the three funnel files (each instrument's bar dropped per basis at 0, 1, 49, 50, 59, 60,
    61, 199, 200, 249 and 250 sessions back, each proxy, each membership): 57 calls and 1,474
    variants. HEAD (`864 passed, 103 skipped`) and the tree (`884 passed, 104 skipped`, its one
    line from the new E4/T2 test left out) are byte-identical: 1,531 lines, sha256 `1cd5ec90…`.
  - **The count form on the same variants.** Each variant also ran under count forms with the
    share run's count and with 3. Compared with the share run, the cut came out the same: return,
    sector and relative values, `leader_rank`, `leader_count`, the band and `leader_below_cut`
    agreed in all 10,478 comparisons. No invariant broke: no SMA value, `ema_50` recorded or
    named missing, the reason consistent with the recorded close, EMA and cut. Each of the
    17,461 EMA calls read exactly `5n` closes and matched an exact `Fraction` recursion quantized
    once. `trend_close_not_above_ema` was the verdict of 52 member evaluations.
  - **The EMA.** The hand values E1 to E4 and T1 were re-derived. 20,000 random series
    (n = 1, 2, 3, 5, 20, 50) matched the exact recursion. E2 and three random series where a
    per-step quantize differs ran through `evaluate_daily`, each recording the once-quantized
    value (`ema_3` `100.00999023`, not `…24`).
  - **The builder.** For the shipped and a count-form document, its canonical dict equals the raw
    `definition` (hashes `ffaaf7a9…ca61`, `21a9ffe3…3fcc`). Thirty leader sections built in code
    went through the builder, the schema's first error and `load_setup_file`, on the tree and at
    HEAD (D1 and N below).
  - **Migration and database.** 0008's list is 0007's 31 literals plus
    `trend_close_not_above_ema` after `trend_sma50_not_above_sma200`, in `ReasonCode` order.
    `SWING_REQUIRE_DATABASE=1 make test` gave `988 passed`. A count-form demo set made end to end
    in a throwaway database: `swing db upgrade` ended at `0008 trend_close_not_above_ema applied`,
    3 PASS and 6 `leader_below_cut` were stored, the report carries `ema_50` and `max_leaders`,
    and `swing replay` and `swing verify` gave `equal`.
  - **Mutants** (import hook, one string each): 31. The feature, setup and funnel files killed
    22; 9 survived the whole suite, and each failed one hand case written for it. A control
    died every time.
  - **Not run:** a random HEAD-against-tree differential (the share path is textually unchanged
    inside its branches, and the dump and sweeps cover it) and an ADR-only model agent.

  Findings and the owner's choices (one AskUserQuestion round; every recommended option was
  taken, and three options were declined):

  | ID | Finding | Evidence | Action |
  |---|---|---|---|
  | D1 | The `oneOf` makes `load_setup_file` report every leader-section fault as one message for the whole section (`$.definition.leader: {…} is not valid under any of the given schemas`). Nine share-form faults named their field at HEAD (`sma_fast: 0`, a 9-decimal share, `count_rounding: "round"`, an extra key, …). The builder's named refusals are reached only by documents built in code, and by `count: 3.0`, which the schema accepts. | the thirty sections, tree and HEAD | kept (owner); under Not done |
  | T | Nine count-form behaviours had no test: the EMA quantized before the leg; close and EMA read from split-adjusted bars (two mutants); the band reported before an unknown EMA; a band member failing the leg is FAIL; an unknown close is UNKNOWN; a count-form file keeps the ATR order check; the EMA's own context under a hostile caller's; `ema_<n>` follows the window | each mutant passed `884 passed, 104 skipped` and failed only its hand case | six test items and one assert added: `ema-quantizes-onto-the-close` (T1), the unknown close (T2), `test_the_band_and_the_ema_leg_keep_the_status_precedence`, `test_the_count_form_reads_split_adjusted_levels`, `test_the_recorded_ema_name_follows_the_window`, `test_exponential_moving_average_ignores_the_caller_context`, `test_the_count_form_skips_only_the_leader_sma_pair_check`; each former survivor now fails exactly its new test |
  | B | The 0008 database test asserted the open-ended `outcomes[6:]`, so the next migration (#35, #36) breaks it; the 0007 test's second apply ran 0008 too | a no-op 0009 beside the tree's 0008 in the worktree: `1 failed, 1 passed` | both second applies stop at the migration under test (`<= 7`, `<= 8`; the 0007 slice back to `[5:]`): `2 passed` with the 0009 present |
  | K1 | The first red run's exit was recorded as `1`, but it was never captured (`red exit=?`) | the file on HEAD's `src`: exit 2 | the cell now reads `–` |
  | K2 | Not done said `rapor_tr.py` "nothing breaks"; its `--kontrol` asserts its map equals `ReasonCode` | `--kontrol` exit 1, `AssertionError: {'trend_close_not_above_ema'}` | C2 below |
  | K3 | "the six refusals"; there are eight, and the schema names no field for any | the parametrization | text corrected here and in the README |
  | K4 | V's database half and `test_cli.py`'s pin were never observed red before the code | the two tests against HEAD's migrations: `2 failed` | recorded above |
  | K5 | `docs/current-decisions.md` cited "#34", which has no ADR section, for wording the 2026-10-07 section holds, and its Results line named 0008 against the view's ADR-only rule | the view's head and its ADR section | `[10-07][lr]` cited; Results back to HEAD's wording; "since M3-01" |
  | K6 | The #16 records appended a sentence to the dated 2026-10-07 ADR section, which is never edited; `06-mvp-scope.md` still said #16 waits on its re-scope | ADR head, "ADR shape" | the sentence dropped; 06 reworded; the #16 entry says so |
  | N | A count of 10^20 loads and then fails every evaluation unnamed; text windows give `KeyError` (HEAD too); `_window`'s message and the module docstring's list of renamed thresholds; an unreachable raise; link labels from the docs commits | the thirty sections; the review's reads | not taken (owner); under Not done |

  Part C, also chosen: C2 added the plain-Turkish sentence for `trend_close_not_above_ema` to
  the gitignored `artifacts/sunum/rapor_tr.py` (`--kontrol` exit 0, nothing committed). C3
  stops the Compose database after the last database run. C1, the per-area Storage row, was not
  chosen: 0008 has no ADR section. Counts after the fixes: `890 passed, 104 skipped` in the CI
  form, `994 passed` with the database; the dump is unchanged (its three new-test lines left
  out).

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`, and `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv
…` under `timeout` and `ulimit -u 2569` (2,069 threads measured + 500). The Compose database was
started with `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60
db` (exit 0, `Healthy`, port 55432). The tree also held the #16 record files of the same day,
committed separately.

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python <scratch>/probe.py` (the measurements above) | 0 | as listed under "Measured before writing code" |
| the five red runs above | –, 1, 1, 2, 1 | the collection errors and assertion failures quoted above; the first exit was not captured (the command echoed zsh's empty `PIPESTATUS`); Review 2 ran that file on HEAD's `src`: exit 2, the collection error |
| the five green runs above | 0 each | `14 passed`; `39 passed, 26 skipped`; `41 passed, 11 skipped`; `159 passed`; `182 passed` |
| `sha256sum migrations/0008_trend_close_not_above_ema.sql` | 0 | `68dad8cb27ac7110a8bf06daf8f5d9d559020f62446d8c601c5e8c2b98ceb23e` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db` | 0 | `Container swing-trade-db-1 Healthy` |
| `make … check`, `timeout 900`, `ulimit -u 2569`, first run (before the review) | 2 | mypy: the L5 `replace` on the union needed an `isinstance` narrowing and the 0008 row a type annotation (two test lines); then 0 below |
| `make … check` after those fixes; again after the review's edits | 0; 0 | `All checks passed!`, `199 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!` |
| `make … LOAD_ENV=: test` (the CI form; `run_in_background`), `timeout 600` | 0 | `884 passed, 104 skipped in 30.83s` (before the review's edits: `882 passed, 104 skipped`) |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`), `timeout 600` | 0 | `988 passed in 111.82s` (before the review's edits: `986 passed`); no `swing_test_*` database left behind |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.39ms` |
| `git diff --check`; `git diff --no-index --check /dev/null` on `migrations/0008_trend_close_not_above_ema.sql` and on this entry; `git diff HEAD -- src tests schemas migrations \| grep -c 'ponytail:'` | 0; 1; 1; 1 | no whitespace error; nothing printed for either new file (the two sides differ); `0` |
| after this entry's last edit, this row included: `make … check`, `timeout 900`, `ulimit -u 2569`; `git diff --check` | 0; 0 | `All checks passed!`, `200 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

Review 2 ran each heavy command alone, under `timeout` and `ulimit -u` of the measured thread
count (2,100 to 2,157) plus 1,000, not the prompt's plus 500; scratch paths are `<scratch>`, and
`make` still ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`.

| Command | Exit | Result |
|---|---|---|
| the step-0 check (both diff hashes, the three untracked files' hashes, `git status --porcelain`) before each recorded run until the fixes | 0 each | `tree_check OK` |
| `git worktree add --detach <scratch>/wt-head HEAD`; `uv sync --frozen --offline` there | 0; 0 | a worktree of `4130d37` |
| the tree's `test_daily_features.py` on HEAD's `src` (K1) | 2 | `ImportError … EMA_WINDOW_FACTOR` at collection |
| `uv run pytest -q -p dump34 -p no:cacheprovider tests`: HEAD (worktree); the tree with the count-form checks | 0; 0 | `864 passed, 103 skipped`, 1,531 lines; `884 passed, 104 skipped`, 1,532 lines, 0 mismatches, 0 invariant breaks, 0 raises |
| `compare_dumps.py`; `cmp` of HEAD's dump and the tree's without the new test | 0; 0 | byte-identical, sha256 `1cd5ec90…` |
| `run_mutants34.py` (31 mutants: the feature, setup and funnel test files, then the whole non-database suite for a survivor) | 0 | 22 killed (pytest 1); 9 survived (pytest 0, `884 passed, 104 skipped`); every marker written, no `SyntaxError` |
| the nine survivors and the control on the scratch hand cases | 1 each | each survivor `1 failed, 7 passed`, its own case; the control `2 failed` |
| `uv run python <scratch>/probe34.py` | 0 | 20,000 series, 0 mismatches; four series record the once-quantized `ema_3`; both canonical dicts equal the raw definition |
| `uv run python <scratch>/errpath34.py`: the tree; HEAD | 0; 0 | thirty leader sections each (D1, N) |
| `uv run python <scratch>/migration34.py` | 0 | 0007: 31 literals; 0008: 32, the one added in `ReasonCode` order |
| `SWING_REQUIRE_DATABASE=1 make … test` (`run_in_background`); `swing_test_%` counted before and after | 0; 0; 0 | `988 passed in 128.08s`; `0`; `0` |
| the 0008 test and `test_cli.py`'s pin against HEAD's migrations (worktree copies through `make test` and `PYTEST_ADDOPTS`) | 2 | `2 failed` (K4) |
| a count-form demo set through `make test` and `PYTEST_ADDOPTS` (throwaway database, `swing db upgrade`, `swing demo --setup <scratch>`, the shipped file with its leader section in the count form); `swing replay`; `swing verify` | 0; 0; 0 | `1 passed`: upgrade ends at 0008, 3 PASS and 6 `leader_below_cut` stored; `reproduced`; `equal: canonical-output-v1 eb7eaa9f…` |
| `uv run python artifacts/sunum/rapor_tr.py --kontrol`, before and after C2 | 1; 0 | `AssertionError: {'trend_close_not_above_ema'}`; `kontrol tamam` |
| `make … web-build`; `make … web-test`; `make … compose-check` | 0; 0; 0 | `built in 329ms`; `12 passed (12.3s)`; no output |
| the 0007 and 0008 database tests beside a no-op 0009 in the worktree, before and after B | 2; 0 | `1 failed, 1 passed`; `2 passed` |
| the nine former survivors and the control after the fixes | 0 | each survivor `1 failed, 189 passed`, its new test; the control `4 failed` |
| the dump on the fixed tree; `compare_dumps.py`; `cmp` | 0; 0; 0 | `890 passed, 104 skipped`, 1,534 lines, the three new tests' lines left out; byte-identical, `1cd5ec90…` |
| after the fixes: `make … check`; `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test`; `uv --directory <repo> lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0 | `200 files already formatted`, `Success: no issues found in 87 source files`; `890 passed, 104 skipped in 33.78s`; `994 passed in 119.84s`, `swing_test_%` `0`; `Resolved 34 packages in 0.56ms`; no output |
| after this entry's last edit, this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry, on 0008 and on the #16 entry; `git diff HEAD -- src tests schemas migrations \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1; 1 | `All checks passed!`, `200 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed for the three files (the two sides differ); `0` |

The close-out (part B of the review prompt, on the owner's yes):

| Command | Exit | Result |
|---|---|---|
| `git fetch origin`; `git rev-parse HEAD origin/main`; `git log --oneline origin/main..HEAD`; `gh repo view onurqnel/swing-trade --json visibility` | 0; 0; 0; 0 | both `4130d37` and nothing pending: another session had pushed the docs commits `8205ad2` and `4130d37` at 18:16Z on the owner's ask (CI 37972080291 green), so this push carried three commits, not the prompt's five; `PRIVATE` |
| `git commit -F …` three times | 0; 0; 0 | `f30bf3c` the #16 records (its entry, `docs/worklog.md` as HEAD plus the #16 row, the `06-mvp-scope.md` sentence; the subject names that sentence, since the ADR status line was dropped); `82a96be` the code, contracts, tests and READMEs (17 files); `ac06a01` this entry, its row and `docs/current-decisions.md` |
| `git push origin main` | 0 | `4130d37..ac06a01` |
| `gh run watch 37974112045 --exit-status`; `gh run view 37974112045 --json status,conclusion,headSha` | 0; 0 | `completed`, `success`, `ac06a013…`; its log: `All checks passed!`, `200 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`, `890 passed, 104 skipped in 53.89s` (no database in CI) |
| the closing comment's hygiene grep (`passw`, `secret`, `token`, `api key`, `private`, local paths, the port, `.env`, `scratchpad`, agent ids), after one accuracy reader's ten precision items were taken; `gh issue close 34 --reason completed --comment …`; `gh issue view 34 --json state,stateReason,closedAt,comments` | 1; 0; 0 | nothing found; `CLOSED`, `COMPLETED`, `2026-10-09T18:44:21Z`, `issuecomment-6087113419`, the posted text equal to the checked draft |
| `docs/design/06-mvp-scope.md`: M3-01 `open` → `closed`, its Blocked-by cell `–` | – | the next open row is M3-02 (#35), blocked by #34; 14,549 characters |
| after this entry's last edit, this row included: `make … check`; `git diff --check` | 0; 0 | `All checks passed!`, `200 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output |

## Not done

- **The CI run of the commit recording the close-out** (this entry's last rows and the M3-01
  row): it starts after this edit, so it is reported in the session's report, not here.
- **D1, the schema's message for a leader section:** kept, as the owner decided (`oneOf`).
  Through `load_setup_file` every leader-section fault the schema catches, a share-form one
  included, is reported for the whole section, not by field; only `count: 3.0` and the SMA
  pair's fast-before-slow rule still reach the builder's named message. An `if`/`then`/`else` keyed on `count` or `ema_window`
  would accept and refuse the same sections and name the field; not taken on 2026-10-09.
- **A count of 10^20 or more** passes the schema and the builder, then fails every evaluation
  with `NumericPolicyError` naming no field (`thresholds()` quantizes it): the class of #23's
  open CR6 (`universe.min_history_sessions`), for an issue with it.
- **Pre-existing, HEAD too:** a window other than `count` and `ema_window` written as text, or a
  decimal threshold written as a whole JSON number, in a document built in code ends in
  `KeyError` rather than a `ContractError` naming the field; the schema refuses both in a file.
- **Wording not changed (owner):** `_window`'s "(thresholds are decimal text, never a JSON
  number)" in the message for a text `count` or `ema_window` and for `count: 3.0`; the `setup.py`
  module docstring's list of renamed thresholds, which leaves out the `leader.count` →
  `max_leaders` its next sentence names. The share form's `rounding is None` raise, which no
  input reaches, stays as before #34.
- **Outside #34:** `docs/worklog.md`'s head and several links labelled "ADR" open
  `docs/current-decisions.md` since the docs commits `8205ad2` and `4130d37`; not changed.
- **`docs/design/README.md`'s Storage row** still names 0007 beside the #19 record; 0008 has no
  ADR section, so `migrations/README.md` is its record (C1 not chosen).
- **`artifacts/sunum/rapor_tr.py`** (gitignored): the reason's sentence is in (C2); labels for the
  value `ema_50` and the threshold `max_leaders` are not, so a count-form page would show the
  close beside the reason, not the EMA.
- **Review 2's plan items not run:** a random HEAD-against-tree differential and an ADR-only
  model agent (reasons in Review 2).
- **`ponytail:` markers:** none added (`git diff HEAD -- src tests schemas migrations` holds none).
- **Review suggestions not taken (judgement calls):** a per-form helper replacing the four
  `isinstance(rule, LeaderCountRule)` checks in `funnel.py`, renaming `LeaderRule` to
  `LeaderShareRule`, one `conftest.py` helper for the count-form document the two test files
  each build, and a `{file: added codes}` map in `test_results_persistence.py`. The first adds an
  abstraction for two call sites, the second touches the owner's "`LeaderRule` untouched"
  decision, the third shares six lines, the fourth is a test refactor outside the issue.
- **`docs/agents/issue-tracker.md`**, which the code-review skill looks for, does not exist; the
  tracker is GitHub through `gh`, as `/work-issue` says (unchanged practice).
