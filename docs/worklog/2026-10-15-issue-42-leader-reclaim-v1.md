# 2026-10-15: Issue #42: `setups/leader_reclaim_v1.json`, its dataset and the end-to-end run

## Work

- **Owner round** (every recommended option): open points 1, 2, 5 as proposed (no second pin, no
  ADR section; a masked note and claim; `valid_from` 2025-08-15); index `nasdaq-100`; cutoffs
  2026-08-13T20:20Z (MKT-VOL ready 16 min after a close) and 2026-08-14T20:05Z; the seams below.
- **Measured before writing code**: `nyse-v1` from 2025-08-15: session 250 is 2026-08-13, 251 is
  2026-08-14; `sha256sum` of the 1111 hand-written canonical definition bytes `f49d231f…e4cf`.
- **File and dataset**: `setups/leader_reclaim_v1.json` (sha256 `afe1089e…77e9`, `hypothesis`,
  approval null, each number's source in its note); `fixtures/leader_reclaim/README.md`'s hand
  table before `scripts/generate_leader_reclaim_fixtures.py`, which imports the demo writers.
- **Red, then green** (red exits 1 or 2): case 1 in `test_setup_definition.py`; cases 2-4 offline
  in `test_leader_reclaim_fixture.py` via the replay's two calls; case 5 in `test_cli_demo.py`;
  `make config-check`. Every hand value held. Case 6: pins kept, plus v1's file sha256. End to
  end: result hash `7a16b632…0c3b`; one throwaway database holding the demo run too stores both.
- **Review 1** (two-axis): taken S1 the `development.md` cause, S3/P4 a view clause reverted, S7
  `_tree` imported, S8/S9 the receipt pair, `INDEX_MEMBERS`, `//`, S10 one setup name, P2 context
  windows E, P3 case 5's report-v3 labels and replay report; docs: the issue's five, view folded.
- **Review 2** (`/code-review max`: 15 findings, none above medium; `Fraction` hand table; 20:15:59Z
  UNKNOWN, 20:16:00Z the README's run; five mutants on copies): took a cutoff test, the note test by
  (key, value) pair, a receipt test, the manifest-hash pin (`ef3813aa…8be1`, read by shell first),
  two view folds and two README sentences; the three new pins were red on a plain-receipt-rule copy.

## Verification (with exit codes)

| Command (overrides as in the #41 entry; `swing_test_%` 0 around each database run) | Exit | Result |
|---|---|---|
| `make … check` (after this entry) | 0 | `All checks passed!`, `248 files already formatted`, mypy, 7 payloads |
| `make … LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make … test` | 0; 0 | `1117 passed, 113 skipped`; `1230 passed` |
| `uv … lock --check --offline`; `git diff --check`; new files' `--no-index --check` | 0; 0; 1 | `Resolved 34 packages`; no output |
| `make … web-build`; `web-test`; `compose-check`; `gh repo view --json visibility`; Compose db `up --wait`; `stop` | 0; 0; 0; 0; 0; 0 | built; `12 passed`; quiet; `PRIVATE`; Healthy; Exited |
| commit `126318b` (code, dataset, tests, docs) and `851a433` (records); `git push`; CI 38813138346; `gh issue close 42`; M3-09 row | 0; 0; 0; 0; 0 | two commits; `db1983c..851a433`; `success`; closed `completed`; `06-mvp-scope.md` 14,494 characters |

## Not done

- **`LEADER_RECLAIM_RESULT_HASH`** (open point 1): its own change, after the owner's review.
- **`make demo`**: rewrites `artifacts/demo`; its command runs green in `test_cli_demo.py`.
- **Not taken (review 1)**: S2/P5 the design index (16,209 characters, over 15,000; #43 cuts it);
  S5 shared writers (the dataset follows the demo generator's constants); S6 `_demo` setup argument.
