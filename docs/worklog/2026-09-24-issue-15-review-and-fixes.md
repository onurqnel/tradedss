# 2026-09-24: Issue #15: correctness review of the uncommitted tree and the owner's fixes

## Work

- **Trigger.** The owner's correctness review of the uncommitted #15 work before any commit
  (`git diff HEAD` on `main` at `9a778a2`, plus the untracked
  [2026-09-22 entry](2026-09-22-issue-15-threshold-and-amount-bound.md)). The brief is
  `~/.claude/plans/issue-15-review-prompt.md`, outside the repository; this entry is the
  record. The spec is the issue #15 body (no comments) and the four owner decisions of
  2026-09-22, which are fixed. The review ran read-only in plan mode on 2026-09-23; the fixes,
  the database run and this entry are of 2026-09-24.
- **Review, read-only, in plan mode.**
  - The built-in `code-review` skill at `high` over the scope: nine candidates, no correctness
    bug. Seven restated judged items (the two exception classes, the `_decimal` message shape,
    the two one-file builders, the shipped-threshold assertions, the ADR silence, exponent text
    hashing differently); two carried a new angle and were checked below (`-0` past the
    negativity check; no file-format document stating the amount's width bound).
  - A lens workflow (`wf_8d65c509-6a7`, 53 agents, 0 errors, 746 tool uses, 25 minutes): six
    read-only lenses (test strength, boundary semantics, error boundary end to end, documents,
    records, spec and standards on the reworded tree), each reproducing its own findings; a
    reproduction skeptic and a by-design skeptic per finding; a completeness critic. 23
    findings: 9 survived both skeptics (three distinct items), 14 refuted; 143 holds. The lead
    closed the critic's seven items (below) before reporting.
- **Measured before writing code.**
  - `git status` matched the brief's list; HEAD `9a778a2`; Python 3.14.7; 1 253 threads in the
    desktop session, so `ulimit -u 4000`; `db` was `Exited (0)`.
  - The mutant harness of the memory note was rebuilt in the scratchpad, with the rebind done
    generically: every name an already-imported module had bound to an object of the old module
    is re-pointed at the fresh one. Controls before any new mutant: the identity mutant on
    `setup._decimal` exited 0 (`53 passed`); the killed control (`if parsed < 0:` →
    `if parsed < 1:`) exited 1 (`7 failed, 44 passed, 2 errors`), as the 2026-09-22 table
    records.
  - A HEAD copy (`git archive HEAD`) with the two new test files: `4 failed, 49 passed`, every
    failure `DID NOT RAISE` (the entry's red). On HEAD the 21-digit setup file loads (hash
    `9337aeb2…`), the builder accepts `min_raw_close = "5.000000001"` (hash `ee9c7f23…`) and
    `parse_corporate_actions_file` accepts a 21-digit amount.
  - `to_policy_decimal` admits, and the bound passes, `5E-8`, `5e-8`, `+1.5`, `.5`, `5.`, `1_0`,
    `" 1.5 "`, `00.5`, `1E+1` and `-0`, all refused by the schema pattern and by `_PRICE_TEXT`;
    `5E-9` and `5.0E-9` are refused as nine decimals, `1E+21` as too wide.
- **Records: every re-runnable number of the 2026-09-22 entry reproduced.** `53 passed` over the
  two files (`19` and `34` alone); `726 passed, 102 skipped` without a database; `make check`
  with `165 files already formatted` and `85 source files`; `uv lock`; `git diff --check`; 69
  relative links, 0 missing; the mutant table (identity `53`, killed `7 failed, 44 passed, 2
  errors`, M1 `3 failed, 50 passed`, M2 `3 failed, 50 passed` with the `"0.12.0"` rejection,
  M3 `1 failed, 52 passed`, M4 `3 failed, 50 passed`, M5 `4 failed, 49 passed`); the exponents,
  the quantize results and the schema pattern of the "Measured before writing code" bullet;
  HEAD `contracts.py:395` and the five renamed OHLCV sites; the eleven shipped texts; no
  `.amount` reader in `src/` or `scripts/`; `make_setup_instance` quantizes and has test
  callers only. Unverifiable, marked as such: the 2026-09-22 workflow counts (62 agents, 854
  tool uses). Rows 176-178 and 183-185 (`828 passed`) were not re-run at review time and are
  consistent: 726 + 102 = 828 = 823 (#14) + 5 new tests.
- **Test strength: five mutants of the changed modules survive, all judged.** Each is one string
  replaced in one module, over the two changed test files unless marked (four files adds
  `test_daily_funnel.py` and `test_daily_funnel_robustness.py`).

  | Mutant | Module: replacement | Exit | Result |
  |---|---|---|---|
  | MQ (four files) | setup.py: `_decimal` returns `parsed.quantize(Decimal("0.00000001"))` | 0 | `94 passed`: value-equivalent in `src` (0 fields differ by value, 11 by `str`; the hash is over text; `_threshold` quantizes; leader counts and epsilon products equal) |
  | MHQ (four files) | contracts.py: the helper returns `quantize_contract_value(value)` | 1 | `3 failed, 91 passed` (`test_ohlcv_stays_unquantized`, two robustness tests) |
  | MA | contracts.py: the amount stored as `quantize_contract_value(…)` | 0 | `53 passed`: the `0.12345678` pin is a fixed point of quantize; no `.amount` reader in `src` |
  | MN1 / TS6 (four files) | setup.py: the negativity check disabled / moved before the bound | 0 | `94 passed` each; pre-existing #3 code, no test names a negative threshold |
  | MN3 | setup.py: the message reverted to `must be decimal text: ` | 0 | `53 passed`; already judged (no test quotes it) |
  | MCATCH | setup.py: `_decimal` also catches `ContractError` (double prefix) | 0 | `53 passed`; the unanchored regex still matches |
  | TS2 | contracts.py: the amount bound moved inside the dividend branch | 0 | `53 passed`; a split with a nine-decimal amount then reports the split rule first (Not done of the 2026-09-22 entry) |
  | TS7 | contracts.py: `amount <= 0` → `amount < 0` | 0 | `53 passed`; pre-existing #3 code, a CSV amount `0` passes the grammar |
  | TS1 | contracts.py: the helper's `isinstance` guard removed | 0 | `53 passed`; caught by mypy (`Unsupported operand types for <`), unreachable past `to_policy_decimal` |
  | ME9; ME7; MNAME | contracts.py: `_MIN_EXPONENT = -9`; `-7`; the field name dropped from the message | 1; 1; 1 | `3 failed`; `2 failed`; `2 failed` |
  | TS3; TS4 (four files); TS5 | the helper on a quantized amount; `_decimal` quantizing before the helper; the loader wrap dropping the path | 1; 1; 1 | `1 failed`; `3 failed, 91 passed`; `1 failed`, killed only by the new loader test |

- **Boundary semantics: not #15's concern.** Through a setup document built in code and through
  `make_corporate_action_revision`, every form above is accepted and hashed as written:
  `"5E-8"` renders `0.00000005`, `"-0"` passes `parsed < 0`, hashes `-0` and renders
  `0.00000000`. For each the engine's value equals the rendered value, so the #15 defect class
  (a comparison the document did not show) does not arise; the issue's in-scope line names
  the decimals and width bound and its out-of-scope line excludes the schema; text aliasing
  of one value already exists inside the grammar (`0.2` and `0.20` hash differently and render
  alike); the 2026-09-22 entry files exponent text under Not done. Recorded below as a later
  issue's call by owner choice.
- **Error boundary end to end, without a database.** `swing demo --setup` and
  `swing replay --setup` with the 21-digit file (placeholder `POSTGRES_*` values, no `.env`):
  exit 1, one line `swing: <path>: universe.min_median_dollar_volume must be decimal text under
  decimal-v1: decimal-v1 cannot quantize …`, no traceback, no output directory left; the setup
  is read before any connection (`runs.py:211`, the connection at `:257`). A nine-decimal or
  negative file is refused by the schema first, one line naming the JSON path
  (`$.definition.universe.min_raw_close`). Replay without `--setup` names the `setup.json`
  beside the run; the 2026-09-15 artifact set still replays `reproduced`. The corporate-actions
  file is a `DataOnlyFile` ("loaded into no table"): `swing ingest` never opens it, so the
  brief's "one rejected attempt" cannot occur and the check was struck; a run parses it at
  evaluation (`original.py:230`) and a 21-digit amount surfaces as `CommandError` (demo) or
  `non_reproducible` naming `corporate actions: row 3: …` (replay, run by the lens on a scratch
  record; the same record replays `reproduced` on HEAD). `parse_corporate_actions_file` alone:
  `BarFileError: row 3: decimal-v1 cannot quantize …`.
- **Documents.** Every sentence of the two READMEs' hunks, the four docstrings and the test
  comments reads true of the code, except the `_MIN_EXPONENT` universal below. The fixture
  README states the bar grammar with no width clause either, so the amount's undocumented
  width refusal is consistent with #12, not a #15 gap.
- **Findings and the owner's choices (one `AskUserQuestion` round, every answer the recommended
  option).** Three surviving items, two record precisions the skeptics refuted as defects but
  the critic recommended, the unquantized question, the database run and the text forms:
  1. `contracts.py:71` said "so no programmatic constructor admits a finer value than the file
     grammars do"; `make_setup_instance` (`contracts.py:368`) admits `12.000000005` and rounds
     it half-even by design, pinned by `test_core_contracts.py:345-355`. Fixed: "so none of
     these three sites admits a finer value …; a computed setup value (`make_setup_instance`)
     is quantized instead."
  2. Row 187 of the 2026-09-22 entry counted itself: the saved file gives 4 `ponytail:` lines
     and the marker form matched the row's own quotation (exit 0), not `3` and `0 markers`
     with exit 1. Fixed: the row (now line 190) names the marker form in words and records the
     fixed-point counts.
  3. Its lines 69-71 quoted the pre-review wording "never wider than its 28-digit precision"
     and "the schema and, since #15, the builder refuse", which exist nowhere in the tree.
     Fixed: "(both reworded in the review, below)".
  4. Its line 143 said a 21-digit CSV amount "ingested before this change"; the file is never
     ingested. Fixed: "parsed", with the data-only sentence and how a run surfaces it. Its
     untested-neighbour list gained the dividend positivity check `amount <= 0` (#3 code).
  5. The unquantized question: the owner chose two one-line `str` pins, recorded as regression
     pins of decimal-v1's "raw inputs are preserved" (green before and after, not red-green):
     `assert str(setup.leader.share) == "0.20"` in
     [`test_setup_definition.py`](../../tests/reference/test_setup_definition.py) and
     `assert str(_dividend("0.25").amount) == "0.25"` in
     [`test_core_contracts.py`](../../tests/reference/test_core_contracts.py). After them MQ
     is `1 failed, 52 passed` (two files) and `1 failed, 93 passed` (four files), killed by
     `test_thresholds_are_the_design_hypotheses_as_decimals`; MA `1 failed, 52 passed` and
     `1 failed, 93 passed`, killed by `test_a_dividend_amount_is_bounded_like_ohlcv`; identity
     `53 passed` and `94 passed`.
  6. The database set runs after the Python edits; the text forms go under Not done.
- **How the commands ran.** Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`;
  direct `uv` commands as `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv` (uv
  warned that the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it). Exit codes
  were captured by redirecting each command to a scratchpad file (the Bash tool is zsh). The
  database run used `ulimit -u 4000`, `timeout 520` and `PYTEST_ADDOPTS="-p no:cacheprovider"`,
  and its output was read through `grep -iv password`; `.env` was sourced only by the `test`
  recipe and never read. `db` was started with `docker compose -f compose.yaml -f
  compose.local.yaml up -d --wait --wait-timeout 60 db` and stopped afterwards. Mutants ran as
  `MUTANT_SPEC="$(cat <spec>.json)" PYTHONPATH=<scratch>/plug … pytest -p mutant_plugin -p
  no:cacheprovider -q <files>`. Leaving plan mode wiped the scratchpad: the first post-fix batch
  failed on the redirect before any command ran (`no such file or directory`), and was re-run
  after `mkdir -p` with the harness rebuilt; every exit code below is from the re-run. The
  harness, the specs, the HEAD copy and the workflow's scratch files stay in the scratchpad.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --short`; `git rev-parse --short HEAD` | 0; 0 | the brief's file list; `9a778a2` |
| `uv run --frozen --offline python -c` (version); `ps -u onur -L --no-headers \| wc -l` | 0; 0 | Python 3.14.7; 1 253 threads |
| boundary probe (`uv run --frozen --offline python <scratch>/probe_boundary.py`) | 0 | the acceptance list above; `parse_corporate_actions_file` `row 3` for 21 digits and for nine decimals; a 20-digit amount accepted |
| `pytest -p no:cacheprovider -q tests/reference/test_setup_definition.py tests/reference/test_core_contracts.py` (review tree) | 0 | `53 passed in 0.32s`; alone `19 passed`, `34 passed` |
| harness controls: identity; killed | 0; 1 | `53 passed`; `7 failed, 44 passed, 2 errors` |
| M1; M2; M3; M4; M5 | 1; 1; 1; 1; 1 | `3 failed, 50 passed`; `3 failed, 50 passed`; `1 failed, 52 passed`; `3 failed, 50 passed`; `4 failed, 49 passed` |
| MA; MN1; MN3; MCATCH | 0; 0; 0; 0 | `53 passed` each |
| ME9; ME7; MNAME | 1; 1; 1 | `3 failed, 50 passed`; `2 failed, 51 passed`; `2 failed, 51 passed` |
| four files: identity; MQ; MHQ | 0; 0; 1 | `94 passed`; `94 passed`; `3 failed, 91 passed` |
| `pytest -p no:cacheprovider -q tests` (no database, `ulimit -u 4000`, `timeout 520`) | 0 | `726 passed, 102 skipped in 29.54s` |
| `make check` (review tree) | 0 | Ruff `All checks passed!`, `165 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `uv lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 1ms`; no whitespace error |
| `ponytail:` grep over `git diff HEAD`; over the 2026-09-22 entry; its marker form | 1; 0; 0 | no match; 4 lines (170, 181, 187, 202) where row 187 recorded 3; 1 match (row 187 itself) where it recorded 0 |
| relative-link check over the four changed Markdown files (inline Python); trailing-space grep | 0; 1 | 69 relative links, 0 missing; no match |
| HEAD copy (`git archive HEAD` plus the two new test files), `pytest` over the two files | 1 | `4 failed, 49 passed in 0.47s`, four `DID NOT RAISE` |
| HEAD copy probes: `load_setup_file` on the 21-digit file; the builder on `5.000000001`; the parser on the 21-digit amount | 0 | loads, hash `9337aeb2…`; accepted, hash `ee9c7f23…`; `Decimal('123456789012345678901')` |
| `swing demo --manifest fixtures/demo/manifest.json --setup <21-digit file>` with placeholder `POSTGRES_*` | 1 | one line naming the path and `universe.min_median_dollar_volume`; 0 `Traceback`; no output directory |
| `code-review` skill at `high` | n/a | nine candidates, no correctness bug |
| workflow `wf_8d65c509-6a7` | 0 agent errors | 53 agents, 746 tool uses, 24 min 38 s; 9 surviving findings (3 items), 14 refuted, 143 holds |
| lens runs (test strength): TS1; TS2; TS7; TS6 (four files); TS3; TS4 (four files); TS5; TS5 with the loader test deselected | 0; 0; 0; 0; 1; 1; 1; 0 | `53 passed` ×3; `94 passed`; `1 failed, 52 passed`; `3 failed, 91 passed`; `1 failed, 52 passed`; `52 passed, 1 deselected` |
| lens runs (error boundary): `swing demo` wide, nine-decimal, negative, shipped control; `swing replay --setup` wide, nine, negative; replay with the setup beside the run (wide, nine); replay without a run record; replay control on the 2026-09-15 set | 1; 1; 1; 1; 1; 1; 1; 1; 1; 1; 0 | one line each, no traceback; the control reached `database connection failed … port 1`; `reproduced` |
| after the fixes: `pytest … test_setup_definition.py test_core_contracts.py` | 0 | `53 passed in 0.22s` |
| after the fixes: identity; killed; MQ; MA (two files) | 0; 1; 1; 1 | `53 passed`; `7 failed, 44 passed, 2 errors`; `1 failed, 52 passed`; `1 failed, 52 passed` |
| after the fixes: identity; MQ; MA (four files) | 0; 1; 1 | `94 passed`; `1 failed, 93 passed`; `1 failed, 93 passed` |
| after the fixes: `make check` | 0 | Ruff `All checks passed!`, `165 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `uv lock --check --offline`; `git diff --check` | 0; 0 | `Resolved 34 packages in 6ms`; no whitespace error |
| `ponytail:` grep over `git diff HEAD`; over the 2026-09-22 entry; the marker form (a hash, a space and the name) over it | 1; 0; 1 | no match; 4 lines; no match |
| relative-link check over the four changed Markdown files; trailing-space grep | 0; 1 | 69 relative links, 0 missing; no match |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make test` (`ulimit -u 4000`, 1 208 threads, `timeout 520`) | 0 | `828 passed in 112.96s (0:01:52)` |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `166 files already formatted` (this entry is the 166th), mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `git diff --check`; `git diff --no-index --check /dev/null` on each of the two entries | 0; 1; 1 | no whitespace error; exit 1 only because the sides differ, no whitespace line in either |
| relative-link check over the five changed Markdown files (inline Python); trailing-space grep over them; the marker form (a hash, a space and the name) over the two entries; `ponytail:` grep over `git diff HEAD` | 0; 1; 1; 1 | 73 relative links, 0 missing; no match; no match; no match |
| after these rows: `make check`; `git diff --check` | 0; 0 | the same five lines with `166 files already formatted`; no whitespace error |
| on the owner's ask: `git push origin main` | 0 | `9a778a2..24e779d  main -> main` |
| `gh run watch 36051577415 --exit-status` | 0 | `All checks passed!`, `166 files already formatted`, `Success: no issues found in 85 source files`, `726 passed, 102 skipped in 48.75s` |
| `gh issue close 15 --comment …` | 0 | `Closed issue onurqnel/swing-trade#15`; `CLOSED 2026-09-24T19:58:53Z` |
| after the row flip and these rows: `make check`; `git diff --check` | 0; 0 | Ruff `All checks passed!`, `166 files already formatted`, mypy `Success: no issues found in 85 source files`, Prettier clean; no whitespace error |

## Not done

- **`make compose-check`, `make web-build`, `make web-test`:** not run; no Compose or web file
  changed (`make check` ran the web static checks).
- **ADR:** no dated bullet; none of the four decisions changes (a docstring, two test pins and
  four record corrections change no parameter of decision 3).
- **The text forms both grammars refuse** (`5E-8`, `5e-8`, `+1.5`, `.5`, `5.`, `1_0`,
  `" 1.5 "`, `00.5`, `1E+1`, `-0`) pass `to_policy_decimal` and the bound through the builder
  and the constructor, and `-0` passes the negativity check; by the rule under "Boundary
  semantics" this is a later issue's call, chosen by the owner over a draft issue body and over
  refusing them in #15.
- **Pre-existing test gaps, recorded and not fixed:** the threshold negativity check (MN1, TS6),
  the dividend positivity check `amount <= 0` (TS7), the split-order neighbour (TS2), the two
  message pins (MN3, MCATCH), and the replay problem text for a corporate-actions parse failure
  naming no object hash (`original.py:232`, unlike the read and calendar problems). Each is #3
  or #12 code on lines #15 did not change, or already judged.
- **The `swing ingest` rejected-attempt check of the brief:** struck, not skipped; the
  corporate-actions file never reaches ingestion (above).
- **Refuted findings, kept as they are:** the built-in review's seven judged items; the lenses'
  MQ and MA as #15 defects (answered by the owner's pins instead), the "ingested" word as a
  defect (in this repo "ingestion" also names the parser package; corrected as a precision),
  the Built bullets as a record error (two of three skeptic pairs called them honest history;
  the pointer was added by owner choice), and one skeptic's "value, not text" reading of the
  `_MIN_EXPONENT` sentence (five pairs kept it; the sentence was narrowed).
- **The 2026-09-22 workflow counts** (62 agents, 854 tool uses) are unverifiable here and were
  not treated as false.
- **The mutant harness** stays in the session scratchpad, which is wiped between sessions and
  was wiped once inside this one; this entry holds its tables and commands.
- **`ponytail:` markers:** none added.
- **Nothing:** on the owner's ask, the work was committed as `c0327f2` (the bound and its
  tests) and `24e779d` (the records) and pushed as `9a778a2..24e779d`. CI run 36051577415
  finished success: `make check` clean with `166 files already formatted` and mypy `Success:
  no issues found in 85 source files`, and `make test` `726 passed, 102 skipped`, the skips
  being the PostgreSQL tests, since CI has no database service. Issue #15 was closed with a
  summary comment naming the bound, the tests, the review's fixes and the later-issue items,
  and work-order row M2-02 now reads `closed`. This commit records all of them.
