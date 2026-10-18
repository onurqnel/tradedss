# 2026-10-18: Issue #56: every evening scan kept in History, `make evening`, `make evenings` and the cached listing

## Work

- **Owner round** (one `AskUserQuestion`, all recommended but Q2): Q1 a failed `make evenings`
  ends with make's own exit 2, not the issue's 1 (measured: GNU make 4.4.1 exits 2 for any failed
  recipe), and with no fetch it stops with `make evening`'s message; Q2 the timing may also use
  copies of the owner's real set, read only in the scratchpad and deleted after; Q3 the issue's
  four test seams; Q4 the owner's `.local/aksam-rutini.md` step 2 becomes
  `make UV=.tools/bootstrap/bin/uv evening`.
- **Measured before writing code.**
  - **Make.** On a scratch Makefile, `$(error)` in a recipe stops `make -n` with exit 2. An
    `$(if)` line that expands to nothing prints nothing. Under `-n` the recursive `$(MAKE)` line
    still runs and the sub-makes print both commands, oldest first. A failing loop goes on and
    make exits 2 (`Error 1`). An inherited `MAKELEVEL=1 MAKEFLAGS=' -- LOAD_ENV=: UV=…'`, as under
    `make … test`, swaps in `:` and the local uv and adds `make[1]` lines. `EVENING` in the
    environment beats `?=`.
  - **The planned lstat signature**, through `prepare_output`/`commit_output` on ext4 and tmpfs.
    Re-committing identical bytes changes the inode and mtime of the directory and of all five
    members, and leaves nothing beside the set. A same-size rewrite in place changes the mtime: all
    2,000 consecutive writes, each lstat'ed, got distinct mtimes (kernel 6.18).
  - **The uncached route, on hard-linked copies of the real 1,741,280-byte set.** One listing took
    57-80 ms for 1 set, 0.40 s for 10, 1.95 s for 50 and 9.8 s for 250. That is about 39 ms a set;
    the issue's 35-37 ms is `read_complete_set` alone, so the ceiling below reads ~250 sets, not
    ~280. At 250 sets the name scan took 0.12 ms, the 250 signatures 9.1 ms, and an entry is
    3.1 KiB.
- **Makefile.**
  - `evening` sits beside `demo` and loads `.env` the same way. It runs the issue's
    `swing demo --setup setups/leader_reclaim_v1.json` command on `EVENING`, which defaults to the
    newest `$(FETCH_ROOT)/*/manifest.json`, with `FETCH_ROOT` defaulting to `.local/alpaca`. The
    set is named after the fetch's directory.
  - `evenings` runs `$(MAKE) evening` for every fetch, oldest first. It goes on past a failure,
    then exits 1, so make exits 2.
  - With no fetch, both stop with `no fetch under …: run the fetch first, or set FETCH_ROOT`
    (exit 2).
  - The LOAD_ENV comment now names four recipes.
- **Fetch and adapter.**
  - The fetch's last line is `next: make evening EVENING=<target>/manifest.json`.
  - `swing.infrastructure.evenings` gains `signature(directory)`: the lstat name, mode, inode, size
    and mtime of the directory, then of each member by name, or `None` when the set cannot be read.
  - It also gains `evening_ids(root)` (formerly `_names`) and `read_set(directory)` (formerly
    `_evening`). `list_evenings` and `read_evening` keep their signatures.
- **The cache.**
  - `swing.api.routes` keeps each listing entry in a `functools.cache` keyed by path and
    signature. A set without a signature is read every time, and `/api/evenings/{id}` stays
    uncached.
  - A ponytail note on the cache replaces the old one on `list_evenings`.
  - On the same copies, the first listing after a start took 70 ms for 1 set, 0.41 s for 10,
    1.97 s for 50 and 9.8-10.2 s for 250. The second took 4.0 ms, 4.7 ms, 7.6 ms and 16-20 ms. The
    copies were deleted right after.
- **Tests first** (`mattpocock-skills:tdd`, slice by slice).
  - The exact `next:` line was red on the old `uv run … swing demo` line.
  - Three `make evening` tests were red (`No rule to make target 'evening'`), then three
    `make evenings` tests (`Nothing to be done for 'evenings'`).
  - The second-listing count was red at (4, 4) and went green on a path-keyed cache. The changed-set
    test was then red against that cache (it showed the old headline) and went green with the
    signature key.
  - Mutants on the final code: a constant signature fails the changed-set test, and a `None`
    signature fails the count test. The control passes both.
