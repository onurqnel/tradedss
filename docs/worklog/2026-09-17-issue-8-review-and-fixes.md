# 2026-09-17: Issue #8: correctness review of the uncommitted tree and the owner's fixes

## Work

- **Trigger.** The owner's correctness review of the uncommitted #8 work before any commit
  (`git diff HEAD` on `main` at `c192ac6`, plus the untracked `web/tests/health.spec.ts`
  and the two #8 entries of
  [2026-09-16](2026-09-16-issue-8-browser-scenarios.md) and
  [2026-09-17](2026-09-17-issue-8-retry-and-timeout-checks.md)). The brief is
  `~/.claude/plans/issue-8-review-prompt.md`, outside the repository; this entry is the
  record. The spec is issue #8 with its two comments, the 2026-09-14 comment holding where
  they differ, and the ADR section "Browser scenarios (2026-09-16, issue #8)", whose four
  owner decisions are fixed.
- **Review, read-only, in plan mode.**
  - The built-in `code-review` skill at `high` over the scope, including the three untracked
    files: no findings. It raised two flake hypotheses without having seen either happen.
  - A lens workflow of five read-only agents plus one skeptic per document or record finding
    (`wf_90c94849-723`, 14 agents, 0 errors): test strength in logic, test strength in
    rendering and layout, flakiness, documents, records.
  - The lead ran every reproduction in sequence, because the mutant harness and `make
    web-test` share ports 18001 and 15173.
- **Measured before writing code.**
  - Ports 18001 and 15173 were free; `git status` matched the brief's list; `HEAD` and
    `origin/main` were both `c192ac6190f2912e5237bf0834a4704b7b7e7564`.
  - The harness of the 2026-09-17 entry was rebuilt in this session's scratchpad, and a
    scratch Vite on port 15999 served `/src/App.tsx`, `/src/api/client.ts`,
    `/src/styles.css` and `/src/main.tsx`. All four are byte-identical, apart from the
    source-map comment, to the copies the previous session measured its table against, so
    that table's anchors still hold. Every anchor used below occurs exactly once in the
    served text.
  - Controls before any new mutant: `M0` (identity) exited 0 with `12 passed`; `M7` exited 1
    with `10 failed, 2 passed`, as both entries record.
- **Test strength: 18 mutants pass all 12 tests.** Each is one string replaced in one served
  module; each survivor also has a liveness probe (below).

  | Mutant | Module: replacement | Exit | Result | What it means |
  |---|---|---|---|---|
  | PF | App.tsx: the empty-state text becomes "Showing cached market data and calculation results." when `connection === "unavailable"` | 0 | 12 passed | a failed state may claim cached data |
  | P1 | App.tsx: `setAttempt((value) => value + 1)` → `setAttempt(() => 1)` | 0 | 12 passed | only the first refresh ever works |
  | R1 | client.ts: `status: z.literal("ok")` → `z.string()` | 0 | 12 passed | `status: "error"` shows "API connection active" |
  | R3 | client.ts: `scope: z.literal("api")` → `z.string()` | 0 | 12 passed | the scope value is unchecked |
  | R4 | client.ts: `mode: z.literal("scaffold")` → `z.string()` | 0 | 12 passed | the mode value is unchecked |
  | R2 | client.ts: `z.strictObject(` → `z.object(` | 0 | 12 passed | unknown keys are accepted |
  | P4 | client.ts: `healthSchema.parse(payload)` → `healthSchema.partial().parse(payload)` | 0 | 12 passed | missing fields are accepted |
  | P5 | client.ts: `if (!response.ok)` → `if (response.status >= 500)` | 0 | 12 passed | 4xx with a valid body shows active |
  | R5 | App.tsx: `disabled: connection === "checking"` → `!== "unavailable"` | 0 | 12 passed | refresh is unusable once connected |
  | R6 | App.tsx: the failure branch reports "connected" from the second attempt on | 0 | 12 passed | a failed retry is never asserted |
  | P6A | App.tsx: `disabled:` → `"aria-disabled":` | 0 | 12 passed | `toBeDisabled()` accepts `aria-disabled` |
  | PV3 | styles.css: `main { opacity: 0 }` inserted | 0 | 12 passed | the whole workspace can be invisible |
  | PV2 | styles.css: `.connection { position: absolute; left: -9999px }` inserted | 0 | 12 passed | the status label can be off-screen |
  | PV4 | styles.css: the mobile empty state collapsed to `height: 0; overflow: hidden` | 0 | 12 passed | mobile content can be clipped away |
  | PV9 | styles.css: `@media (max-width: 600px)` → `300px` | 0 | 12 passed | no mobile rule need apply at 375 px |
  | PSP | App.tsx: the spinner class is set in every state | 0 | 12 passed | a finished check still looks like loading |
  | R9 | App.tsx: `connection connection-${connection}` → `connection connection-connected` | 0 | 12 passed | every state is coloured success-green |
  | R7 | client.ts: `AbortSignal.any([signal, AbortSignal.timeout(5e3)])` → `AbortSignal.timeout(5e3)` | 0 | 12 passed | the component's abort is not forwarded |

  Killed while probing, so the suite's boundary is known:

  | Mutant | Module: replacement | Exit | Result |
  |---|---|---|---|
  | R8 | App.tsx: the `catch` guard `if (!controller.signal.aborted)` removed | 1 | 2 failed, 10 passed (the stall test) |
  | C3 | App.tsx: `disabled: connection === "checking"` → `disabled: false` | 1 | 6 failed, 6 passed |
  | C2 | styles.css: `.connection { visibility: hidden }` inserted | 1 | 12 failed |

  `C2` against `PV2`/`PV3` places the boundary exactly: Playwright's role and visibility
  model sees `display` and `visibility`, not opacity or position.
