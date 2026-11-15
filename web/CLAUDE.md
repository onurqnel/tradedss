# Web presentation rules

- Render API results only: no indicator, ranking, threshold, state, price, count or timestamp is
  computed or made up here. Validate responses at the boundary; keep loading, no data, an empty
  result and a failed request distinct. The screen rules are in
  [Web app](../docs/current-decisions.md#web-app).
- No `dangerouslySetInnerHTML`; relative `/api` URLs; no credential in browser code, `VITE_*`
  variables, bundles or fixtures; nothing loaded from another host.
- Add a package with `npm_config_before=<date> npm --prefix web install -E <package>`, `<date>` 7
  days before today.
- A shadcn or 21st.dev component enters only from a registry URL the owner names:
    - read the item's JSON first and refuse one that declares `envVars`;
    - add it from the repository root with `npx --yes shadcn@4.21.4 add <URL> --cwd web`,
      `npm_config_before=<date>` and `npm_config_save_exact=true` set (the CLI loads `.env*` files
      from its `--cwd`);
    - point its `cn` import at `@/lib/utils` and a `radix-ui` import at the matching
      `@radix-ui/react-*` package;
    - keep `@import "shadcn/tailwind.css"` and the `shadcn` package out of `web/`;
    - after an add, read `git diff -- web/components.json`: `--dry-run` hides its `registries`
      edit;
    - give it a header comment naming the source URL, the author and the licence, and remove its
      demo data; no count-up or number-ticker animation.
