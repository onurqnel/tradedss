# Web presentation rules

- React and TypeScript render API results. All indicators, ranking, thresholds,
  and signal state transitions remain in `src/swing/calculation/`.
- Validate HTTP responses at the boundary. Keep loading, unavailable data, an
  empty computed result, and a failed request distinct.
- No fabricated prices, candidates, counts, charts, or calculation timestamps.
  Future result views must preserve `as_of` and run/data/setup references.
- The no-digit assertion in `web/tests/health.spec.ts` holds only while the
  scaffold renders no result; it changes when real results arrive
  ([Web app](../docs/current-decisions.md#web-app)).
- Treat source text as untrusted data; do not use `dangerouslySetInnerHTML`.
- Use relative `/api` URLs. Never put database or provider credentials in browser
  code, `VITE_*` variables, bundles, or fixtures.
- Keep local assets bundled and development servers bound to loopback.
