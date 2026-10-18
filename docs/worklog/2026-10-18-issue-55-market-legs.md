# 2026-10-18: Issue #55, the market gate's two legs each with their own verdict

## Work

- **Where and the owner's round.**
  - Worked in the sibling worktree `swing-trade-issue-55` (branch `issue-55` off `9a97e4a`) while
    a peer session worked #56 in the main checkout; #56 was to land first (its H4), but on
    2026-10-18 the owner chose to land #55 first, from `9a97e4a`, so #56 lands on top of it.
  - The owner's round of 2026-10-18 took each recommended answer:
    - open point 3: the verdicts live beside `result.json`, carried by the snapshot as #54's funnel
      is;
    - open point 1: an unknown VIX leg reads "VIX koşulu bilinmiyor." in grey;
    - open point 2: both legs are served, and the card shows the VIX sentence alone;
    - the three test seams, with report.html's legs table gaining a status column.
  - Open point 4 was settled at the filing: `report-v5` alone.
- **Measured before writing code.**
  - decimal-v1: (2 × 600 + 49 × 623.50) / 51 = 622.5784313725490196078431373, 622.57843137 at
    eight decimals, and 600 is not above it.
  - 15.50000000 < 17 holds, 17.00000000 < 17 does not, and 16.999999996 quantizes to
    17.00000000.
  - A `StrEnum` dumps as its value.
  - Zod 4.5.4: `.nullable().optional()` takes an absent key, null and a value, and `z.object` drops
    unknown keys.
- **Engine.**
  - `market_legs` (`funnel.py`) gives each leg PASS, FAIL or UNKNOWN by the gate's strict
    comparisons on the contract values.
  - `market_verdict` is `_market_pair(market_legs(...))`, and `evaluate_daily` decides both once
    into `_Market`. The issue's "`market_verdict` also returns each leg's status" became a separate
    function, so #35's callers and tests G1–G5 keep the pair unchanged.
  - `MarketLegs` and `CandidateSnapshot.market_legs` (`types.py`) sit outside the canonical
    document. `result.json`, both golden masters and `test_replay.py` are unchanged.
- **Report.**
  - A `canonical-output-v2` run writes `report-v5`. Each `MarketLeg` gains `status`, the snapshot's
    verdict (null when it carries none), in the JSON and as the last column of report.html's legs
    table.
  - report-v2's pinned bytes are unchanged.
- **Web.**
  - Zod accepts `report-v5` and an optional, nullable leg `status`.
  - The card's verdict is each leg's served verdict as a large sentence in the shape of the
    reason labels, `indexLegLabels`' then `volatilityLegLabels`', in `text-primary` (pass),
    `text-destructive` (fail) or `text-muted-foreground` (unknown); without a served status the
    reason label and the report's statement stand as before.
- **Tests, red first.**
  - `test_daily_funnel.py`: each leg on hand values; VIX at exactly 17 fails.
  - `test_reporting.py`: hand legs that the values contradict are copied, never compared.
  - `test_leader_reclaim_fixture.py`: the three evening sets, in the JSON and the HTML.
  - `test_evenings_api.py`: a label for every leg status.
  - `test_cli_demo.py` (PostgreSQL): `report-v5` and both runs' statuses.
  - `evenings.spec.ts`:
    - the two leg sentences as the verdict, larger than the table's text: both green on the
      candidates set, the index red and the VIX green on the market-closed set, the index green
      and the VIX grey on the data shortage, no reason label and no statement beside them
      (Review 2);
    - a rewritten "fail" in red, which shows the page compares nothing;
    - the market-closed set rewritten with its reason hidden, as an evening with no leader is
      served: the same sentences, no "not recorded" label (Review 2);
    - a rewritten report-v4 with the reason label, the statement and no sentence. It passes
      before and after the change, since the old page shows no sentence.
  - The version literals `report-v4` → `report-v5` and the new hand `status` keys are expectations
    of the owner's new report version, typed from the README's and the tests' own values. No
    numeric expected value or golden master changed.
