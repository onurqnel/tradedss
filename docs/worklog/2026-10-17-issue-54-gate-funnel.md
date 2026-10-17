# 2026-10-17: Issue #54: the evening's gate funnel, served and drawn

## Work

- **Owner round** (one `AskUserQuestion`, all recommended): D1 `evaluate_daily` counts the funnel
  beside `_counts` and the snapshot carries it outside the canonical document, the steps a new
  `FunnelStep` vocabulary, never a `Stage` (design 07); D2 the report-v3 version literals of fresh
  v2 renders become report-v4, a snapshot without a funnel writes `funnel: null`; D3 the report-v3
  list scenario routes the newest set into its report-v3 form; D4 "Ulaştı · Kaldı · Bilinmiyor"
  per step, `stepLabels` with "Kurulum", "Bağlam (eleme yapmaz)" with the context badges. The
  worktree `swing-trade-issue-54` (branch `issue-54` from 29bf88b) kept the main checkout's
  uncommitted UI work apart.
- **Measured before writing code.** `make_evening_test_sets.py` at 29bf88b twice: `diff -r` exit 0,
  so its sets are deterministic (HEAD's `4-candidates/report.json` sha256 `8d8ac960…dfa7`). With
  `uv run --frozen --offline python`: a frozen slots dataclass takes a defaulted field after a
  defaulted one and `replace` keeps it, `==` sees it; a `StrEnum` iterates in definition order;
  HEAD's report.json survives `json.loads` → `canonical_json_bytes` byte for byte (14 keys). No
  test builds a `gates` definition without the market section.
- **Calculation.** `FunnelStep` (`reasons.py`), `FunnelCount` and `GateFunnel` (`types.py`) and
  `gate_funnel(evaluations, market, *, gates)` beside `_counts`: per step of `_FUNNEL_STEPS[gates]`
  the instruments that passed every earlier step, the market step decided by the run's verdict,
  the stages no step reads named as context. `evaluate_daily` sets `CandidateSnapshot.funnel`
  under the `gates` key; `candidate_snapshot_document` never reads it.
- **Report and web.** `report-v4` for `canonical-output-v2` runs: report-v3's document plus
  `funnel`, in the JSON alone. The web accepts it in Zod and first drew one centred bar per step;
  report-v2 and report-v3 keep the stage list.
- **The owner's second round** ("UI bu şekilde görünmeli", with 21st.dev's ECharts sankey pasted):
  take the ECharts component, flows by step outcome, from `https://evilcharts.com/r/
  echarts-sankey-chart.json` (its 21st.dev URL needs an API key in the URL). The three item JSONs
  were read first (no `envVars`; code byte-equal to what the CLI wrote but for its import paths);
  `npx --yes shadcn@4.21.4 add` under `npm_config_before=2026-10-10` pinned `echarts` 6.1.0
  (2026-05-19) and `motion` 14.1.0 (2026-10-09; 14.1.1 came 2026-10-13); the CLI's `@evilcharts`
  entry in `components.json` was reverted. Changed in the vendored files: the color CSS as the
  `<style>` text (`react/no-danger`), 26 strict-TypeScript errors, a source header. `FunnelChart`
  feeds it served counts only (a step's `passed` to the next step or "Geçti", `failed` and
  `unknown` to its own nodes, zero flows left out, each label "name count" from the served data),
  in SVG, `aria-hidden`, labels from `sm` up, over the step list. Measured in Chromium: SVG text
  is in `innerText`, so the digit check reads the labels; one end-anchored label tripped the cut
  check, which now skips SVG elements; the bundle grew from 347 kB to 955 kB (gzip 105 to 309).
