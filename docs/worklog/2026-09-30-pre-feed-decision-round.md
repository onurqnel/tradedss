# 2026-09-30: Owner round on the four pre-feed engine decisions and the two comparison edges

## Work

- **Trigger.** The owner ran the brief `~/.claude/plans/pre-feed-engine-decisions-prompt.md`, the
  third work item of the 2026-09-27 assessment
  ([section 8](../reviews/2026-09-27-project-assessment.md#8-three-next-work-items)). Not issue
  work; the brief was the spec. Decisions and documents only: no file under `src/`, `tests/`,
  `setups/`, `migrations/`, `schemas/`, `fixtures/` or `scripts/` changed, and #16 was not
  edited. `main` was at `ac8c04b`, equal to `origin/main`, with a clean tree.
- **Read**, at `ac8c04b`: the last two worklog entries, the assessment's findings 7, 8, 10 and
  11, the ADR sections of #3, #10, #4, #5 and #13, sections 2.6, 2.7 and 5.1 of the
  [preparation text](../reviews/2026-09-30-issue-16-preparation.md), and the cited lines of
  `aggregation.py`, `reclaim.py`, `funnel.py`, `series.py`, `contracts.py`,
  `infrastructure/finality.py`, `infrastructure/results.py`, `infrastructure/database.py`,
  `reporting/model.py`, `migrations/0006_stage6_completeness.sql` and `test_daily_funnel.py`.
- **Measured before any question.** Six scratch scripts, run with
  `uv run --frozen --offline python`. They import the helpers of `test_reclaim.py` and
  `test_daily_funnel.py` and call the engine under the shipped setup file. Every output the
  brief quotes was reproduced; the differences are additions, listed per decision.
  - **Decision 1, a minute with no trade** (`p1_no_trade_minute.py`). Hand session
    13:30–16:00Z, completeness instant 16:01:00Z, P 50.00, ε 0.20; the fixture at its stage-6
    cutoff 2026-08-28T20:05Z.

    ```text
    closes ['50.30', '49.70', '50.30', '50.40', '50.40']; minutes: 150 after removing 14:17Z: 149
    all 150 minutes, cutoff 16:01:00Z       reclaimed/pass/None available=5/5 events=1 final=True
    minute 14:17Z absent, cutoff 16:00:30Z  above/unknown/interval_pending available=3/5 missing=['14:00', '15:30'] final=False
    minute 14:17Z absent, cutoff 16:01:00Z  invalid/fail/interval_missing available=4/5 missing=['14:00'] events=0 final=True
    a zero-volume minute revision is accepted by make_bar_revision: volume = 0
    14:17Z filled, volume 0 at 49.70, 16:01 reclaimed/pass/None available=5/5 events=1 final=True
    fixture, all minutes:                   SYN-A1 reclaimed/pass 13/13; SYN-A2 expired/fail/session_ended 13/13
    SYN-A1 minute 14:03Z absent:            SYN-A1 invalid/fail/interval_missing 12/13 missing=['14:00'] events=0
    SYN-A1 minute 17:42Z absent:            SYN-A1 reclaimed/pass 12/13 events=1 (the hole lies after the event)
    SYN-A2 minute 17:42Z absent:            SYN-A2 invalid/fail/interval_missing 12/13 missing=['17:30']
    ```

    Added to the brief: the bar contract already accepts a volume of 0, so a vendor that emits
    a bar for a minute without a trade needs no engine change.
  - **Decision 2, a gap becomes FAIL** (`p2_history_gap.py`). The fixture, 260 closed sessions
    at the cutoff, `min_history_sessions` 200. Every row kept `leader_count` 2 and the watchlist
    `SYN-A1`, `SYN-A2`.

    ```text
    fixture as shipped                                  SYN-A pass breadth=8/9=0.88888889
    SYN-A3 earliest 60 sessions absent, all bases       universe=pass history=200              breadth=8/9
    SYN-A3 earliest 61 sessions absent, all bases       universe=fail/universe_history_short history=199 breadth=7/8=0.87500000
    SYN-A5 earliest 61 sessions absent, all bases       universe=fail/universe_history_short history=199 breadth=8/8=1.00000000
    SYN-A3 earliest 61 absent, total_return only        universe=fail/universe_history_short history=199 breadth=7/8
    SYN-A3 61 scattered holes (every 3rd of first 183)  universe=fail/universe_history_short history=199 breadth=7/8
    SYN-A3 60 scattered holes (every 3rd of first 180)  universe=pass history=200              breadth=8/9
    SYN-A3 last 5 sessions absent                       universe=unknown/bars_missing history=255 missing=['raw_close', 'median_dollar_volume_20'] breadth=7/8
    SYN-A3 last 61 sessions absent                      universe=fail/universe_history_short history=199 breadth=7/8
    ```

    Added: one basis is enough, scattered holes count like leading ones, and an UNKNOWN
    universe row leaves the sector population as a FAIL row does.
  - **Decision 3, final before the completeness instant** (`p3_finality.py`, case H in
    `p5_edges.py`). The hand session; `final` is `stage6_finality` of the triple.

    ```text
    A. minutes ready 10 s after their end; a correction of minute 15:59Z ready at 16:00:45Z
      16:00:30Z expired/fail/session_ended final=True -> 16:00:50Z reclaimed/pass final=True (16:05Z the same)
    B. the reverse
      16:00:30Z reclaimed/pass final=True -> 16:00:50Z expired/fail/session_ended final=True (16:05Z the same)
    C. ready 60 s after the end (the fixture's timing); a correction of minute 14:29Z ready at 15:15Z
      15:10Z reclaimed/pass 3/5 events=1 final=True -> 15:20Z above/unknown/interval_pending events=0 final=False -> 16:05Z expired/fail/session_ended
    D. base_broken; a correction of minute 14:29Z ready at 15:15Z
      15:10Z invalid/fail/base_broken final=True -> 15:20Z reclaimed/pass events=1 final=True
    E. a minute at 13:00Z, before the open, ready at 15:15Z
      15:10Z reclaimed/pass final=True -> 15:20Z wait_above/unknown/session_unknown final=False (16:05Z the same)
    F. a split learned at 15:15Z, effective 2026-08-28
      15:10Z reclaimed/pass final=True -> 15:20Z invalid/fail/split_pending final=True
    G. the fixture: SYN-A1, a correction of minute 14:59Z (99.70 -> 99.90) ready at 16:08Z
      16:05Z reclaimed/pass 5/13 final=True, event 1aa36508894c at 16:00
      16:10Z above/unknown/interval_pending final=False, no event
      20:05Z expired/fail/session_ended 13/13 final=True, no event
    H. split known at 12:00Z, then a minute at 13:00Z ready at 15:15Z
      15:10Z invalid/fail/split_pending final=True -> 15:20Z wait_above/unknown/session_unknown final=False
    ```

    Added: the brief names RECLAIMED and EXPIRED; `base_broken` (D) and `split_pending` (H)
    reached before the instant change too, so every final triple does except
    `interval_missing`, which exists only from the instant on. G shows the case on the
    fixture's own minutes. That the stored `reclaim_observed` row survives was read, not run:
    `results.py:342-345` inserts with `ON CONFLICT (idempotency_key) DO NOTHING` and no run
    deletes an event.
  - **Decision 4, the sector cap** (`p4_sector_cap.py`). `evaluate_sectors` with S-A 0.05/0.80,
    S-B 0.04/0.70, S-C 0.02/0.60 (RS20/breadth), `max_sectors` 3.

    ```text
    S-U RS20 0.03, breadth unknown   S-C pass, selected, rank 3; S-U unknown/sector_breadth_unknown
    S-U RS20 0.03, breadth 0.80      S-C fail/sector_beyond_cap; S-U pass, rank 3
    S-U RS20 0.03, breadth 0.50      S-C pass, rank 3; S-U fail/sector_breadth_below_min
    S-U RS20 unknown, breadth 0.80   S-C pass, rank 3; S-U unknown/sector_proxy_missing
    S-U RS20 0.01, breadth unknown   S-C pass, rank 3; S-U unknown/sector_breadth_unknown
    fixture, one split-adjusted bar of SYN-A3 absent (2026-07-16, 30 sessions before the cutoff):
      SYN-A3 universe=pass; SYN-A unknown/sector_breadth_unknown breadth=None/9
      stage 1 (pass, fail, unknown) (9, 0, 0) -> (0, 0, 9); watchlist ['SYN-A1', 'SYN-A2'] -> []
    ```

    Added: the fifth row is decidable, because S-U cannot outrank S-C, and one hole of one
    member makes a whole sector UNKNOWN on the fixture.
  - **The two comparison edges** (`p5_edges.py`, `p6_successor.py`).

    ```text
    membership valid_to = T:   as_of T - 1 us -> 'S'; T -> None; T + 1 us -> None
    with a successor from T:   as_of T - 1 us -> 'OLD'; T -> 'NEW'; T + 1 us -> 'NEW'
    revision tie, content hashes equal: True
      original first: selected interval_end 13:31, 30-minute bar exists
      twin first:     selected interval_end 13:32, 30-minute bar absent
    ```
- **The round**, run with `mattpocock-skills:grilling` in three rounds of `AskUserQuestion`, in
  Turkish, each case shown before its question. Every answer was the recommended option except
  the first.

  | Question | Answer |
  |---|---|
  | Has #16's pending input arrived? Take decisions 1 and 3 anyway? | Not arrived; **decisions 1 and 3 deferred** |
  | Decision 2 | **Kept**; reopened together with #16's D6 |
  | Decision 4 | **Changed**: the cut becomes UNKNOWN |
  | The two comparison edges in this round? | Both |
  | Decision 4: which UNKNOWN sectors count | Those that could outrank the passing sector |
  | Decision 4: output contract version | `canonical-output-v1` stays |
  | Membership at `valid_to` | Half-open `[valid_from, valid_to)`, as coded |
  | Full tie of two revisions | Refused with a `ContractError` |
  | Golden-master re-pin protocol | Adopted now |
  | Where the tie is refused | `select_bars` |
  | Which issue carries the `valid_to` test | The comparison-edge issue |

- **Kept: decision 2.** The gap rule and the universe gate stay as the #3 and #10 sections
  record them. The reason given to the owner: both alternatives, counting an unknown member
  with bounds and a rule for the history tolerance, need to know whether a stock was listed at
  the cutoff. The engine has no listing date (`types.py:93-99`) and D6 decides it. With bounds
  before D6, a delisted stock would count as an unknown member for as long as it is UNKNOWN
  `bars_missing` (the "last 5 sessions absent" row). What #16's sub-issue (a) inherits: the
  tolerance is the number of closed sessions minus 200, so it is near zero at the first
  cutoffs of a research run, and a gap that becomes FAIL is reported as a decided candidacy
  (`reporting/model.py:919-951`), against design `03:192-195`.
- **Deferred: decisions 1 and 3**, until the input #16 waits on arrives, because it may
  replace stage 6. Nothing was decided. The measured facts stand for that round:
  - Decision 1: whether a vendor emits a bar for a minute without a trade is still unmeasured
    (preparation text, vendor question 7). If it does, the engine needs no change.
  - Decision 3: the caveat of the #13 section, "The fixture's bars are ready exactly 60 s after
    their end, so it cannot produce that case", is too narrow. With exactly that timing a
    RECLAIMED row is final at 15:10Z and open again at 15:20Z (case C), and the fixture's own
    `SYN-A1` does the same between 16:05Z and 16:10Z (case G). What avoids the case is the
    fixture run's cutoff, 20:05Z, after the instant 20:01Z. The candidate rule also has to
    cover `base_broken` and the split outcomes (cases D and H), not only RECLAIMED and EXPIRED.
    A change would touch `finality.py`, the 0006 CHECK and its tests, and no canonical byte.
- **Recorded.**
  - ADR: the section
    [Pre-feed decision round](../architecture-decisions.md#pre-feed-decision-round-the-sector-cut-two-comparison-edges-and-the-golden-master-re-pin-2026-09-30).
    Triggers: a fixed decision changes (the sector selection), and decisions the design leaves
    open are taken (the membership at `valid_to`, the full tie, the re-pin). It says that no
    code changed and that the older sentence holds until each issue lands.
  - [`docs/development.md`](../development.md): the re-pin rule, under "What a passing run does
    not prove".
  - [`docs/design/README.md`](../design/README.md#which-files-to-read-per-area): the section in
    the funnel row and in the replay row.
  - Two issue drafts outside the repository, not filed:
    `~/.claude/plans/issue-draft-sector-cut-unknown.md` and
    `~/.claude/plans/issue-draft-comparison-edges.md`, each with hand-computed reference
    cases, the open points for its own decision round and its dependencies.
- **One precision the lead added to the owner's answer.** The option read "two revisions equal
  on the three order keys whose fields differ are refused; an exact copy is not". The ADR
  bullet narrows "fields" to the ones the database compares on a re-delivery
  (`database.py:300-315`): among closed `ok` revisions with one content hash that is
  `interval_end`. `raw_object_hash` and `provider_available_at` are first-observation metadata
  there and make no conflict. The owner has not yet confirmed this wording.
- **Issues:** none filed or edited. **Work order:** no row added.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran under `ulimit -u 4000` (the session held 1,614
threads) and `timeout`.

| Command | Exit | Result |
|---|---|---|
| `git log --oneline`; `git status --short` at the start; `git rev-parse HEAD origin/main` | 0; 0; 0 | `ac8c04b` on top; clean; both `ac8c04bd992e699809714c50378b4fab086bc757` |
| `gh issue view 16 --repo onurqnel/swing-trade --json title,state,updatedAt,comments`; `gh issue list --state open` | 0; 0 | open, 0 comments, updated `2026-09-15T21:28:17Z`; #16 only |
| `uv run --frozen --offline python p1_no_trade_minute.py` | 0 | the decision-1 block above |
| `uv run --frozen --offline python p2_history_gap.py` | 0 | the decision-2 block above |
| `uv run --frozen --offline python p3_finality.py` | 0 | cases A–G above |
| `uv run --frozen --offline python p4_sector_cap.py` | 0 | the decision-4 block above |
| `uv run --frozen --offline python p5_edges.py`; `… p6_successor.py` | 0; 0 | case H and the two edge blocks above |
| After the documents: `make -C <repo> UV=… check`, `timeout 900` | 0 | Ruff `All checks passed!`, `180 files already formatted`, mypy `Success: no issues found in 87 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make -C <repo> LOAD_ENV=: UV=… test` (no `POSTGRES_*`, the CI form), `timeout 600` | 0 | `798 passed, 102 skipped in 35.42s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.57ms` |
| `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 1 | no whitespace error; nothing printed, exit 1 only because the sides differ |
| trailing-space grep over this entry, `docs/worklog.md`, the ADR, `docs/development.md` and `docs/design/README.md` | 1 | no match |
| relative-link check (`check_links.py` in the scratchpad) over the same five files | 1 | `190 relative links checked, 1 missing`: the offset pattern `Z`, `+hh:mm`, `-hh:mm` in the utc-v1 section, bracketed text that is not a link; every link this session added resolves |
| `git status --short`; `git diff -- src tests setups migrations schemas fixtures scripts \| wc -l` | 0; 0 | four modified documents and this entry; `0` |
| `git diff \| grep -c 'ponytail:'`; `grep -c 'ponytail:'` on this entry | 1 (count 0); 0 | no marker added; 2 in this entry, both its own mentions of the word |
| grep for `passw`, `secret`, `token`, `api key`, `PRIVATE` over `git diff HEAD` and this entry | 0; 1 | one match, a context line of `docs/development.md` naming `POSTGRES_PASSWORD` in prose; no value |
| After this table: `make -C <repo> UV=… check`; `git diff --check`; the trailing-space grep; the relative-link check | 0; 0; 1; 1 | the same five lines with `180 files already formatted`; no whitespace error; no match; `190 relative links checked, 1 missing`, the same non-link |

## Not done

- **Decisions 1 and 3** were not taken; the owner deferred them until #16's input arrives.
- **Decision 2's alternatives** were not taken; they are reopened with #16's D6.
- **No code and no test.** The sector cut, the tie refusal and the `valid_to` pin wait for
  their issues. Neither draft is filed, and no work-order row exists for them.
- **The re-pin sentence of `tests/reference/README.md`** is not written, because this session
  changed nothing under `tests/`; the comparison-edge draft carries it.
- **Design 02 and 03 are unchanged.** They describe the implemented behaviour; each draft
  lists its design edit.
- **The 2026-09-27 entry's "Not done" is not reworded.** Two of its three unpinned edges now
  have the owner's words in the ADR section; the third (`funnel.py:990`) needs none.
- **The grilling skill's closing confirmation** was not asked as a separate round; the owner
  reads the recorded answers in the session report.
- **Read, not run:** that a stored `reclaim_observed` event survives a later run without the
  event, and that a closed membership range would make two sectors valid at `T`. The "bounds"
  consequence on the fixture (`SYN-A2` becoming `leader_cut_unknown`, one watchlist row) is
  hand arithmetic, `ceil(0.20 × 10) = 2` with one unknown member, and the #10 section's own
  statement; no engine variant was written.
- **Unmeasured on real data:** how often a member's SMA50 window has a hole, which decides how
  often the new UNKNOWN cut appears; and the no-trade minute. No real bar was read.
- **`make test` with the database, `make web-build`, `make web-test`, `make compose-check`:**
  not run. No code, web or Compose file changed.
- **The probe scripts are not versioned;** they sit in the session scratchpad, and their
  output above is the record.
- **Commit and push:** on the owner's ask.
- **`ponytail:` markers:** none added.
