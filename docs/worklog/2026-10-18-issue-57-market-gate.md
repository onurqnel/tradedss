# 2026-10-18: Issue #57, the market card on an evening with no universe member, built from the run's own market gate

## Work

- **Where and the owner's round.**
  - Worked in the sibling worktree `swing-trade-issue-57` (branch `issue-57` off `9667866`):
    two peer sessions were working in the main checkout, a third in `swing-trade-issue-58`.
  - The owner's round of 2026-10-18 took every recommended answer:
    - open point 1 (c), the run's own record, which settles open point 2;
    - report-v5 stays, no key added or removed;
    - a passing gate carries no statement;
    - the three test seams below.
- **Measured before writing code.**
  - decimal-v1: 5102/51 = 100.0392156862745098039215686, 100.03921569 at eight decimals.
    17 quantizes to 17.00000000, and 17.00000000 < 17.00000000 is false.
  - The engine on #35's market bars (IDX 101.00 on `d`, VOL 17.00), under the gated definition
    with a raw close floor of 1000, reproduces the issue's premise:
    - all 15 universe rows fail, and no stage-5 row exists;
    - the snapshot still carries `market_legs` (index pass, volatility fail);
    - the report of such a snapshot serves both legs null and "No stage-5 evaluation recorded
      the market values in this run.".
  - The four evening sets were written at `9667866` for the comparison below.
- **Engine.**
  - `MarketGate` (`types.py`) holds:
    - both legs (`MarketLegs`, unchanged) and the gate's (status, reason) pair;
    - the values compared, in stage 5's order, each quantized once and stamped with IDX's or
      VOL's id, or named missing;
    - the setup's maximum.
  - `CandidateSnapshot.market` replaces `market_legs`, outside the canonical document.
  - `evaluate_daily` builds the gate once from `_Market` (`_market_gate`). `_computed_value`,
    the stamping `_recorder` did inline, now serves both.
- **Report.**
  - `_market_section` reads the snapshot's gate alone: each leg's values, missing names and
    verdict, and the gate's own reason. It reads no stage-5 row, so the stage-5 scan
    (`records_market`) is gone.
  - A carried gate gives no statement. A v2 snapshot without one, which only a hand builds,
    reads "The run recorded no market values." (`MARKET_NOT_RECORDED` reworded,
    `MARKET_NO_REASON` deleted).
  - `MarketLeg.status` is now `str`. report.html's reason row reads "reason of the market
    gate". The version stays report-v5.
- **Web.**
  - No code change: the card already renders served legs.
  - Comments in `views.tsx` and the spec now say which sets still serve no leg: a report-v4 or
    older, or a report-v5 written before #57.
  - The report-v4 scenario's rewrite now restores the passing statement that report-v4 sets
    carry.
