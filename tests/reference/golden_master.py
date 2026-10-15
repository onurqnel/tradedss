"""The pipeline's end-to-end golden masters, written once for every test that asserts them (#17,
#42).

`BASELINE_RESULT_HASH` is the sha256 of the fixture's `canonical-output-v1` document, which
`swing demo` reproduces. It was measured on the `test_replay.py` original path of the
unchanged tree `c8d0ed8`, before any #5 code existed (37,439 canonical bytes, worklog
2026-09-13): independent of #5's code, and a regression pin for the engine, which produced it.

`LEADER_RECLAIM_RESULT_HASH` is the sha256 of the `canonical-output-v2` document of the
`leader_reclaim` dataset under `setups/leader_reclaim_v1.json` at the README's cutoffs (26,497
canonical bytes), measured by `sha256sum` of the #42 end-to-end case's `result.json` on the tree
of #42's commit (worklog 2026-10-15, #42 follow-up C1); the offline original run of
`test_leader_reclaim_fixture.py` writes the same bytes. A regression pin the engine produced,
never an independent derivation: the hand values stay in `fixtures/leader_reclaim/README.md`
and the tests that read it. Both move only under the ADR's golden-master re-pin rule.
"""

BASELINE_RESULT_HASH = "aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5"
LEADER_RECLAIM_RESULT_HASH = "7a16b6327307dde2fe35e22479675301835907749b041a875a63a727cfe40c3b"
