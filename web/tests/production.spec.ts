import { expect, test, type Page } from "@playwright/test";

import { apiRequests, expectSafeScreen, watch, type Watched } from "./screen";

// The production build, as the web project serves it (`vite build`, then `vite preview`, in
// `playwright.config.ts`), asking the production API over a fake Supabase
// (`scripts/serve_production_test_api.py`): the document is titled TradeDSS and declared English;
// the landing, About and Terms ask the API for nothing; the evening views need a session, which
// the Login page starts and the browser keeps. The account and its password are the fakes of
// `tests/reference/test_production_api.py`; the address whose sign-up is closed is the server's.

test.use({ baseURL: "http://127.0.0.1:15174" });

const EMAIL = "owner@example.invalid";
const PASSWORD = "fake-user-password-0010";

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

// The newest evening's candidates: the evening list has loaded.
function candidates(page: Page) {
  return page.getByRole("region", { name: "Adaylar", exact: true });
}

function outcome(page: Page) {
  return page.locator("form output");
}

async function signIn(page: Page, password: string) {
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in →" }).click();
}

async function signUp(page: Page, email: string) {
  await page.getByLabel("Name").fill("Ada Lovelace");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("New password", { exact: true }).fill(PASSWORD);
  await page.getByLabel("Repeat password", { exact: true }).fill(PASSWORD);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Sign up →" }).click();
}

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

test("a sign-in loads the evening list, and a new page of the same browser opens #/evening and #/login straight into it", async ({
  page,
  context,
}) => {
  await page.goto("/#/evening");
  await expectSignInForm(page);
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  expect(new URL(page.url()).hash).toBe("#/evening");
  await expectSafeScreen(page, watched);
  for (const address of ["/#/evening", "/#/login"]) {
    const other = await context.newPage();
    const seen = watch(other);
    await other.goto(address);
    await expect(candidates(other)).toBeVisible();
    expect(new URL(other.url()).hash).toBe("#/evening");
    await expectSafeScreen(other, seen);
    await other.close();
  }
});

test("Log out leads back to the Login page, and a later #/evening shows the form", async ({
  page,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/#\/login$/);
  await expectSignInForm(page);
  expect(await page.context().cookies()).toEqual([]);
  await page.evaluate(() => {
    location.hash = "#/evening";
  });
  await expectSignInForm(page);
  await page.reload();
  await expectSignInForm(page);
  expect(new URL(page.url()).hash).toBe("#/evening");
  await expectSafeScreen(page, watched);
});

test("a wrong password says so, and the evenings stay closed", async ({
  page,
}) => {
  await page.goto("/#/login");
  await signIn(page, "wrong-password-0019");
  await expect(outcome(page)).toHaveText("Wrong email or password.");
  expect(await page.context().cookies()).toEqual([]);
  await expectSafeScreen(page, watched);
});

test("a closed sign-up says so; an open one says the account was created and starts no session", async ({
  page,
}) => {
  await page.goto("/#/login?signup");
  await signUp(page, "closed@example.invalid");
  await expect(outcome(page)).toHaveText("Sign-up is closed.");
  await expectSafeScreen(page, watched);
  await signUp(page, "new@example.invalid");
  await expect(outcome(page)).toHaveText(
    "Account created. Sign in to open your evenings.",
  );
  expect(await page.context().cookies()).toEqual([]);
  await page.evaluate(() => {
    location.hash = "#/evening";
  });
  await expectSignInForm(page);
  await expectSafeScreen(page, watched);
});