- **Liveness of the survivors.** A scratch spec asserts each mutant's changed behaviour
  (`status: "error"` shown as active, a refresh disabled while connected, a failed retry
  shown as active, the StrictMode request left uncancelled, the failed state carrying the
  connected class). Under its own mutant each of the eight probes passed; under `M0` all
  eight failed on the behaviour assertion, not on the harness. In a per-mutant run the seven
  skipped probes count as failures, because the harness's `afterEach` still requires a
  served module.
- **Flakiness: nothing reproduced.**
  - The `requestfailed` event does not arrive after the label here. A probe that replaces
    the expect polling with a 1 ms in-page poll found the stamp already updated in 30 runs
    of 30; the event preceded the rendered label by 2.2 to 7.2 ms.
  - The 4.5 to 5.5 s window kept 4 980 to 5 004 ms idle and 4 960 to 5 008 ms with the whole
    run pinned to two CPUs, so at least 460 ms of margin on each side. The real stall test
    passed 16 of 16 pinned to two CPUs and 8 of 8 pinned to one.
  - A cold Vite dependency cache (`vite --force`) produced no optimizer reload: `12 passed`
    twice.
  - The held retry outliving the app's own 5 s timeout is real but needs a roughly twentyfold
    slowdown: with an injected 5.2 s hold the retry is cancelled while paused and the test
    fails on the label assertion, rather than hanging.
  - The overflow check has margin on this host: page overflow is 0 on both projects and
    `.environment` fits its 94 px box under the fallback font (Noto Sans).
  - The port collision on 18001 and 15173 stays the one real failure mode; it is by design
    (`reuseExistingServer: false`) and documented.
- **Fixed, as the owner chose** (test-only; no application file changed).
  - [`web/tests/health.spec.ts`](../../web/tests/health.spec.ts): the eight no-data strings
    moved out of the happy path into the per-state helper, renamed `expectNoDataScreen`, so
    every state the suite waits for asserts them beside the overflow and digit checks.
  - The same spec: the failure tests call `expectRetryToRecover` a second time, from the
    connected state.
  - Red before, green after: `PF`, `P1` and `R5` each exited 0 with `12 passed` against the
    unchanged spec, and exit 1 against the fixed spec (`PF` 10 failed, `P1` and `R5` 4 failed
    each), while `M0` still exits 0. `R6` still passes; it is under Not done.
  - Documents: the ADR section's decision 3, its failure default and its status line, and
    `docs/development.md` "Browser tests", now describe the no-data check in every state and
    the second retry. The count is unchanged: six scenarios, 12 tests.
  - Records, both reproduced first: in the 2026-09-17 entry, the prettier row named
    `node_modules/.bin/prettier --check web/tests/health.spec.ts`, which exits 127 because
    the repository root has no `node_modules`; it now names the form that ran from the root,
    `web/node_modules/.bin/prettier --check web/tests/health.spec.ts`. The two `docker
    compose` rows carried `docker compose ps` output; the `up` and `stop` rows now carry
    their own output and the `ps` calls have their own rows, marked "not captured" because
    their exit codes were not recorded.
