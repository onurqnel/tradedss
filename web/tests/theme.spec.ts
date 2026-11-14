import { expect, test, type Page } from "@playwright/test";

// The two grounds, as `styles.css` writes them.
const light = "oklch(0.91 0.005 248)";
const dark = "oklch(0.145 0 0)";

async function expectTheme(page: Page, theme: "light" | "dark") {
  await expect(page.locator("html")).toHaveClass(
    theme === "dark" ? "dark" : "",
  );
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    theme === "dark" ? dark : light,
  );
}

test("with nothing saved the page opens dark whatever the system's colour scheme", async ({
  page,
}) => {
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    await page.goto("/");
    await expectTheme(page, "dark");
  }
});

test("the menu's theme toggle flips the theme and its choice outlasts a reload", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expectTheme(page, "dark");
  const toggle = page.getByRole("button", { name: "Toggle theme" });

  await toggle.click();
  await expectTheme(page, "light");
  await page.reload();
  await expectTheme(page, "light");

  await toggle.click();
  await expectTheme(page, "dark");
  await page.emulateMedia({ colorScheme: "light" });
  await page.reload();
  await expectTheme(page, "dark");
});
