import { expect, test, type Page } from "@playwright/test";

import { apiRequests, expectSafeScreen, watch, type Watched } from "./screen";

// The production build, as the web project serves it (`vite build`, then `vite preview`, in
// `playwright.config.ts`), asking the production API over a fake Supabase
// (`scripts/serve_production_test_api.py`): the document is titled TradeDSS and declared English;
// the landing, About and Terms ask the API for nothing; the evening views need a session, which
// the Login page starts and the browser keeps.

test.use({ baseURL: "http://127.0.0.1:15174" });

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

async function expectSignInForm(page: Page) {
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Your setups, every close.",
  );
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign in");
}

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
];

for (const [address, loaded] of publicPages) {
  test(`${address} loads and asks the API for nothing`, async ({ page }) => {
    await page.goto(address);
    await loaded(page);
    expect(await apiRequests(page, watched)).toEqual([]);
    await expectSafeScreen(page, watched);
  });
}

for (const [address, form] of [
  ["/#/login", "Sign in"],
  ["/#/login?signup", "Sign up"],
]) {
  test(`${address} asks the API once whether the browser holds a session, and shows its form to one that does not`, async ({
    page,
  }) => {
    await page.goto(address!);
    await expect(page.getByRole("heading", { level: 2 })).toHaveText(form!);
    const asked = await apiRequests(page, watched);
    expect(asked.map((url) => new URL(url).pathname)).toEqual(["/api/session"]);
    await expectSafeScreen(page, watched);
  });
}

for (const address of [
  "/#/evening",
  "/#/evening/4-candidates",
  "/#/evening/4-candidates/row/LR-1",
  "/#/history",
]) {
  test(`${address} asks the API, and without a session shows the Login page at its address`, async ({
    page,
  }) => {
    await page.goto(address);
    await expectSignInForm(page);
    expect(new URL(page.url()).hash).toBe(address.slice(1));
    expect(await apiRequests(page, watched)).not.toEqual([]);
    await expectSafeScreen(page, watched);
  });
}
