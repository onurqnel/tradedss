import { expect, test, type Page } from "@playwright/test";

import { expectSafeScreen, watch, type Watched } from "./screen";

// The landing hero at the app's address (`src/landing.tsx`): reuno-ui's hero section from
// 21st.dev, pasted by the owner and rebuilt over the Aurora with the owner's English copy, the
// newest evening moved to `#/evening` (2026-10-18). Its timing is the paste's: the headline's
// words rise in reading order from 1.6 s, so a reworded line keeps the check. Below it an
// empty page draws in the same lines and dots, and no section menu shows (the owner, the same
// day).

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function hero(page: Page) {
  return page.getByRole("main");
}

// How many of the hero's elements are fixed to the window: none, since the paste's glow under
// the pointer, the one there was, went on the owner's ask (2026-10-18).
function fixedCount(page: Page) {
  return hero(page).evaluate(
    (main) =>
      [...main.querySelectorAll("*")].filter(
        (element) => getComputedStyle(element).position === "fixed",
      ).length,
  );
}

test("the app opens on the TradeDSS hero, in English and without the menu, whose icon leads back to it", async ({
  page,
}) => {
  await page.goto("/");
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toContainText(
    "Every evening, every stock through the setup's gates.",
  );
  // the second line's first sentence ends a row, and "Unknown stays unknown." stands alone below
  // it (the owner, 2026-10-18): its words grouped by their row, in reading order
  const rows = await heading
    .locator(":scope > span")
    .nth(1)
    .locator(":scope > span")
    .evaluateAll((words) => {
      const byTop = new Map<number, string[]>();
      for (const word of words as HTMLElement[])
        byTop.set(word.offsetTop, [
          ...(byTop.get(word.offsetTop) ?? []),
          word.textContent ?? "",
        ]);
      return [...byTop.values()].map((row) => row.join(" "));
    });
  expect(rows.at(-1)).toBe("Unknown stays unknown.");
  expect(rows.at(-2)).toMatch(/\.$/);
  // the title alone, in bold, ends right on the guide line a fifth of the way down (the owner,
  // 2026-10-18: "Welcome to TradeDSS — " dropped and the title moved onto the line)
  const title = await hero(page).evaluate((main) => {
    const element = [...main.querySelectorAll("p")].find(
      (candidate) => candidate.textContent === "Trade Decision Support System",
    );
    const line = main.querySelector("svg line");
    if (!element || !line) return null;
    return {
      weight: getComputedStyle(element).fontWeight,
      gap:
        line.getBoundingClientRect().top -
        element.getBoundingClientRect().bottom,
    };
  });
  expect(title?.weight).toBe("600");
  expect(Math.abs(title?.gap ?? Infinity)).toBeLessThanOrEqual(1);
  await expect(hero(page)).toContainText(
    "No orders · no broker keys · no guessed data · decision support, not advice.",
  );
  // the hero is English, so its capitals are English: "DECISION", never the page's Turkish
  // "DECİSİON"
  await expect(hero(page)).toHaveAttribute("lang", "en");
  await expect(hero(page)).toContainText("TRADE DECISION SUPPORT SYSTEM", {
    useInnerText: true,
  });
  // no evening on the landing: neither the pipeline nor the results
  for (const name of ["Akşam akışı", "Piyasa kapısı"])
    await expect(page.getByRole("region", { name, exact: true })).toHaveCount(
      0,
    );
  // and no section menu over it (the owner, 2026-10-18)
  const menu = page.getByRole("navigation", { name: "Bölümler" });
  await expect(menu).toHaveCount(0);
  await expectSafeScreen(page, watched);

  // the pill's icon goes home, to the hero, from any other view, and the menu stays behind;
  // an unknown address lands there too
  await page.goto("/#/history");
  await menu.getByRole("link", { name: "Home" }).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(heading).toBeVisible();
  await expect(menu).toHaveCount(0);
  await page.goto("/#/no-such-view");
  await expect(heading).toBeVisible();
  await expect(menu).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("the hero's words rise one by one, nothing follows the pointer, and a click leaves a fading dot", async ({
  page,
}) => {
  await page.goto("/");
  // the headline's words rise in reading order, the first at 1.6 s, each later than the last
  const delays = await page
    .getByRole("heading", { level: 1 })
    .locator("span span")
    .evaluateAll((all) =>
      all.map((word) => parseFloat(getComputedStyle(word).animationDelay)),
    );
  expect(delays[0]).toBe(1.6);
  expect(delays.slice(1).every((delay, index) => delay > delays[index]!)).toBe(
    true,
  );

  // no glow under the pointer
  await page.mouse.move(200, 300);
  expect(await fixedCount(page)).toBe(0);

  // a click leaves one dot where it lands, which pulses once and goes
  await page.mouse.click(300, 500);
  const dot = page.locator("body > span");
  await expect(dot).toHaveCount(1);
  const box = await dot.boundingBox();
  expect(box!.x + box!.width / 2).toBeCloseTo(300, 0);
  expect(box!.y + box!.height / 2).toBeCloseTo(500, 0);
  await expect(dot).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

// Which is at a height of the window (a share of its height): the hero or the page below it.
function pageAt(page: Page, y: number) {
  return page.evaluate((y) => {
    const element = document.elementFromPoint(
      window.innerWidth / 2,
      y * window.innerHeight,
    );
    if (element?.closest("main")) return "hero";
    if (element?.matches("main + div")) return "below";
    return element?.tagName;
  }, y);
}

// Scrolls the window so the page below the hero has its top `at` (a share of the window's
// height) down it; 0 scrolls to the bottom.
function scrollBelowTo(page: Page, at: number) {
  return page
    .locator("main + div")
    .evaluate(
      (element, at) =>
        window.scrollTo(
          0,
          (element as HTMLElement).offsetTop - at * window.innerHeight,
        ),
      at,
    );
}

test("below the hero an empty page on its Aurora draws in the hero's lines and dots once in view", async ({
  page,
}) => {
  await page.goto("/");
  // one page below the hero, empty, so decoration alone, out of the accessibility tree, with
  // the hero's guide lines and dots holding their animations until it comes into view, so they
  // draw in as the hero's do when the app opens (the owner, 2026-10-18: every item of the
  // paste removed, a white page tried and dropped)
  const below = page.locator("main ~ div");
  await expect(below).toHaveCount(1);
  const running = () =>
    below
      .locator("line")
      .first()
      .evaluate((line) => getComputedStyle(line).animationPlayState);
  await expect(below).toHaveText("");
  await expect(below).toHaveAttribute("aria-hidden", "true");
  await expect(below.locator("line")).toHaveCount(6);
  await expect(below.locator("circle")).toHaveCount(5);
  await expect(below.locator("span")).toHaveCount(8);
  expect(await running()).toBe("paused");
  expect(await pageAt(page, 0.75)).toBe("hero");

  // a quarter in, below the hero, its lines still wait; at the bottom it fills the window and
  // they draw in
  await scrollBelowTo(page, 0.75);
  await expect.poll(() => pageAt(page, 0.9)).toBe("below");
  expect(await pageAt(page, 0.5)).toBe("hero");
  expect(await running()).toBe("paused");
  await scrollBelowTo(page, 0);
  await expect.poll(() => pageAt(page, 0.25)).toBe("below");
  await expect.poll(running).toBe("running");
  await expectSafeScreen(page, watched);

  // no background of its own, so the page's Aurora shows through it as behind the hero, and
  // the lines and dots in the hero's colour, on either screen
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme });
    await expect(below).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
    const [onHero, onBelow] = await page.evaluate(() =>
      ["main svg", "main + div svg"].map(
        (selector) => getComputedStyle(document.querySelector(selector)!).color,
      ),
    );
    expect(onBelow).toBe(onHero);
  }
});

test("under reduced motion the hero and the page below stand still: every word at once, no dot on a click", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  // nothing in the hero or the page below it animates, so every word, line and dot shows
  // from the start
  expect(
    await page.evaluate(
      () =>
        [...document.querySelectorAll("main *, main ~ div *")].filter(
          (element) => getComputedStyle(element).animationName !== "none",
        ).length,
    ),
  ).toBe(0);
  await page.mouse.click(200, 300);
  await expect(page.locator("body > span")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});
