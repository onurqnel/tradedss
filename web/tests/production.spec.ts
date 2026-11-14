import { expect, test, type Page } from "@playwright/test";

import {
  apiRequests,
  expectSafeScreen,
  markLoading,
  returnToTab,
  sawLoading,
  watch,
  type Watched,
} from "./screen";

// The production build, as the web project serves it (`vite build`, then `vite preview`, in
// `playwright.config.ts`), asking the production API over a fake Supabase
// (`scripts/serve_production_test_api.py`): the document is titled TradeDSS and declared English;
// the landing, About and Terms ask the API for nothing, unless the browser's last answer found a
// session; the evening views need a session, which the Login page starts and the browser keeps.
// The account and its password are the fakes of `tests/reference/test_production_api.py`; the
// address whose sign-up is closed is the server's.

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
        "Every market close, stocks checked rule by rule",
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

// Opens #/evening by the hero's framed link, its first request held until the returned function
// runs; a browser whose last answer found a session asks it from the landing already.
const heroLink = "Sign in";
async function heroLinkHeld(page: Page) {
  let answer = () => {};
  const held = new Promise<void>((resolve) => {
    answer = resolve;
  });
  await page.route("**/api/evenings/newest", async (route) => {
    await held;
    await route.continue();
  });
  const asked = page.waitForRequest("**/api/evenings/newest");
  await page.goto("/");
  await page.getByRole("link", { name: heroLink }).click();
  await asked;
  return answer;
}

const signInSkeleton = "Loading sign-in";
const dashboardSkeleton = "Loading your evenings";
const landingHeading = "Every market close, stocks checked rule by rule";
const newestAndReport = ["/api/evenings/newest", "/api/evenings/4-candidates"];

async function askedPaths(page: Page, seen: Watched) {
  return (await apiRequests(page, seen)).map((url) => new URL(url).pathname);
}

// The skeleton whose screen-reader words these are is on screen, busy, and neither the Login
// page nor an evening view is.
async function expectSkeleton(page: Page, words: string) {
  const skeleton = page.getByRole("status").filter({ hasText: words });
  await expect(skeleton).toBeVisible();
  await expect(skeleton).toHaveAttribute("aria-busy", "true");
  await expect(page.getByText(words)).toHaveClass(/\bsr-only\b/);
  await expect(page.locator("main")).toBeHidden();
  await expect(page.getByRole("button", { name: "Log out" })).toHaveCount(0);
  await expect(page.getByLabel("Password")).toHaveCount(0);
}

test("the hero's link without a session shows the sign-in skeleton and no evening view until the API answers, then the form", async ({
  page,
}) => {
  const answer = await heroLinkHeld(page);
  await expectSkeleton(page, signInSkeleton);
  await expectSafeScreen(page, watched);
  answer();
  await expectSignInForm(page);
  await expect(
    page.getByRole("status").filter({ hasText: signInSkeleton }),
  ).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("a signed-in browser shows the dashboard skeleton until the API answers, then the evenings", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  const other = await context.newPage();
  const seen = watch(other);
  await markLoading(other);
  const answer = await heroLinkHeld(other);
  await expectSkeleton(other, dashboardSkeleton);
  await expectSafeScreen(other, seen);
  answer();
  await expect(candidates(other)).toBeVisible();
  await expect(
    other.getByRole("status").filter({ hasText: dashboardSkeleton }),
  ).toHaveCount(0);
  await expectSafeScreen(other, seen);
  // the hero's link joined the landing's request; the mark is alive, as the next test relies on
  expect(await askedPaths(other, seen)).toEqual(newestAndReport);
  expect(await sawLoading(other)).toBe("");
});

test("a signed-in browser's landing asks the newest name and its report once, and the hero's link opens them with no request and no loading state", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  const other = await context.newPage();
  const seen = watch(other);
  await markLoading(other);
  await other.goto("/");
  await expect(other.getByRole("heading", { level: 1 })).toContainText(
    landingHeading,
  );
  expect(await askedPaths(other, seen)).toEqual(newestAndReport);
  await expectSafeScreen(other, seen);
  await other.getByRole("link", { name: heroLink }).click();
  await expect(candidates(other)).toBeVisible();
  expect(await askedPaths(other, seen)).toEqual(newestAndReport);
  expect(await sawLoading(other)).toBeNull();
  await expect(
    other.getByText("AKŞAM · 2026-08-13", { exact: true }),
  ).toBeVisible();
  await expectSafeScreen(other, seen);
});

test("a landing whose session has gone stays the landing, and the next one asks the API for nothing", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await context.clearCookies();
  const other = await context.newPage();
  const seen = watch(other);
  await other.goto("/");
  expect(await askedPaths(other, seen)).toEqual(["/api/evenings/newest"]);
  await expect(other.getByRole("heading", { level: 1 })).toContainText(
    landingHeading,
  );
  await expect(other.getByLabel("Password")).toHaveCount(0);
  await expectSafeScreen(other, seen);
  const next = await context.newPage();
  const seenNext = watch(next);
  await next.goto("/");
  await expect(next.getByRole("heading", { level: 1 })).toContainText(
    landingHeading,
  );
  expect(await apiRequests(next, seenNext)).toEqual([]);
});

