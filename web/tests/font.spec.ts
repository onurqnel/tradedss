import { expect, test } from "@playwright/test";

// The app's one font is Geist Mono, bundled from `@fontsource-variable/geist-mono` (the
// owner, 2026-10-17); the screen check fails on any request to another host.

test("the page is set in Geist Mono, loaded from the bundle", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("body")).toHaveCSS(
    "font-family",
    /^"Geist Mono Variable"/,
  );
  const loaded = await page.evaluate(async () => {
    await document.fonts.ready;
    return [...document.fonts].some(
      (face) => face.family.includes("Geist Mono") && face.status === "loaded",
    );
  });
  expect(loaded).toBe(true);
});

// The root font size is 112.5% (18 px) from Tailwind's `sm` up; a phone keeps the browser's
// 16 px, where the larger size cut the rules panel and the market gate's table (the owner,
// 2026-10-17).
test("the root font size is 18 px from sm up and 16 px on a phone", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveCSS(
    "font-size",
    test.info().project.name === "mobile" ? "16px" : "18px",
  );
});