- **Review** (`mattpocock-skills:code-review`, two agents). Taken:
  - the Storage "Settings" decision, which still named three `.env` recipes, replaced;
  - `_kept` renamed `_cached_entry`;
  - the per-miss `read_evening` round trip (a root rescan and a `None` branch) replaced by
    `read_set`, so a set gone since the scan is listed as refused, as before #56;
  - the 1024-entry bound replaced by `functools.cache` (ruff's UP033), which removes its 1024-set
    cliff;
  - the docs' signature wording completed with the name;
  - an empty, rather than missing, `FETCH_ROOT` in the no-fetch test;
  - the `next:` test now reading `_dataset()`.

  The rest is under Not done.
- **Records.**
  - Current decisions: the cached listing under HTTP API, an "Evening sets" bullet under
    Reporting, and the Storage settings line.
  - `docs/development.md`: the `.env` targets, "Fetching real data" and the API section.
  - The reference README's two rows, and the design index's tooling row.
  - Outside the diff (the file is ignored): the owner's routine note. Its `swing demo … --output
    artifacts/owner-evening/$V` line became `make UV=.tools/bootstrap/bin/uv evening`, whose
    `make -n` names `20261016T193226.599709Z`.
- **Close-out** (on the owner's "commit push and close related issue").
  - The owner's other session committed #56 with its review as 082d4f1, landing on #55
    (`f1a6b5b`) after merging the main checkout's work over it
    ([its entry](2026-10-18-main-merged-over-55.md): `make check` 0 and 1267 passed, 114 skipped
    on the merged tree). It pushed f1a6b5b..097534f; CI 39145265514 success on 2195987, the
    first pushed commit carrying #56, and 39145298762 success on 097534f.
  - #55's close-out landed first (805d598, 93e2635). This close-out moves M5-06 to the closed
    list after M5-05 and names M4-03 the next open row.
  - #56 was closed with a comment, before acceptance criterion 3, on the owner's ask.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `pytest tests/reference/test_alpaca_fetch.py -k absent_symbol`, before the change; the file after | 1; 0 | the old `next: uv run …` line; 29 passed, 1 skipped |
| `pytest tests/reference/test_evenings_api.py -k make_`, before `evening`; after | 1; 0 | 3 failed, `No rule to make target 'evening'`; 3 passed |
| the same with the `evenings` tests, before `evenings`; after | 1; 0 | 3 failed, `Nothing to be done for 'evenings'`; 6 passed |
| `-k second_listing` before the cache; `-k changed_after` on the path-keyed cache | 1; 1 | `(4, 4, …) == (4, 0, …)`; the old headline |
| `test_evenings_api.py` with the signature key; after the review fixes, with the fetch tests | 0; 0 | 39 passed; 68 passed, 1 skipped |
| mutants `constant` and `none`, control `off` (the two cache tests) | 1; 1; 0 | 1 failed each; 2 passed |
| `make UV=.tools/bootstrap/bin/uv check`, first | 2 | E501 in the new test, wrapped |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test`, before the review fixes | 0 | 1263 passed, 114 skipped |
| `make UV=.tools/bootstrap/bin/uv check` | 0 | `All checks passed!`, `165 files already formatted`, mypy `no issues found in 99 source files`, Prettier clean |
| `make UV=.tools/bootstrap/bin/uv LOAD_ENV=: test` | 0 | 1263 passed, 114 skipped |
| `SWING_REQUIRE_DATABASE=1 make UV=.tools/bootstrap/bin/uv test`, on the Compose db a peer session started with the owner's OK | 0 | 1377 passed; no `swing_test_*` database left |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 1 | no output; no output |

## Not done

- **The owner's run (criterion 3)** is the owner's to make and record, after the close: the
  fetch on a trading evening, then `make evening`. History should then list the new evening above
  `20261016T193226.599709Z`, and a second page load should be instant.
- **`ponytail:` marker** at `src/swing/api/routes.py`, on the cache. The first listing after a
  start still reads every set, and past ~250 sets it outlasts the client's 10 s once. A replaced
  set's entry stays until a restart. A same-size edit in place within one timestamp tick can go
  unseen. The upgrade path is paging, or heads written at demo time.
- **Review items left as they are:**
  - The `make` tests stay in `test_evenings_api.py`, not a new `test_make_evening.py`: fewest
    files, and they pin the directory the API lists.
  - The copy-and-rewrite lines of two tests stay inline: there are only two uses.
  - `Signature` stays a plain tuple: it is an opaque cache key that no code reads.
  - `list_evenings` now has only test callers; the issue asks to keep it.
  - The count test compares the cached answer with the first one; the listing test pins each entry
    by hand.
- **Two checks beyond the issue's test list**, which pin the owner's Q1: a real `make evenings`
  (`UV=false LOAD_ENV=:`) and the `evenings` case with no fetch. They are kept, since they pin
  what the owner decided.
- **The comment in `web/src/api/client.ts`**, "A listing re-checks every set it names", now holds
  only for the first listing after an API start. Changing it is a web change, left for the owner's
  ask.
- **A note on #51** that its runner writes `<state>/artifacts/owner-evening/<V>` waits for the
  owner's ask, as it did at the filing.
- **The issue's checkboxes** stay unticked, as #52's, #54's and #55's did.
- **`make web-build`, `make web-test` and `make compose-check`** were not run: no web or Compose
  file changed.
