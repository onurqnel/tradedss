# 2026-10-09: Two doc lines after issue #27

## Work

- **Trigger.** Part C1 of the owner's review prompt for #27. The owner left the choice of part C to
  the reviewing session on 2026-10-09, and it chose C1a and C1b (and C2, an issue draft outside
  the repository). They run after part B's record commit `a98a9f3` was pushed. There is no issue
  for them: the prompt offered them as follow-ups, and choosing them is the ask to commit and
  push. #27's entry listed both lines under Not done.
- **C1a, `tests/reference/README.md:232-235`,** in the bullet "Run inputs, persistence, reports,
  artifacts, preview and the demo CLI". It said `test_results_persistence.py` is `postgres`
  "except the vocabulary and finality tests that read the migration text". Counted on the tree
  with an `ast` walk, the file has seven database-free test functions (17 items):
  - two read the migration text: `test_every_migration_vocabulary_is_the_code_vocabulary_it_mirrors`,
    and `test_the_finality_check_calls_final_what_the_code_calls_final`, which also reads the
    finality table;
  - three more read the finality table through `stage6_finality`:
    `test_the_finality_of_every_stage_6_triple_is_the_owner_decision`,
    `test_a_triple_the_engine_never_produces_is_refused_not_guessed` and
    `test_the_code_classifies_the_eleven_hand_triples_and_no_other`;
  - one reads the triples the engine declares (#27):
    `test_the_engine_declares_the_eleven_hand_triples_and_no_other`;
  - one reads the 0002 constructors:
    `test_the_hand_listed_0002_vocabularies_are_what_the_constructors_accept`.

  The sentence now reads "(`postgres`, except seven database-free tests of the finality table, the
  engine's declared triples, the 0002 constructors and the migration text: the eleven stage-6
  finality triples …". The rest of the bullet is unchanged; its "refused before any write"
  passage moves one line down, to 241. Later issues edit this bullet: #29 the bullet itself, #30
  the "refused before any write" passage, and #34 adds reason vocabularies the sentence lists.
- **C1b, `docs/design/README.md:59`,** the "Stage 6, sessions and calendar" row. Its reference
  tests column gains `test_results_persistence`, because
  `test_the_engine_declares_the_eleven_hand_triples_and_no_other` pins
  `reclaim.STAGE6_TRIPLES`, the engine's outcomes. The README fixes no rule for that column beyond
  "read its row, every column" (lines 45-49); the "CLI, runs and result persistence" row already
  names the file. #28 (M2-13) edits this row next, only its ADR column; its In scope says "the
  row's test list stays as it is and is re-verified", which it now re-verifies with this name in
  it.
- **Records.** No ADR section: doc wording meets none of the three triggers. No test, code line or
  expected value changed.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`. Every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. `make` ran as `make -C /home/onur/git/swing-trade
UV=/home/onur/git/swing-trade/.tools/bootstrap/bin/uv …` under `ulimit -u` (the measured thread
count plus 500) and `timeout`.

| Command | Exit | Result |
|---|---|---|
| `uv run … python` with the `ast` walk over `test_results_persistence.py` | 0 | seven database-free test functions, read as C1a lists them |
| `make … LOAD_ENV=: test`, `timeout 600` | 0 | `864 passed, 103 skipped in 31.88s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.45ms` |
| after this entry's last edit, this row included: `make … check`, `timeout 900`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; a trailing-space grep over this entry and the three changed files; `git diff HEAD \| grep -c 'ponytail:'` | 0; 0; 1; 1; 1 | `All checks passed!`, `196 files already formatted` (ruff's count includes this entry), `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ); no match; `0` |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`:** not run. The change is two doc lines, and the same code
  passed with the database earlier today in #27's Review 2 (`967 passed`).
- **`make web-build`, `make web-test`, `make compose-check`:** not run. No web or Compose file
  changed; they ran earlier today in #27's Review 2.
- **A code review:** none on two doc lines.
- **Part C2's issue draft** (CR5: `_outcome` mirroring 0005's `reclaim_evaluation_complete`) is
  outside the repository and is filed only on the owner's ask.
- **The push and CI run of this entry's commit:** not recorded here, as in the entries before it.
- **`ponytail:` markers:** none added.
