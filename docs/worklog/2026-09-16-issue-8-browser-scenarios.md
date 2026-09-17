# 2026-09-16: Issue #8: the Playwright browser scenarios under `web/tests/`

## Work

- **Trigger and reading.**
  - Issue #8 (M1-04) was worked as `/work-issue 8` in plan mode. `main` was at `c192ac6`,
    equal to `origin/main`, with a clean tree.
  - Read, in the protocol's order:
    - the root and `web/` `CLAUDE.md`;
    - the issue body and both owner comments; the 2026-09-14 current-scope comment holds where
      it and the body differ;
    - the ADR Deferred list, decimal-v1, utc-v1, "Presentation skeleton" and "Minimum CI";
    - `web/playwright.config.ts`, `web/src/`, `src/swing/api/`;
    - the last two worklog entries.
  - One session, so no planning-with-files plan was started. The approved plan is
    `~/.claude/plans/8-temporal-peacock.md`, outside the repo; this entry is the record.
- **Owner decisions (2026-09-16, one grilling round; each the recommended option).** They are
  recorded in the ADR section "Browser scenarios (2026-09-16, issue #8)":
  1. no horizontal overflow as `scrollWidth <= clientWidth` in every scenario on both projects;
  2. red evidence from in-browser mutants, with no repository file edited;
  3. the happy path also asserts the real `/api/health` response;
  4. no digit in `#root` in any state.
- **Measured before writing code.**
  - Ports 18001 and 15173 were free.
  - `.venv/bin/python` imports `swing.api.app` with uvicorn 0.52.4 and FastAPI 0.141.1.
  - Versions: `@playwright/test` and `playwright-core` 1.63.0, Chromium 1243 and its headless
    shell in `~/.cache/ms-playwright`, Node v20.20.2, npm 12.0.2.
  - Under the system npm 12 on Node 20, `make web-test` and `make web-build` run. npm warns that
    it does not support Node 20, and no `NPM=` override was needed. The memory had marked this
    pair unconfirmed for these two targets.
  - Baseline red: `make web-test` exited 2 with `Error: No tests found`.
  - Vite's dev server serves the modules transformed, so the mutant anchors were counted in the
    served text, not the source. `AbortSignal.timeout(5_000)` is served as
    `AbortSignal.timeout(5e3)`. Every anchor used occurs exactly once; the base64 sourcemap does
    not repeat it as plain text.
  - The harness works. A scratch config spreads the repo config, with `testDir` and `outputDir`
    in the scratchpad and the Vite `webServer` `cwd` set to `web/`. A scratch spec that imports
    `web/tests/health.spec.ts` applies its root `beforeEach` route to the imported tests.
    - A missing anchor fails with `anchor occurs 0 times`.
    - The identity mutant passes and serves the module once per test.
  - Each page load sends two `/api/health` requests, because of React's development StrictMode.
    - The first request ends `net::ERR_ABORTED` from the component's cleanup; `route.abort()`
      ends the second with `net::ERR_FAILED`.
    - No run logged a page error, and a route handler that never settles leaves no error at
      teardown.
    - M8's overflow was 125 px, which is 500 − 375: `clientWidth` is 375 in the headless mobile
      project.
  - During the review, three probe runs, desktop only:
    - `page.clock.install()` plus `runFor(6_000)` does fire `AbortSignal.timeout`.
    - A stalled routed request emits `requestfailed` 4 978–4 985 ms after its route handler ran.
      The label was seen 5 355–5 362 ms after the handler, and 5 689–5 749 ms after `goto`
      started.
- **Built.** [`web/tests/health.spec.ts`](../../web/tests/health.spec.ts) holds six scenarios on
  the `desktop` and `mobile` projects, 12 tests:
  - the real API: HTTP 200 and exactly `status=ok`, `scope=api`, `mode=scaffold`; "API
    connection active"; the eight static no-data strings;
  - an HTTP 500 carrying a valid health body, and an aborted request: "API connection failed",
    then `unroute` and the refresh button give "API connection active";
  - malformed JSON and a wrong field type (`mode: 1`): "API connection failed";
  - a response that never arrives: "Checking connection" with the refresh button disabled, then
    "API connection failed"; the request is cancelled more than 4 500 ms and less than 5 500 ms
    after its route handler ran;
  - after every state, the overflow check and no digit in `#root`.

  No application, configuration or dependency file changed; `web/package-lock.json` is
  untouched.
- **Test-first order.** Four vertical slices:
  1. the real API;
  2. failure and retry;
  3. invalid responses;
  4. the stall.

  For each slice, the mutants aimed at it failed first (red), then `make web-test` passed
  (green): 2, 6, 10 and 12 tests. M9 first replaced "Not yet available". That failed the
  visible-text assertion before the digit check ran, so M9 was moved to the text "Daily review",
  which no scenario asserts.
