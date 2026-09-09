# Schemas

`extraction.schema.json` is a draft raw-claim envelope corresponding to the
`LLMExtractedRawData` type. Numeric claims stay as strings and unknown fields
are rejected. This file is not yet a complete extraction service contract or a
runnable setup.

`make config-check` validates the schema syntax with the locally installed JSON
Schema implementation; it does not download `$schema` URLs. Explicit date/time
checks, per-source evidence limits, entitlement checks, and symbol resolution
must be added when ingestion is implemented. JSON format alone does not prove
correctness.

HTTP responses are separate from the extraction schema in this directory:
[API schemas](../src/swing/api/schemas.py) are defined with Pydantic and the
[web client](../web/src/api/client.ts) with Zod. The current HTTP contract is
only the `/api/health` response; it does not convert an LLM claim into a
computed result. OpenAPI is served by the running FastAPI service at
`/api/openapi.json`.
