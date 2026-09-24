# Versioned setups

`base_reclaim_v1.json` is the single setup of the MVP
([`docs/design/03-funnel-and-reclaim.md`](../docs/design/03-funnel-and-reclaim.md),
[#3](https://github.com/onurqnel/swing-trade/issues/3)). Every tunable number of
the initial universe and stages 1-5 lives in this file, never in code, a prompt
or an instruction file; the engine reads it through
`swing.infrastructure.setups.load_setup_file`, which validates the file against
[`schemas/setup.schema.json`](../schemas/setup.schema.json) and then
`swing.calculation.setup.setup_definition_from_document`, which reads every
threshold under decimal-v1 (at most eight decimals, renderable at the
28-digit precision; #15) and recomputes the hash.

## File format

- Identity: `setup_id` (`base_reclaim`) and `setup_version` (`v1`); the file is
  named `<setup_id>_<setup_version>.json`. `SetupInstance` and every computed
  value carry these two names.
- Approval metadata: `status` (`hypothesis`, `approved`, `retired`) and an
  `approval` block with `approved_by`, `approved_at` (both null until the owner
  reviews) and a note. `base_reclaim_v1.json` is an unreviewed hypothesis; the
  engine records the status and does not refuse it.
- Validity bounds: `validity.valid_from` and `valid_to` (instant text under
  utc-v1); `evaluate_daily` rejects an `as_of` outside `[valid_from, valid_to)`.
- `numeric_policy_version`: `decimal-v1`.
- `definition`: the hashed rule set, one object per stage (`universe`,
  `sector`, `leader`, `consolidation`, `accumulation`, `setup`, `ranking`,
  `price_bases`). Thresholds are decimal text with at most eight decimals
  (`"0.55"`, never a JSON number; the schema refuses finer text and, since #15,
  the builder refuses finer or wider text), windows are integers, the rounding
  and tie rules are enumerations, and
  `universe.instrument_types` is the list of instrument types the universe
  admits (every other type fails with `universe_instrument_type_excluded`).
  Since #10 the "positive RS20" rule is the threshold
  `sector.min_relative_strength` (strictly above it) and nothing about the
  rules lives in code.
- `definition_hash`: sha256 of the canonical JSON (sorted keys, no whitespace,
  ASCII) of the `definition` object only. Metadata changes keep the hash; a
  changed threshold changes it and is a new definition, a changed rule a new
  setup version.

## Deterministic rules fixed in v1 (owner decisions of 2026-09-11)

- Leader count `= ceil(share × members of the sector's universe)`; members are
  ranked by relative R60 descending, then `instrument_id` ascending; the cut is
  a strict count.
- Sector selection: sectors with positive RS20 and breadth at least
  `min_breadth_share`, ordered by RS20 descending then sector id, at most
  `max_sectors`.
- Ranking of survivors: sector relative strength, relative return and median
  dollar volume descending, base width ascending, then `instrument_id`; at
  most `max_rows` rows are displayed and the rest are recorded as beyond the
  limit.
- Windows are the last n sessions of the session list; a gap makes the feature
  UNKNOWN. A zero denominator is UNKNOWN. Price bases: `levels`
  split-adjusted, `returns` total-return, `dollar_volume` raw.
- Cross-field rules the schema cannot express are enforced by the builder: a
  fast window is shorter than its slow window (`sma`, `atr`, `volume`),
  `approved_by` and `approved_at` are set together, `valid_to` follows
  `valid_from`.