- **Review** (`mattpocock-skills:code-review`: two read-only sub-agents; spec: the issue and
  its comments; standards: the root and `web/` `CLAUDE.md`). Hard violations: none. Acted on:
  - Both reviewers noted that the happy path left out the footer's "Awaiting calculation".
    Added, with mutant M11.
  - The spec reviewer found the planned timeout bound loose: at least 5 000 ms from the start
    of `goto` counts the page load and the expect polling, so a 4-second timeout would likely
    pass. The first run's M4 used 1 s and could not show this.
    - The probes above chose the event-based window, measured on the last routed request.
    - Mutants M4 (4 s) and M10 (6 s) prove the window.
    - The Playwright clock was not used: under a fake clock, a "still checking" assertion needs
      a settle wait, and time keeps flowing after `install()`.
  - The standards reviewer's naming smells: `response` held a promise and was awaited twice
    (now `responsePromise`); `health` became `healthBody`.
  - The invalid-response title dropped "not rendered", because for malformed JSON that part
    can never fail.
- **Mutant runs on the final spec** (the scratch harness,
  `node_modules/.bin/playwright test --config <scratchpad>/mutants/mutants.config.ts`, one run at
  a time, never beside `make web-test`):

  | Mutant | Module: replacement | Exit | Failed / passed | Failure |
  |---|---|---|---|---|
  | M0 | client.ts: identity | 0 | 0 / 12 | none |
  | M1 | client.ts: the `!response.ok` throw removed | 1 | 2 / 10 | HTTP 500 on both projects: received "API connection active" |
  | M2 | client.ts: `healthSchema.parse(payload)` → `payload` | 1 | 2 / 10 | wrong field type: received "API connection active" |
  | M3 | client.ts: `AbortSignal.timeout(5e3)` → `6e5` | 1 | 2 / 10 | stall: received "Checking connection" after 10 s |
  | M4 | client.ts: `5e3` → `4e3` | 1 | 2 / 10 | stall: 3 981 and 3 984 ms, expected > 4 500 |
  | M10 | client.ts: `5e3` → `6e3` | 1 | 2 / 10 | stall: 5 985 and 6 000 ms, expected < 5 500 |
  | M5 | client.ts: `response.json()` falls back to a valid body | 1 | 2 / 10 | malformed JSON: received "API connection active" |
  | M6 | App.tsx: `value + 1` → `value` (retry does nothing) | 1 | 4 / 8 | both retries: received "Checking connection" |
  | M7 | App.tsx: `setConnection("unavailable")` → `"connected"` | 1 | 10 / 2 | every failure path: received "API connection active" |
  | M8 | styles.css: `min-width: 280px` → `500px` | 1 | 6 / 6 | every mobile test, no desktop test: overflow 125, expected <= 0 |
  | M9 | App.tsx: "Daily review" → "Daily review 2026-09-16" | 1 | 12 / 0 | every test: `not /\d/` |
  | M11 | App.tsx: "Awaiting calculation" → "Calculated today" | 1 | 2 / 10 | real API: the footer text not visible |

- **Documents.**
  - `docs/development.md` "Browser tests" describes the suite, how to run it and how to read
    a pass.
  - `docs/design/06-mvp-scope.md`: every path to be created exists.
  - `tests/reference/README.md` names the spec.
  - The ADR: the Playwright row, and the dated section with the four decisions and the defaults.
  - README unchanged, as the 2026-09-14 comment says: its "Not built yet" line points at the
    work order.
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`. `uv` is not on
    this host's PATH, so the direct `uv` commands in the table ran
    `<repo>/.tools/bootstrap/bin/uv`.
  - Exit codes were captured by redirecting to a file (the Bash tool is zsh).
  - `make test` and pytest ran under `ulimit -u 1600` and `timeout 570`, with
    `PYTEST_ADDOPTS="-p no:cacheprovider"`. Their output went through `grep -iv password`.
  - `.env` was not read; only the `test` recipe sourced it.
  - uv warned that the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it.
  - One `pkill -f 'vite --port 15999'` ended its own shell (exit 144), because the pattern
    matched the shell's command line. A second check showed Vite gone and the port free.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --porcelain`; `git rev-parse HEAD origin/main` | 0; 0 | clean; both `c192ac6190f2912e5237bf0834a4704b7b7e7564` |
