# Schemas

`extraction.schema.json` is a draft raw-claim envelope corresponding to the
`LLMExtractedRawData` type. Numeric claims stay as strings and unknown fields
are rejected. This file is not yet a complete extraction service contract or a
runnable setup.

`dataset-manifest.schema.json` is the envelope of `fixtures/demo/manifest.json`
(#2), `setup.schema.json` the envelope of the versioned setup files under
`setups/` (#3) and `calendar.schema.json` the envelope of the versioned session
calendars under `calendars/` (#7); each is checked in code again after the
schema, and the manifest and definition hashes are recomputed by the contracts,
never trusted from the file.

`make config-check` validates the schema syntax with the locally installed JSON
Schema implementation and the shipped manifest, claim, setup and calendar
payloads against them; it does not download `$schema` URLs. JSON format alone does not
prove correctness: the ingestion code checks after the schema what it cannot
express (instants through `parse_instant_text`, evidence offsets as real ints
inside the note, the manifest hash, the receipt metadata and the recorded
collection and storage rights); symbol resolution and per-source evidence
limits have no implementing issue yet.

HTTP responses are separate from the extraction schema in this directory:
[API schemas](../src/swing/api/schemas.py) are defined with Pydantic and the
[web client](../web/src/api/client.ts) with Zod. The current HTTP contract is
only the `/api/health` response; it does not convert an LLM claim into a
computed result. OpenAPI is served by the running FastAPI service at
`/api/openapi.json`.
