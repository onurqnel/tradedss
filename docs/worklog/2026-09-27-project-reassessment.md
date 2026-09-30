# 2026-09-27: Project reassessment by a mixed Claude panel and the refreshed second-opinion prompt

## Work

- **Trigger.** The owner's brief asked for a current assessment, more accurate than the one of
  2026-09-15, to help decide what to do while #16 waits, plus a refreshed prompt for a
  non-Claude second opinion. Not issue work. No code, test, fixture, schema, setup or
  configuration file changed. `main` was at `3d8de6d`, equal to `origin/main`, clean.
- **Plan** (`~/.claude/plans/wild-wiggling-lovelace.md`, approved before any agent started).
  Three deviations from the brief's defaults, each with its reason there: the model probe has
  two agents, one per model; a verifier runs even when its reader returns nothing; and
  `make test` runs in its database-free form.
- **Model probe** `wf_f47fb1e8-5f1`: two one-word agents, 0 errors, 64,647 tokens, 3.3 s.
  Their transcripts under the session's `subagents/workflows/` directory carry
  `"model":"claude-fable-5-1"` (1) and `"model":"claude-opus-5-5"` (1), so the full IDs land
  and no alias was needed.
- **Assessment workflow** `wf_1634574e-45e`, read-only, 8 agents in one pipeline.
  - Four readers on `claude-fable-5-1`, effort `xhigh`, one per dimension: trading domain and
    the research plan; engine correctness; test oracles and evidence; platform and governance.
    They were blind to `docs/reviews/` and the 2026-09-15 assessment worklog, and each carried
    the goal, its scope and the evidence bar, with the exact probe command.
  - Four verifiers on `claude-opus-5-5`, effort `high`, one per reader, pipelined. Each
    re-opened every cited line, re-ran the reader's probes, gave one verdict per finding
    (confirmed, overstated, wrong, decision-not-defect) and reported the status at `HEAD` of
    its dimension's 2026-09-15 items (the split is in the script), including the corrected
    claims, which stay corrected unless there is new evidence.
  - 8 of 8 agents finished with 0 errors, 0 skipped, 0 empty results: 1,417,647 subagent
    tokens, 344 tool calls, 27 min 51 s.
  - Per-agent `"model"` field counts from the transcripts: `read:domain` fable × 61,
    `read:engine` fable × 106, `read:tests` fable × 97, `read:platform` fable × 88;
    `verify:domain` opus-5-5 × 41, `verify:engine` opus-5-5 × 47, `verify:tests`
    opus-5-5 × 80, `verify:platform` opus-5-5 × 87; no other model id in any transcript.
  - 41 probe files were written under the session scratchpad, none in the repository. No agent
    ran `make`, Docker, a database or the network, none read `.env`, and none reported a
    permission refusal.
- **The lead's own checks** re-ran every probe the headline and the priorities rest on, from
  the repository root with `timeout … uv run --frozen --offline python <script>`, and
  reproduced the panel's output; the assessment's section 6 lists each with its result. The
  headline items: the boundary mutants (a control killed by 9 tests, thirteen edge mutants
  surviving 397 database-free tests), the stage-6 null rate, the power arithmetic (also
  hand-checked), the finality flips, the sector cap, the SQL-vocabulary guard, the history
  gap, and a recount of the commit classes behind the reversed correction X7.
- **Findings.** The merged, deduplicated record is
  [`docs/reviews/2026-09-27-project-assessment.md`](../reviews/2026-09-27-project-assessment.md):
  the headline, the status of every 2026-09-15 item (four resolved, nine changed, one
  correction mislabelled), 17 ranked findings each marked new, known or both, this run's
  refuted claims, the lead's checks, what #16 can proceed on, three next work items with the
  case for and against, what a Claude-only panel cannot vouch for, and candidate issues. The
  headline:
  - The engine is confirmed a second time by a second model: no look-ahead path, 63 of 63
    reference literals re-derived without the engine.
  - The suite pins values, not the direction of comparisons: thirteen one-token edge mutants
    survive the whole database-free suite and the golden master.
  - Stage 6 has no rationale beyond one sentence, its trigger fires on about 11% of at-pivot
    paths under pure noise, and #16 has no plain-breakout benchmark.
  - #16's data plan lacks point-in-time sector membership and a share-unit rule, its
    6-month test period resolves only about 0.22 R, and its decisions are frozen although
    most are setup-independent.
  - Four recorded engine decisions deserve an owner round before the first real bar.
- **Second-opinion prompt.** Rebuilt from the assessment as
  [`docs/reviews/2026-09-27-second-opinion-prompt.md`](../reviews/2026-09-27-second-opinion-prompt.md)
  on the 2026-09-15 pattern: the leading HTML comment that marks it as a record, the ground
  rules, a fresh orientation (commit, counts), eight strengths and six concerns to check, the
  corrected-claims list (the old ones that hold, X7 restated, X6 retired, this run's refuted
  claims) and the four questions updated to today. It says nothing about the third party
  beyond what #16 says. The 2026-09-15 prompt and worklog entry are unchanged.