| `ss -ltn '( sport = :18001 or sport = :15173 )'` | 0 | no listener |
| `.venv/bin/python -c 'import uvicorn, fastapi, swing.api.app'` | 0 | `0.52.4 0.141.1` |
| `make web-test` before `web/tests/` existed | 2 | uvicorn started on 18001, then `Error: No tests found` |
| `make web-build` (baseline, npm 12 on Node 20) | 0 | `vite v8.2.2`, `✓ built in 293ms` |
| scratch Vite on 15999; `curl` of `/src/api/client.ts`, `/src/App.tsx`, `/src/styles.css` | 0 | anchors counted once each; `AbortSignal.timeout(5e3)` |
| harness probe MX (missing anchor); M0 (identity, one test) | 1; 0 | `mutant MX: anchor occurs 0 times in /src/App.tsx`, 2 failed; 2 passed, one mutated serve per test |
| slice greens: `make web-test` after slices 1, 2, 3, 4 | 0, 0, 0, 0 | `2 passed (2.6s)`, `6 passed (4.0s)`, `10 passed (5.1s)`, `12 passed (10.9s)` |
| first-round mutants (M1, M2, M3, M5, M6, M7, M8, M9; M4 at 1 s) | 1 each | each failed its slice's target tests; M0 12 passed |
| first verification: `make check`; `make web-build`; `make web-test` | 0; 0; 0 | Ruff, mypy, config, `tsc`, Oxlint and Prettier clean; built; `12 passed (13.0s)` |
| `node_modules/.bin/oxlint --deny-warnings tests`; the same without a path | 0; 0 | no finding |
| three probe runs, `--project desktop` (clock, `requestfailed` timing) | 0, 0, 0 | `runFor(6000)` gives "API connection failed"; `requestfailed` +4 978, +4 985, +4 985 ms |
| final mutant runs M0–M11 (table above) | 0 for M0, 1 for the rest | as in the table |
| `node_modules/.bin/prettier --check tests/health.spec.ts` | 0 | `All matched files use Prettier code style!` |
| `make check` | 0 | Ruff `All checks passed!`, `158 files already formatted`, mypy `Success: no issues found in 84 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make web-build` | 0 | `vite v8.2.2`, `✓ 1824 modules transformed.`, `✓ built in 180ms` |
| `make web-test`, run 1 | 0 | `Running 12 tests using 2 workers`, `12 passed (12.7s)` |
| `make web-test`, run 2 | 0 | `12 passed (10.9s)` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.87ms` |
| `git diff --check`; `git diff --no-index --check /dev/null web/tests/health.spec.ts` | 0; 1 | no whitespace error; exit 1 only because the sides differ |
| `make test` (`db` stopped: `Exited (0) 12 hours ago`) | 2 | `1 failed, 720 passed, 100 errors in 32.15s`; all 101 are `Connection refused` on 127.0.0.1:55432, in the seven PostgreSQL test files |
| `uv run --frozen --offline pytest --tb=short` with `POSTGRES_*` unset (as in CI) | 0 | `719 passed, 102 skipped in 28.00s` |
| `ss -ltn` for 18001 and 15173 after the runs | 0 | no listener |
| `git diff HEAD -- web/package-lock.json`; `ponytail:` grep over `git diff HEAD` and `web/tests` | 0; 1 | empty; no match |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `159 files already formatted` (Ruff 0.16.6's default `include` counts Markdown, so this entry is the 159th), mypy `Success: no issues found in 84 source files`, Prettier clean |
| `git diff --check`; trailing-space grep over the changed and new files | 0; 1 | no whitespace error; no match |
| relative-link check over the six changed Markdown files (inline Python) | 0 | 122 links, 1 reported missing: the utc-v1 grammar `(Z\|+hh:mm\|-hh:mm)` in the ADR, text rather than a link |

## Not done

- **`make test` against the database:** it exited 2. `db` was stopped and was not started,
  because the memory asks for the owner's word before `docker compose up`. No Python changed; the
  CI-equivalent run passed. The full 821-test run waits for the owner's ask.
- **`make compose-check`:** not run; no Compose file changed.
- **A browser job in CI:** out of scope; Minimum CI keeps CI at `make check` and `make test`.
- **The mutant harness** stays in the session scratchpad, which is wiped between sessions.
  Decision 2 keeps it out of the repository; this entry holds its table.
- **Review items not acted on:**
  - The repeated "status label then helper" pair (a Duplicated Code judgement call): about six
    lines saved, not worth a second helper.
  - A made-up row without a digit, such as a ticker, would pass: only digits are guarded, as
    decision 4 chose.
  - The helper after "Checking connection" is not held to that state. It takes milliseconds
    against a 5 s window, and a late run can only fail, not pass wrongly.
  - A negated `toContainText` passes on its first poll: every call runs after the label has
    settled, and the scaffold has no other async render.
- **README:** unchanged, per the 2026-09-14 comment.
- **Work-order row M1-04:** stays `open` until the owner closes #8.
- **Commit, push and closing #8:** not done; the owner decides.
- **`ponytail:` markers:** none added.
