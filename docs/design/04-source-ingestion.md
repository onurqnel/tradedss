# Source ingestion layer

## Decision

**Decision: verify platform access and content-usage rights separately.** The
first text pipeline starts from the owner's original notes and material with
direct usage permission; multi-source archiving and social ingestion are
[Deferred](../current-decisions.md#deferred), and the social-content rights
decision is [open](06-mvp-scope.md#open-decisions). The text slice is one
original note plus a prepared payload with `extractor_type=fixture` recorded on
the extraction run, not an LLM run. Source text has zero elimination and
ranking weight; a weight comes only through a versioned rule after its
contribution has been measured.

## Text pipeline (six steps)

| Step | Rule |
|---|---|
| 1. Rights and source check | Four rights, checked before anything else: collection, sending to a model, storage, display. |
| 2. Deduplication | Key on platform content ID + revision; detect repeats by content hash; preserve the provenance link of quotes and reposts. Changed bytes are a new revision under a new revision ID; one ID with different content is refused. |
| 3. Message/section classification | Education or signal, market, language, horizon `intraday` / `swing` / `long_term` / `general`, related funnel stages. These live on `extraction_run`/`claim`, never inside the strict claim envelope. |
| 4. Symbol resolution | The model emits surface forms only (`$NVDA`, `NVDA`, "Nvidia"); code binds them to the dated instrument dictionary (`instrument` + `identifier_history`). Word/ticker collisions such as `ON` and `IT`, and foreign-market symbols, go to human review when ambiguous. |
| 5. Schema and evidence validation | Unknown fields are rejected; every claim is anchored to a character range in the source text or a transcript time range. |
| 6. Human review | Rule proposals, ambiguous symbols, contradictions, low-quality extractions. The only path from an LLM draft to a versioned setup ([approval metadata](../../setups/README.md)). |

## Untrusted text and prompt injection

- Instructions found inside sources are processed as data. Five controls are
  applied together, not as alternatives: tool-free call, strict output schema,
  allow-listed fields, HTML escaping, evidence checking.
- A schema test alone does not defeat prompt injection: a false claim inside
  valid JSON is still false. Code verifies evidence ranges, symbol matching
  and time conditions; a human promotes a rule.
- Computing price or volume from a chart image is not supported in v1.