- **Mutants** (in-memory import hook, `-p mutant_hook` over the touched test files): all ten live
  and killed (table below). They include the issue's VIX `<` → `<=`, the controls, and wiring that
  drops, swaps or nulls the legs in the engine, the report JSON and the HTML.
- **Review** (`mattpocock-skills:code-review`, Standards and Spec agents). Spec: the change meets
  the issue. Acted on:
  - the legs computed twice per run (now once, in `_Market`);
  - the report-version line kept beside its replacement;
  - the undated contract-list edit;
  - the sankey line naming report-v4 only;
  - development.md's browser count (fifteen, while seventeen scenarios existed at HEAD; nineteen
    now, each described);
  - the `vix` name.
- **Review 2** (the review prompt of 2026-10-18: the owner's built-in `/code-review` at `high`,
  read as lead, with the lead's own evidence). Seven findings: the empty universe (C1, below);
  the test-literal question (a sentence in the close comment, the owner's choice); four
  judgement calls kept (`market_verdict` test-only, `_Market.verdict` derivable, `null` in the
  HTML status cell of a hand snapshot, a test's unlabelled row split); and one real display gap,
  the review's mechanism corrected: on an evening with no leader every stage-5 row carries
  `prior_stage_failed`, so no row records the market reason and the card read "Piyasa nedeni
  kaydedilmedi" over a green VIX sentence while the served index status was `fail`. The owner
  chose C7, the index sentence from its served status, and then, asked whether the VIX verdict
  could read in the shape of the index's reason sentence, the long shape for both legs in place
  of the reason label and the statement (the short "VIX koşulu tutuyor." was D2's); the records
  follow. The lead's evidence: the card seen on both projects; report-v5 equal to
  report-v4 plus the statuses byte for byte on the four evening sets; `vix_le`, `index_ge` and
  `engine_ignores_pair` killed again; the empty-universe snapshot served without legs; both
  renderer modules clean in a fresh `-I` interpreter; the records against the logs.
- **Records.**
  - Current decisions: the daily funnel's "Market legs", the CLI's contract list, the report
    versions, and the web app's market card and sankey.
  - `docs/development.md`: the artifact contract, the evening view, browser tests and the
    `leader_reclaim` run's report.
  - `tests/reference/README.md`.

## Verification (with exit codes)

From the worktree, `make` ran with `UV=<main>/.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=<main>/.cache/uv`, the main checkout's uv and cache.

| Command | Exit | Result |
|---|---|---|
| red: `uv run --frozen --offline pytest tests/reference/test_daily_funnel.py -k each_market_leg` | not captured (piped) | `ImportError: cannot import name 'market_legs'`, 1 error during collection |
| red: `uv run … pytest` over `test_reporting.py`, `test_leader_reclaim_fixture.py`, `test_evenings_api.py` | not captured (piped) | `10 failed, 96 passed`: the v4 strings, no `market_legs` field, no `status`, no labels map |
| red: `npm --prefix web test -- tests/evenings.spec.ts`, the schema already taking report-v5 | 1 | `8 failed, 30 passed`: the VIX sentence missing, 4 scenarios on both projects |
| mutants (`-p mutant_hook`, 248 tests of the 4 touched Python files), one run each | 1 each, all live | `vix_le` 3 failed; `index_ge` 4; `unknown_index_only` 6 + 23 errors (the engine's own `ContractError`, "PASS with a missing feature: volatility_close"); `snapshot_no_legs` 2; `snapshot_swaps_legs` 1; `engine_ignores_pair` 11 + 23 errors (the same guard); `report_index_takes_volatility` 2; `report_volatility_takes_index` 2; `json_status_null` 3; `html_status_null` 2 |
| Review 2, red: `pytest tests/reference/test_evenings_api.py -k turkish_label` | 1 | `IndexError` in `_labels("indexLegLabels")`: no such map yet |
| Review 2, red: `npm --prefix web test -- tests/evenings.spec.ts` | 1 | `8 failed, 32 passed`: the index sentence missing, 4 scenarios on both projects |
| Review 2, green: `pytest tests/reference/test_evenings_api.py`; the spec again | 0; 0 | `31 passed`; `40 passed` |
| Review 2, red: the spec with the long sentences as the verdict | 1 | `10 failed, 30 passed`: 5 scenarios on both projects |
| Review 2, green: the labels test; the spec again | 0; 0 | `31 passed`; `40 passed` |
| Review 2, mutants `vix_le`, `index_ge`, `engine_ignores_pair` again | 1 each, all live | 3 failed; 4 failed; 11 failed + 23 errors, as before |
| Review 2, the four evening sets written at `9a97e4a` and on this tree, compared | 0 | `run.json`, `result.json`, `setup.json` identical; `report.json` identical bar `report_version` and both `status` keys; `report.html` differs in the status header and one cell per leg |
| `make check` | 0 | `All checks passed!`, `165 files already formatted`, mypy no issues in 99 files, Prettier clean |
| `make LOAD_ENV=: test` | 0 | `1258 passed, 114 skipped` |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<script: uv in this worktree> test` | 0; 0 | `1372 passed` before and after Review 2, rootdir the worktree; the Compose db started and stopped on the owner's yes each time, the first time used meanwhile by the #56 session; no `swing_test_*` left |
| `make web-build` | 0 | `built in 902ms` |
| `make web-test` | 0 | `48 passed` (46 before Review 2's scenario) |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; `--no-index --check` on this entry | 0; 1 | no output; no output |
| `git commit` twice: the code and tests, then the records | 0; 0 | `dc4773b`; `f1a6b5b` |
| `git push origin issue-55:main` | 0 | `9a97e4a..f1a6b5b`, a fast-forward; #56 lands on top |
| `gh run watch 39144195881 --exit-status`; `gh run view --json status,conclusion,headSha` | 0; 0 | `completed`, `success`, `f1a6b5b…`: `All checks passed!`, `165 files already formatted`, mypy no issues in 99 files, `1258 passed, 114 skipped` |
| `gh issue comment 55 --body-file <draft>`; `gh issue close 55 --reason completed`; `gh issue view 55 --json state,stateReason,closedAt` | 0; 0; 0 | issuecomment-6252279440, the posted body equal to the draft; `CLOSED`, `COMPLETED`, 2026-10-18T16:26:59Z |

## Not done

- **The fast-forward onto #56**: not done; #55 landed first on the owner's choice. #56's records
  (`docs/worklog.md`, `docs/current-decisions.md`, `tests/reference/README.md`) will conflict
  with these when #56 lands on top; keep both rows, #55's first.
- **A run where no instrument passes the universe**: the report has no stage-5 row to read the
  legs' values from (`MARKET_NOT_RECORDED`). It serves no leg, so no `status` and no VIX
  sentence, although the snapshot carries the legs. Serving a verdict without its values is the
  owner's call: filed as #57 (M5-07) in the review's part C.
- **The owner's own evenings** (`artifacts/owner-evening/`, report-v4) show no VIX sentence until
  they are re-run: `make evening`/`make evenings` from #56, or `swing demo` on the same fetch.
- **#55's body** still names the daily-performance draft as pending in its header and open point
  4; the review's part C added one line under "Owner decisions" that supersedes them, on the
  owner's delegation.
- **Review points kept, each a judgement call**:
  - the test helpers `_legs` and `_market`, and the row split in two test files, stay separate,
    explicit tests;
  - `legColours` stays apart from `statusColours`: text only, with an unknown grey;
  - the `v3` flag keeps its name (report-v3's keys);
  - comments naming the funnel "report-v4's" still say where it came from;
  - from Review 2: `market_verdict` with no caller in `src` (the same two functions the engine
    composes), `_Market.verdict` derivable from `legs` (one construction site), `null` in a hand
    snapshot's HTML status cell (the page's convention for an absent optional; the setup schema
    makes `gates` require `market`), and the tests' unlabelled row split (the header assertion
    before it names the set).
- **No ponytail marker** was added: a search of `git diff HEAD` for the marker finds none.
- **`make compose-check`**: no Compose file changed.
