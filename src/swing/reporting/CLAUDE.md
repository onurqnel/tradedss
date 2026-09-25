# Reporting constraints

- Render what the engine computed and the storage layer returned; never compute an
  indicator, threshold, rank, state or finality here. Import no evaluation module
  (`features`, `funnel`, `reclaim`, `aggregation`, `series`, `sessions`,
  `session_calendar`, `result`) and no `swing.infrastructure` adapter: database ids and
  the stage-6 finality arrive as data.
- A computed cell is `ComputedText`, minted by `computed_text` from a computed value only.
  A claim's text is never a computed cell; a missing value stays a missing name, never zero.
- Every text that enters the HTML page passes the one escaping element builder; tag and
  class names are constants; no script, link, image, `src` or `href`, no external asset.
- Source notes are a separate section of untrusted text with zero weight: shown only with a
  recorded display right and once the note, and for a claim the claim and its extraction,
  was ready at the run's `as_of`; a note is escaped preformatted text, never markdown.
- A replay report is labelled "Replay observation of run R — not a live entry signal"; a
  valid empty result, a data shortage and a data failure are different headlines.
- The same report renders to the same bytes: no clock, no random value, no environment read
  in rendering. Every candidate, instrument, sector and stage-6 row carries its run, setup,
  dataset, code and raw-input ids; a replay row keeps the recorded run's ids and adds
  `computed_by`, the replay run and code that recomputed its values.
- `preview.py` is the only module here that listens on a socket: loopback only, a complete
  generated artifact set only, else the placeholder.
