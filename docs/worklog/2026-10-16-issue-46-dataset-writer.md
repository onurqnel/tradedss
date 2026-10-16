# 2026-10-16: Issue #46: one writer for the dataset directory; both generators move onto it

## Work

- **Trigger.** `/work-issue 46` (M4-02); the owner's round: the db for the database run, the seams
  plus (a) one parse step per kind, (b) `manifest.json` first, (c) ingest order, `../escape.csv`.
- **Measured first** (3.14.8): `format(187, "f")` gives `187.000000`, of `Decimal(187)` `187`;
  `strftime` without `%f` drops microseconds; a directory renames onto a missing target and
  `Path.replace` swaps one file; `mkdtemp`: `.demo.` + 8 at 0o700; a `StrEnum` dumps as its value.
- **Code.** `market_data`: `BarRow`, `bar_file_bytes`, `csv_bytes`, `instant_text`; `dataset`:
  `check_dataset` over `_input_step`, whose parse step builds every record its loader stores; the
  new `dataset_writer`; both generators on it, as in the prototype (scripts as at `09920d0`).
- **Tests.** `test_dataset_writer` (39, then 48), per slice red (`ImportError`) then green; five
  writer mutants each killed by its test; the import guard lists `swing.ingestion.dataset_writer`.
- **Reviews.** Standards and Spec agents: ingest's two text-slice checks moved into the parse
  steps, clashing references refused, six smaller items. Review 2 (the built-in review at max,
  ten finders; a written dataset ingested whole, the moved checks `rejected` as at HEAD, hand
  bytes and hashes in the shell), red first: `is_closed` and the instant cells typed and named, a
  conflicting existing tree or a dangling-symlink target refused before any replace, the
  manifest stage naming `manifest.json`, `check_dataset` tests for the two dispatch survivors.
- **Cost** (min of 3): demo 0.39 → 1.02 s, leader_reclaim 0.18 → 0.69 s; drift tests 1.23 → 6.26 s.

## Verification (with exit codes)

| Command (`make UV=.tools/bootstrap/bin/uv`; `uv` is that binary, `UV_CACHE_DIR=.cache/uv`) | Exit | Result |
|---|---|---|
| both generators from the root; `git diff --exit-code fixtures/`; its porcelain; `git grep -nE 'def (zulu\|price\|csv_bytes)[(]' -- scripts/` | 0; 0; 0; 1 | no diff; 0 lines; nothing |
| `make … check` (before and after this entry); `make … LOAD_ENV=: test` | 0; 0 | `All checks passed!`, `127 files already formatted` (126 before #45's entry), mypy 92 files; `1167 passed, 113 skipped` |
| `SWING_REQUIRE_DATABASE=1 make … test` (Compose db started, then stopped) | 0 | `1280 passed`; no `swing_test_*` left |
| `uv … lock --check --offline`; `git diff --check` (`--no-index --check` on this entry: 1, nothing printed); `make … web-build`; `web-test`; `compose-check` | 0; 0; 0; 0; 0 | `Resolved 34 packages`; no output; built; 12 passed; quiet |
| `wc -lm`: 01; current decisions (after #45 landed first); design README | 0 | 14,989 chars; 488 lines, 41,694 chars; 12,185 chars |
| commits dcb39b9, b7be19f on 8ca1271 (#45 first: stash, fast-forward, re-gate); `git push origin main`; CI run 38918919830 (`gh run watch --exit-status`); `gh issue close 46` (comment 6218233697); the M4-02 row to the closed list | 0; 0; 0; 0; 0; 0 | pushed; `success` (1167 passed, 113 skipped); CLOSED, COMPLETED; #44 blocked_by reads `46 closed` |

## Not done

- **Review items left**, with reasons: an existing target's files replaced (the issue's placement);
  shared generator blocks, writer types beside the reader's, positional `Cutoff`, `instant_text`
  (older, or the issue's interface and names); review 2's simplifications and docstring precision
  (the owner's choice); a nested claim's raw `RecursionError` (pre-existing; its own issue).
- **Not chosen** (part C): C1, C2, C5–C7; the prototype worktrees stay (C8); C4's note for #44 follows.
