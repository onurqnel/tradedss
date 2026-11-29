# Versioned setups

`base_reclaim_v1.json` ([design 03](../docs/design/03-funnel-and-reclaim.md)),
`leader_reclaim_v1.json`, the main setup ([design 07](../docs/design/07-leader-reclaim.md), dataset
`fixtures/leader_reclaim/`), and `momentum_breakout_v1.json`
([design 08](../docs/design/08-momentum-breakout.md), dataset `fixtures/momentum_breakout/`).
Every tunable number of the universe and stages 1-5 lives in these
files, never in code, a prompt or an instruction file. `swing.infrastructure.setups.load_setup_file`
validates a file against [`schemas/setup.schema.json`](../schemas/setup.schema.json), then
`swing.calculation.setup.setup_definition_from_document` reads every threshold under decimal-v1 and
recomputes the hash. Stage 6 reads no number from these files: its timeframe, price basis and
completion wait are contract constants in `swing.calculation.reclaim`.

## File format

- Identity: `setup_id` and `setup_version` (`v1`); the file is named
  `<setup_id>_<setup_version>.json`.
- Approval: `status` (`hypothesis`, `approved`, `retired`) and `approval` with `approved_by`,
  `approved_at` (null until the owner reviews) and a note. The engine records the status and does
  not refuse a hypothesis.
- Validity bounds: `validity.valid_from` and `valid_to` (utc-v1 text); `evaluate_daily` rejects an
  `as_of` outside `[valid_from, valid_to)`.
- `numeric_policy_version`: `decimal-v1`.
- `definition`: the hashed rule set, one object per stage (`universe`, `sector`, `leader`,
  `consolidation`, `accumulation`, `setup`, `ranking`, `price_bases`), and the optional keys:
  `market` (`index_ema_window`, `max_volatility_close`), `gates` (`leader_and_market`, requires
  `market`; `move_and_base`, design 08), `context` (eight windows, requires `gates`),
  `universe.index_ids` and `sizing` (`account_size`, `risk_per_trade`, `max_position`: decimal
  text, read by no stage; an account above 0, a risk above 0 and below 1, a position above 0 and at
  most 1). A file without
  an optional key keeps its behaviour and its hash.
- Thresholds are decimal text with at most eight decimals (`"0.55"`, never a JSON number), windows
  are integers ≥ 1, `leader.count_rounding` is `ceil` or `floor` (or a leader section names a fixed
  `count` and an `ema_window`: exactly one form per file), and each tie breaker and `price_bases`
  entry admits only the one value this engine implements. The "positive RS20" rule is the threshold
  `sector.min_relative_strength` (strictly above it).
- Cross-field rules the builder enforces: a fast window is shorter than its slow window (`sma` in
  the share form, `atr`, `volume`, the context `ema` pair), `approved_by` and `approved_at` are set
  together, `valid_to` follows `valid_from`.
- `definition_hash`: sha256 of the canonical JSON of `definition` only. Metadata changes keep it; a
  changed threshold is a new definition, a changed rule a new setup version.

## Publishing a new version

- A new version is a new file `<setup_id>_<setup_version>.json` (`^v[1-9][0-9]*$`); a changed
  threshold ships under a new version.
- It starts as `hypothesis` with null approval; the owner approves in place (outside the hash).
- `swing demo --setup <file>` evaluates it; applied to past cutoffs it is a historical experiment
  ([design 02 run modes](../docs/design/02-data-model.md#run-modes)), kept apart from the original
  run.
- Add the file to `PAYLOAD_PATHS` in `scripts/check_scaffold.py` and pin it in
  `tests/reference/test_setup_definition.py`; neither covers it until it is named there.
- No threshold, window or pivot is re-derived from what price did afterwards
  ([03 "Calibration and measurement"](../docs/design/03-funnel-and-reclaim.md#calibration-and-measurement-post-mvp-research)),
  and an LLM draft reaches a setup only through human review.
