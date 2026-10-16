# 2026-10-16: Issue #45: Tailwind CSS v4 and shadcn/ui in `web/`, the skeleton restyled

## Work

- **Trigger.** `/work-issue 45` while another session worked #46 in the main checkout, so in the
  worktree `swing-trade-issue-45` (branch `issue-45` from `3489b7d`, own `.venv`, `node_modules`).
- **Owner decisions (three rounds, each the recommended option).** Open points 1–4 as proposed;
  after measuring, `cn()` on clsx + tailwind-merge (CLI 4.21 uses a `cn` package), Radix
  `radix-nova` over the CLI's Base UI (`asChild`), the CLI only via `npx shadcn@4.21.4`; after the
  review, a standing rule: every new package exact at its newest version at least 7 days old.
- **Measured before writing code.** HEAD's 17 requests and HMR socket go to 127.0.0.1; Tailwind
  4.3.3 builds under Vite 8.2.2 and TS 6.0.3. The CLI (303 packages) loads `.env*` from `--cwd`,
  writes `envVars` to `.env.local`, installs item dependencies itself and honours
  `npm_config_before` (`sonner@2.0.4` under a 2025 floor). Oxlint 1.82 has `react/no-danger`.
- **Built.** Button, Badge, Card from the CLI, a source header, imports on `@/lib/utils` and
  `@radix-ui/react-slot` (2 packages, not `radix-ui`'s 74); tokens in `styles.css` (neutral,
  #237151 as `--primary`, dark by media query, system font); `App.tsx` with the same strings and
  states; the guards red first on HEAD's UI, then on the restyled one (harness outside the repo).
- **Review.** Both reviewers flagged the intake rule (read after `add`, unpinned installs, the
  `--cwd` wording), now rewritten; also fixed the WebSocket gap, `--ring`, the alias in two places.
- **Records.** Current decisions (479 lines, 40,808 characters), `development.md`, `web/CLAUDE.md`;
  screenshots in `~/.claude/plans/issue-45/screenshots/`.

## Verification (with exit codes)

| Command (worktree; `UV=` the main checkout's uv and uv cache) | Exit | Result |
|---|---|---|
| `make check`; `make LOAD_ENV=: test` | 0; 0 | clean; 1118 passed, 113 skipped |
| `uv lock --check --offline`; `git diff --check`; `--no-index --check` ×5 | 0; 0; 1 | `Resolved 34 packages`; silent; silent |
| `make web-build`; `make web-test` | 0; 0 | CSS 24.26 kB; `12 passed` |
| harness: CSS `@import`, `App.tsx`/`card.tsx` image, `ws://localhost:9/`; identity | 1; 0 | 12 failed each (socket: 12 passed without the listener); 12 passed |
| `make web-check`, temporary `dangerouslySetInnerHTML`: no rule; rule; removed | 0; 2; 0 | gap; `react(no-danger)`; clean |
| one-off: `http(s)://` in `web/dist` HTML and CSS | 0 | the `tailwindcss` licence banner only |
| on the owner's ask: `git push origin ca8846e:refs/heads/main`; CI for `ca8846e`; `gh issue close 45` | 0; 0; 0 | `3489b7d..ca8846e`; 38909404408 `success`; `CLOSED` `COMPLETED`, issuecomment-6216779766; M5-01 in the closed list |

## Not done

- **`SWING_REQUIRE_DATABASE=1 make test`, `compose-check`**: no Python, database or Compose file.
- **Review calls not taken**: the two maps in `App.tsx` (the old label map stays), the vendored
  files' unused variants and CLI version (provenance). No `ponytail:` marker added.