- **Tests first.** `test_gate_funnel.py` (the issue's six instruments, both verdicts) red at
  collection (no `gate_funnel`), then green; the fixture's offline report-v4 funnel by the
  README's table and one second before `MKT-VOL`'s bar (market unknown) red (`'report-v3' ==
  'report-v4'`, `KeyError: 'funnel'`), then green; the label test red (no `stepLabels`), then
  green; three browser scenarios red on both projects (the v4 report failed the old Zod enum),
  then green. The render test (`funnel` in the JSON, the page the same without it, null without
  one, none in report-v2) and the sankey's label checks came after their code: red under a mutant
  dropping the key, and under one keeping zero flows (three desktop scenarios).
- **Mutants**, each run and restored: the market step reading stage 5 (killed by the open-market
  hand case), an unknown counted as passed and an unknown carried on (each killed by three tests),
  `evaluate_daily` passing a constant PASS verdict (killed by the unknown-leg and closed-market
  fixture tests).
- **Report-v3 bytes.** Every new set's `report.json` without `funnel` and named report-v3 equals
  29bf88b's bytes, and every other set file (run, result, setup, report.html) is identical: the
  routed scenario shows exactly what older sets hold, and the HTML carries no funnel.
- **Review** (`mattpocock-skills:code-review`, two agents): taken: a ninth report-v3 assertion
  D2's count missed, the key set at `test_cli_demo.py:828` (it failed the database suite), with
  its docstring and README row; `Steps` renamed `FunnelChart`; the #48 test builds its report
  through the new helper, its assertions kept; the closed-market set's funnel, 2 = 2 market
  reasons, noted as fixture-only. The rest is under Not done.
- **Records.** Current decisions: the Reporting versions line replaced, a "Gate funnel" bullet,
  the Web app sentence on the sankey amending #52's E2 and #54's "no package";
  `docs/development.md` (report-v4, the artifact contract, eleven scenarios, the cut check's SVG
  exception); the design index's funnel row; the reference README's rows.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `scripts/make_evening_test_sets.py` at 29bf88b twice; `diff -r` | 0 | identical sets |
| `pytest tests/reference/test_gate_funnel.py` before the code; after | 2; 0 | `ImportError` (no `gate_funnel`); 2 passed |
| the two fixture funnel tests before the wiring | 1 | 2 failed: `'report-v3' == 'report-v4'`, `KeyError: 'funnel'` |
| nine affected test files after D2's literals | 0 | 402 passed, 25 skipped |
| the render test under the dropped-key mutant; restored | 1; 0 | failed at `test_reporting.py:1375`; passed, `render.py` sha256 as before |
| mutants: market step reads stage 5; passed counts unknowns; unknowns carried on; constant PASS verdict | 1 each | 1, 3, 3 and 1 failed; `funnel.py` restored, sha256 as before |
| the label test before `stepLabels`; after | 1; 0 | `IndexError`; 31 passed |
| four browser scenarios before the view; after | 1; 0 | 3 failed on both projects, the routed report-v3 passed; 8 passed |
| new sets' `report.json` minus `funnel`, as report-v3, against 29bf88b's; `diff -r -x report.json` | 0 | equal for all four sets; identical |
| `make UV=<main>/.tools/bootstrap/bin/uv check`, first | 2 | E501 in `funnel.py`, wrapped |
| `make web-test`, first; `-g "aborted request" --repeat-each=5` | 2; 0 | 33 passed, 1 failed (`health.spec.ts:61`, mobile); 10 of 10 passed |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<uv run in the worktree> test`, first | 2 | 1 failed (`test_cli_demo.py:828`, the key set), 1367 passed |
| the closed-market test under the constant-PASS mutant | 1 | failed; restored |
| the database suite as above, after the review (Compose db started and stopped on the owner's yes, 0 `swing_test_*` left; no Python change since) | 0 | `1369 passed` |
| `npx --yes shadcn@4.21.4 add <the URL> --cwd web --dry-run`; the add (`npm_config_before=2026-10-10`, `npm_config_save_exact=true`) | 0; 0 | 3 files, `echarts` and `motion`; created 3 files |
| `make web-check` with the vendored files; after the fixes and Prettier | 2; 0 | 26 TypeScript errors (strict options); clean |
| Chromium on the worktree's dev server, 375 and 1280 px | — | SVG text in `innerText`; one end-anchored label cut; phone labels overlapping, then none |
| the funnel scenarios with zero flows kept; restored | 1; — | 3 failed on desktop, mobile passed; `views.tsx` sha256 as before |
| final: `make UV=<main>/.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `148 files already formatted`, mypy 99 files, Prettier clean |
| final: `make UV=<main>/.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | `1255 passed, 114 skipped` |
| final: `make web-check`; `make web-build`; `make web-test` | 0; 0; 0 | Prettier clean; `built`, 955.62 kB (gzip 309.21 kB); 34 passed |
| final: `uv lock --check --offline`; `git diff --check`; `--no-index --check` on the five new files | 0; 0; 1 | `Resolved 34 packages`; no output; no output |
| on the owner's "commit push": 3ca3b49 (the filing records, taken from the main checkout byte for byte), 8863d51 (code and tests), 3840ad7 (records); `make check` on the head; `git diff --check 29bf88b HEAD` | 0; 0 | `149 files already formatted`; no output |
| `git push origin issue-54:main` | 0 | `29bf88b..3840ad7` |
| CI 39064205865 (`gh run watch --exit-status`) | 0 | success |
| the main checkout onto 3840ad7: `git stash create` + `git merge-tree` dry run; tagged `git stash push -u`, `merge --ff-only`, `stash apply` (its sessions paused) | 1; 0; 0; 1 | six conflicts foreseen and met (views.tsx, evenings.spec.ts, screen.ts, current-decisions, development.md, worklog.md), each kept both sides; the stash dropped after the gate |
| in the main checkout: `npm --prefix web install`; `make check`; `make LOAD_ENV=: test`; `make web-build`; `make web-test`, first and after `FunnelChart`'s Section took the sessions' new `untitled` | 0; 0; 0; 0; 2, 0 | echarts and motion added; `157 files already formatted`; `1255 passed, 114 skipped`; `built`; 2 failed (a level-2 heading), then 30 passed |
| `gh issue comment 54 --body-file …`; `gh issue close 54` | 0; 0 | issuecomment-6240065822; closed |

## Not done

- **The main checkout's UI work**: still uncommitted, now on 3840ad7 with the merged conflicts,
  `FunnelChart`'s `untitled` Section (it exists only in that work) and the count of fifteen
  browser scenarios in `docs/development.md`; committing it is its sessions' and the owner's.
- **Names kept** (D2 changed literals only): test names and docstrings saying report-v3 where they
  now assert report-v4, and the `v3` flag in `reporting/model.py` (commented: report-v3's keys).
- **Review judgement calls not taken**: the gating stages named in three places (`_FUNNEL_STEPS`,
  `_gating_statuses`, reporting's `_CONTEXT_STAGES`); a `Mapping` over the one `Gates` member (F6
  asks for steps derived from `gates`); `None` standing for the market step; the count-field clump
  shared with `StageCounts`; the engine's `GateFunnel` held in `Report`.
- **The owner's real sets**: not opened (real data); they keep the list until a new scan writes
  report-v4 (the issue's Out of scope).
- **`health.spec.ts`**: one mobile run of "an aborted request" failed its screen check (no evening
  body captured before the page text was read), then passed ten of ten; the main checkout has
  deleted that file.
- **Sankey limits**: the component's HTML tooltip and its `toLocaleString` value format stay in
  the vendored file, unused; it recolors on a `.dark` class change only, so an OS theme flip
  shows after a reload; no code split keeps echarts off the first load; a phone draws the sankey
  without labels, so the zero-flow mutant fails on the desktop project alone; a vendored file
  updated from upstream needs the same fixes again.
- `make compose-check`: no Compose file changed. No `ponytail:` comment was added.
