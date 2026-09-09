# 2026-09-08: decimal-v1, utc-v1 decisions and minimum CI

## Work

- `decimal-v1`: 28 significant digits, explicit context/trap list,
  `ROUND_HALF_EVEN`, eight decimal places at the contract boundary, and a
  canonical JSON/hash representation. `utc-v1`: tz-aware required, naive
  rejected, UTC normalisation, fixed microsecond representation, and the DST
  boundary recorded. The runtime implementation and independent reference
  checks are the pre-engine acceptance condition of #1.
- Added `DTZ` to Ruff. Added a single `.github/workflows/ci.yml` that runs the
  locked `make install` and then only `make check` on push/PR. Root rules, the
  development plan, and the system design were aligned with this narrow CI
  scope.

## Verification

- `make install` with the local UV/NPM overrides passed. The first attempt
  could not reach PyPI because of the sandbox DNS restriction; the rerun with
  approved network access succeeded. Lock files did not change.
- `make check` passed: Ruff lint/format, strict mypy on 17 source files,
  TOML/schema, and TypeScript/Oxlint/Prettier. Local Node.js is 20.20.2; CI
  uses Node.js 24.
- Three naive datetime samples fed to Ruff on stdin produced the expected
  `DTZ001`, `DTZ005`, and `DTZ003`; the `datetime.now(UTC)` sample passed.
  These check the linter configuration, not runtime behaviour.
- Prettier accepted `.github/workflows/ci.yml`. `git diff --check` passed.

## Not done

The workflow did not run on a GitHub runner. No commit, push, or issue update.
Implementation of #1 was not started. Build, browser, and Compose checks were
not rerun because web and Compose did not change.
