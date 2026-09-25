# 2026-09-24: Post-MVP documentation refresh: per-area navigation, a trimmed instruction layer, one project-state memory

## Work

- **Trigger.** The owner's brief `~/.claude/plans/post-mvp-docs-refresh-prompt.md`, outside the
  repository. No issue exists for this work, so the brief is the spec. The approved plan with the
  full migration table is `~/.claude/plans/run-claude-plans-post-mvp-docs-refresh-p-woolly-horizon.md`,
  also outside the repository; this entry is the record. Documents only: no code, schema, setup,
  migration, fixture, web, Makefile, CI or lock file changed.
- **Rules and standard.** Precedent: the [2026-09-14 context audit](2026-09-14-context-audit.md)
  (measure, row table, one owner round, apply, post-apply review); its Q1–Q3 and the plugin set
  stayed closed. mattpocock `writing-for-agents` was loaded before any instruction file was edited.
  Record (worklogs, the ADR's dated sections, `docs/reviews/`) was read as evidence and not edited;
  the only additions are this entry, its index row and the ADR section of the owner round.
- **A peer session.** On 2026-09-24 the session swing-trade-97 filed #17 and #18 in milestone
  "M2 Post-MVP cleanup" with the owner's approval and adds their work-order rows and filing record
  after this refresh is committed. So this refresh adds no row for them, and the ADR bullet on
  `.claude/settings.json` (its "read-only `git` … queries", contradicted by
  `git diff/log/show --output=<file>`) is left to #18.
- **Measured before editing** (HEAD `c42de7d`, tree clean):

  | File | Bytes / lines | Design file | Lines / chars (`wc -m`) |
  |---|---|---|---|
  | `CLAUDE.md` | 8,762 / 150 | 01 | 181 / 11,746 |
  | six directory `CLAUDE.md` | 5,765 / 90 | 02 | 158 / 13,105 |
  | `work-issue` skill | 3,560 / 77 | 03 | 244 / 14,977 |
  | `MEMORY.md` (machine-local) | 5,005 / 29 | 04 | 189 / 14,042 |
  | ADR living head | 11,669 (lines 1–182) | 05 | 163 / **15,010, over the limit** |
  | ADR dated log | 121,936 (lines 183–1,850) | 06 | 231 / 13,058 |
  | | | README | 73 / 7,097 |

  A throwaway checker in the session scratchpad lists, for every guidance file, relative links and
  anchors that do not resolve and backticked repo paths, make targets, `swing` subcommands and
  `swing.*` module paths that do not exist. A liveness probe planted one defect of each kind and all
  were caught. At HEAD: guidance 154 links, 0 in every error column; record 119 links, 0 broken
  links, 0 broken anchors, 28 missing paths, 3 bad make targets, 0 bad `swing` commands, 1 bad
  module (history, not edited); memory 4 dangling `[[links]]`. There were 14 closed-issue memories,
  not the 13 the brief names.
- **Inventory.** A read-only workflow, `wf_48fdbc3a-8dd` (263 agents, 0 errors): 7 cluster finders,
  a skeptic per finding, 3 drafters with a verifier each (the per-area table, an ADR index, the
  cold-start expected lists) and a completeness critic. 249 findings: 46 confirmed, 188 amended,
  15 refuted. The lead reproduced a sample from every cluster, and all held: the reporting import
  allow-list lacks `session_calendar`; `claim.review_status` exists in `0002`; `make demo` prints
  candidate and event counts; the web client has no automatic retry; SYN-A8 and SYN-B2 have 259 and
  150 daily rows; the ranking key order is sector strength, relative return, base width, dollar
  volume, id; `ensure_setup_version` conflicts on another hash; the Makefile and `pyproject.toml`
  comments carry the `.env`-recipe and `--tb=short` reasons.
- **Owner decisions, 2026-09-24, one AskUserQuestion round**, each the recommended option:
  - C1: the 06 table stays the single copy of the order; with no open row, the owner names the
    next issue; #16 waits on the owner's input.
  - C2 + C3: a per-area table replaces the per-issue table and is the ADR index (each area's
    sections oldest to newest; a later section's "Replaced sentences" win); a "superseded by" note
    inside a dated section counts as editing the record, so none is added.
  - C4: one project-state memory replaces the 14 closed-issue memories.
  - Extras: only "design status columns become code-home columns" was taken; the Deferred-list
    additions, `SWING_REQUIRE_DATABASE=1` in the root verification set and a new
    `src/swing/infrastructure/CLAUDE.md` were not (see Not done). C5's other surfaces were moot:
    root shrank without them.

  C1 and C2 meet the root triggers (a decision the design left open; a parameter of
  "Work order: plan IDs, milestones and blocked-by links (2026-09-14)" changes), recorded in the ADR
  section [Post-MVP documentation refresh (2026-09-24)](../architecture-decisions.md#post-mvp-documentation-refresh-2026-09-24).
- **After the critic.** The "Clarifications added in the English edition" sections stay as
  written: they are the provenance list of the 2026-09-09 edition (repo practice `9b975bf`,
  `ed938ed`), so every row touches body text only.
- **Applied**, 135 rows (group A unless marked). A workflow, `wf_73e2d234-033` (15 agents, one
  owner per file, 0 errors), applied the READMEs and `development.md`, then the design files, then
  the ADR head, in the brief's order; the lead applied the skill, the directory `CLAUDE.md` files,
  root `CLAUDE.md` last, and the memory. Each row came from its finding's skeptic-amended change.
  - `tests/reference/README.md` (T1–T8): bullets retitled by area with no regrouping (C2); every
    "since #N" attribution dropped with each assertion kept; the "Owning issue" column became
    "Tests"; stale "while the MVP is being implemented" and "when the numeric implementation
    arrives" gone; the skip and `--tb=short` text points to `development.md`. The baseline-hash
    sentences stay verbatim for #17.
  - `fixtures/demo/README.md` (F1–F6), `migrations/README.md` (M1–M3), `schemas/README.md`
    (SC1–SC5): issue keys and history clauses dropped, the ingest command points to
    `development.md`, the daily row counts (259 for SYN-A8, 150 for SYN-B2), the `StageStatus`
    home, the add-table rule without "MVP work", what `make config-check` checks (`PAYLOAD_PATHS`).
  - `setups/README.md` (S1–S6): "the first versioned setup"; stage 6 takes its timeframe, basis and
    completion wait from contract constants; the ranking keys in code order; a new "Publishing a new
    version" section (a setup version is its definition hash, so a changed threshold ships as a new
    version; approval null until the owner reviews; `--setup`; `PAYLOAD_PATHS`; run mode 2).
  - `README.md` (RM1–RM4), `docs/development.md` (D1–D11), the `docs/worklog.md` header (W1):
    current status, the CI database gap, versions pointed to their config files, one exit-code
    paragraph, the `make demo` output, no automatic web retry, topic-labelled ADR links.
  - `docs/design/README.md` (DR1–DR5, C2/C3): "Which files to read per area" (13 area rows) and
    "Post-MVP phases" (each phase's seam, the Deferred items it would lift and its open decision,
    with **Decision needed** where the design leaves a home open); the protocol and precedence
    copies went.
  - Design 01–06 (A1-1 … A6-9): "Read this for" lines by topic; the status columns became "Code
    home and boundary" (01), "Notes" (02) and "In code" (04), and 05's "State (2026-09-09)" column
    was dropped with its rule clauses moved into the Choice and Alternative cells (extras); 01's
    Collector, Text extractor and Job scheduler cells carry **Decision needed** for new code homes;
    02's `universe_snapshot` and `corporate_action_revision` are marked deferred, `feature_value`
    unwritten, run modes 2–3 without a runner; 03 keeps every threshold, its reason-code, ranking and
    price-basis copies point to their homes; 06's Work order gains the C1 fallback, its layout list
    points to the ADR directory mapping and each phase to the phase table.
  - ADR living head (H1–H15): the MVP is delivered; the pointer to the per-area table; `jsonschema`
    and `tzdata` rows; the uv version and the Playwright details point to their sources; the module
    paragraph describes the code; the Deferred history clauses, the "open rows" clause and the
    "no issue owns them" notes went; thresholds point to 05. The settings bullet is unchanged (H6).
  - `/work-issue` (K1–K2): step 1.4 reads the per-area rows; step 7 defers to root.
  - Directory `CLAUDE.md` (DC1–DC10): duplicates of root removed, issue keys replaced by ADR section
    names, replay described as the code does it, `session_calendar` added to reporting's list, and
    `web/CLAUDE.md` gained the no-digit-assertion rule of ADR "Browser scenarios".
  - Root `CLAUDE.md` (R0–R8): "Read first" points trigger-first to the per-area table; the C1
    fallback; the LLM-grade sentence, the GitHub Actions sentence, the `.env`-recipe sentence, the
    production-inference clause and the `make check`/`make test` sentence went to their homes
    (design 01 and 04, the ADR, the Makefile and `pyproject.toml` comments, `development.md`); the
    "(#11 section)" pointer names the ADR bullet.
  - Memory (C4, machine-local): the 14 closed-issue memories were copied to
    `~/.claude/projects/-home-onur-git-swing-trade/memory-archive/2026-09-24/` and replaced by
    `project-state.md` (the review practice, plans outside the repo, the browser-harness port
    clash, a pointer to the local-database worklog); stale Turkish-era references, cached repo facts
    and links to the folded files were fixed. The peer's `issues-m2-03-m2-04-drafts.md` and its
    index line were not touched.
- **Sizes after:**

  | File | Bytes / lines | Design file | Lines / chars (`wc -m`) |
  |---|---|---|---|
  | `CLAUDE.md` | 8,221 / 146 | 01 | 186 / 14,648 |
  | six directory `CLAUDE.md` | 5,945 / 93 | 02 | 161 / 14,331 |
  | `work-issue` skill | 3,566 / 77 | 03 | 243 / 14,508 |
  | `MEMORY.md` | 2,961 / 16 | 04 | 194 / 14,376 |
  | ADR living head | 11,806 (lines 1–180) | 05 | 162 / 13,903 |
  | | | 06 | 221 / 12,153 |
  | | | README | 116 / 14,996 |

- **Post-apply review.** A read-only workflow, `wf_b59cf33f-cc5`, compared the diff with the
  approved table (5 reviewers, a skeptic per discrepancy). 4 were reported; 3 confirmed and fixed
  (the phase-1 row gained the ADR #6 "Data-quality failures (decision 4)" link; three area rows
  gained the ADR sections that hold their current decisions; an unapproved "Dated sections are
  never edited." sentence left the ADR head); 1 refuted.
- **Cold-start probe.** The expected lists were fixed in the plan before applying. Three fresh
  read-only agents got only "Start from the root CLAUDE.md of this repo. List, in order, the files
  you would read and the rules you would follow before writing code." and a task:
  - Licensed end-of-day bar adapter: 13 of 13 items reached, with gaps inside three (design 05's
    IEX note, design 02's run mode 3, the ADR "Working boundary" paragraph) and one miss, ADR #10
    "One feed per run". Fixed: the market-data area row now lists the #10 section.
  - Stored ranked candidates from the API to the web app: 13 of 14; the `development.md`
    "Artifact contract" (the `report.json` shape) was not named. Reported.
  - `base_reclaim_v2` with one changed threshold: 11 of 13; missed 06 "Fixed scope" ("exactly one
    `base_reclaim_v1`") and the run-mode-2 separation. Fixed: the setups README's publishing section
    points to run mode 2 and `src/swing/replay/CLAUDE.md`. All three agents stopped before code and
    routed the scope question to the owner.

## Verification (with exit codes)

| Command | Exit | Result |
|---|---|---|
| `git status --short`; `git rev-parse --short HEAD`, before the first edit | 0; 0 | empty; `c42de7d` |
| checker (scratchpad `check_docs.py`) on HEAD | 0 | guidance 154 links, 0 errors; record 119 / 0 / 0 / 28 / 3 / 0 / 1; memory 4 dangling links |
| checker liveness probe (synthetic text, one planted defect per kind) | 0 | every kind caught, valid forms passed |
| checker on the edited tree | 0 | guidance 251 links, 0 in every error column |
| checker `--baseline-record` (this entry, its row and the new ADR section excluded) | 0 | record 119 / 0 / 0 / 28 / 3 / 0 / 1, equal to HEAD |
| `git diff -- docs/worklog/ docs/reviews/` before this entry | 0 | empty; `docs/worklog.md` changed only in its header |
| `wc -l`, `wc -m` over `docs/design/*.md` | 0 | every file ≤ 250 lines and ≤ 15,000 chars (05 from 15,010 to 13,903) |
| `make UV=.tools/bootstrap/bin/uv check` (with `-C` and an absolute `UV`) | 0 | Ruff `All checks passed!`, `166 files already formatted`, mypy `Success: no issues found in 85 source files`, `Validated 2 TOML file(s), 1 JSON settings file(s), dependency declarations, 4 JSON schema(s), and 4 payload(s).`, Prettier clean |
| `docker compose -f compose.yaml -f compose.local.yaml up -d --wait --wait-timeout 60 db` | 0 | `Healthy` (it was `Exited (0)`) |
| `SWING_REQUIRE_DATABASE=1 make … test`, under `ulimit -u 4000` and `timeout 520` | 0 | `828 passed in 216.82s` |
| `docker compose … stop db` | 0 | `Stopped`, as found |
| `.tools/bootstrap/bin/uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | no whitespace error |
| inventory, apply and review workflows | n/a | `wf_48fdbc3a-8dd` 263 agents, `wf_73e2d234-033` 15, `wf_b59cf33f-cc5` 12; 0 errors |
| after this entry and its row: checker | 0 | guidance 251 links, 0 errors; record 123 links with 2 "broken", both links to this entry, which exists but is untracked until committed; `--baseline-record` 119 / 0 / 0 / 28 / 3 / 0 / 1 |
| checker functions over this entry alone | 0 | 2 links, both resolve; 3 paths named as candidates not created (`src/swing/infrastructure/CLAUDE.md`, `.claude/rules/`) |
| after this entry: `make … check`; `git diff --check` | 0; 0 | the same five lines with `167 files already formatted`; no whitespace error |
| `git diff --no-index --check /dev/null` on this entry; trailing-space grep | 1; 1 | exit 1 only because the sides differ, no whitespace line; no match |

`uv` is not on this machine's `PATH`; each `make` used `.tools/bootstrap/bin/uv`.

## Not done

- **The ADR settings bullet** (".claude/settings.json … read-only `git` … queries"): left
  unchanged for #18, which owns it.
- **Suspected code defects and rule contradictions, reported and not fixed:** stale docstrings in
  `src/swing/__init__.py:1`, `src/swing/api/routes.py:1`, `src/swing/reporting/__init__.py:1` and
  `src/swing/ingestion/dataset.py` ("since #7"); `src/swing/infrastructure/schemas.py` names three
  loaders, not the calendar's; the `0002` comment "never runtime checks" (applied migration);
  `funnel.py` `rank_candidates` docstring groups the keys by direction; the generator comment "260
  sessions per instrument" and the manifest's `data_only_files` text (fixture data);
  `setups/base_reclaim_v1.json` `description` vs the setup-version conflict rule; design 03's "every
  numeric bound … is a setup-version parameter" vs the stage-6 contract constants; 03's one
  minute-data contract vs the run path's daily files; 03's per-bar completion wait vs the engine's
  session-close instant; `swing demo --setup <new version>` at a past cutoff records run mode 1
  (plausible); no code writes `market_session`; the `test_cli.py` pin of the last migration line
  changed in the same commit as `0006` (`0c0a7ad`), against the expected-value rule.
- **Candidates not taken:** Deferred-list bullets for run modes 2–3 and calibration research and a
  pointer to design-only deferrals; `SWING_REQUIRE_DATABASE=1` in the root verification set;
  `src/swing/infrastructure/CLAUDE.md` (it would change the #5 decision); `.claude/rules/`, a
  point-in-time review skill, the five 2026-09-14 hook candidates and a docs-link check in
  `make check`; the stale Deferred condition of the point-in-time review skill; the `.codex`
  Deferred bullet; a merge of the frozen #2 paragraphs in `fixtures/demo/README.md`; a regroup of
  `tests/reference/README.md` by file.
- **Clarifications sections left as provenance**, although some bullets now annotate changed text:
  01 ("left to #3", the "MVP subset and status" column, "06 is expected to link here"), 02 (the
  first-migration subset, the MVP raw archive, run modes), 03, 04 (the status column, "processing",
  "before #7's calendar", "outside #1–#8"), 05 (the State column, "no issue owns"), 06 (the #1
  wiring note, the layout list).
- **Issue keys left outside every row:** `tests/reference/README.md` "(#8)" and "measured before
  #5"; the per-file "(issue #N)" tags in `migrations/README.md`; design 04's rule cells "(#2 …)" and
  "#1"; design 05's risk cells "(already tested by #2 and #6)", "(#4)" and "Landed: #1/#3/#6".
  Also left: `README.md` "the nightly scan" beside "no schedule"; 05's "delayed data for the MVP".
- **Cold-start misses reported, not fixed:** the `development.md` artifact contract for the API
  task; 06 "Fixed scope" for the setup task; the gaps inside items of the adapter task. The design
  index is at 14,996 of 15,000 characters, so further cells need a trim first.
- **Refuted findings, no change:** INS-7, INS-13, INS-17, INS-21, DSA-21, DSB-13, DSB-20, DSB-31,
  DEV-12, DEV-19, ADR-8, ADR-13, CRT-7, CRT-8, CRT-15, and the review's DA-3.
- **Line numbers:** the ADR head is two lines shorter, so every dated section moved up two lines;
  record entries cite `ADR:NNN` as of their own commit.
- **Memory:** the peer's `issues-m2-03-m2-04-drafts.md` still links the folded
  `[[issue-15-decisions]]`.
- **Not run:** `/context` in a fresh session, which the owner ran on 2026-09-25 (the
  [2026-09-25 entry](2026-09-25-synced-plugins-disabled.md)); `make web-build`, `make web-test`
  and `make compose-check`, since no web or Compose file changed.
- **`ponytail:` markers:** none added.
- **Scratchpad:** the checker, the row packets and the workflow outputs are wiped with the session;
  this entry and the ADR section hold what they established.
- **No GitHub edit.** On the owner's ask (2026-09-25) the guidance files were committed as
  `59213f4`, and this entry with the ADR section and the index row as `71467bc`; both were pushed
  as `c42de7d..71467bc`, and CI run 36127396881 finished success (`726 passed, 102 skipped`).
