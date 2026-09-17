# 2026-09-17: Issue #8: tighter retry and timeout checks, and the database run

## Work

- **Trigger.**
  - The owner asked what was still missing to complete #8. After the answer, they asked for
    the gaps to be fixed before their `/code-review`, which runs in another session.
  - `main` was at `c192ac6`. The #8 work of
    [2026-09-16](2026-09-16-issue-8-browser-scenarios.md) was still uncommitted.
- **Gap audit.** A read-only workflow of seven agents looked at the issue body, both owner
  comments and the uncommitted tree: three auditors (spec coverage, document consistency,
  test strength), one skeptic per auditor, and a completeness critic. Confirmed, besides the
  open closing steps (commit, push, CI, closing #8, row M1-04) and the missing database run
  of `make test`:
  - three ways to pass all 12 tests with broken behaviour (N1–N3 below);
  - the stall timing used the wall clock (`Date.now()`);
  - `docs/development.md` said "no digit in the page", and the ADR that "a fabricated price,
    count or timestamp fails the suite". The check reads only the text under `#root`;
  - `docs/design/06-mvp-scope.md` still cited the removed `No tests found` evidence;
  - the 2026-09-16 entry names a bare `uv` for its direct commands.

  Refuted: a `/code-review` round by the owner as a closing requirement; the rule covers
  numeric issues.
- **Measured before writing code.**
  - A scratch Vite on port 15999 served the transformed `/src/App.tsx`,
    `/src/api/client.ts`, `/src/styles.css` and `/src/main.tsx`. The ten anchors used below
    each occur exactly once in the served text.
  - The harness was rebuilt in the session scratchpad, as decision 2 of the ADR section
    "Browser scenarios" describes:
    - a scratch config that spreads `web/playwright.config.ts`, with `testDir` and
      `outputDir` in the scratchpad and the Vite `webServer` `cwd` set to `web/`;
    - a `package.json` with `"type": "module"` and a `node_modules` symlink to
      `web/node_modules`, so both files resolve the same `@playwright/test`;
    - a wrapper spec that imports the spec under test, serves the mutated module from a root
      `beforeEach` route, and checks in `afterEach` that the mutated module was served.
  - Controls against the unchanged spec: the identity mutant M0 passed 12. MX, a missing
    anchor, failed 12 with `anchor occurs 0 times`. M7 failed 10 and passed 2, as on
    2026-09-16.
  - Against the unchanged spec, N1, N2 and N3 each exited 0 with `12 passed`: the gaps were
    real.
  - Node v20.20.2 and Playwright 1.63.0, as on 2026-09-16.
- **Built.** [`web/tests/health.spec.ts`](../../web/tests/health.spec.ts) still holds six
  scenarios, 12 tests.
  - A new helper, `expectRetryToRecover`:
    1. removes the failing route and holds the retry in a new route handler;
    2. clicks the refresh button and expects "Checking connection" with the button disabled;
    3. releases the handler, which continues the request to the real API;
    4. expects "API connection active" and HTTP 200 on the retried response.

    The overflow and digit checks run after both states. The HTTP 500 and aborted-request
    scenarios use the helper.
  - The stall scenario is now titled "a stalled response times out and a later retry
    recovers". It stamps with `performance.now()` and ends with the same helper. The retry
    starts more than 5 s after the page loaded.

  No application, configuration or dependency file changed.
- **Test-first order.** Two vertical slices:
  1. The held retry. N1 and N2 each failed 4 of 12: both failure scenarios on both projects,
     `Expected: "Checking connection"`. M0 passed. Then `make web-test`: 12 passed.
  2. The retry after the timeout. N3 failed 2 of 12: the stall scenario on both projects.
     Then `make web-test`: 12 passed.
- **Final mutant table against the changed spec**, one sequential Playwright run each. M1–M11
  are the 2026-09-16 mutants, re-created from that entry's table.

  | Mutant | Module: replacement | Exit | Failed / passed | Failure |
  |---|---|---|---|---|
  | M0 | App.tsx: identity | 0 | 0 / 12 | none |
  | MX | App.tsx: an anchor that does not occur | 1 | 12 / 0 | `anchor occurs 0 times` |
  | M1 | client.ts: the `!response.ok` throw removed | 1 | 2 / 10 | HTTP 500: received "API connection active" |
  | M2 | client.ts: `healthSchema.parse(payload)` → `payload` | 1 | 2 / 10 | wrong field type: received "API connection active" |
  | M3 | client.ts: `AbortSignal.timeout(5e3)` → `6e5` | 1 | 2 / 10 | stall: received "Checking connection" |
  | M4 | client.ts: `5e3` → `4e3` | 1 | 2 / 10 | stall: 3 988.6 and 3 999.3 ms, expected > 4 500 |
  | M10 | client.ts: `5e3` → `6e3` | 1 | 2 / 10 | stall: 5 978.7 and 5 986.4 ms, expected < 5 500 |
  | M5 | client.ts: `response.json()` falls back to a valid body | 1 | 2 / 10 | malformed JSON: received "API connection active" |
  | M6 | App.tsx: `value + 1` → `value` (retry does nothing) | 1 | 6 / 6 | the three retries: received "Checking connection" |
  | M7 | App.tsx: `setConnection("unavailable")` → `"connected"` | 1 | 10 / 2 | every failure path: received "API connection active" |
  | M8 | styles.css: `min-width: 280px` → `500px` | 1 | 6 / 6 | every mobile test: overflow 125, expected <= 0 |
  | M9 | App.tsx: "Daily review" → "Daily review 2026-09-16" | 1 | 12 / 0 | every test: `not /\d/` |
  | M11 | App.tsx: "Awaiting calculation" → "Calculated today" | 1 | 2 / 10 | real API: the footer text not visible |
  | N1 | App.tsx: `setConnection("checking")` in the refresh handler → `void 0` | 1 | 6 / 6 | the three retries: received "API connection failed" while held |
  | N2 | App.tsx: `setAttempt((value) => value + 1)` → `setConnection("connected")` (no request) | 1 | 6 / 6 | the three retries: received "API connection active" while held |
  | N3 | client.ts: one `AbortSignal.timeout(5e3)` shared by every attempt (`globalThis.__healthTimeout ??=`) | 1 | 2 / 10 | stall retry: aborted at once, received "API connection failed" |

  M6 now fails 6 tests instead of 4, because the stall scenario also retries.
- **Documents.**
  - The ADR section "Browser scenarios":
    - decision 4 names what the digit check reads;
    - the failure and stall defaults describe the held retry, `performance.now()` and the
      retry after the timeout;
    - the status line links this entry.
  - `docs/development.md` "Browser tests": the same three changes.
  - `docs/design/06-mvp-scope.md`: the stale `No tests found` clause is dropped.
  - The 2026-09-16 entry: its direct `uv` commands ran `<repo>/.tools/bootstrap/bin/uv`, the
    only uv on this host. Whether `UV_CACHE_DIR` was set then is not recorded, so nothing is
    added about it.
- **Database run.**
  - `db` was found stopped. The owner's yes of 2026-09-17 covered the question that listed
    starting `db` for `make test`.
  - `db` was started with `compose.local.yaml`, `make test` ran, and `db` was stopped again.
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`.
  - The direct `uv lock` ran as
    `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv`.
  - Exit codes were captured by redirecting to a file (the Bash tool is zsh).
  - `make test` ran:
    - with `SWING_REQUIRE_DATABASE=1`;
    - under `ulimit -u 1600` and `timeout 570`, with `PYTEST_ADDOPTS="-p no:cacheprovider"`;
    - with its output read only through `grep -iv password`.
  - `.env` was not read; only the `test` recipe sourced it.
  - uv warned that the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it.
  - The mutant runs and `make web-test` never ran at the same time, because they share ports
    18001 and 15173.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| unchanged tree: `make check`; `make web-build`; `make web-test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0; 0 | Ruff, mypy, config, `tsc`, Oxlint and Prettier clean; `✓ built in 214ms`; `12 passed (11.2s)`; `Resolved 34 packages in 6ms`; no whitespace error |
| scratch Vite on 15999; `curl` of the four served modules | 0 | each anchor occurs once |
| harness controls against the unchanged spec: M0; MX; M7 | 0; 1; 1 | `12 passed (12.3s)`; `12 failed`, `anchor occurs 0 times`; `10 failed, 2 passed (43.3s)` |
| N1, N2, N3 against the unchanged spec | 0, 0, 0 | `12 passed` each |
| slice 1 red: N1, N2; control M0 | 1, 1; 0 | `4 failed, 8 passed` each; `12 passed (12.2s)` |
| slice 1 green: `make web-test` | 0 | `12 passed (11.9s)` |
| `web/node_modules/.bin/prettier --check web/tests/health.spec.ts` after slice 2 (from the repository root; corrected on 2026-09-17, see the [review entry](2026-09-17-issue-8-review-and-fixes.md)) | 0 | `All matched files use Prettier code style!` |
| slice 2 red: N3 | 1 | `2 failed, 10 passed (18.5s)` |
| slice 2 green: `make web-test` | 0 | `12 passed (12.1s)` |
| final mutant table (above) | 0 for M0, 1 for the rest | as in the table |
| `docker compose -f compose.yaml -f compose.local.yaml up -d db` | 0 | `Container swing-trade-db-1 Starting`, `Container swing-trade-db-1 Started` |
| a poll of `docker compose ps db --format '{{.Status}}'` until `healthy` (at most 60 s), then `docker compose ps --format '{{.Service}} {{.Status}}' \| grep -iv password` | not captured | `db Up 5 seconds (healthy)` |
| `SWING_REQUIRE_DATABASE=1 make test` | 0 | `821 passed in 109.23s (0:01:49)` |
| `docker compose -f compose.yaml -f compose.local.yaml stop db` | 0 | `Container swing-trade-db-1 Stopping`, `Container swing-trade-db-1 Stopped` |
| `docker compose ps -a --format '{{.Service}} {{.Status}}' \| grep -iv password` | not captured | `db Exited (0) Less than a second ago` |
| `make check` | 0 | Ruff `All checks passed!`, `159 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make web-build` | 0 | `vite v8.2.2`, `✓ 1824 modules transformed.`, `✓ built in 177ms` |
| `make web-test`, run 1; run 2 | 0; 0 | `Running 12 tests using 2 workers`, `12 passed (12.9s)`; `12 passed (11.1s)` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.75ms` |
| `git diff --check` | 0 | no whitespace error |
| `ss -ltn` for 18001 and 15173 after the runs | 0 | no listener |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `160 files already formatted` (this entry is the 160th), mypy `Success: no issues found in 84 source files`, Prettier clean |
| `git diff --check`; `git diff --no-index --check /dev/null` on the spec and both #8 entries; trailing-space grep over the changed and new files | 0; 1, 1, 1; 1 | no whitespace error; exit 1 only because the sides differ; no match |
| `ponytail:` grep over `git diff HEAD`, the spec and both #8 entries | 0 | only the worklog lines that name the grep; no marker in code |
| relative-link check over the seven changed Markdown files (inline Python) | 0 | 126 links, 1 reported missing: the utc-v1 grammar `(Z\|+hh:mm\|-hh:mm)` in the ADR, text rather than a link |

## Not done

- **Commit, push, CI, closing #8 and work-order row M1-04:** the owner decides, after their
  `/code-review` in another session.
- **The mutant harness** stays in the session scratchpad, which is wiped between sessions.
  Decision 2 keeps it out of the repository; this entry holds its table and its layout.
- **`make compose-check`:** not run; no Compose file changed.
- **A browser job in CI:** out of scope; Minimum CI keeps CI at `make check` and `make test`.
- **The digit check** still reads only the text under `#root`, not attributes, input values
  or portals outside `#root`. The documents now say so. Decision 4 has to change anyway when
  real results arrive.
- **`ponytail:` markers:** none added.
