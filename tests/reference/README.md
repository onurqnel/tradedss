# Independent numeric references

Expected values follow root [`CLAUDE.md`](../../CLAUDE.md#tests-and-evidence) "Tests and
evidence". Each module's docstring names where its hand values come from; a "worklog YYYY-MM-DD"
there resolves with `git show docs-archive-2026-10:docs/worklog/`, else the tag
`docs-archive-2026-10-18`.

The regression pins the engine or the renderer produced (`golden_master.py`, the demo report bytes
in `test_reporting.py`) change only in their own change, after the owner has reviewed the
`compare_documents` difference
([Golden masters](../../docs/current-decisions.md#replay-and-verify)). Tests marked `postgres` need `POSTGRES_*` for a local PostgreSQL
([Local database](../../docs/development.md#local-database)).

## Priority numeric checks

| Check | Tests |
|---|---|
| Return, ATR and dollar volume against hand-computed OHLCV examples | `test_daily_features.py`, `test_daily_funnel.py`, `test_fixture_reference_examples.py` |
| Price bases on split and dividend examples; an unresolved split cannot trigger | `test_daily_funnel.py`, `test_reclaim.py` |
| Holiday, 13:00 early close, DST and open bars: 13 / 7 / 0 closed 30-minute intervals | `test_session_calendar_v1_contract.py`, `test_sessions.py`, `test_aggregation.py`, `test_reclaim.py` |
| The evening job's window, from `d`'s 20:15 final instant to the next open, across a holiday, a 13:00 close and both DST changes | `test_session_calendar_v1_contract.py`, `test_evening_job.py` |
| Appending future data never changes a past result | `test_daily_funnel.py`, `test_mvp_acceptance.py` |
| A later correction never changes a replay under the old manifest | `test_replay.py`, `test_mvp_acceptance.py` |
| Identical inputs give identical order, events and result hash | `test_fixture_ingestion.py`, `test_reclaim.py`, `test_replay.py`, `test_cli_demo.py`, `test_mvp_acceptance.py` |
| Forward returns across a holiday and an early close, a dividend, the controls, the Newey–West standard error and the verdict | `test_forward_measure.py`, `test_cli_measure.py` |
| A breakout signal's entry session: not triggered, entered at the trigger or a gap's open, stopped the same session at −1, across a holiday, pending and unknown | `test_breakout_entry.py` |
| A breakout signal's exits: the stop and a gap through it, half sold at the third session's close with the stop at the entry price, the trail exit at the next open, open, pending and unknown, splits and the average's closes, the result quantized once | `test_breakout_exits.py` |

`tests/typecheck/` holds the mypy fixtures for the raw/computed type boundary and the exhaustive
`InputKind` match. A green run proves no rule's economic value.
