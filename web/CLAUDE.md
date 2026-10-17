# Web presentation rules

- React and TypeScript render API results. All indicators, ranking, thresholds,
  and signal state transitions remain in `src/swing/calculation/`.
- Validate HTTP responses at the boundary. Keep loading, unavailable data, an
  empty computed result, and a failed request distinct.
- No fabricated prices, candidates, counts, charts, or calculation timestamps.
  An instrument's page (Kaynaklar) preserves `as_of` and the run/data/setup
  references; the evening view leaves them out, on the owner's ask.
- Show a value as the report's text, never reformatted or computed: every word
  on screen holding a digit must be a whole word or number of the served data,
  in every state, the instrument table's page sizes and the evening pipeline's
  rules text (`src/rules.tsx`, held to its setup's definition hash) the fixed
  exceptions;
  its price column and the market gate alone drop the zeros past a number's
  cents, never a non-zero digit
  (`web/tests/screen.ts`; [Web app](../docs/current-decisions.md#web-app)).
- Screen text is Turkish: a fixed label per code in `src/labels.ts`, free of
  digits, with the report's own sentence beside it as the report's text (the
  market gate's reason excepted, on the owner's ask);
  tickers, market terms and value names stay as they are.
- Treat source text as untrusted data; do not use `dangerouslySetInnerHTML`
  (Oxlint's `react/no-danger` fails `make web-check` on it).
- Use relative `/api` URLs. Never put database or provider credentials in browser
  code, `VITE_*` variables, bundles, or fixtures.
- Keep local assets bundled and development servers bound to loopback; the
  browser suite fails on any request to another host.
- Style with Tailwind CSS v4 and the shadcn/ui primitives in
  `web/src/components/ui/` (`web/components.json`, style `radix-nova`); `cn()`
  is `@/lib/utils`, on clsx and tailwind-merge.
- Pin every new package exactly at its newest version at least 7 days old:
  `npm_config_before=<date> npm --prefix web install -E <package>`, with
  `<date>` 7 days before today.
- A shadcn or 21st.dev component enters only from a registry URL the owner
  names:
    - read the item's JSON at that URL first (its code, dependencies and any
      `envVars`) and refuse one that declares `envVars`;
    - add it from the repository root with
      `npx --yes shadcn@4.21.4 add <URL> --cwd web`, `npm_config_before=<date>`
      and `npm_config_save_exact=true` set in the environment; the CLI loads
      `.env*` files from its `--cwd`, and every package it installs gets the
      pin above;
    - point its `cn` import at `@/lib/utils` and uninstall `cn`; point a
      `radix-ui` import at the matching `@radix-ui/react-*` package;
    - give it a header comment naming the source URL, the author and the
      licence, and remove its demo data;
    - no count-up or number-ticker animation, and nothing the page loads from
      another host.
