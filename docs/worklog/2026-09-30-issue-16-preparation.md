# 2026-09-30: The 2026-09-27 tree committed; the setup-independent preparation text for issue #16

## Work

- **Trigger.** The owner asked what is next. The work-order table has no open row and #16
  waits on its input, so the lead proposed two steps and the owner agreed to both: commit the
  tree left uncommitted on 2026-09-27 after re-running the verification set, then prepare the
  setup-independent parts of #16 as text for the owner (work item 2 of
  [section 8](../reviews/2026-09-27-project-assessment.md#8-three-next-work-items) of the
  assessment). Not issue work. No file under `src/`, `tests/`, `migrations/`, `setups/`,
  `schemas/` or `scripts/` changed today, and #16 was not edited.
- **The 2026-09-27 tree.** `main` was at `3d8de6d`, equal to `origin/main`, with the files of
  the [reassessment](2026-09-27-project-reassessment.md) and the
  [comparison-edge](2026-09-27-comparison-edges.md) entries uncommitted and unchanged since
  2026-09-27 (modification times). After the verification set below, three commits on `main`,
  as the repository's history does, none pushed:
  - `1df7cbc` the reassessment documents, their worklog entry and its index row;
  - `62e5fe9` the comparison-edge tests with the three README changes;
  - `db588c2` the comparison-edge worklog entry and its index row.
  `docs/worklog.md` carried both rows in one diff; the first commit staged the file with the
  reassessment row only (`git hash-object -w` on `HEAD`'s text plus that row, then
  `git update-index --cacheinfo`).
- **Read for the preparation**, at `db588c2`: #16 (body; 0 comments, last updated 2026-09-15),
  the assessment's findings 3, 4, 5, 6 and 12 and its section 7, design 02, 03, 05 and 06, the
  ADR Deferred list, and the cited lines of `types.py`, `funnel.py`, `reclaim.py`,
  `aggregation.py`, `session_calendar.py`, `market_data.py` and `reporting/model.py`.
- **Measured before writing.** Two scratch scripts, run with
  `uv run --frozen --offline python`.
  - `power.py`, stdlib only (`statistics.NormalDist`, no `swing` import). One-sided alpha
    0.05 and power 0.80 give `z_alpha=1.6449 z_beta=0.8416 sum=2.4865`.

    ```text
    A. minimum independent trades, one sample (mean > 0)
    delta_R | sigma=1.0 | sigma=1.5 | sigma=2.0
       0.05 |      2474 |      5565 |      9893
       0.10 |       619 |      1392 |      2474
       0.15 |       275 |       619 |      1100
       0.20 |       155 |       348 |       619
       0.25 |        99 |       223 |       396
       0.30 |        69 |       155 |       275
       0.40 |        39 |        87 |       155
       0.50 |        25 |        56 |        99
    B. two independent samples, trades per arm, sigma=1: 0.10 -> 1237, 0.20 -> 310, 0.30 -> 138
    C. DEFF = 1 + (m - 1) rho, rho 0.1 / 0.3 / 0.5:
       m=2: 1.1 1.3 1.5; m=5: 1.4 2.2 3.0; m=10: 1.9 3.7 5.5; m=20: 2.9 6.7 10.5
    D. smallest resolvable delta (sigma=1, rho=0.3) by test length T and trades per session m
    T \ m   |  0.25 |   0.5 |     1 |     2 |     5
        126 | 0.443 | 0.313 | 0.222 | 0.179 | 0.147
        189 | 0.362 | 0.256 | 0.181 | 0.146 | 0.120
        252 | 0.313 | 0.222 | 0.157 | 0.126 | 0.104
        378 | 0.256 | 0.181 | 0.128 | 0.103 | 0.085
        504 | 0.222 | 0.157 | 0.111 | 0.089 | 0.073
    E. test sessions needed (sigma=1, rho=0.3)
    delta \ m |  0.25 |   0.5 |     1 |     2 |     5
         0.10 |  2474 |  1237 |   619 |   402 |   273
         0.15 |  1100 |   550 |   275 |   179 |   121
         0.20 |   619 |   310 |   155 |   101 |    69
         0.30 |   275 |   138 |    69 |    45 |    31
    F. span = 200 + 756 + E + 126 + E + T sessions, 252 per year
       E=20: T=126 1248 (4.95 y), T=252 1374 (5.45 y), T=378 1500 (5.95 y), T=504 1626 (6.45 y)
       E=40: T=126 1288 (5.11 y), T=252 1414 (5.61 y), T=378 1540 (6.11 y), T=504 1666 (6.61 y)
    G. minute rows at most = cutoffs x 20 rows x 390 minutes
       126 -> 982,800; 252 -> 1,965,600; 756 -> 5,896,800; 1008 -> 7,862,400
       whole universe per year: 3000 x 252 x 390 = 294,840,000 (150x)
    ```

    The assessment's 618 trades for 0.10 R is 618.27 before rounding up. An inline run gave
    the ratios behind "7 to 21 times" and "0.12 to 2.14 reclaims per session" from the
    assessment's null rates: 0.744/0.107 = 6.95, 0.360/0.030 = 12.0, 0.129/0.006 = 21.5;
    20 × 0.107 = 2.14, 20 × 0.030 = 0.6, 20 × 0.006 = 0.12.
  - `delisted.py`, the engine under the shipped setup file: 260 consecutive-day sessions from
    2025-09-01, flat series identical on the three bases, instruments that differ only in
    which sessions carry a bar, one sector with a proxy and a benchmark.

    ```text
    as_of 2026-05-18T21:05:00+00:00
    DELISTED-5   unknown  bars_missing            history=255 missing=['raw_close', 'median_dollar_volume_20']
    DELISTED-70  fail     universe_history_short  history=190 missing=['raw_close', 'median_dollar_volume_20']
    FULL         pass     -                       history=260 missing=[]
    LISTED-50    fail     universe_history_short  history=50  missing=[]
    NEVER        fail     universe_history_short  history=0   missing=['raw_close', 'median_dollar_volume_20']
    sector S fail sector_rs_not_positive members 1
    ```

    The history values print as `255.00000000`, `0E-8` and so on; they are shortened here.
