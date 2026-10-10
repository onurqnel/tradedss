"""Original-run replay on the same calculation package (issue #4; design 02, run mode 1).

`record.py` defines the run record (`run-record-v3`) a recorded run pins: the #1 manifest,
the execution metadata kept apart, the hashed run configuration, the dataset manifest inline
and the original result hash; its `start_run_record` starts an original run's draft record from
its inputs (#31). `original.py` resolves every retained input by content hash,
re-derives the sessions from the recorded calendar (#7), runs `evaluate_daily` and
`evaluate_reclaim` at the recorded cutoffs and reports
`reproduced`, `diverged`, `unverified`, `non_reproducible` or `incompatible`; its
`attach_result` checks that an original run's record, result and setup describe one run and
finishes the record before `persist_run` stores it (#30). `comparison.py`
lists the differences between two canonical result documents for `swing verify` (#5).
"""
