import { defineConfig, devices } from "@playwright/test";
import { fileURLToPath } from "node:url";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  workers: 2,
  forbidOnly: true,
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:15173",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    {
      name: "mobile",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 375, height: 812 },
      },
    },
  ],
  webServer: [
    {
      // The API serves the synthetic evening sets the script writes from
      // fixtures/leader_reclaim under the ignored artifacts/web-test, never the owner's sets.
      command:
        ".venv/bin/python scripts/make_evening_test_sets.py artifacts/web-test/owner-evening && exec .venv/bin/python -m uvicorn swing.api.app:create_app --factory --host 127.0.0.1 --port 18001",
      cwd: fileURLToPath(new URL("..", import.meta.url)),
      env: { SWING_ARTIFACT_DIR: "artifacts/web-test" },
      url: "http://127.0.0.1:18001/api/health",
      reuseExistingServer: false,
    },
    {
      command: "node_modules/.bin/vite --port 15173",
      url: "http://127.0.0.1:15173",
      env: { SWING_API_PROXY_TARGET: "http://127.0.0.1:18001" },
      reuseExistingServer: false,
    },
    {
      // The production build, as the web project serves it (`tests/production.spec.ts`),
      // asking the production API below.
      command:
        "node_modules/.bin/vite build && exec node_modules/.bin/vite preview --port 15174",
      url: "http://127.0.0.1:15174",
      env: { SWING_API_PROXY_TARGET: "http://127.0.0.1:18002" },
      reuseExistingServer: false,
    },
    {
      // The production app over the reference tests' fake Supabase, holding the same four
      // sets; without a session it answers 401, its health included.
      command: ".venv/bin/python scripts/serve_production_test_api.py 18002",
      cwd: fileURLToPath(new URL("..", import.meta.url)),
      url: "http://127.0.0.1:18002/api/health",
      reuseExistingServer: false,
    },
  ],
});