- **How the commands ran.**
  - Every `make` ran as `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv`; `uv` is not on
    this host's PATH. The direct `uv lock` ran
    `UV_CACHE_DIR=<repo>/.cache/uv <repo>/.tools/bootstrap/bin/uv`.
  - Exit codes were captured by redirecting to a file (the Bash tool is zsh).
  - Mutant runs used
    `MUTANT=<id> MUT_DIR=<scratchpad>/mut/wrap-now MUT_OUT=<scratchpad>/mut/out/now-<id> timeout 300 web/node_modules/.bin/playwright test --config <scratchpad>/mut/playwright.mutant.config.ts`,
    one at a time, never beside `make web-test`. The load probes prefixed it with
    `taskset -c 0,1` and `taskset -c 0`.
  - `.env` was not read; no database was started.
  - uv warned that the shell's pyenv `VIRTUAL_ENV` does not match `.venv` and ignored it.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --porcelain`; `git rev-parse HEAD origin/main` | 0; 0 | the brief's file list; both `c192ac6190f2912e5237bf0834a4704b7b7e7564` |
| `ss -ltn` for 18001, 15173 before the runs | 0 | no listener |
| scratch Vite on 15999; `curl` of the four served modules; `cmp` against the previous session's copies | 0 | identical apart from the source-map comment |
| controls before the new mutants: `M0`; `M7` | 0; 1 | `12 passed (11.5s)`; `10 failed, 2 passed (44.1s)` |
| `make web-test` on the unchanged spec | 0 | `12 passed (12.3s)`, stall tests 5.9 s and 6.1 s |
| `make check` on the unchanged tree | 0 | Ruff `All checks passed!`, `160 files already formatted`, mypy `Success: no issues found in 84 source files`, the config line, `All matched files use Prettier code style!` |
| 18 survivors of the table above, one run each | 0 each | `12 passed` each |
| `R8`; `C3`; `C2` | 1; 1; 1 | `2 failed, 10 passed`; `6 failed, 6 passed`; `12 failed` |
| liveness: 8 probes, each under its own mutant, `--project desktop` | 1 each | the selected probe passed in each; the 7 skipped ones fail the harness `afterEach` |
| liveness control: the 8 probes under `M0` | 1 | `8 failed`, each on its behaviour assertion |
| ordering probe, `--repeat-each 15`, both projects | 0 | `30 passed (1.6m)`; stamp updated at the 1 ms poll in 30 of 30; event minus label −2.2 to −7.2 ms; window 4 980–5 004 ms |
| `vite --force` (cold dependency cache), two runs of the real spec | 0; 0 | `12 passed` each; `Forced re-optimization of dependencies`, no reload |
| held-retry probe with an injected 5.2 s hold | 1 | `Expected: "API connection active"`, `Received: "API connection failed"` |
| `taskset -c 0,1` real stall test, `--repeat-each 8` | 0 | `16 passed (1.0m)` |
| `taskset -c 0,1` ordering probe, `--repeat-each 6` | 0 | `12 passed`; window 4 960–5 008 ms |
| `taskset -c 0` real stall test, `--repeat-each 4` | 0 | `8 passed (39.4s)` |
| font and overflow probe, both projects | 0 | page overflow 0; `.environment` 94 px content in a 94 px box; fallback Noto Sans |
| `node_modules/.bin/prettier --check web/tests/health.spec.ts` as row :124 recorded it | 127 | `no such file or directory` |
| `web/node_modules/.bin/prettier --check web/tests/health.spec.ts` from the repository root | 0 | `All matched files use Prettier code style!` |
| after the fixes: `web/node_modules/.bin/prettier --check web/tests/health.spec.ts` | 0 | `All matched files use Prettier code style!` |
| after the fixes: `make web-test` | 0 | `12 passed (13.0s)`, stall tests 5.9 s each |
| after the fixes: `M0`; `PF`; `P1`; `R5`; `R6` | 0; 1; 1; 1; 0 | `12 passed`; `10 failed, 2 passed`; `4 failed, 8 passed`; `4 failed, 8 passed`; `12 passed` |
| after this entry and its index row: `make check` | 0 | Ruff `All checks passed!`, `161 files already formatted` (this entry is the 161st), mypy `Success: no issues found in 84 source files`, the config line, `All matched files use Prettier code style!` |
| `make web-build` | 0 | `vite v8.2.2`, `✓ 1824 modules transformed.`, `✓ built in 174ms` |
| `make web-test` | 0 | `Running 12 tests using 2 workers`, `12 passed (11.8s)` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages in 0.46ms` |
| `git diff --check` | 0 | no whitespace error |
| relative-link check over the eight changed Markdown files (inline Python); trailing-space grep over them and the spec | 0; 1 | 132 links, 1 reported missing: the utc-v1 grammar `(Z\|+hh:mm\|-hh:mm)` in the ADR, text rather than a link; no match |
| `ss -ltn` for 18001 and 15173 after the runs | 0 | no listener |
| on the owner's ask: `git push origin main` | 0 | `c192ac6..932007e  main -> main` |
| `gh run watch 35270244811 --exit-status` | 0 | `make check: success`; `All checks passed!`, `161 files already formatted`, `Success: no issues found in 84 source files`, `719 passed, 102 skipped in 36.99s` |
| `gh issue close 8 --comment …` | 0 | `Closed issue onurqnel/swing-trade#8`; `CLOSED 2026-09-17T20:22:34Z` |
| after the row flip and these rows: `make check`; `git diff --check` | 0; 0 | Ruff `All checks passed!`, `161 files already formatted`, mypy `Success: no issues found in 84 source files`, Prettier clean; no whitespace error |