- **Written:**
  [`docs/reviews/2026-09-30-issue-16-preparation.md`](../reviews/2026-09-30-issue-16-preparation.md),
  with the leading comment that marks it as a record. Its parts:
  - a data-requirements sheet for D2: identity, daily bars on three bases with the share-unit
    problem and a proposal (derive the adjusted bases from raw bars, one re-based revision per
    split), dated sector membership, the split and dividend list, the calendar, the minute
    rows one stage-6 test needs, a simulated readiness rule, and eight vendor questions;
  - the power calculation for D5, a proposed sizing rule and the span each upper bound
    implies;
  - a fifth benchmark, the first breakout close, as a proposed bullet for D5;
  - the survivorship inventory for D6 with the probe's table;
  - the order of the owner's decisions, and what was not checked.
- **Two points the text adds to the assessment.**
  - The purchase list for targeted minute data comes from running stages 1–5 on real history,
    which #16's pre-registration and its single test-period run both constrain; D5 has to
    name that run in advance.
  - When the sizing rule hits its upper bound, the trade count is below the minimum and D5's
    verdict is "inconclusive" whatever the result, so `delta` and the bound are one choice.
- **Commit, push and CI, on the owner's ask the same day.** `fb7fb5f` holds the preparation
  text, this entry and its index row. `3d8de6d..fb7fb5f` (four commits) was pushed to `main`, and
  CI run 36709527831 on `fb7fb5f` finished success: `make check` clean and
  `798 passed, 102 skipped`, the skips being the postgres tests, since CI has no database
  service. The runs of the three earlier commits were not looked at.
- **A brief for the next session** was written at the owner's ask, outside the repository:
  `~/.claude/plans/pre-feed-engine-decisions-prompt.md`, the owner round on the four engine
  decisions of the assessment's third work item. It asks for a decision round and documents
  only, no code.
- **ADR:** no section; no decision was taken, so none of the three triggers applies.
  **Issues:** none filed or edited.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran under `ulimit -u 4000` (the session held 1,246
threads) and `timeout`.

