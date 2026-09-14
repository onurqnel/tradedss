# Design index

The English design set for the swing-trade decision-support system. It was
translated and condensed on 2026-09-09 from the Turkish design document, which
stays in git history (`git show 7f767f1:swingtrade-system-design.md`). Each file
fits one agent read (at most 250 lines and 15,000 characters), opens with its
former section number and a "Read this for" line, and ends with the
clarifications the English edition added, so every addition can be reviewed.

Target flow: Python computes → PostgreSQL stores → FastAPI serves → React
displays. Today the React → FastAPI `/api/health` link, the #1 contracts,
schema, migration runner and `swing db upgrade`, the #2 synthetic dataset
with its file-only ingestion (`swing ingest`), the #3 pure daily funnel
(stages 1–5, ranking, frozen setup, `setups/base_reclaim_v1.json`) and, since
2026-09-13, the #4 stage-6 reclaim (closed 30-minute intervals from the session
bounds, minute aggregation, the state machine with its events) and the
original-run replay with the canonical comparison contract exist, with the
#11 and #12 review fixes of the same day; since #5 (also 2026-09-13) runs are stored with
their evaluations and events, and `swing demo`, `swing replay` and
`swing verify` write provenance-linked static HTML/JSON reports.
Implementation state is recorded in the
[architecture decisions](../architecture-decisions.md) and the
[worklog](../worklog.md), never in these files.

Conventions: **Unverified**, **Decision needed** and **Assumption:** are kept
as markers; dates are ISO (`accessed 2026-09-07`); decimal points, not commas;
British spelling as in the ADR. The design files are the source for numbers
and rules; GitHub issues #9, #1–#8 and #10–#15 are the source for procedure and definition of
done; the ADR is the source for fixed decisions and their parameters.

## Files

| File | Contents |
|---|---|
| [01-architecture.md](01-architecture.md) | System proposal and scope assumptions, the two corrected strategy statements, data flow, component boundaries with their MVP subset, candidate snapshot and intraday hand-off, deterministic ranking, "why here" text, zero social weight and the LLM grade column, terminology, implementation status |
| [02-data-model.md](02-data-model.md) | Store revisions and runs; table vocabulary with the first-migration subset; bar logical key and the two hash families; the three kinds of time; run modes; point-in-time and price-basis rules; manifest fields |
| [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md) | Notation, initial universe, the six stages with thresholds, sector proxies and 13F, the frozen setup, the stage-6 reclaim state machine, sessions and bars, evaluation output, calibration and allowed metrics |
| [04-source-ingestion.md](04-source-ingestion.md) | Rights decision, the six-step text pipeline with its #1–#8 status, validity and intraday handling, untrusted text and prompt injection, retention and deletion, the deferred source catalogue and X/YouTube access limits |
| [05-technology-and-risks.md](05-technology-and-risks.md) | Technology choices with alternatives and current state, provider and storage notes, the archive decision, the risk table with owners, post-MVP observability and recovery targets |
| [06-mvp-scope.md](06-mvp-scope.md) | Deliverable and fixed scope, the work order for #9, #1–#8 and #10–#15 (replaces the former development plan), target layout, the nine acceptance criteria, the CLI contract, the phases after the MVP, open decisions |

## Where the former sections went

| Turkish section (lines) | Now |
|---|---|
| Implementation status (1–23) | 01, "Implementation status"; per-decision state in the ADR |
| 1 System architecture (24–71) | 01 |
| 2 Data model (72–114) | 02 |
| 3 Funnel stages (115–157) | 03 |
| 4 Source ingestion (158–205) | 04 |
| 5 Technology choices (206–234) | 05 |
| 6 Cost estimate (235–263) | Dropped. The licence decision and the no-paid-service boundary are in 06, "Open decisions"; the price survey stays in git history |
| 7 Risks (264–293) | 05 |
| 8 Agent operations plan (294–437) | Dropped. Its durable agent rules and the independent-evidence rule are in the root [CLAUDE.md](../../CLAUDE.md), linked from 06; the six priority numeric checks (8.7) are in [tests/reference/README.md](../../tests/reference/README.md) |
| 9 Core MVP (438–545) | 06; the day-by-day table and week estimates are dropped, the ordering survives as the work order |

## Which files to read per issue

| Issue | Read | Also |
|---|---|---|
| [#9](https://github.com/onurqnel/swing-trade/issues/9) Claude Code setup readiness | ADR "Local infrastructure and agent tooling" and "Claude Code replaces Codex" | root `CLAUDE.md`, `.claude/settings.json`, `.claude/skills/work-issue/SKILL.md` |
| [#1](https://github.com/onurqnel/swing-trade/issues/1) contracts and schema | 02, 05 (technology table), 06 | ADR decimal-v1 and utc-v1 |
| [#2](https://github.com/onurqnel/swing-trade/issues/2) fixtures and ingestion | 02, 04, 06 | 03 for the initial-universe thresholds the fixtures must satisfy |
| [#3](https://github.com/onurqnel/swing-trade/issues/3) daily funnel and setup | 01, 02, 03, 06 | `setups/README.md` |
| [#10](https://github.com/onurqnel/swing-trade/issues/10) daily funnel review follow-up | 03, 02 | ADR "Daily funnel and `base_reclaim_v1`", README "Daily funnel engine (#3)" |
| [#4](https://github.com/onurqnel/swing-trade/issues/4) aggregation and reclaim | 02, 03, 06 | #7's calendar contract |
| [#11](https://github.com/onurqnel/swing-trade/issues/11) #1/#2 review follow-up | 02, 04 | ADR "Review follow-up of #1 and #2 (2026-09-13, issue #11)", `migrations/README.md`, `fixtures/demo/README.md` |
| [#12](https://github.com/onurqnel/swing-trade/issues/12) stage-6 and replay review follow-up | 02, 03 | ADR "Closed-bar aggregation, the reclaim state machine and original replay (2026-09-13, issue #4)" and ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)", README "Stage 6, events and replay (#4)" |
| [#5](https://github.com/onurqnel/swing-trade/issues/5) demo CLI and reports | 01, 02, 06 | 04 for HTML escaping of source notes |
| [#6](https://github.com/onurqnel/swing-trade/issues/6) acceptance suite | 06, 03, 02 | `tests/reference/README.md` |
| [#7](https://github.com/onurqnel/swing-trade/issues/7) session calendar | 03, "Sessions and bars" | ADR utc-v1 |
| [#13](https://github.com/onurqnel/swing-trade/issues/13) stage-6 completeness signal | 03 "Sessions and bars" (the completion wait), 02 | ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)", README "Stage 6, events and replay (#4)", #7's calendar contract |
| [#8](https://github.com/onurqnel/swing-trade/issues/8) browser scenarios | ADR "Presentation skeleton" | `web/CLAUDE.md`, `web/playwright.config.ts` |
| [#14](https://github.com/onurqnel/swing-trade/issues/14) input-kind vocabulary | 02, 04 | `schemas/dataset-manifest.schema.json`, ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)" |
| [#15](https://github.com/onurqnel/swing-trade/issues/15) threshold and amount precision | 02, 03 | ADR decimal-v1 and ADR "Stage-6 and replay review follow-up (2026-09-13, issue #12)", `setups/README.md` |

The working protocol for an issue (read order, measuring first, test first,
verification commands, worklog entry, report) is
[`.claude/skills/work-issue/SKILL.md`](../../.claude/skills/work-issue/SKILL.md),
run as `/work-issue N`; the standing rules are in the root
[CLAUDE.md](../../CLAUDE.md).
