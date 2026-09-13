# 2026-09-13: Issue #12 review, push, CI run and close

## Work

- On the owner's instruction of 2026-09-13 (review first, then the low items,
  the commits, the push, the CI run, the issue comment and the close):
  `/code-review high` over the working tree (the forked skill returned before
  its lead phase both times, so the eight finder angles ran twice and the
  lead work was done in the session; the accepted fixes, the clarifications
  and the rejected candidates are recorded in the same-day entry
  `2026-09-13-issue-12-stage-6-replay-follow-up.md` and the ADR bullet
  "Review refinements"), then four commits in the order that keeps every
  intermediate commit green: `825fd0c` the changed `test_ohlcv_stays_
  unquantized` expectation and `ef782a0` the re-derived manifest-contract
  hand hash (both pass on the previous code as well; each carries its
  rationale), `7fc7296` the code with its tests (the six defects, item 8, the
  four low items and the review fixes), `32335d6` the documents. Before the
  code commit the interim state (old code plus the two literals) was run:
  `55 passed`. The tree after the commits is byte-identical to the verified
  tree (`git diff HEAD --stat` empty).
- `git push origin main` (`bc1efbf..32335d6`), the CI run of the head commit
  watched to completion (`success`), the verification comment on #12, its
  twelve boxes ticked (a copy with the boxes unticked again differs from the
  original body only in the trailing newline GitHub appends) and the close
  as completed. No source file changed in this step.
- Working conditions: the permission classifier denied one combined
  commit command (retried as two plain `git commit -m` calls) and one
  comment post (transient; retried).

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `uv run --frozen --offline pytest tests/reference/{test_core_contracts,test_manifest_contract}.py -q` (interim: old code + the two literal changes) | 0 | `55 passed in 0.13s` |
| `git diff HEAD --stat` (after the four commits) | 0 | empty: the committed tree is the verified tree |
| `git push origin main` | 0 | `bc1efbf..32335d6  main -> main` |
| `gh run watch 34781781922 --exit-status` | 0 | `success`; log: `All checks passed!`, `118 files already formatted`, mypy `Success: no issues found in 64 source files`, `521 passed, 55 skipped in 29.90s` (no database service in CI by the minimum-CI decision; the skips are the `postgres` tests; 521 + 55 = 576, the local count) |
| `gh issue comment 12 --body-file …` | 0 | issuecomment-5656049150 |
| `gh issue edit 12 --body-file …` | 0 | 12 boxes ticked, 0 open; body otherwise identical to the original |
| `gh issue close 12 --reason completed` | 0 | `CLOSED COMPLETED 2026-09-13T20:51:46Z` |
| `git diff --check` (before this commit) | 0 | no whitespace errors |

Not run: `make check`, `make test`, `make web-build`, `make web-test`,
`make compose-check`; only this document and the index changed after the
same-day entry's verification of `32335d6`.

## Not done

- The CI run for this record's own commit is not watched.
- Follow-ups outside #12, named in the issue comment for the owner to file
  or fold into #5: a completeness signal for a session whose last interval
  never arrives (its rows stay `interval_pending`); an `InputKind` enum; the
  precision bound for setup thresholds and dividend amounts; the `:` join of
  `setup_instance_id`; a watchlist filter in `select_bars`; a finality field
  on the reclaim evaluation.
- Next in the work order: #5.
