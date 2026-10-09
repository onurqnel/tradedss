# 2026-10-09: Issue #16 re-scoped to `leader_reclaim`

## Work

- **Trigger.** Owner decision O7: on 2026-10-08 the owner delegated the drafting of #16's
  re-scope to `leader_reclaim` (the next-session prompt outside the repository), with the edit
  applied only on a yes. The yes came in this session on 2026-10-09 ("apply the body as
  drafted"; the title, D2's consistency edits and the other options were offered and not
  chosen). The issue's own Status bullet had said the owner re-scopes it before any sub-issue
  starts and that an agent does not edit the body on its own.
- **Reads.** #16's body and its 2026-10-07 comment (`issuecomment-6053730515`), design 07, the ADR
  section "Fuat's setup `leader_reclaim`: gates, zero-weight context and stop reference levels
  (2026-10-07)" and the record `docs/meetings/2026-10-07-fuat-answer.md`.
- **The draft** (scratchpad, twelve asserted replacements over the fetched body; 235 lines /
  20,597 characters before, 231 / 22,551 after). Changed, as the old Status bullet named the
  setup-specific parts: the Status section (Fuat answered on 2026-10-07, consent recorded; the
  setup is `leader_reclaim`, encoded by M3 #34–#42; D1 and D3 stay open because the exit plan was
  left blank (F19); the market-cap figure (F3) and "2 kez reclaim" (F16) were asked back; the
  trade record stays out, the rules enter git only while the repository is private); the Context
  paragraph on the setup under test (design 07's gates and its mechanical-half assumption); the
  research setup version with `leader_reclaim_v1`'s definition, its `definition_hash` arriving
  with M3-09 (D2 "Setup validity", sub-issue (b)); the variant names `leader_reclaim_v2` … `vN`
  (D3); the daily-proxy rule (D4: it cannot test F15's 30-minute reclaim or F16's rule, and can
  neither retire nor approve `leader_reclaim_v1`); benchmark (iii) as `leader_reclaim`'s watchlist
  (relative return, then id, `max_rows` 33); the verdict (D5: retirement applies to
  `leader_reclaim_v1`; `base_reclaim_v1` is the golden-master setup, neither tested nor retired);
  the invariants (`leader_reclaim_v1` byte-identical once shipped, `canonical-output-v2`
  unchanged) in the binding rules, In scope, Out of scope and the acceptance criteria. Unchanged:
  every rule that applies to any setup version (the binding rules, D2–D6 otherwise, the
  simulation, the report, the protocol, the sub-issue list, the placement line). No decision
  D1–D6 taken; no sub-issue, milestone or row added.
- **Left for the owner, named in the session's report and not applied:** D2 "Span" still says 200
  warm-up sessions (v1's SMA200; design 07's history gate is 250) and its data list names neither
  QQQ and VIX nor the dated Nasdaq-100 membership history; benchmark (ii) nearly coincides with
  (iii) under `leader_reclaim`; sub-issue (a) says "Blocked by #14" (closed) and would also need
  M3-07's membership input; the title still names `base_reclaim_v1`.
- **Applied.** `gh issue edit 16 --body-file` after the visibility re-check; the body re-read and
  diffed against the draft (content identical; GitHub appends one trailing newline); the dated
  comment `issuecomment-6084117217`.
- **Records.** This entry and its row. A sentence first added to the Status line of the
  2026-10-07 ADR section was dropped in the review of #34 on the same day (owner's choice): the
  ADR's dated sections are written once and never edited ("A note inside a dated section counts
  as editing the record", ADR "ADR shape"), so this entry is the re-scope's record. The review
  also found `docs/design/06-mvp-scope.md` still saying that #16 waits on the re-scope; that
  sentence now says #16, re-scoped on 2026-10-09, waits on the owner's D1–D6 decisions and links
  this entry.

## Verification (with exit codes)

`uv` is not on this machine's `PATH`; every `uv` command used `.tools/bootstrap/bin/uv` with
`UV_CACHE_DIR=<repo>/.cache/uv`. The peer session's current-decisions change (`8205ad2`, `4130d37`)
was committed before these records were written; the tree held nothing else.

| Command | Exit | Result |
|---|---|---|
| `gh repo view onurqnel/swing-trade --json visibility` (before the write) | 0 | `PRIVATE` |
| `gh issue view 16 --json body` (the old body, saved outside the repository) | 0 | 235 lines, 20,597 characters |
| `python3 -I rescope.py` (twelve replacements, each asserted to match exactly once) | 0 | 231 lines, 22,551 characters |
| `gh issue edit 16 --repo onurqnel/swing-trade --body-file <draft>` | 0 | — |
| `gh issue view 16 --json body` re-read; `diff <draft> <re-read>` | 0; 1 | one trailing newline more on GitHub, no content difference |
| `gh issue comment 16 …` | 0 | `issuecomment-6084117217` |
| `make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv LOAD_ENV=: test` (the CI form; `run_in_background`), `timeout 600`, `ulimit -u 2569` (2,069 threads + 500) | 0 | `864 passed, 103 skipped in 33.88s` |
| `uv --directory <repo> lock --check --offline` | 0 | `Resolved 34 packages in 0.43ms` |
| after this entry's last edit, this row included: `make … check`, `timeout 900`, `ulimit -u 2569`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `199 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |
| after the review's edits of 2026-10-09 (#34's Review 2: the ADR sentence dropped, the `06-mvp-scope.md` sentence reworded, the Records bullet above), this row included: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry | 0; 0; 1 | `All checks passed!`, `200 files already formatted`, `Success: no issues found in 87 source files`, `All matched files use Prettier code style!`; no output; nothing printed (the two sides differ) |

## Not done

- **The D2 consistency edits, benchmark (ii), sub-issue (a)'s dependency and the title:** not
  applied; the owner chose the body as drafted and may fold them into the D2–D6 rounds.
- **Commit and push:** on the owner's ask.
- **`SWING_REQUIRE_DATABASE=1 make test`, `make web-build`, `make web-test`, `make compose-check`:**
  not run; no code, web or Compose file changed.
- **`ponytail:` markers:** none added.
