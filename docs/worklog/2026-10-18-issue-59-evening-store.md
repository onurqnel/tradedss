# 2026-10-18: Issue #59: one store for the evening sets, sets bound by their bytes, a run's evidence published write-once

## Work

- **Owner rounds.** Three rounds through AskUserQuestion, every answer the recommended one; the
  answers are the dated lines of the
  [current decisions](../current-decisions.md#storage-settings-and-migrations).
  - Proceed before #51's spike. Storage's behaviour is read from its server code (tag v1.83.5)
    and documentation, and the spike confirms it later.
  - Sets keep the fetch instant as their name, and every publish is write-once. `make evening`
    and `make evenings` are unchanged.
  - `set.json` is written by the store's publish. Round 2 moved it there from every set, since
    round 1's placement changed about ten existing tests.
  - gzip in the Supabase adapter; stdlib `urllib` against Storage REST. The job holds a
    dedicated user whose policies grant INSERT and SELECT only.
  - The interface and seams S1-S6 as previewed.
- **Measured before writing.**
  - The leader_reclaim run stores 40 objects, counted by hand from its README. A probe through
    `swing demo` on a throwaway database stored the same 40, with no `.tmp-` leftover.
  - Storage, from its code:
    - a POST to a name that holds an object is HTTP 400 with the code `KeyAlreadyExists`,
      race-free;
    - no write takes a conditional header;
    - S3 PutObject always overwrites;
    - an INSERT-only policy refuses an upsert.
  - gzip compresses the fixture x10.5 and a synthetic set x7.9, and `mtime=0` is byte-stable.
  - `os.rename` silently replaces an empty directory.
  - `urllib`'s errors hold no request header, but a server's error body can echo one.
- **Candidate 1.**
  - `RawArchive.stored`, `DemoResult.stored`, and the fetch's `Fetched(lines, stored)`.
  - `publish_run` copies only those objects to `raw/<hh>/<sha256>`, then the dataset to
    `datasets/<dataset_version>/` with its manifest last. Equal bytes count as already there, and
    other bytes stop the publish.
- **Candidate 4.**
  - `side_from_files` and `check_complete_set` read `Mapping[name, bytes]`, and `read_side` and
    the preview read through them. Error messages keep today's text.
  - `run_record_from_bytes` reads run.json from bytes.
  - `bound_members` writes `set.json` (`set-v1`), and every reader checks it.
  - A file outside a set's members is still never opened.
- **Candidate 3.**
  - `EveningStore` has two adapters: `LocalEvenings`, the API's store, and `SupabaseEvenings` over
    `SupabaseStorage`.
  - The routes key their entry cache by store, name and token.
  - One contract suite runs both adapters, Supabase through a hand-written fake of its REST API.
- **Existing tests.**
  - test_evenings_api's call sites take a `LocalEvenings`; its read counter and race test patch
    the store's seams.
  - test_preview's served-result test builds its four records by hand: the one read no longer
    calls `read_side`.
  - Every expected value is unchanged.
- **Review (step 5).** Two reviewers, Standards and Spec; every finding was taken but the smells
  under Not done.
  - The dataset prefix is back to the owner's previewed layout.
  - A Storage set is read by listing its prefix: a malformed manifest is now refused for its
    `set.json`, and a malformed list entry is an error.
  - New tests cover a name holding other bytes, and the secrets test covers `publish` and
    `publish_run`.
  - The demo test's docstring cites its independent sources.
  - Renames, the shared publish prelude, and the CLI line of open point 6.
- **Peer session.** swing-trade-2e worked a landing page in `web/` of this same checkout
  meanwhile. Browser runs were taken in turns. The final web checks ran in a scratch worktree of
  HEAD plus this diff only.
- **Landed** on the owner's "eger 59 commit push ve close icin uygunsa proceed" (if #59 is fit
  for commit, push and close, proceed) of 2026-10-18: three commits (tests red alone, code,
  records) pushed to `main` as a fast-forward of `0ea53d6`, CI green, #59 commented and closed.
  - The four docs files both sessions edited were split by hunk through the index, and
    swing-trade-2e's lines stayed in the working tree.
  - The first records commit lacked those four files: the split's check failed on the peer's
    newer edit, and the command chain did not stop the commit. It was amended before the push,
    from a rebuild equal byte for byte to the first split.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| probe: `swing demo` on leader_reclaim, throwaway db, fresh raw dir (scratch pytest through `make … test`) | 0 | 40 objects, equal to the 40 hand-listed files' sha256 |
