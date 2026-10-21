import { expect, test, type Page } from "@playwright/test";

import { apiRequests, expectSafeScreen, watch, type Watched } from "./screen";

// The production build, as the web project serves it (`vite build`, then `vite preview`, in
// `playwright.config.ts`): the document is titled TradeDSS and declared English; each public page
// loads and asks the API for nothing; each evening address shows the Login page, the evening
// views needing a sign-in.

test.use({ baseURL: "http://127.0.0.1:15174" });

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

test("the document is titled TradeDSS and declared English", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page).toHaveTitle("TradeDSS");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

const publicPages: [string, (page: Page) => Promise<void>][] = [
  [
    "/",
    (page) =>
      expect(page.getByRole("heading", { level: 1 })).toContainText(
        "Every market close, stocks checked against your rules",
      ),
  ],
  [
    "/#/about",
    (page) =>
      expect(page.getByRole("log", { name: "Conversation" })).toBeVisible(),
  ],
  [
    "/#/terms",
    (page) =>
      expect(page.getByRole("heading", { level: 1 })).toHaveText("Terms"),
  ],
  [
    "/#/login",
    (page) =>
      expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign in"),
  ],
  [
    "/#/login?signup",
    (page) =>
      expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign up"),
  ],
];

for (const [address, loaded] of publicPages) {
  test(`${address} loads and asks the API for nothing`, async ({ page }) => {
    await page.goto(address);
    await loaded(page);
    expect(await apiRequests(page, watched)).toEqual([]);
    await expectSafeScreen(page, watched);
  });
}

for (const address of [
  "/#/evening",
  "/#/evening/4-candidates",
  "/#/evening/4-candidates/row/LR-1",
  "/#/history",
]) {
  test(`${address} shows the Login page, keeps its address and asks the API for nothing`, async ({
    page,
  }) => {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      "Your setups, every close.",
    );
    await expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign in");
    expect(new URL(page.url()).hash).toBe(address.slice(1));
    expect(await apiRequests(page, watched)).toEqual([]);
    await expectSafeScreen(page, watched);
  });
}
