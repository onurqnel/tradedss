import { expect, test, type Page, type Route } from "@playwright/test";

const healthBody = { status: "ok", scope: "api", mode: "scaffold" };

const noDataTexts = [
  "Not yet available",
  "Unknown",
  "Not determined",
  "Awaiting data",
  "No watchlist yet",
  "No market data or calculation results available.",
  "Awaiting calculation",
  "Data source not connected",
];

// Every request and WebSocket the test's page has opened, the document included.
let requestedUrls: string[] = [];
test.beforeEach(({ page }) => {
  requestedUrls = [];
  page.on("request", (request) => requestedUrls.push(request.url()));
  page.on("websocket", (socket) => requestedUrls.push(socket.url()));
});

// Every state shows the same no-data screen, whatever the API answered: no horizontal
// overflow, no digit (one would be a fabricated price, count or time) and the static text
// that states plainly that nothing is available. Every request so far went to the loopback
// host, so an external font, stylesheet, image or script fails the state it appears in.
async function expectNoDataScreen(page: Page) {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.locator("#root")).not.toContainText(/\d/);
  for (const text of noDataTexts) {
    await expect(page.getByText(text, { exact: true })).toBeVisible();
  }
  expect(
    requestedUrls.filter((url) => new URL(url).hostname !== "127.0.0.1"),
  ).toEqual([]);
}

// The retry is held until "Checking connection" is seen, then answered by the real API.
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
  await page.getByRole("button", { name: "Refresh connection" }).click();
  await expect(page.getByRole("status")).toHaveText("Checking connection");
  await expect(
    page.getByRole("button", { name: "Refresh connection" }),
  ).toBeDisabled();
  await expectNoDataScreen(page);

  release();
  await expect(page.getByRole("status")).toHaveText("API connection active");
  expect((await retried).status()).toBe(200);
  await expectNoDataScreen(page);
}

test("the real API shows an active connection and no data", async ({
  page,
}) => {
  const responsePromise = page.waitForResponse("**/api/health");
  await page.goto("/");
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual(healthBody);

  await expect(page.getByRole("status")).toHaveText("API connection active");
  await expectNoDataScreen(page);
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
    await expect(page.getByRole("status")).toHaveText("API connection failed");
    await expectNoDataScreen(page);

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
    await expect(page.getByRole("status")).toHaveText("API connection failed");
    await expectNoDataScreen(page);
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
  await expect(page.getByRole("status")).toHaveText("Checking connection");
  await expect(
    page.getByRole("button", { name: "Refresh connection" }),
  ).toBeDisabled();
  await expectNoDataScreen(page);

  await expect(page.getByRole("status")).toHaveText("API connection failed", {
    timeout: 10_000,
  });
  expect(failedAt - routedAt).toBeGreaterThan(4_500);
  expect(failedAt - routedAt).toBeLessThan(5_500);
  await expectNoDataScreen(page);

  // More than 5 s after the page loaded: the retry must get a timeout of its own.
  await expectRetryToRecover(page);
});
