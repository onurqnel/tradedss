"""The pipeline's end-to-end golden masters: regression pins the engine produced, never
independent derivations.

`BASELINE_RESULT_HASH` is the sha256 of the demo fixture's `canonical-output-v1` document, which
`swing demo` reproduces, measured on the `test_replay.py` original path of tree `c8d0ed8`, before
the replay code existed (37,439 canonical bytes, worklog 2026-09-13).

`LEADER_RECLAIM_RESULT_HASH` is the sha256 of the `canonical-output-v2` document of the
`leader_reclaim` dataset under `setups/leader_reclaim_v1.json` at the README's cutoffs (26,497
canonical bytes), measured by `sha256sum` of an end-to-end run's `result.json` (worklog
2026-10-15); the offline original run of `test_leader_reclaim_fixture.py` writes the same bytes.
Its hand values stay in `fixtures/leader_reclaim/README.md` and the tests that read it.

`MOMENTUM_BREAKOUT_RESULT_HASH` is the sha256 of the `canonical-output-v3` document of the
`momentum_breakout` dataset under `setups/momentum_breakout_v1.json` at the README's daily cutoff
(26,826 canonical bytes), as an end-to-end run's `result.json` and the offline original run of
`test_momentum_breakout_fixture.py` both write it; two runs from fresh archives compare equal.
Its hand values stay in `fixtures/momentum_breakout/README.md` and the tests that read it.
"""

BASELINE_RESULT_HASH = "aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5"
LEADER_RECLAIM_RESULT_HASH = "7a16b6327307dde2fe35e22479675301835907749b041a875a63a727cfe40c3b"
MOMENTUM_BREAKOUT_RESULT_HASH = "f350be22b50fbc45254aec2dc59d58ad2473033fda5c81c312e359481d1c061e"
