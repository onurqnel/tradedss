# Source ingestion layer

*Formerly section 4 of the Turkish design document (git history
`7f767f1:swingtrade-system-design.md`); translated and condensed 2026-09-09.
Target design, not implementation status — see
[current decisions](../current-decisions.md) and the
[worklog](../worklog.md).*

Read this for text ingestion (the rights gate, deduplication, evidence checks,
untrusted text), the tables it binds to ([02](02-data-model.md)), HTML
escaping and evidence per report row, replay of a stored extraction, and the
permitted-text-extraction phase of [06](06-mvp-scope.md#after-the-core-mvp).

## Decision

**Decision: verify platform access and content-usage rights separately.** The
first working text pipeline starts from the owner's original notes and material
with direct usage permission. Automated archiving of every named source is not a
precondition of the first delivery: multi-source archiving is deferred
([Deferred](../current-decisions.md#deferred)), and the social-content rights
decision is still open ([open decisions](06-mvp-scope.md)). The MVP text slice
is one original note plus a prepared payload with `extractor_type=fixture`
recorded on the extraction run, not an LLM run. No model is in the loop yet:
`src/swing` makes no model call, and permitted text extraction is a
[post-MVP phase](06-mvp-scope.md#after-the-core-mvp).

## Text pipeline (six steps)

| Step | Rule | In code |
|---|---|---|
| 1. Rights and source check | Four rights, checked before anything else: collection, sending to a model, storage, display. | Collection and storage: `load_manifest` (`swing.ingestion.dataset`) refuses the source before any write. Display: `swing.reporting.model` withholds the note. Model transmission is a recorded-decision field (`rights_model_transmission`), not a runtime check, while no model is called. |
| 2. Deduplication | Key on platform content ID + revision; detect repeats by content hash; preserve the provenance link of quotes and reposts. | `content_revision` (migration 0002): identical bytes create no duplicate; changed bytes are a new revision under a new revision ID and the earlier observation stays ([02-data-model.md](02-data-model.md)); one ID with different content is refused. No quote/repost source exists. |
| 3. Message/section classification | Education or signal, market, language, horizon `intraday` / `swing` / `long_term` / `general`, related funnel stages. These live on `extraction_run`/`claim`, not inside the strict claim envelope (#2: it contains no `extractor_type` field; extra fields are rejected). | None. |
| 4. Symbol resolution | The model emits surface forms only (`$NVDA`, `NVDA`, "Nvidia"); code binds them to the dated instrument dictionary (`instrument` + `identifier_history`, #1). Word/ticker collisions such as `ON` and `IT`, and foreign-market symbols, go to human review when ambiguous. | None; the tables exist (0001). |
| 5. Schema and evidence validation | Unknown fields are rejected; every claim is anchored to a character range in the source text or a transcript time range. `schemas/extraction.schema.json` is shape only: it pins `additionalProperties: false` and integer `evidence_start`/`evidence_end` with `minimum: 0`, but does not bound offsets by document length, does not reject reversal and has no transcript time-range field. | `swing.ingestion.text` makes the code checks: offsets outside or reversed, dates, a number instead of `raw_value_text`. The transcript time range is unmodelled. |
| 6. Human review | Rule proposals, ambiguous symbols, contradictions, low-quality extractions. The only path from an LLM draft to a versioned setup ([approval metadata](../../setups/README.md)). | None: `claim.review_status` is stored, and the review queue is on the ADR Deferred list. |

Steps 1, 2 and 5 have partial code; steps 3, 4 and 6 have none.

## Validity, intraday content and drafts

- Default validity: a dated opinion lives three sessions; an intraday opinion
  lives for its own session. These are versioned strategy assumptions, not
  prose rules. A session is a trading session of the versioned session
  calendar (today `calendars/nyse-v1.json`; ADR "Session calendar `nyse-v1`
  and packaged tzdata"); no code applies these lifetimes yet.
- Educational content, even when treated as timeless, is not exempt from
  rights and validity checks.
- Intraday content is not excluded outright: tag it `intraday`, exclude it
  from the swing rule search, and never forward it automatically into
  **funnel stage 6, the 30-minute reclaim of
  [03-funnel-and-reclaim.md](03-funnel-and-reclaim.md)** (not pipeline step 6
  above). A human must explicitly restate the timeframe used and the
  applicable condition.
- Keep both the raw transcript and the distilled rule when storage rights
  allow. The LLM produces drafts only. Statements that cannot be quantified
  stay recorded as uncertainty; the model never invents a threshold for them.
  The post-MVP watchlist grade is a draft of the same kind: stored, displayed
  beside the rank, never a ranking input (ADR 2026-09-09).
- The text extractor process has no access to SQL, shell, broker or
  data-provider tools (component table in
  [01-architecture.md](01-architecture.md)).
- Replay uses the stored verified extraction, never a new model call.

## Untrusted text and prompt injection

- Instructions found inside sources are processed as data. Five controls are
  applied together, not as alternatives: tool-free call, strict output schema,
  allow-listed fields, HTML escaping, evidence checking.
- A schema test alone does not defeat prompt injection: a false claim inside
  valid JSON is still false. Code verifies evidence ranges, symbol matching
  and time conditions; a human promotes a rule.
- Computing price or volume from a chart image is not supported in v1.
- Where this holds: the ingestion path (`swing.ingestion.text`;
  `test_text_fixture.py`: a note with shell or tool instructions or URLs stays
  literal data; no ingestion module imports a model client, and only the
  owner-run `ingestion/alpaca.py` a network client);
  the report (`swing.reporting.render` escapes every text server-side and
  renders source notes apart from computed reasons; the script-bearing note
  test in `test_reporting.py`); the runtime (`test_cli_demo.py`: the demo page
  carries no script, and an import allowlist shows no provider or LLM path).
  The React rule in `web/CLAUDE.md` covers only the browser, not the static
  report.

## Retention and deletion

- "Immutable for the retention period" is not "indefinite retention". A
  required deletion must reach raw copies, quotations, embeddings, related
  derivatives and backups. The tombstone/deletion machinery
  (`deletion_tombstone`) is in no [migration](../../migrations/README.md):
  deferred.
- Live now: a run must declare explicitly when stored evidence cannot
  reproduce the original; keeping a hash is not keeping the content. The
  original-run replay (`swing.replay`) reports this as `non_reproducible`; the
  acceptance tests are listed in
  [tests/reference/README.md](../../tests/reference/README.md).

## Sources and platform access (deferred)

The classifications below are initial inferences from the primary material
that could be accessed. Full account histories and video transcripts were not
reviewed, and no source's trading success was verified. Social content has
zero elimination and ranking weight in v1, as does the LLM watchlist grade
([01-architecture.md](01-architecture.md)). The catalogue is six assessed
sources plus two unverified, not eight usable sources. "Funnel stage" refers to
stages 1–6 of 03-funnel-and-reclaim.md.

| Source | Proposed default type | Funnel stage | Language | Assessment and evidence |
|---|---|---|---|---|
| Julian Komar | Both; education-weighted | 1–5 | EN | Growth/momentum, leading stocks, bases and volume align with the system. [Own education scope](https://julian-komar.com/growth-traders-toolbox/), accessed 2026-09-07. |
| Sunil Gurjar | Both; education first in this system | 3, 5 | EN examples; some HI in courses | India-market focus: dated calls must not be transferred to US symbols. [Own site](https://sunilgurjar.com/), accessed 2026-09-07. |
| Cuma Cevik | Dated opinion; education direction **Unverified** | 1, 2 | TR | The accessed sample supports theme and company research; it is not evidence of a technical setup. [Own post](https://x.com/cevikfinance/status/2002413600917401892), accessed 2026-09-07. |
| Sean Trades | **Unverified**; the owner had no prior familiarity | no stage assigned | **Unverified** | Access to the primary profile failed. [Given profile](https://x.com/SRxTrades), access attempted 2026-09-07. |
| Ian / `ohiain` | **Unverified** overall; the owner did not know the source well enough | no stage assigned | Single accessible example EN | One risk-management post does not characterise the account's swing methodology. [Indexed post](https://x.com/ohiain/status/2034364554231296219), accessed 2026-09-07 via index; direct open failed. |
| Bora Ozkent | Both; dated market commentary weighted | 1, 2 | TR | Context for technology, macro and company research; do not assume a technical-setup source. [Own site](https://www.boraozkent.net/), accessed 2026-09-07. |
| Daytrade Warrior | Education | 6, review only; closed for v1 (note below) | EN | Intraday momentum focus confirmed; use of a 30-minute reclaim method is **not** confirmed. [Official day-trading guide](https://www.warriortrading.com/day-trading/), accessed 2026-09-07. |
| Qullamaggie | Education | 2, 3, 5 | EN | Strong-stock, consolidation and breakout methodology aligns; transfer of intraday details needs separate review. [Own setup description](https://qullamaggie.com/my-3-timeless-setups-that-have-made-me-tens-of-millions/), accessed 2026-09-07. |

Note on Daytrade Warrior: the original "may be reviewed for stage 6" cannot
happen in v1. Stage 6 is closed for v1: a fixed `base_reclaim_v1` state
machine with no intraday volume condition in the first version, where an
alternative pivot is a new setup version, not a code fork
([03](03-funnel-and-reclaim.md)).

**Pre-production sample — BLOCKED, not a ready checklist.** Before production,
run human classification over 20 permitted samples per X account spread across
four weeks and three permitted items or notes per YouTube channel, then update
the source defaults from that review. It cannot start: X text must not be sent
to a model until the scope below is settled, YouTube automatic extraction is
**Unverified**, and the social-content rights decision is open.

**X access.** Resolve account names to permanent user IDs; read the official
user-timeline endpoint incrementally with `since_id` and pagination. The
timeline returns limited history; it is not a complete historical archive.
[X timeline integration](https://docs.x.com/x-api/posts/timelines/integrate),
accessed 2026-09-07.

X requires stored content to stay consistent with deletion and edit events; a
removal request carries a 24-hour limit. Redistribution and the approved use
purpose are also restricted.
[X Developer Policy](https://docs.x.com/developer-terms/policy), accessed
2026-09-07. No scheduler exists to meet the 24-hour limit: no migration
creates the `job`/`outbox` tables, and queue workers are
[deferred](../current-decisions.md#deferred).

Do not confuse the foundation/frontier model training and fine-tuning
prohibition with permission to run inference. The suitability of the planned
third-party LLM processing, storage and derivative-output use is
**Unverified**; do not send X text to a model until that scope is settled.
[X Developer Agreement](https://docs.x.com/developer-terms/agreement), accessed
2026-09-07.

**YouTube access.** For known channels use `channels.list` → uploads playlist
→ `playlistItems.list` → `videos.list`; search is not needed. Metadata access
is not caption-download authority: `captions.download` requires OAuth plus edit
permission on the video, and public captions are not a general-purpose
transcript API. Without those rights the transcript-evidence half of step 5
has no input.
[YouTube Data API](https://developers.google.com/youtube/v3/getting-started),
[Captions download](https://developers.google.com/youtube/v3/docs/captions/download),
accessed 2026-09-07.

YouTube terms restrict scraping, unauthorised audio/video download and derived
data built from API data; most stored metadata must be refreshed or deleted
within 30 days (no scheduler exists). Permission for automatic setup
extraction in this project is **Unverified**. Use the API for discovery
and links; extract only from material the author has directly licensed or from
original notes. Author permission does not by itself waive the platform terms.
[YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies),
accessed 2026-09-07.

## Clarifications added in the English edition

- Per-step status column; only steps 1, 2 and 5 have partial #2 coverage.
- The model-transmission right is a recorded-decision field, not a runtime
  check, in #1–#8; "processing" in the directory rule file means that right.
- Classification fields live on `extraction_run`/`claim`, not in the envelope.
- The dated instrument dictionary named as `instrument` + `identifier_history`.
- `schemas/extraction.schema.json` described as shape only; the transcript
  time range recorded as unmodelled; #2's code checks listed.
- "Stage six" disambiguated to funnel stage 6, the 30-minute reclaim.
- Validity lifetimes marked as unexpressible before #7's calendar.
- Deletion machinery scoped to "outside the first migration set"; the
  replay-honesty half marked live (#4, #6).
- Catalogue counted as six assessed plus two unverified; "no stage assigned"
  written into the two cells instead of leaving them blank.
- Daytrade Warrior's stage-6 review marked closed for v1 (03 and #4).
- Pre-production sample marked BLOCKED with the three blocking reasons.
- 24-hour deletion limit and 30-day refresh annotated "no scheduler; outside
  #1–#8".
- `extractor_type=fixture` (from the MVP scope) stated here.
- Tool-free extractor boundary and "schema test alone is not enough" imported
  from the former sections 1 and 8; landing points #2/#5/#6 and the browser
  scope of `web/CLAUDE.md` added.
- Dates rendered ISO; "access attempted" kept distinct from "accessed".
