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
      command:
        ".venv/bin/python -m uvicorn swing.api.app:create_app --factory --host 127.0.0.1 --port 18001",
      cwd: fileURLToPath(new URL("..", import.meta.url)),
      url: "http://127.0.0.1:18001/api/health",
      reuseExistingServer: false,
    },
    {
      command: "node_modules/.bin/vite --port 15173",
      url: "http://127.0.0.1:15173",
      env: { SWING_API_PROXY_TARGET: "http://127.0.0.1:18001" },
      reuseExistingServer: false,
    },
  ],
});
