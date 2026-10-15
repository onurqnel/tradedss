# Versioned setups

`base_reclaim_v1.json` is the first versioned setup
([`docs/design/03-funnel-and-reclaim.md`](../docs/design/03-funnel-and-reclaim.md);
ADR ["Daily funnel and `base_reclaim_v1`"](../docs/architecture-decisions.md#daily-funnel-and-base_reclaim_v1-2026-09-11)).
`leader_reclaim_v1.json` (#42) is the second, the main setup of
[design 07](../docs/design/07-leader-reclaim.md): a `hypothesis` under every
optional key below, whose approval note names each number's source, with its
own dataset `fixtures/leader_reclaim/`.
Every tunable number of the initial universe and stages 1-5 lives in these files,
never in code, a prompt or an instruction file; the engine reads it through
`swing.infrastructure.setups.load_setup_file`, which validates the file against
[`schemas/setup.schema.json`](../schemas/setup.schema.json) and then
`swing.calculation.setup.setup_definition_from_document`, which reads every
threshold under decimal-v1 (at most eight decimals, renderable at the
28-digit precision) and recomputes the hash.

Stage 6 reads no number from this file directly: it works on the setup
instances stage 5 froze, whose epsilon is `setup.epsilon_atr_multiple` times
the ATR over `setup.atr_window`. Its 30-minute timeframe, raw minute price
basis and 60-second completion wait are contract constants in
`swing.calculation.reclaim` (`RECLAIM_TIMEFRAME`, `RECLAIM_PRICE_BASIS`,
`RECLAIM_COMPLETION_WAIT`); `make_run_record` pins them in the hashed run
configuration and refuses any other value (ADR
["Stage-6 completeness instant"](../docs/architecture-decisions.md#stage-6-completeness-instant-2026-09-15-issue-13),
decision 2).

## File format

- Identity: `setup_id` (`base_reclaim`, `leader_reclaim`) and `setup_version`
  (`v1`); the file is named `<setup_id>_<setup_version>.json`. `SetupInstance`
  and every computed value carry these two names.
- Approval metadata: `status` (`hypothesis`, `approved`, `retired`) and an
  `approval` block with `approved_by`, `approved_at` (both null until the owner
  reviews) and a note. Both shipped files are unreviewed hypotheses; the
  engine records the status and does not refuse it.
- Validity bounds: `validity.valid_from` and `valid_to` (instant text under
  utc-v1); `evaluate_daily` rejects an `as_of` outside `[valid_from, valid_to)`.
- `numeric_policy_version`: `decimal-v1`.
- `definition`: the hashed rule set, one object per stage (`universe`,
  `sector`, `leader`, `consolidation`, `accumulation`, `setup`, `ranking`,
  `price_bases`), plus the optional `market` section (#35): an integer
  `index_ema_window` and a decimal-text `max_volatility_close`, both
  required when the section is present; a file without it, such as
  `base_reclaim_v1.json`, evaluates no market and keeps its hash; and the
  optional `gates` key (#36), whose one value `leader_and_market` names the
  leader stage and the market as the gates of stage 5 and so requires the
  market section (the schema's `dependentRequired`, the builder by name); a
  file without it keeps v1's gates, ranking and output, and its hash; and the
  optional `context` section (#37): eight integer windows, `ema_fast`,
  `ema_slow`, `relative_volume_window`, `adr_window`, `atr_window`,
  `return_window`, `jump_window` and `up_volume_window`, which requires the
  `gates` key (only `canonical-output-v2` rows carry the values); a file
  without it writes no context block and keeps its hash.
  Thresholds are decimal text with at most eight decimals
  (`"0.55"`, never a JSON number; the schema refuses finer text and the
  builder refuses finer or wider text), windows are integers ≥ 1,
  `leader.count_rounding` is `ceil` or `floor` (the share form; a leader
  section may instead name a fixed `count` and an `ema_window`, exactly one
  form per file, checked by the schema's `oneOf` and by the builder, #34),
  each tie breaker and
  `price_bases` entry admits only the one value this engine implements
  (another value is refused on load, so changing one needs a code change, not
  only a new setup file), and `universe.instrument_types` is the list of
  instrument types the universe admits (every other type fails with
  `universe_instrument_type_excluded`); the optional `universe.index_ids`
  (#40) is a non-empty list of distinct index ids, and a file without it,
  such as `base_reclaim_v1.json`, has no index gate and keeps its hash. The
  "positive RS20" rule is the
  threshold `sector.min_relative_strength` (strictly above it) and nothing
  about the rules lives in code. Four thresholds are reported in the
  canonical output under names other than their file keys:
  `sector.min_relative_strength` as `min_sector_relative_strength`,
  `leader.share` as `leader_share`, the count form's `leader.count` as
  `max_leaders` (unit `count`) and `accumulation.min_ratio` as
  `min_accumulation_ratio` (each rule's `thresholds()` in
  `swing.calculation.setup`). The reported names are output vocabulary, not a
  rule: the file keys and `definition_hash` are unchanged.
- `definition_hash`: sha256 of the canonical JSON (sorted keys, no whitespace,
  ASCII) of the `definition` object only. Metadata changes keep the hash; a
  changed threshold changes it and is a new definition, a changed rule a new
  setup version. How storage treats a changed hash:
  [Publishing a new version](#publishing-a-new-version).

## Deterministic rules fixed in v1 (owner decisions of 2026-09-11)

- Leader count `= ceil(share × members of the sector's universe)`; members are
  ranked by relative R60 descending, then `instrument_id` ascending; the cut is
  a strict count. Under the count form (#34, design 07) the count is the
  file's `count`, cut by the same rule, and the trend check is the one strict
  leg `C > EMA_n`, with `EMA_n` design 07's seeded recursion over `5n` closes;
  an EMA that cannot be computed is UNKNOWN.
- Under `universe.index_ids` (#40, design 07 "Universe"), the universe
  checks right after the instrument type that the stock holds a binding to
  a named index valid and known at `as_of` (`known_at ≤ as_of`,
  `valid_from ≤ as_of < valid_to`), of each binding's rows the one learned
  last; without one it fails with `universe_not_index_member`, and a run
  with no index-membership source leaves it UNKNOWN
  `index_membership_unknown` naming `index_membership`, unless a known
  universe failure decides it. Two rows of one binding learned by the cutoff
  at the same instant with different ends are refused. The key records no value and
  reports no threshold.
- Under the market section (#35, design 07 "Market gate"), stage 5 checks
  right after the prior stages that the index closes above its
  `EMA_index_ema_window` and the volatility index below
  `max_volatility_close`, both strict, once per run from the cutoff session's
  split-adjusted bars ready at `as_of`, never the session before. A known
  failure wins (`market_index_not_above_ema`, then
  `market_volatility_not_below_max`); otherwise a value that cannot be
  determined, an index or volatility id not supplied included, makes the
  market UNKNOWN `bars_missing`, and stage 5 reports it in its check order.
  Every stage-5 evaluation records `market_index_close`,
  `market_index_ema_<n>` and `volatility_close`, or names in `missing` the
  ones that cannot be determined, and reports the threshold
  `max_volatility_close` (unit `price`).
- Under `gates` `leader_and_market` (#36, design 07 "Stage 5, ranking and
  stage 6"), stage 5 reads only stage 2 among the prior stages, beside the
  market, split, next-session and feature checks. Stages 1, 3 and 4 are
  still evaluated and recorded with their thresholds, and the pivot distance
  is recorded with `max_pivot_distance` reported, but none of them decides
  stage 5: they are zero-weight context. The survivors are ranked by relative
  return descending, then `instrument_id`; a row's sector relative strength
  and base width are context that may be unknown (null in the row), and the
  result names `canonical-output-v2`.
- Under the context section (#37, design 07 "Context (zero weight)"), each
  displayed row carries a `context` block computed after the ranking, its
  names following the windows: `distance_to_ema_<n>` for both EMA windows
  (`C_d / EMAn − 1`), `relative_volume_<n>` (`V_d` over the mean volume of
  the n sessions before, split-adjusted shares), `adr_pct_<n>` (the mean of
  `H/L − 1`), `atr_pct_<n>` (`ATRn / C_d`), `relative_return_vs_market_<n>`
  (`Rn` of the stock minus `Rn` of the run's market index, total return),
  `largest_jump_<n>` with `largest_jump_<n>_date` and
  `largest_jump_<n>_relative_volume_<m>` (the largest one-session total
  return, compared at eight decimals with a tie to the later session), and
  `sector_proxy_up_volume_share_<n>` (stage 4's formula on the row's sector
  proxy, an up-volume share, never "money flow"). Each entry carries its
  value (an eight-decimal number with unit `ratio`, the date with unit
  `date`) or null with its own name in `missing`; none filters, ranks or
  is frozen.
- Sector selection: sectors with positive RS20 and breadth at least
  `min_breadth_share`, ordered by RS20 descending then sector id, at most
  `max_sectors`; a passing sector that an UNKNOWN sector could still outrank at
  the cut is UNKNOWN, not selected (ADR
  ["Stage-1 sector cut UNKNOWN"](../docs/architecture-decisions.md#stage-1-sector-cut-unknown-2026-09-30-issue-19)).
- Ranking of survivors without `gates`, in the order of
  [01 "Deterministic ranking"](../docs/design/01-architecture.md#deterministic-ranking):
  sector relative strength descending, relative return descending, base width
  ascending, median dollar volume descending, then `instrument_id`; at most
  `max_rows` rows are displayed and the rest are recorded as beyond the limit.
- Windows are the last n sessions of the session list; a gap makes the feature
  UNKNOWN. A zero denominator is UNKNOWN. Price bases: `levels`
  split-adjusted, `returns` total-return, `dollar_volume` raw.
- Cross-field rules the schema cannot express are enforced by the builder: a
  fast window is shorter than its slow window (`sma` in the share form,
  `atr`, `volume`, the context section's `ema` pair),
  `approved_by` and `approved_at` are set together, `valid_to` follows
  `valid_from`.

## Publishing a new version

A new version is a new file `<setup_id>_<setup_version>.json`; the schema
admits `setup_version` values `v1`, `v2`, … (`^v[1-9][0-9]*$`). What the code
does with it:

- Storage keys a setup version by `setup_id` and `setup_version` and compares
  only `definition_hash`: storing a run whose file carries another hash under
  a pair the database already holds raises `StoredRecordConflict`, and the
  run's transaction stores nothing
  (`swing.infrastructure.database.ensure_setup_version`; ADR
  ["Demo CLI, run persistence and reports"](../docs/architecture-decisions.md#demo-cli-run-persistence-and-reports-2026-09-13-issue-5),
  decision 7). A changed threshold therefore ships under a new
  `setup_version`, for example `base_reclaim_v2.json`.
- As for v1, `status` stays `hypothesis` and `approved_by`/`approved_at` null
  until the owner reviews the file; the owner approves a version in place,
  and the approval lies outside the hash. The builder recomputes
  `definition_hash` and refuses a file whose recorded hash differs.
- `swing demo --setup <file>` evaluates a file other than the default named
  by `swing demo --help`. A new version applied to past cutoffs is a
  historical experiment (run mode 2 in
  [design 02](../docs/design/02-data-model.md#run-modes)), kept apart from the
  original run ([`src/swing/replay/CLAUDE.md`](../src/swing/replay/CLAUDE.md)).
- `make config-check` validates only the payloads named in `PAYLOAD_PATHS` of
  `scripts/check_scaffold.py` ([`schemas/README.md`](../schemas/README.md)),
  and `tests/reference/test_setup_definition.py` pins each shipped file and its
  hash, so a new file is covered by neither until they name it; its tests follow the
  root [`CLAUDE.md`](../CLAUDE.md) "Tests and evidence".

The rules that bind the new values: no threshold, window or pivot is
re-derived from what price did afterwards
([03 "Calibration and measurement"](../docs/design/03-funnel-and-reclaim.md#calibration-and-measurement-post-mvp-research)),
and an LLM draft reaches a setup only through human review
([04 step 6](../docs/design/04-source-ingestion.md#text-pipeline-six-steps)).