| red runs, one per slice (archive, demo, fetch, bytes check, local store, Supabase store, publish) | 1 or 2 each | each new test failed for its missing name or behaviour |
| red runs after the review (`pytest tests/reference/test_evening_store.py`) | 1 | 3 failed: the manifest by name (supabase), `datasets/1/`, a malformed list entry |
| mutants via a scratchpad replace script, `pytest … -k` | 1 each | killed: no redaction, server body repeated, cause chained, user info allowed, other bytes accepted; source restored (`cmp`) |
| `make UV=.tools/bootstrap/bin/uv check`, before the review | 0 | ruff, 179 files formatted, mypy 101 sources, config check, tsc, oxlint, Prettier |
| `make UV=… LOAD_ENV=: test`; `SWING_REQUIRE_DATABASE=1 make UV=… test`, before the review | 0; 0 | 1296 passed, 115 skipped; 1411 passed |
| `make UV=… web-build`; `make UV=… web-test`, before the review | 0; 0 | built; 52 passed |
| scratch worktree (HEAD plus this diff, no peer `web/`): `make … check` | 0 | ruff, 179 files formatted, mypy 101 sources, config check, tsc, oxlint, Prettier |
| the same worktree: `make … web-build`; `make … web-test` | 0; 2, then 0 | built; first 2 failed (`font.spec.ts`: a linked `node_modules` outside `web/`, which Vite's `fs.allow` refuses), then 52 passed after `npm ci --offline` there |
| final tree: `make UV=… lint typecheck config-check` | 0 | ruff, 180 files formatted, mypy 101 sources, config check |
| final tree: `make UV=… LOAD_ENV=: test` | 0 | 1300 passed, 115 skipped |
| final tree: `SWING_REQUIRE_DATABASE=1 make UV=… test` (Compose db already up) | 0 | 1415 passed |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | Resolved 34 packages |
| `git diff --check`; each new file `git diff --no-index --check /dev/null <file>` | 0; 1, no output | clean (exit 1 is the difference itself) |
| AC3: `git grep --untracked -nE '\b(PK\|AK)[A-Z0-9]{16,}\b'` | 1 | no match |
| `git commit` three times: the tests, the code, the records, amended once (see Landed) | 0; 0; 0 | `4ccfb62`; `432a1a2`; `81de70f` |
| a fresh worktree of `81de70f`: `make … check`; `make … LOAD_ENV=: test`; `uv lock --check --offline` | 0; 0; 0 | 180 files formatted, mypy 101 sources; 1300 passed, 115 skipped; Resolved 34 packages |
| `git diff --check 0ea53d6 81de70f` | 0 | no output |
| `git push origin main` | 0 | `0ea53d6..81de70f`, a fast-forward |
| `gh run watch 39163282234 --exit-status`; `gh run view --json status,conclusion,headSha` | 0; 0 | `completed`, `success`, `81de70f…`: `All checks passed!`, `180 files already formatted`, mypy no issues in 101 source files, `1300 passed, 115 skipped` |
| `gh issue comment 59 --body-file <draft>`; `gh issue close 59 --reason completed`; `gh issue view 59 --json state,stateReason,closedAt` | 0; 0; 0 | issuecomment-6254763208, the posted body equal to the draft bar the API read's trailing newline; `CLOSED`, `COMPLETED`, 2026-10-18T20:28:23Z |

## Not done

- **swing-trade-2e's landing page** stays uncommitted in the main checkout: its `web/` files, its
  entries and its lines of the four shared docs files, for its own commit on top of this one.
- **#51's part.**
  - The runner and the job user's sign-in.
  - The buckets and the policy SQL applied in Supabase.
  - The root `CLAUDE.md` exception for the job: the Standards review's "owner's call", since the
    adapter can make live calls but nothing calls it yet.
  - The spike confirming Storage's behaviour on a project (**Unverified on a project**).
- **Regenerating published evenings after a format change.** A later issue (round 1, Q2).
- **The real-data gzip ratio.** It comes from the owner's optional command, which was not run.
  The decision rests on the fixture's ratio.
- **`ponytail:` in `LocalEvenings.publish`.** It checks the name, then renames, one publisher at a
  time. A rename replaces an empty directory made in between, since `os` has no
  `RENAME_NOREPLACE`; it never replaces a set (ENOTEMPTY). Upgrade path: a lock beside the root.
- **Review smells kept, each a judgement call.**
  - `_opener` repeats `alpaca.data_opener`, because infrastructure must not import ingestion.
  - `LocalEvenings.publish` repeats `commit_output`'s staging. That one replaces a set and this
    one refuses, and `check_output` refuses `set.json`.
  - The test fakes `_Sock` and `_reply` copy `test_alpaca_fetch.py`'s.
  - The listing's `(name, token)` tuples get no type of their own.
  - The preview's placeholder line still reads the directory a second time; the record says so.
  - A store's own failure (`StorageError`) stays outside the protocol's `ArtifactError`. It is
    documented, and the API reads only `LocalEvenings` until #60.
- **The Compose database.** It was up before this session started (2 hours), was used, and was
  left running.
