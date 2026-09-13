# 2026-09-13: Issue #12 follow-ups filed or folded into #5

## Work

- On the owner's instruction of 2026-09-13 ("do not start developing #5 but
  file or fold into #5" the six follow-ups the #12 review named), each item
  was reproduced or re-read before it was written up, then filed as its own
  issue or folded into #5 as a comment. Nothing in the tree changed but this
  entry and its index row; no work-order document was edited, because the
  placement of the new issues is the owner's decision (as with #11 and #12).
- Measured first (`.tools/bootstrap/bin/uv run --frozen --offline python`,
  scratch `probe_followups.py` and `probe_threshold.py`, on `main` at
  `362216e`): `setup_definition_from_document` accepts
  `universe.min_raw_close = "5.000000001"` once the definition hash is
  recomputed (exponent −9); `Decimal("5.00000000") < threshold` is True while
  `canonical_numeric_text` renders both as `5.00000000` (the setup schema's
  `decimal` pattern protects files, so only the programmatic path is open);
  `make_corporate_action_revision` accepts `amount_text="0.123456789"`
  (`parse_corporate_actions_file` bounds file text through the price
  grammar); `f"{'run-a:b'}:{'c'}" == f"{'run-a'}:{'b:c'}"` is True. Read
  from the tree: `setups/base_reclaim_v1.json` has no threshold with more
  than eight decimals; issues #5, #6 and #7 (data, not instructions) mention
  none of the six items; the repository's issues carry no labels.
- Filed: #13 "[MVP P1] Declare a session's stage-6 data complete from the
  calendar close and the completion wait (follow-up to #12)" with the three
  decisions the owner must take before code (the completeness instant, the
  meaning of a minute arriving after it, where the completion wait lives),
  depending on #7; #14 "[MVP P2] One InputKind vocabulary across the manifest
  schema, ingestion and the contracts (follow-up to #12)"; #15 "[MVP P2] Apply
  the eight-decimal contract bound to setup thresholds and dividend amounts
  (follow-up to #12)". Each body has context with the reproduced facts, in and
  out of scope, acceptance criteria, dependencies, definition of done and a
  suggested placement.
- Folded into #5 (one comment, issuecomment on #5): the stage-6 states that
  are not final (`interval_missing`, `interval_pending`) and the two ways to
  represent finality, the first recommended; the `setup_instance_id` join
  colliding on a `:` in the run id, with the minting and contract options;
  the `select_bars` watchlist filter as a measure-first performance item
  against #6's ≤ 10 s target.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline python probe_followups.py` (scratch) | 0 | dividend amount `0.123456789` accepted; `setup_instance_id` collision `run-a:b:c == run-a:b:c -> True`; the first threshold probe failed on the definition hash (`ContractError … a changed threshold is a new hash`), proving nothing, and was redone |
| `uv run --frozen --offline python probe_threshold.py` (scratch, hash recomputed) | 0 | `.universe.min_raw_close` accepted `5.000000001` (exponent −9), rendered `5.00000000`, `close < threshold: True`, document shows the same value for both |
| `gh issue view {5,6,7}` and `gh issue list --state open` | 0 | bodies read; open issues #5, #6, #7, #8 before filing |
| `gh issue create` ×3 | 0 | https://github.com/onurqnel/swing-trade/issues/13, /14, /15 |
| `gh issue comment 5 --body-file …` | 0 | issuecomment-5656108683 |
| `git diff --check` | 0 | no whitespace errors |

Not run: `make check`, `make test`, `make web-build`, `make web-test`,
`make compose-check`; no source, test or configuration file changed.

## Not done

- This entry and its index row were committed and pushed on the owner's
  instruction ("commit push"); the CI run for that commit is not watched. No
  work-order placement of #13–#15 in `docs/design/06-mvp-scope.md`, the design
  README or the root `CLAUDE.md` (the owner decides).
- No comment on #7 about #13's dependency; #13 names #7 in its Dependencies,
  and GitHub links the reference.
- #5 itself is untouched, as instructed.
