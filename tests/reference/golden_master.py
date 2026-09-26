"""The pipeline's end-to-end golden master, written once for every test that asserts it (#17).

`BASELINE_RESULT_HASH` is the sha256 of the fixture's `canonical-output-v1` document, which
`swing demo` reproduces. It was measured on the `test_replay.py` original path of the
unchanged tree `c8d0ed8`, before any #5 code existed (37,439 canonical bytes, worklog
2026-09-13): independent of #5's code, and a regression pin for the engine, which produced it.
"""

BASELINE_RESULT_HASH = "aafd5feb74c0707528960c429d93c36fd620744f47873fb02d7ab0ad887eaca5"
