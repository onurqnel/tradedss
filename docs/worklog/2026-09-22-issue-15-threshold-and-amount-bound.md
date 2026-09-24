# 2026-09-22: Issue #15: the eight-decimal bound reaches setup thresholds and dividend amounts

## Work

- **Trigger.** `/work-issue 15` in plan mode on `main` at `9a778a2` (clean tree). Read in the
  skill's order: the six directory `CLAUDE.md` files, the issue body (no comments), the ADR
  Deferred list, `decimal-v1`, `utc-v1` and the #12 section, design 02 and 03, the #15 row of
  the design README, `setups/README.md`, the two #14 entries of 2026-09-22. No plan directory:
  the issue fits one session. Ultracode was on: the understand phase ran as a read-only
  workflow (`wf_20b53d90-70c`, four agents, 0 errors: paths, tests, documents, a design
  critic) and the review as a second (below).
- **Measured before writing code** (Python 3.14.7; `uv run --frozen --offline python -` on the
  unchanged tree, exit 0).
  - `_MIN_EXPONENT` is -8, the exponent of `CONTRACT_QUANTUM`. `Decimal("5.000000001")` has
    exponent -9, `"0.123456789"` -9, `"5E-9"` -9, `"5.0E-9"` -10; `"5.00000000"`, `"1E-8"` and
    `"0.00000001"` -8 (accepted); every integer text 0. `Decimal("5.00000000") <
    Decimal("5.000000001")` is `True`, the comparison the issue describes.
  - `quantize_contract_value` renders `5.000000001` as `5.00000000` and `0.123456789` as
    `0.12345679`; it raises `NumericPolicyError` (`InvalidOperation`) for 21 integer digits
    (`123456789012345678901`: 21 + 8 = 29 > 28) and accepts 20 (`12345678901234567890.5` →
    `12345678901234567890.50000000`).
  - The schema's `decimal` pattern refuses `5.000000001`, `0.123456789` and `5E-9` but admits
    `123456789012345678901` (any number of integer digits), so the too-wide half of the bound
    is reachable from a shipped file: on the unchanged tree the 21-digit
    `min_median_dollar_volume` loads (hash `9337aeb2…`) and would fail only when `_threshold`
    quantizes inside `evaluate_daily`, with no field named; `load_setup_file` wraps only
    `ContractError` into `SetupFileError`.
  - Reproduced on the unchanged tree: `setup_definition_from_document` accepts
    `universe.min_raw_close = "5.000000001"` with its hash recomputed (`ee9c7f23…`) and keeps
    the raw value; `make_corporate_action_revision` accepts `amount_text="0.123456789"` and the
    21-digit amount.
  - The eleven decimal texts of `setups/base_reclaim_v1.json` in file order: `5`, `20000000`,
    `0`, `0.55`, `0.20`, `0.12`, `0.75`, `0.8`, `0.55`, `0.1`, `0.03` (at most two decimals,
    eight integer digits); `definition_hash ffaaf7a9…ca61`.
  - The understand workflow's map: exactly two unbounded `Decimal` entry sites in `src/`
    (`setup._decimal`, the amount at `contracts.py:395`); `make_setup_instance` quantizes and
    has no `src` caller; the amount is read nowhere in `src/` after construction (no document,
    hash or table renders it, only the file's `corporate_actions_hash`); no existing test,
    fixture or script passes a value the bound refuses (robustness variants change integer
    windows and `"0"`; the hand dividend is `0.25`, the fixture's `0.50`); no import cycle
    under either placement; `_contract_decimals` had one caller.
- **Decision round (grilling, one `AskUserQuestion`, every answer the recommended option).**
  1. The bound lives in `contracts.py` as the public `require_contract_decimals` (the
     `require_text` family), called from `setup._decimal` and from the amount of
     `make_corporate_action_revision`; not a `numeric.py` helper with two wrappers.
  2. A too-wide threshold is a `ContractError` naming the field (`setup._decimal` wraps the
     helper's `NumericPolicyError`, so `load_setup_file` names the path and the field); the
     amount keeps the bar rule (`NumericPolicyError` propagates; ingestion's `_guard` rewraps
     it per row).
  3. Seams: `test_setup_definition.py` and `test_core_contracts.py` as built below; documents:
     one clause each in `setups/README.md` and `tests/reference/README.md`, the docstrings,
     this entry; no ADR section (the issue expects none; the critic's reading of the extension
     as a changed parameter of the #12 decision was offered as the alternative and not taken).
  4. The database set runs (Compose `db` up, `SWING_REQUIRE_DATABASE=1 make test`, `db` stopped).
- **Built.**
  - [`contracts.py`](../../src/swing/calculation/contracts.py): `_contract_decimals` is the
    public `require_contract_decimals` (five OHLCV call sites renamed, docstring names the three
    sites); the amount of `make_corporate_action_revision` passes through it before the kind
    branch; the `_MIN_EXPONENT` docstring no longer claims "every constructor caller" (it had
    one) and names the three; the constructor docstring says the amount is bounded like OHLCV.
  - [`setup.py`](../../src/swing/calculation/setup.py): `_decimal` calls the helper inside its
    `try`, so the helper's own `ContractError` (nine decimals, field named) passes through and
    the too-wide `NumericPolicyError` becomes `ContractError("<field> must be decimal text
    under decimal-v1: …")` (the message gained "under decimal-v1"; no test or document quoted
    the old text). The bound now runs before the negativity check; no test pins the order.
    Module docstring: the refusal is the schema's `decimal` pattern applied to a document built
    in code, plus a width the schema does not bound.
  - [`infrastructure/setups.py`](../../src/swing/infrastructure/setups.py) and
    [`setups/README.md`](../../setups/README.md): the same sentence in both gains "(at most
    eight decimals, never wider than its 28-digit precision; #15)"; the README's format bullet
    says the schema and, since #15, the builder refuse finer or wider text (both reworded in
    the review, below). The loader file was outside the owner's list; it carries the identical
    sentence.
  - [`tests/reference/README.md`](../../tests/reference/README.md): the #1 contracts bullet and
    the `test_setup_definition.py` bullet gain their "since #15" clauses.
  - Unchanged on purpose: the schema, every threshold, the bar rule, the split ratios, the ADR.
- **Test-first order.** Seams as agreed in the round; red then green on each slice.
  1. `test_setup_definition.py`: `test_every_shipped_threshold_is_within_the_render_bound` (the
     eleven texts as a hand literal, each with at most two decimals and eight integer digits),
     `test_a_threshold_the_document_cannot_render_is_refused` (two rows: `min_raw_close =
     "5.000000001"` → `ContractError` matching `universe\.min_raw_close 5\.000000001 .*eight
     decimals`; `min_median_dollar_volume = "123456789012345678901"` → `ContractError` matching
     `…cannot quantize 123456789012345678901`; the hash recomputed as the robustness tests do,
     so only the bound can refuse) and `test_the_loader_refuses_a_threshold_too_wide_to_render`
     (the 21-digit document written to `tmp_path` and read through `load_setup_file`:
     `SetupFileError` starting with `<path>: universe.min_median_dollar_volume `).
  2. `test_core_contracts.py`: `test_a_dividend_amount_is_bounded_like_ohlcv` with a hand
     `_dividend(amount_text)` (announced 2026-08-21, effective 2026-08-28, known
     2026-08-28T12:00Z): `0.12345678` accepted as `Decimal("0.12345678")` with `str` unchanged;
     `0.123456789` → `ContractError` matching `amount 0.123456789 has more than eight decimals`;
     the 21-digit amount → `NumericPolicyError`.

  Red on the unchanged source: `4 failed, 49 passed` (every failure `DID NOT RAISE`; the hand
  check passes by design). Green: slice 1 (helper public, `setup._decimal`) `19 passed`;
  slice 2 (the amount) `34 passed`. The robustness variants are the existing tests, unchanged.
- **Mutants (test strength, in-memory, both test files).** A pytest plugin in the scratchpad
  re-executes one module with one string replaced before collection and rebinds the names
  dependents imported (`setup_definition_from_document` on the loader,
  `require_contract_decimals` on `setup`, `make_bar_revision` on `conftest`).

  | Mutant | Module: replacement | Exit | Result |
  |---|---|---|---|
  | identity | setup.py: `if parsed < 0:` by itself | 0 | `53 passed` |
  | killed control | setup.py: `if parsed < 0:` → `if parsed < 1:` | 1 | `7 failed, 44 passed, 2 errors` |
  | M1 | setup.py: the `require_contract_decimals` call dropped | 1 | `3 failed, 50 passed` (the two threshold rows, the loader case) |
  | M2 | setup.py: the `NumericPolicyError` wrap dropped (`raise`) | 1 | `3 failed, 50 passed` (the too-wide row, the loader case, the existing `"0.12.0"` rejection) |
  | M3 | contracts.py: the amount call dropped | 1 | `1 failed, 52 passed` (the dividend test) |
  | M4 | contracts.py: the exponent check disabled | 1 | `3 failed, 50 passed` (the nine-decimal threshold row, the bar test, the dividend test) |
  | M5 | contracts.py: the `quantize_contract_value` probe dropped | 1 | `4 failed, 49 passed` (both too-wide threshold cases, the bar test, the dividend test) |
- **Review (step 5).** `mattpocock-skills:code-review` over `git diff HEAD` (seven files, no
  untracked file), run as one workflow under ultracode (`wf_35932f4b-79e`, 62 agents, 0
  errors, 854 tool uses, 17 minutes): the standards and spec axes plus three lenses (test
  strength, documents, invariance of every recorded value), a reproduction skeptic and a
  by-design skeptic per finding, and a completeness critic. Spec: the issue body (no comments,
  read through `gh`; `docs/agents/issue-tracker.md` does not exist, the `/work-issue` skill
  names GitHub through `gh`) and the four decisions. Standards: the root and calculation
  `CLAUDE.md`, `decimal-v1`, `utc-v1`, the #12 section and the skill's Fowler baseline.
  - Standards: no hard violation, six judgement calls. Spec: every in-scope line, acceptance
    criterion and definition-of-done line met in the diff, the two items pending at review
    time (this entry, the database run) done below, three minors. Test strength: nothing
    tautological; every pinned message reproduced by probe; the hand tuple equals an
    independent read of the file. Invariance: the setup hash, the demo fixtures, every
    existing constructor call and the robustness variants unchanged; the old private name
    survives only in a dated record. Critic: no file unread, no requirement unchecked beyond
    this entry's content, which it itemised.
  - Eight findings survived both skeptics, every one a wording fix in a docstring, a comment
    or the setups README, applied: the `_MIN_EXPONENT` and amount docstrings claimed parity
    with the file grammars ("admits what the file grammars refuse", "no finer or wider value
    than the file grammar"), while the grammars also refuse exponent, sign and leading-zero
    text and bound no width; both now say "no finer value than the file grammar(s), nor a
    wider one than decimal-v1 renders". The `setup.py` docstring applies the pattern's
    eight-decimal bound, not the pattern. "never wider than its 28-digit precision"
    (`setups/README.md`, the loader docstring) misstated the width (a 21-digit integer is
    refused, a 20-digit one admitted) and is "renderable at the 28-digit precision", the
    phrase `contracts.py` uses. The README's "the schema and … the builder refuse finer or
    wider text" is now "the schema refuses finer text and … the builder refuses finer or wider
    text". The test comment's "twenty digits" is "20 integer digits". Before the review, the
    lead had already reworded the amount docstring's "admit the same texts" (the grammar
    refuses exponent text the constructor reads).
  - Twenty findings were refuted by at least one skeptic; each is under Not done with its
    reason. Step 4 ran again after the fixes (the rows below the review rows).
  - The width half of the bound reaches the file path, which the issue's context does not
    say: `_PRICE_TEXT` bounds decimals only, so a corporate-actions CSV with a 21-digit amount
    parsed before this change and is now refused as `BarFileError` naming the row (a
    nine-decimal amount was already refused by the grammar). The file is data-only, never
    ingested: a run parses it at evaluation and surfaces the refusal as `CommandError` (demo)
    or `non_reproducible` (replay). The issue's "only the programmatic path is open; latent"
    holds for the decimals half.
- **How the commands ran.** Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`;
  direct `uv` commands as `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv`
  (uv warned that the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it).
  Exit codes were captured by redirecting each command to a scratchpad file (the Bash tool
  is zsh). The database run used `ulimit -u 4000`, `timeout 520` and
  `PYTEST_ADDOPTS="-p no:cacheprovider"`, and its output was read through `grep -iv password`;
  `.env` was sourced only by the `test` recipe and never read. `db` was started with
  `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`
  and stopped afterwards. The mutant plugin and specs stay in the session scratchpad, which is
  wiped between sessions; the table above holds the commands' shape.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| probe of the exponents, the quantize bound, the schema pattern and today's constructors (`uv run --frozen --offline python -`) | 0 | the values under "Measured before writing code" |
| understand workflow `wf_20b53d90-70c` | 0 agent errors | 4 agents, 112 tool uses, 10 minutes |
| red: `pytest -p no:cacheprovider -q tests/reference/test_setup_definition.py tests/reference/test_core_contracts.py` | 1 | `4 failed, 49 passed in 0.43s`, every failure `DID NOT RAISE` |
| slice 1 green: `pytest … test_setup_definition.py` | 0 | `19 passed in 0.28s` |
| slice 2 green: `pytest … test_core_contracts.py` | 0 | `34 passed in 0.06s` |
| `make check` (first run) | 2 | `E501 Line too long (101 > 100)` at `test_setup_definition.py:184` |
| `pytest -p no:cacheprovider -q tests` (no database, before the wrap) | 0 | `726 passed, 102 skipped in 29.39s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.51ms` |
| `git diff --check` | 0 | no whitespace error |
| `ponytail:` grep over `git diff HEAD`; untracked files | 1; 1 | `0`, no match; no untracked file |
| `ruff format` over the five touched Python files | 0 | `5 files left unchanged` |
| `make check` after the wrap | 0 | Ruff `All checks passed!`, `164 files already formatted`, mypy `Success: no issues found in 85 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `git diff --check`; `pytest … test_setup_definition.py` after the wrap | 0; 0 | no whitespace error; `19 passed in 0.15s` |
| mutants: identity; killed control; M1; M2; M3; M4; M5 | 0; 1; 1; 1; 1; 1; 1 | the table above |
| `make check` after the amount docstring reword; `git diff --check` | 0; 0 | the same five lines; no whitespace error |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Started`, `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make test` | 0 | `828 passed in 110.04s (0:01:50)` (823 before #15 plus the five new reference tests) |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| review workflow `wf_35932f4b-79e` | 0 agent errors | 62 agents, 854 tool uses, 17 minutes; 8 surviving findings, 20 refuted |
| after the review fixes: `make check` | 0 | Ruff `All checks passed!`, `164 files already formatted`, mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |
| `uv lock --check --offline`; `git diff --check`; `ponytail:` grep over `git diff HEAD` | 0; 0; 1 | `Resolved 34 packages in 0.40ms`; no whitespace error; `0`, no match |
| `pytest -p no:cacheprovider -q tests/reference/test_setup_definition.py tests/reference/test_core_contracts.py` | 0 | `53 passed in 0.18s` |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db`; `docker compose … ps db --format '{{.Status}}'` | 0; 0 | `Waiting`, `Healthy`; `Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make test` after the review fixes | 0 | `828 passed in 109.54s (0:01:49)` |
| `docker compose … stop db`; `docker compose … ps -a --format '{{.Service}} {{.Status}}'` | 0; 0 | `Stopping`, `Stopped`; `db Exited (0) Less than a second ago` |
| after this entry and its index row: relative-link check over the four changed Markdown files (inline Python); trailing-space grep over them; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 1; 0; 1 | 69 relative links, 0 missing; no match; no whitespace error; exit 1 only because the sides differ, no whitespace line |
| `ponytail:` grep over this entry; the marker form (a hash, a space and the name) | 0; 1 | 4 lines, all this entry's own mentions of the marker name, this row included; no match, 0 markers |
| `make check` after this entry | 0 | Ruff `All checks passed!`, `165 files already formatted` (this entry is the 165th), mypy `Success: no issues found in 85 source files`, the config line, `All matched files use Prettier code style!` |

## Not done

- **Commit, push, CI, closing #15 and work-order row M2-02:** the owner decides, after their
  `/code-review` in another session (#15 is a numeric issue).
- **`make compose-check`, `make web-build`, `make web-test`:** not run; no Compose or web file
  changed (`make check` ran the web static checks).
- **ADR:** no dated section, by owner decision 3 (the issue expects none: the rule exists and
  this issue extends its reach; the critic's reading of the extension as a changed parameter
  of the #12 decision was offered and not taken). The four decisions live in this entry.
- **`docs/agents/issue-tracker.md`** does not exist; the code-review skill would have the owner
  run `/setup-matt-pocock-skills`. Not created: the `/work-issue` skill names GitHub through
  `gh`, which the review used.
- **`ponytail:` markers:** none added.
- **Refuted review findings, kept as they are:**
  - the module-private `_dividend` builder (`test_core_contracts.py`) and
    `_with_universe_threshold` (`test_setup_definition.py`) rather than `conftest` helpers: the
    repo keeps one-file builders (`_split` in `test_reclaim.py`, the robustness tests' inline
    recompute) and each has one file of callers;
  - the caller roster stated in both the `_MIN_EXPONENT` docstring and the helper's: the
    constant's docstring is where #12 recorded the rule;
  - the `_decimal` message changed without being asked ("must be decimal text" → "must be
    decimal text under decimal-v1") and reads oddly for a too-wide value: the text names the
    field and the helper's cause follows; no test or document quoted the old text; a
    `ContractError` naming the field is decision 2;
  - unescaped regex dots and the incidental "has more than" wording pinned by the amount
    regex: the message is this issue's hand specification; an unescaped dot only loosens the
    match;
  - the shipped-threshold test asserts two decimals and eight integer digits, tighter than the
    rule: it pins the shipped texts as hand facts; a future threshold changes the tuple and
    the hash in its own change;
  - two hunks per README where the round said one clause: the second hunk is the format
    bullet's statement of the same rule; the round named the files;
  - the recomputed hash is not load-bearing on the green tree: it made the red meaningful (with
    the original hash, `HEAD` raises the hash mismatch and the regex fails for the wrong
    reason; with it, `DID NOT RAISE`);
  - the loader assertion pins only the path and the field: the builder row pins `cannot
    quantize` for the same document, and mutants M1 and M2 kill it;
  - untested neighbours, all outside the issue's test list (the two constructors, hand
    values): a 21-digit amount through the corporate-actions file parser (recorded under
    Work), a negative nine-decimal threshold now reporting the bound before negativity (the
    negativity check has no test at all, pre-existing), the dividend positivity check
    `amount <= 0` (#3 code, no test), a split handed a nine-decimal amount failing on the
    amount first, and exponent text such as `5E-8` passing the bound unquantized (the #12
    helper's behaviour, no bar test either). A later issue's call.
- **The mutant harness** stays in the session scratchpad, which is wiped between sessions;
  the table above holds the specs' shape and every result.
