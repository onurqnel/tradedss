import { expect, test } from "@playwright/test";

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

// A phone keeps the browser's 16 px, where 18 px cut the rules panel and the market gate's table.
test("the root font size is 18 px from sm up and 16 px on a phone", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveCSS(
    "font-size",
    test.info().project.name === "mobile" ? "16px" : "18px",
  );
});
