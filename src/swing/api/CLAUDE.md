# API presentation rules

- Keep routes thin. Read stored results through `swing.infrastructure` adapters
  when those adapters exist; do not implement indicators, ranking, or signals here.
- HTTP schemas do not convert LLM claims into computed results. Preserve the
  separate types in `swing.calculation` and represent unknown data explicitly.
- Keep database connections and ingestion out of imports and app construction.
- `/api/health` reports API liveness only. It does not attest database readiness,
  market-data freshness, or a successful calculation.
- Keep local development bound to loopback. The web development proxy handles
  `/api` requests; do not add permissive CORS or expose secrets to the browser.
