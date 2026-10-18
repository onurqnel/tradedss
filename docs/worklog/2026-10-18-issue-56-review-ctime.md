# 2026-10-18: Issue #56 review: the set signature gains ctime, closing the restore-path race

## Work

- **The review** (`~/.claude/plans/issue-56/review-prompt.md`, read-only first) checked the
  uncommitted #56 work against the issue and the owner's round. `make -n` probes on the real
  Makefile: `EVENING=manifest.json` names the set `.`, which pathlib collapses to the root itself,
  refused by `check_output` when it holds sets and failed by `load_manifest` before anything is
  written when it is absent, so no guard; an `EVENING` on the `evenings` command line does not
  reach the sub-makes; `-n` prints the loop line. The cache key was checked against every test
  that lists through the app and against the Playwright server, which writes its sets once.
- **The finding**, confirmed by a probe on tmpfs and ext4: `commit_output`'s restore moves the
  previous set aside and back by rename, which keeps every inode and mtime, so the set's signature
  came back unchanged. A listing whose `signature` ran before the move and whose `read_set` fell
  into the gap had cached a refusal ("absent or not a directory") under that signature and served
  it on every later listing until a restart. A completed swap never brings a key back.
- **The owner's yes** to the fix, in chat.
- **Measured before writing code**: a move aside and back keeps the directory's inode and mtime and
  changes its ctime on tmpfs and ext4 (kernel 6.18); the members' stamps and a `read_complete_set`
  change nothing. The `time` module names no coarse clock; Linux's `CLOCK_REALTIME_COARSE` is id 5,
  3.3 ms resolution here, so on a kernel with coarse timestamps a test must let a tick pass
  between the copy and the moves.
- **Test first**: `test_a_set_moved_aside_and_back_during_a_listing_s_read_is_listed_as_it_is_now`
  in `test_evenings_api.py` replays the race through the route (`read_set` patched to move the set
  aside, read, and move it back) and expects the next listing to show the set accepted; red on the
  five-value signature, green after the change.
- **The change**: `signature` in `swing.infrastructure.evenings` adds `st_ctime_ns` to each tuple,
  so `Signature` has six values. No other code changed; the route's `functools.cache` and its
  `ponytail:` note stay.
- **Records**: the HTTP API decision names the ctime and why; `docs/development.md` names it in the
  listing paragraph, re-wrapped; the reference README row names the new test.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| the review's gate on the tree as received: `make UV=.tools/bootstrap/bin/uv check`; `make UV=… LOAD_ENV=: test`; `uv lock --check --offline`; `git diff --check` | 0; 0; 0; 0 | `165 files already formatted`; 1263 passed, 114 skipped; `Resolved 34 packages`; no output |
| the restore-path probe, tmpfs then ext4 | 0; 0 | `STALE ENTRY SERVED: True` on both |
| the ctime probe, tmpfs then ext4 | 0; 0 | inode and mtime kept, ctime changed, members unchanged, a read changes nothing |
| `pytest tests/reference/test_evenings_api.py -k moved_aside`, before the change; after | 1; 0 | `[('4-candidates', 'refused')] == [('4-candidates', 'accepted')]`; 1 passed |
| `pytest tests/reference/test_evenings_api.py tests/reference/test_alpaca_fetch.py` | 0 | 69 passed, 1 skipped |
| `make UV=.tools/bootstrap/bin/uv lint typecheck` | 0 | `All checks passed!`, `165 files already formatted`, mypy `no issues found in 99 source files` |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | 1264 passed, 114 skipped |
| `make UV=.tools/bootstrap/bin/uv check`, on the final tree | 2 | ruff `All checks passed!`, `166 files already formatted`, mypy `no issues found in 99 source files`, the config check passed; Prettier `[warn]` on `web/src/rules.tsx`, a live edit in the checkout outside #56 and this change (modified while this entry was written), so `make check` on this change alone is the owner's re-run once that edit is done |
| `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 1 | no output; no output (1 is `--no-index`'s "differs") |

## Not done

- **The database suite** (`SWING_REQUIRE_DATABASE=1 make … test`): the Compose database is down,
  stopped by the #55 session on the owner's ask, and starting it needs the owner's yes; the change
  touches no database path. The #56 entry's run recorded 1377 passed.
- **`make web-build`, `make web-test`, `make compose-check`**: no web or Compose file changed.
- **`ponytail:` marker** at `src/swing/api/routes.py`, on the cache, unchanged by this entry: the
  first listing after a start reads every set; a replaced set's entry stays until a restart; a
  same-size edit in place within one timestamp tick can go unseen.
- **The review's other items**, the owner's: the `web/src/api/client.ts` comment (a web change),
  the `EVENING` guard (not recommended), a separate make-test file, a copy helper for the tests,
  `Signature` as a `NamedTuple`, the #51 note, the issue's checkboxes after commit, push and CI,
  and acceptance criterion 3, the owner's run; `list_evenings` keeps only test callers, as the
  issue asks.
- **The `make check` row above** stays as run: the merged tree's gate passed it (`make check` 0,
  [the merge entry](2026-10-18-main-merged-over-55.md)), and the commit, push, CI run and close
  are in [the #56 entry](2026-10-18-issue-56-evening-history.md)'s close-out.
