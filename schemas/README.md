# Schemas

`extraction.schema.json` is a draft raw-claim envelope corresponding to the
`LLMExtractedRawData` type. Numeric claims stay as strings and unknown fields
are rejected. This file is not yet a complete extraction service contract or a
runnable setup.

`dataset-manifest.schema.json` is the envelope of `fixtures/demo/manifest.json`
(#2) and `setup.schema.json` the envelope of the versioned setup files under
`setups/` (#3); both are checked in code again after the schema, and the
manifest and definition hashes are recomputed by the contracts, never trusted
from the file.

`make config-check` validates the schema syntax with the locally installed JSON
Schema implementation and the shipped manifest, claim and setup payloads
against them; it does not download `$schema` URLs. Explicit date/time
checks, per-source evidence limits, entitlement checks, and symbol resolution
must be added when ingestion is implemented. JSON format alone does not prove
correctness.

HTTP responses are separate from the extraction schema in this directory:
[API schemas](../src/swing/api/schemas.py) are defined with Pydantic and the
[web client](../web/src/api/client.ts) with Zod. The current HTTP contract is
only the `/api/health` response; it does not convert an LLM claim into a
computed result. OpenAPI is served by the running FastAPI service at
`/api/openapi.json`.
