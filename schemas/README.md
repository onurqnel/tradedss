# Schemas

`extraction.schema.json` is the draft raw-claim envelope of the
`LLMExtractedRawData` type, shape only: numeric claims stay as strings and
unknown fields are rejected. It is not yet an extraction service contract; the
validation rules are [design 04,
step 5](../docs/design/04-source-ingestion.md#text-pipeline-six-steps),
checked in code by `src/swing/ingestion/text.py`.

`dataset-manifest.schema.json` is the envelope of `fixtures/demo/manifest.json`
and `fixtures/leader_reclaim/manifest.json` (#42),
`setup.schema.json` the envelope of the versioned setup files under `setups/`
(its leader section a `oneOf` of the share form and the count form, #34, and
an optional `market` section with `index_ema_window` and
`max_volatility_close`, issue #35, an optional `gates` key whose one
value `leader_and_market` requires the market section, issue #36, and an
optional `context` section of eight windows, which requires the `gates` key,
issue #37, and an optional `universe.index_ids`, a non-empty list of distinct
index ids, issue #40)
and `calendar.schema.json` the envelope of the versioned session calendars under
`calendars/`; each is checked in code again after the schema, and the manifest
and definition hashes are recomputed by the contracts, never trusted from the
file. The manifest's `fixture` block, outside the hash, may carry an optional
`market_instruments` block naming the market gate's `index` and `volatility`
ids (issue #39), each non-empty; `swing demo` records each id in the run
configuration only when it is given.

`make config-check` validates the schema syntax with the locally installed JSON
Schema implementation, and checks each payload listed in `PAYLOAD_PATHS` of
`scripts/check_scaffold.py` against its schema. It does not download `$schema`
URLs. A payload file that is not in that list, such as a new setup version or
calendar, is not checked by this target. JSON format alone does not prove
correctness: the ingestion code checks after the schema what it cannot express
(instants through `parse_instant_text`, evidence offsets as real ints inside
the note, the manifest hash, the receipt metadata and the recorded collection
and storage rights); symbol resolution and the transcript time range are not
implemented (steps 4 and 5 of the text pipeline in
[design 04](../docs/design/04-source-ingestion.md#text-pipeline-six-steps)).

HTTP responses are separate from the extraction schema in this directory:
[API schemas](../src/swing/api/schemas.py) are defined with Pydantic and the
[web client](../web/src/api/client.ts) with Zod. Routes and the OpenAPI URL:
[docs/development.md](../docs/development.md#the-api-and-the-web-app).