## Not done

- **The invalid-body rows the owner declined.** `R1`, `R3`, `R4`, `R2`, `P4` and `P5` still
  pass all 12 tests, so only `mode: 1` and HTTP 500 are exercised at the boundary. Each row
  would add two tests.
- **The native-disabled assertion.** `P6A` still passes: `toBeDisabled()` accepts
  `aria-disabled`, so a natively clickable button is not caught.
- **A failed retry.** `R6` still passes: every retry in the suite is answered by the real
  API.
- **The visual class, recorded only.** `PV3`, `PV2`, `PV4`, `PV9`, `PSP` and `R9` pass. The
  issue puts visual-regression snapshots out of scope, and each guard would pin styling the
  scaffold may still change.
- **`R7` and the HTTP cache.** `R7` is not observable in this scaffold. A `cache: "no-store"`
  → `force-cache` mutant cannot be killed by any routed test, because `page.route` disables
  the browser cache; it is a review judgement, not a test gap.
- **The declined wordings.** The ADR's "after each state it reaches" and "a valid body with
  `mode: 1`", `docs/development.md` on a skipped test, and the `MX` failure column, which
  quotes a console line rather than the assertion. All four were reproduced or verified and
  left as they are.
- **`make test` against the database:** not run. No Python changed, and
  `SWING_REQUIRE_DATABASE=1 make test` passed with `821 passed` on 2026-09-17.
- **`make compose-check`:** not run; no Compose file changed.
- **The mutant harness** stays in the session scratchpad, which is wiped between sessions.
  Decision 2 keeps it out of the repository; this entry holds its tables and its commands.
- **`ponytail:` markers:** none added.
- **Nothing:** on the owner's ask, the work was committed as `8dd483c` (the suite) and
  `932007e` (the records) and pushed as `c192ac6..932007e`. CI run 35270244811 finished
  success: `make check` clean with `161 files already formatted` and mypy
  `Success: no issues found in 84 source files`, and `make test` `719 passed, 102 skipped`,
  the skips being the PostgreSQL tests, since CI has no database service. Issue #8 was
  closed with a summary comment, and work-order row M1-04 now reads `closed`. This commit
  records all of them.