| Command | Exit | Result |
|---|---|---|
| `git rev-parse HEAD origin/main`; `git status --short` at the start | 0; 0 | both `3d8de6df9beff0d132890dff1398d101e3744cc1`; the 15 modified and 5 untracked files of the two 2026-09-27 entries |
| `gh issue list --repo onurqnel/swing-trade --state open` | 0 | #16 only |
| `gh issue view 16 --json body,comments,title,labels,milestone,updatedAt` | 0 | 0 comments, updated `2026-09-15T21:28:17Z`, no milestone |
| `make -C <repo> UV=… check`, `timeout 900`, on the uncommitted tree | 0 | Ruff `All checks passed!`, `177 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `git diff --check`; `git diff --no-index --check /dev/null <file>` for the five untracked files | 0; 1 each | no whitespace error; nothing printed, exit 1 only because the sides differ |
| `git diff -- src migrations setups schemas scripts \| wc -l` | 0 | `0` |
| `make -C <repo> LOAD_ENV=: UV=… test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `798 passed, 102 skipped in 30.58s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 5ms` |
| grep for `passw`, `secret`, `token`, `api key`, `PRIVATE` over `git diff HEAD` and the untracked files | 0 | 13 matches, all prose ("one-token mutants", "subagent tokens", "secret handling", "password in a traceback"); no value |
| `git commit` three times; `git status --short`; `git log --oneline -4` | 0, 0, 0; 0; 0 | `1df7cbc`, `62e5fe9`, `db588c2` on `3d8de6d`; clean |
| `uv run --frozen --offline python power.py` | 0 | the tables above |
| `uv run --frozen --offline python delisted.py` | 0 | the six lines above |
| After the two new files and the index row: `make -C <repo> UV=… check`, `timeout 900` | 0 | the same five lines, `179 files already formatted` |
| `make -C <repo> LOAD_ENV=: UV=… test`, `timeout 600` | 0 | `798 passed, 102 skipped in 28.34s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.41ms` |
| `git diff --check`; `git diff --no-index --check /dev/null <file>` for the two new files | 0; 1, 1 | no whitespace error; nothing printed (the sides differ) |
| trailing-space grep over the two new files and `docs/worklog.md` | 1 | no match |
| relative-link check over the two new files and `docs/worklog.md` (`check_links.py` in the scratchpad) | 0 | `71 relative links checked, 0 missing` |
| `git diff HEAD \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on the two new files | 1 (count 0); 0 | no marker: 0 in the preparation text, 2 in this entry, both its own mentions of the word |
| After this table: `make -C <repo> UV=… check`; `git diff --check`; the trailing-space grep; the relative-link check | 0; 0; 1; 0 | the same five lines with `179 files already formatted`; no whitespace error; no match; `71 relative links checked, 0 missing` |
| `git commit` (the preparation text, this entry, the index row); `git push origin main` | 0; 0 | `fb7fb5f`; `3d8de6d..fb7fb5f  main -> main`, `HEAD` equal to `origin/main` |
| `gh run watch 36709527831 --exit-status`; `gh run view 36709527831 --json status,conclusion,headSha` | 0; 0 | `completed success` on `fb7fb5f9274c1882bf6943b4125021afc3eaf707` |
| `gh run view 36709527831 --log`, the result lines | 0 | Ruff `All checks passed!`, `179 files already formatted`, mypy `Success: no issues found in 87 source files`, the `Validated …` line, `All matched files use Prettier code style!`, `798 passed, 102 skipped in 50.37s` |
| After these rows: `make -C <repo> UV=… check`; `git diff --check`; the trailing-space grep and the relative-link check on this entry | 0; 0; 1; 0 | the same five lines with `179 files already formatted`; no whitespace error; no match; `4 relative links checked, 0 missing` |

## Not done

- **The commit that records the push and the CI run** is pushed without its own CI result
  being recorded here.
- **The brief for the next session is not versioned;** it lives under `~/.claude/plans/`, as
  the earlier briefs do.
- **`make test` with the database, `make web-build`, `make web-test`, `make compose-check`:**
  not run. No code, web or Compose file changed today, and the Compose database is stopped;
  the database run of this test tree is the one recorded on 2026-09-27 (`900 passed`).
- **The commits went to `main` directly,** without a branch, as every earlier commit of this
  repository did.
- **Whether the pending answer of #16 has arrived was not asked before writing.** The text
  assumes it has not and says which sections a new first setup would change.
- **No vendor was researched.** Coverage, prices and licence terms are questions in the text,
  not answers. The dates of sector-taxonomy and proxy-fund changes were not checked.
- **The re-based revisions proposed for the share-unit problem were not probed** on a
  synthetic split; that belongs to sub-issue (a).
- **`sigma`, `rho` and the signal rate are placeholders.** Only real history gives them, and
  no real bar was read.
- **The assessment's third work item** (the owner round on the four engine decisions), the
  golden-master re-pin protocol, the small fixes and the three unpinned comparison edges were
  not touched.
- **The probe scripts are not versioned;** they sit in the session scratchpad, and their
  output above is the record.
- **`ponytail:` markers:** none added.
