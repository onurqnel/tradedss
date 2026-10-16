# 2026-10-16: Issue #44: a fractional split rate becomes its exact ratio

## Work

- **Trigger.** The owner's first real fetch (no Claude Code process running) reached the
  corporate-actions page, so SIP bars were served to the paper-only key (open point 1, history),
  then stopped, exit 1 and nothing written, on a reverse split with a fractional `new_rate` (Q3).
- **Owner decision** ("Kodu düzeltelim", plan approved): a split's two rates become their exact
  ratio in lowest terms; the ratio grammar, the contract and the engine stay as they are.
- **Measured first** (3.14.8): `Fraction(Decimal(...))` is exact (1.96875 / 2 is 63/64, 2.5 /
  1.5 is 5/3, 3.0 / 1.0 is 3); `alpaca.document` reads rates as `Decimal` or `int`; `_RATIO_TEXT`
  takes a five-digit `new:old`. The split check `|raw × old − adj × new| ≤ quantum × new`,
  divided by `new`, does not depend on the ratio's scale.
- **Tests.** `fractional-rate` became `zero-rate` (a rate must be positive); new
  `test_a_fractional_split_rate_becomes_its_exact_ratio`: a reverse 1.96875 for 2 is `63:64`, a
  forward 2.5 for 1.5 is `5:3`, by hand, on synthetic symbols (no real symbol or rate). In-memory
  mutants: new and old swapped (killed by three tests), a zero rate allowed (by `zero-rate`).
- **Code.** `ingestion/alpaca.py`: `_whole` replaced by `_ratio` (`fractions.Fraction`, positive
  rates only). `GENERATOR_VERSION` stays `fetch-alpaca-v1`: no v1 dataset was ever written.
- **Records.** 02 "Provider notes" gains the ratio clause and drops "(URLs in the response
  list)" for its cap (now 162 lines, 14,990 characters); `development.md` names each URL.
- **Commit order** (on the owner's yes): the tests alone, red by themselves (root `CLAUDE.md`:
  a changed expectation in its own change), then the code, then these records.

## Verification (with exit codes)

| Command (`make UV=.tools/bootstrap/bin/uv`; `uv` is that binary, `UV_CACHE_DIR=.cache/uv`) | Exit | Result |
|---|---|---|
| `git merge --ff-only origin/main` | 0 | `681a97d..e8c19b7` |
| `uv run … pytest tests/reference/test_alpaca_fetch.py -k …` without the code; the file with it | 1; 0 | 3 failed, 2 passed; 29 passed, 1 skipped |
| control, swapped and zero-allowed mutants on that file | 0; 1; 1 | 29 passed; 3 failed; 1 failed |
| `make … check`; `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `136 files already formatted`, mypy 95 files; `1207 passed, 114 skipped` |
| `uv … lock --check --offline`; `git diff --check`; `--no-index --check` on this entry | 0; 0; 1 | `Resolved 34 packages`; no output; nothing printed |

## Not done

- **The owner's rerun of the fetch**, then `swing demo` (criterion 4), the dividend hand check
  and the licence note; #44 stays open.
- **`SWING_REQUIRE_DATABASE=1 make test`**: the database is stopped and no database code changed.
- **Commits and push**: on the owner's yes.