- **Tests, red first.**
  - S1, `test_daily_funnel.py`, the evening above:
    - the gate carries legs (pass, fail), the pair FAIL on the volatility code, the three values
      stamped IDX, IDX and VOL, and the 17.00000000 maximum;
    - with no market id there is no value, all three names are missing, and both legs and the
      pair are UNKNOWN;
    - the canonical document is the same without the gate.
  - S2, `test_reporting.py`:
    - #41's case 4, read anew: no stage-5 row and the gate carried, giving case 2's values,
      verdicts and reason, no statement and the page's reason row;
    - the same snapshot without a gate;
    - an evening with no leader: every stage-5 row reads `prior_stage_failed` and records
      other values, and the section serves the gate's values and reason.
  - The other #41 market cases keep their expected values, with their inputs moved to the gate
    (`_gate`). The test of the stage-5 scan's `bars_missing` filter was removed with the scan.
  - S3, `evenings.spec.ts`: the market-closed set served as an evening with no universe member
    reads both sentences and the values.
    - It passes before the change (HEAD's engine and report, below) and after, since the served
      gate is the same.
    - A control copy serving #55's shape (both legs null) failed on both projects.
  - The pins of the passing statement now read null, the owner's statement answer:
    `PASSING_MARKET_SECTION`, and `GATED_MARKET_SECTION` in `test_cli_demo.py`. No numeric
    expected value or golden master changed.
- **Review** (`mattpocock-skills:code-review`, Standards and Spec agents). Spec: the change
  meets the issue and the owner's round. Acted on:
  - `_market_section` reuses `_thresholds`, which also retires the name `maximum`;
  - `_computed` is renamed `_computed_value`;
  - the tests share `MAX_VOLATILITY` rather than `SETUP_THRESHOLDS[:1]`;
  - the "Market legs" bullet points to the gate bullet instead of repeating its clause;
  - S3's "before" was run, not only argued: with `src/swing` stashed, the API served the sets
    HEAD's code writes;
  - the Standards review's question on the root rule "change an independent reference expected
    value only in its own change", raised for the passing statement's pins and case 4's text:
    they landed in the tests commit, apart from the code commit, with the owner's statement
    answer of 2026-10-18 as their rationale.
- **Landed** on the owner's "yapılmayanları yapalım" (do what was not done) of 2026-10-18: three
  commits (tests red alone, code, records) pushed to `main` as a fast-forward, CI green, #57
  commented and closed. #58 landed on top (`114aff0..b0a970b`), and this close-out record on
  top of it, the work-order table losing the M5-07 row.
- **Records.**
  - Current decisions: "Market legs" and a new "Market gate" bullet, report-v5's sentence and
    the card's clause on unserved legs.
  - `docs/development.md`: report.json's `market` and the twenty-one browser scenarios.
  - `tests/reference/README.md`.

## Verification (with exit codes)

From the worktree, `make` ran with `UV=<main>/.tools/bootstrap/bin/uv` and `UV_CACHE_DIR=<main>/.cache/uv`, the main checkout's uv and cache.

| Command | Exit | Result |
|---|---|---|
| red S1: `pytest tests/reference/test_daily_funnel.py -k no_universe_member` | 1 | `AttributeError: 'CandidateSnapshot' object has no attribute 'market'`, 1 failed |
| green S1 with `test_reporting`, `test_leader_reclaim_fixture`, `test_evenings_api`, `test_replay` | 0 | `345 passed` |
| red S2: `pytest tests/reference/test_reporting.py` | 1 | `8 failed, 50 passed`: the new cases, the passing statement, the wording test's deleted text |
| green S2 with `test_daily_funnel`, `test_leader_reclaim_fixture`, `test_evenings_api`, `test_cli_demo` | 0 | `264 passed, 25 skipped` (the database tests) |
| S3: `npm --prefix web test -- tests/evenings.spec.ts -g "no universe member"` | 0 | `2 passed` |
| S3 control, a copy serving both legs null | 1 | `2 failed`: the leg sentences missing |
| the four sets written at `9667866` and on this tree, compared | 0 | `run.json`, `result.json` and `setup.json` identical; report.json's passing statement null (4-candidates, 1-refused), the rest identical; report.html without that paragraph, the reason row relabelled (3-market-closed, 2-data-shortage) |
| `make web-test`, first run | 2 | `2 failed, 48 passed`: the report-v4 scenario's rewrite lacked the old statement |
| `make LOAD_ENV=: test`, before the review's changes | 0 | `1267 passed, 114 skipped` |
| S3 before: `git stash push -- src/swing`, the scenario, `git stash apply <hash>` | 0 | `2 passed` on HEAD's engine and report; the five files' sha256 equal after the apply, the stash dropped |
| `make check` | 0 | `All checks passed!`, `173 files already formatted`, mypy no issues in 99 source files, Prettier clean |
| `make LOAD_ENV=: test` | 0 | `1267 passed, 114 skipped` |
| `SWING_REQUIRE_DATABASE=1 make -C <main> UV=<script: uv in this worktree> test` | 0 | `1381 passed`, rootdir the worktree, against the Compose db a peer session had started and left up; no `swing_test_*` left |
| `make web-build` | 0 | `built in 826ms` |
| `make web-test` | 0 | `50 passed` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; `--no-index --check` on this entry | 0; 1 | no output; no output |
| `git commit` three times: the tests, the code, the records | 0; 0; 0 | `7415cf8`; `8f8debd`; `114aff0`, the tree equal to the gated one (`0eb91fa`) |
| `git push origin issue-57:main` | 0 | `9667866..114aff0`, a fast-forward |
| `gh run watch 39150663167 --exit-status`; `gh run view --json status,conclusion,headSha` | 0; 0 | `completed`, `success`, `114aff0…`: `All checks passed!`, `173 files already formatted`, mypy no issues in 99 source files, `1267 passed, 114 skipped` |
| `make compose-check` | 0 | the Compose file valid with `.env.example` |
| `gh issue comment 57 --body-file <draft>`; `gh issue close 57 --reason completed`; `gh issue view 57 --json state,stateReason,closedAt` | 0; 0; 0 | issuecomment-6253066464, the posted body equal to the draft bar the API read's trailing newline; `CLOSED`, `COMPLETED`, 2026-10-18T17:43:07Z |

## Not done

- **The owner's own evenings** keep the earlier report until they are made again: `make
  evenings` (#56) re-generates every kept fetch's evening with this code. That is the owner's
  run: it reads the owner's real fetches, and agents work on fixtures only.
- **Review points kept**, each a judgement call:
  - `funnel.py` names the three market values in both `_evaluate_setup` and `_market_gate`. A
    shared helper would need the instrument ids zipped beside it, and S1 and #35's stage-5 tests
    pin both lists.
  - Cases 2 and 3 of `test_reporting.py` pass the same values to the stage-5 row and to the
    gate, as the engine records both.
- **No ponytail marker** was added: a search of `git diff HEAD` and the new files finds none.
