# Independent numeric references

Create small hand-checked inputs and expected results while the MVP is being
implemented. Cover price bases, information cutoffs, sessions, unknown data,
the distinction between first breakout and reclaim, immutable revisions,
ranking, and canonical replay hashes.

Do not generate expected results with the same implementation under test. This
rule also applies to the existing files: the expected values are derived by
hand from the half-even rounding rule, UTC offset arithmetic, and ISO 8601 text
rules; only a single test pins `datetime.fromisoformat` behaviour for CPython
itself.

This directory currently pins only the contract policies:

- `test_decimal_v1_contract.py` verifies the `decimal-v1` context, the
  eight-digit quantize limit, canonical text, `NaN`/infinity rejection, and
  signed zero.
- `test_utc_v1_contract.py` verifies `utc-v1` naive rejection, UTC
  normalisation, canonical time text, unknown time staying `None`, the
  fraction/offset/grammar rejections and canonical text round-trip for
  `parse_instant_text`, and that an offset exceeding the `datetime` range is a
  `TimePolicyError`.

There is still no business behaviour test for the numeric engine or replay;
these policy tests do not prove return, indicator, ranking, or replay
correctness.

## Priority numeric checks

The six priority checks of the design (formerly section 8.7 of the Turkish
design document, lines 427–432; the acceptance criteria they feed are in
[`docs/design/06-mvp-scope.md`](../../docs/design/06-mvp-scope.md)) are the
first business-behaviour tests this directory must gain. None of them exists
yet. The owning issue writes the expected values by hand and never changes an
existing expected value in the same change as the code it checks.

| Check | Owning issue |
|---|---|
| Return, ATR and dollar volume against hand-computed OHLCV examples | [#3](https://github.com/onurqnel/swing-trade/issues/3); the independently documented examples come from [#2](https://github.com/onurqnel/swing-trade/issues/2) |
| Price-basis consistency on split and dividend examples: split-adjusted, total-return and raw dollar volume stay distinct, and an unresolved split cannot trigger | #3 for the daily rules, with fixtures from #2; [#4](https://github.com/onurqnel/swing-trade/issues/4) for the intraday veto |
| Holiday, early close (13:00), DST and open-bar behaviour: 13 / 7 / 0 closed 30-minute intervals derived from the versioned calendar | [#7](https://github.com/onurqnel/swing-trade/issues/7) for the calendar and DST boundaries; #4 for open bars and session tests |
| Appending future data never changes a past result | #3 for the pinned daily evaluation; [#6](https://github.com/onurqnel/swing-trade/issues/6) end to end |
| A later correction never changes a replay under the old manifest | #4 for the replay contract; #6 end to end |
| Identical inputs give identical candidate order, events and canonical result hash | #2 for identical bytes creating no duplicate revision; #4 for the canonical comparison and idempotency key; #6 end to end |

Verification responsibilities live in separate places:

- [`tests/typecheck/`](../typecheck/) verifies the raw/computed type boundary
  with the strict mypy check inside `make check`.
- [`web/playwright.config.ts`](../../web/playwright.config.ts) defines the real
  FastAPI/proxy and desktop/mobile environment for `make web-test`. The
  `web/tests/` directory it expects does not currently exist; test listing
  returns zero scenarios.

These checks do not prove return, indicator, candidate ranking, or replay
correctness. When the numeric implementation arrives, the independent reference
values are still kept in this directory.
