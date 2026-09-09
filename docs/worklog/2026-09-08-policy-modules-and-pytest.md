# 2026-09-08: Policy modules and pytest infrastructure

## Work

- Both decisions became code. `src/swing/calculation/numeric.py`:
  `numeric_context()` (prec 28, `ROUND_HALF_EVEN`, five traps),
  `numeric_localcontext()`, `to_policy_decimal()`,
  `quantize_contract_value()`, `canonical_numeric_text()`.
  `src/swing/calculation/timebase.py`: `to_utc_instant()`,
  `to_optional_utc_instant()`, `canonical_instant_text()`,
  `reject_ambiguous_local_time()`. `types.py` did not change.
- Three CPython 3.14.7 behaviours measured before writing code shaped the
  design: `Decimal("NaN").quantize(...)` does not raise under the policy
  context and silently returns `NaN`, so the `is_finite()` rejection is
  explicit; `decimal.InvalidOperation` is an `ArithmeticError`, not a
  `ValueError`, so every `DecimalException` is converted to
  `NumericPolicyError`; `astimezone(UTC)` silently resolves ambiguous or
  non-existent local times with `fold=0`, so the PEP 495 check is a separate
  function.
- Added pytest 8.4.2 to `[dependency-groups] dev`; `uv lock` now resolves 34
  packages. `[tool.pytest.ini_options]` sets `minversion = "8.4"`,
  `testpaths = ["tests"]`, and `--strict-markers --strict-config`.
- Added a `make test` target. It is deliberately not part of `check`: `check`
  is documented as the static gate, and hiding runtime tests inside it would
  lose failure attribution in CI logs. `.github/workflows/ci.yml` got a
  separate `Test` step.
- Added `tests/reference` to `[tool.mypy] files`. With `warn_unused_ignores`
  the two `# type: ignore[arg-type]` lines on `to_policy_decimal(1.5)` and
  `to_policy_decimal(raw.raw_value_text)` are live static assertions; the
  second was added to `tests/typecheck/trust_boundary.py`. The rejection works
  because of the `MarketDecimalText` `NewType`.

## Verification (local UV/NPM overrides, with exit codes)

| Command | Exit | Result |
|---|---|---|
| `make install` | 0 | 5 packages installed including pytest 8.4.2; `npm ci` 36 packages |
| `make check` | 0 | Ruff lint + format, strict mypy `Success` on 21 source files, TOML/schema, web static checks |
| `make test` | 0 | `collected 58 items` → `58 passed in 0.09s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace errors |

- Empty collection was tried once as an acceptance criterion: with the two test
  files temporarily moved, `make test` reported `collected 0 items`,
  `no tests ran`, raw pytest exit 5 and `make` exit 2. The files were restored
  and 58 tests collected again. An empty test tree therefore fails CI.
- The first `make check` failed on two `E501` and one `ruff format` diff; it
  passed after the fix.
- Versions: CPython 3.14.7, uv 0.12.10, pytest 8.4.2, Ruff 0.16.6, mypy 1.20.2,
  local Node.js 20.20.2 (CI uses Node.js 24).

## Not done

Web, Compose, and browser checks were not rerun. No GitHub runner run, commit,
or push. These tests pin the policy contract only; the numeric engine,
ingestion, database, replay, and report behaviour still do not exist.