test("a tab whose session has gone meets the Login page at its next check", async ({
  page,
  context,
}) => {
  await page.clock.install();
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await context.clearCookies();
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await expectSignInForm(page);
  expect(new URL(page.url()).hash).toBe("#/evening");
  await expectSafeScreen(page, watched);
});

test("after Log out no check asks the API, at a return to the tab or a new view", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await expectSignInForm(page);
  const count = (await apiRequests(page, watched)).length;
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await page.evaluate(() => {
    location.hash = "#/";
  });
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    landingHeading,
  );
  await page.waitForTimeout(300);
  expect(await apiRequests(page, watched)).toHaveLength(count);
});

test("#/history in a signed-in browser asks the newest name and the listing, each once", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  const other = await context.newPage();
  const seen = watch(other);
  await other.goto("/#/history");
  await expect(other.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  const asked = await askedPaths(other, seen);
  expect(asked.filter((path) => path === "/api/evenings")).toHaveLength(1);
  expect(asked.filter((path) => path === "/api/evenings/newest")).toHaveLength(
    1,
  );
});

test("#/login in a browser whose session has gone asks only whether it holds one", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await context.clearCookies();
  const other = await context.newPage();
  const seen = watch(other);
  await other.goto("/#/login");
  await expectSignInForm(other);
  expect(await askedPaths(other, seen)).toEqual(["/api/session"]);
});

test("Log out drops the kept report: a sign-in on the same page asks it again", async ({
  page,
}) => {
  const reportAsked = async () =>
    (await askedPaths(page, watched)).filter(
      (path) => path === "/api/evenings/4-candidates",
    ).length;
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  expect(await reportAsked()).toBe(1);
  await page.getByRole("button", { name: "Log out" }).click();
  await expectSignInForm(page);
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  expect(await reportAsked()).toBe(2);
});

test("a browser whose session has gone shows the dashboard skeleton, then the form, and the sign-in skeleton next time", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await context.clearCookies();
  const other = await context.newPage();
  const answer = await heroLinkHeld(other);
  await expectSkeleton(other, dashboardSkeleton);
  answer();
  await expectSignInForm(other);
  const next = await context.newPage();
  const seen = watch(next);
  const release = await heroLinkHeld(next);
  await expectSkeleton(next, signInSkeleton);
  release();
  await expectSignInForm(next);
  await expectSafeScreen(next, seen);
});

test("after Log out the hero's link shows the sign-in skeleton", async ({
  page,
  context,
}) => {
  await page.goto("/#/login");
  await signIn(page, PASSWORD);
  await expect(candidates(page)).toBeVisible();
  await page.getByRole("button", { name: "Log out" }).click();
  await expectSignInForm(page);
  const other = await context.newPage();
  const answer = await heroLinkHeld(other);
  await expectSkeleton(other, signInSkeleton);
  answer();
  await expectSignInForm(other);
});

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

test("a closed sign-up says so; an open one opens Sign in in its place, with its address and a notice, and starts no session", async ({
  page,
}) => {
  await page.goto("/");
  await page.goto("/#/login?signup");
  await signUp(page, "closed@example.invalid");
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign up");
  await expect(outcome(page)).toHaveText("Sign-up is closed.");
  await expectSafeScreen(page, watched);
  await signUp(page, "new@example.invalid");
  await expectSignInForm(page);
  expect(new URL(page.url()).hash).toBe("#/login");
  await expect(outcome(page)).toHaveText("Sign-up successful.");
  await expect(page.getByLabel("Email")).toHaveValue("new@example.invalid");
  await expect(page.getByLabel("Password")).toHaveValue("");
  await expect(page.getByLabel("Password")).toBeFocused();
  // the notice describes the focused field; Chromium describes it by the status's text, while
  // Playwright's own description of an output is its label, so the reference is checked here
  await expect(page.getByLabel("Password")).toHaveAttribute(
    "aria-describedby",
    (await outcome(page).getAttribute("id"))!,
  );
  expect(await page.context().cookies()).toEqual([]);
  await expectSafeScreen(page, watched);
  await page.getByRole("button", { name: "Sign in →" }).click();
  await expect(outcome(page)).toHaveText("");
  await page.getByRole("link", { name: "No account yet? Sign up →" }).click();
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign up");
  await expect(outcome(page)).toHaveText("");
  await expectSafeScreen(page, watched);
  // Back from the link's Sign up form reaches the Sign in form, which took the sign-up's place
  // in the history, then the landing
  await page.goBack();
  await expectSignInForm(page);
  await expect(outcome(page)).toHaveText("");
  await expect(page.getByLabel("Email")).toHaveValue("");
  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Every market close, stocks checked rule by rule",
  );
  await expectSafeScreen(page, watched);
});