- **ADR:** no section; none of the three triggers applies. **Issues:** none filed or edited.
- **Not a decision.** Section 8's order of the three work items is the lead's opinion.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git rev-parse HEAD origin/main`; `git status --short` before writing | 0; 0 | both `3d8de6df9beff0d132890dff1398d101e3744cc1`; clean |
| Workflow `wf_f47fb1e8-5f1` (task notification); `"model"` field count per transcript | completed; 0 | 2 agents done, 0 errors; `claude-fable-5-1 × 1`, `claude-opus-5-5 × 1` |
| Workflow `wf_1634574e-45e` (task notification) | completed | 8 agents done, 0 errors, 0 skipped, 0 empty results; 1,417,647 tokens, 344 tool uses |
| `python3 flatten_journal.py <run dir> findings.md` (journal to Markdown, `"model"` counts) | 0 | `8 results, 8 agents`; the eight counts above, one model id per agent |
| `git diff --stat 64aa9f6..HEAD -- <six engine files>` | 0 | empty: `funnel.py`, `reclaim.py`, `aggregation.py`, `series.py`, `result.py`, `runs.py` unchanged |
| `gh run list --limit 3`; `gh run view 36267402186 --log` | 0; 0 | `3d8de6d` success; `727 passed, 102 skipped in 49.04s`, the four check lines clean |
| Lead re-run `probes/d3/mutants_funnel.py` (control + F1–F7, S1), under `ulimit -u` and `timeout 300` | 0 | `CTRL … KILLED 33 9` (the golden master among them); F1–F7 `SURVIVED 42 0`; S1 `SURVIVED 94 0` |
| Lead re-run `probes/d3v/wide.py F1 R1 R3 X1 D1`, `timeout 600` | 0 | each `installed SURVIVED 397 passed, 23 deselected` |
| Lead re-run `probes/dim1/reclaim_null_rate.py`; `probes/dim1/power.py`; hand check with `statistics.NormalDist` | 0; 0; 0 | `0.744 0.107 0.143` at the pivot, `0.360 0.030`, `0.129 0.006`; `z 2.486`, n 618 / 155; `delta@126=0.222` |
| Lead re-run `probes/D2/pre_instant_final_flips.py`; `verify_intraday_reclaimed_flips.py`; `sector_cap_unknown.py`; `history_gap_becomes_fail.py` | 0; 0; 0; 0 | A and B flip with `final=True`; `15:10 reclaimed final=True` → `15:20 above/unknown/interval_pending final=False`; S-C `pass rank=3` beside S-U `unknown`; 60 removed `pass`, 61 removed `fail/universe_history_short` |
| Lead re-run `probes/d4/sql_vocab_vs_enum.py`; `pytest -p no:cacheprovider tests/reference/test_results_persistence.py::test_the_stored_reason_vocabularies_follow_the_engine_reason_codes` without `POSTGRES_*` | 0; 0 | `35 … equal: True`, 17 vocabularies, 6 pairs; `1 skipped` (`POSTGRES_PORT … not set`) |
| Lead recount over `git log --name-only` (inline Python) | 0 | `64aa9f6: touch docs/*.md=60 only-.md=43 only-docs/*.md=26`; `HEAD: 76 / 57 / 36` of 123 |
| Reading checks: `funnel.py:807-843,1133-1142`, `reclaim.py:66-74`, design `02:108-115`; `gh issue view 16 --json body \| grep -i 'membership\|sector'` | 0 | share unit expected at the cutoff day, splits filtered by `known_at`; "sector" at lines 73 and 117 only, "membership" absent |
| After the three files and the index row: `UV_CACHE_DIR=<repo>/.cache/uv make -C <repo> UV=<repo>/.tools/bootstrap/bin/uv check` | 0 | Ruff `All checks passed!`, `175 files already formatted`, mypy `Success: no issues found in 86 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, `All matched files use Prettier code style!` |
| `make -C <repo> LOAD_ENV=: UV=… test` (database-free, the CI form; no `POSTGRES_*`), under `ulimit -u` and `timeout 600` | 0 | `727 passed, 102 skipped in 33.94s` |
| `uv --directory <repo> lock --check --offline` (`.tools/bootstrap/bin/uv`) | 0 | `Resolved 34 packages in 5ms` |
| `git diff --check` | 0 | no whitespace error in `docs/worklog.md` |
| `git diff --no-index --check /dev/null <file>` for the three new files | 1, 1, 1 | nothing printed; exit 1 only because the two sides differ |
| Trailing-space grep over the three new files and `docs/worklog.md` | 1 | no match |
| Relative-link check over the four changed files (`check_links.py` in the scratchpad) | 0 | `67 relative links checked, 0 missing` |
| `git diff HEAD \| grep -c 'ponytail:'` | 1 (count 0) | no marker |
| `git status --short` after writing | 0 | `M docs/worklog.md`, `?? docs/reviews/2026-09-27-project-assessment.md`, `?? docs/reviews/2026-09-27-second-opinion-prompt.md`, `?? docs/worklog/2026-09-27-project-reassessment.md` |
| After this table: `make … check`; `git diff --check`; `git diff --no-index --check /dev/null` on this entry; trailing-space grep on this entry and `docs/worklog.md`; the relative-link check over the four files | 0; 0; 1; 1; 0 | the same five lines with `175 files already formatted`; no whitespace error; nothing printed (the sides differ); no match; `67 relative links checked, 0 missing` |

## Not done

- **`make test` with the database, `make web-build`, `make web-test`, `make compose-check`:**
  not run. Only documents changed; the database run needs Docker.
- **The raw workflow output is not in the repository.** The journal and the transcripts live
  in the session directory under `~/.claude/projects/`; the flattened copy (`findings.md`,
  about 55k tokens) and the 41 probe files sit in the session scratchpad, which is wiped
  between sessions. The assessment quotes each probe's decisive lines and names its script.
- **Probes not re-run by the lead:** `adr_shape.py`, `commit_mix.py`,
  `unary_minus_context.py`, `latest_rejected_reverts.py`, `rederive_expected.py`,
  `golden_master_facts.py` (verifier re-runs only), and the strengths, by reading.
- **The second opinion itself** has not been run. Its answer gets its own entry when the owner
  brings it back.
- **No issue was filed** for the candidate issues in the assessment's section 10; each is the
  owner's call.
- **Commit and push:** on the owner's ask.
- **`ponytail:` markers:** none added.
