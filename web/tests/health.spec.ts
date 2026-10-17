import { expect, test, type Page, type Route } from "@playwright/test";

import { expectSafeScreen, watch, type Watched } from "./screen";

const healthBody = { status: "ok", scope: "api", mode: "scaffold" };

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

// The connection badge in every state, whatever the evening data shows beside it: no
// horizontal overflow, only loopback requests and no digit the served data lacks
// (`screen.ts`).
async function expectBadge(page: Page, text: string) {
  await expect(page.getByRole("status")).toHaveText(text);
  await expectSafeScreen(page, watched);
}

// The retry is held until "Bağlantı kontrol ediliyor" is seen, then answered by the real API.
async function expectRetryToRecover(page: Page) {
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.unroute("**/api/health");
  await page.route("**/api/health", async (route) => {
    await held;
    await route.continue();
  });
  const retried = page.waitForResponse("**/api/health");
  await page.getByRole("button", { name: "Bağlantıyı yenile" }).click();
  await expectBadge(page, "Bağlantı kontrol ediliyor");
  await expect(
    page.getByRole("button", { name: "Bağlantıyı yenile" }),
  ).toBeDisabled();

  release();
  await expectBadge(page, "API bağlantısı etkin");
  expect((await retried).status()).toBe(200);
}

test("the real API shows an active connection", async ({ page }) => {
  const responsePromise = page.waitForResponse("**/api/health");
  await page.goto("/");
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual(healthBody);

  await expectBadge(page, "API bağlantısı etkin");
});

// A valid health body, so only the HTTP status or the network error can fail the request.
for (const [failure, handle] of [
  [
    "an HTTP 500",
    (route: Route) => route.fulfill({ status: 500, json: healthBody }),
  ],
  ["an aborted request", (route: Route) => route.abort()],
] as const) {
  test(`${failure} shows the failure and the retry recovers`, async ({
    page,
  }) => {
    await page.route("**/api/health", handle);
    await page.goto("/");
    await expectBadge(page, "API bağlantısı kurulamadı");

    await expectRetryToRecover(page);
    // A second refresh, this time from the connected state, so the button has to stay
    // usable and every attempt has to send its own request.
    await expectRetryToRecover(page);
  });
}

for (const [invalid, body] of [
  ["malformed JSON", '{"status": "ok",'],
  ["a wrong field type", JSON.stringify({ ...healthBody, mode: 1 })],
] as const) {
  test(`${invalid} is reported as a failure`, async ({ page }) => {
    await page.route("**/api/health", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body }),
    );
    await page.goto("/");
    await expectBadge(page, "API bağlantısı kurulamadı");
  });
}

test("a stalled response times out and a later retry recovers", async ({
  page,
}) => {
  // React's development StrictMode sends a first request and cancels it at once;
  // the last routed request is the one left waiting, so its failure marks the timeout.
  let routedAt = 0;
  let failedAt = 0;
  await page.route("**/api/health", () => {
    routedAt = performance.now(); // never answered
  });
  page.on("requestfailed", (request) => {
    if (request.url().endsWith("/api/health")) failedAt = performance.now();
  });
  await page.goto("/");
  await expectBadge(page, "Bağlantı kontrol ediliyor");
  await expect(
    page.getByRole("button", { name: "Bağlantıyı yenile" }),
  ).toBeDisabled();

  await expect(page.getByRole("status")).toHaveText(
    "API bağlantısı kurulamadı",
    { timeout: 10_000 },
  );
  expect(failedAt - routedAt).toBeGreaterThan(4_500);
  expect(failedAt - routedAt).toBeLessThan(5_500);
  await expectSafeScreen(page, watched);

  // More than 5 s after the page loaded: the retry must get a timeout of its own.
  await expectRetryToRecover(page);
});
