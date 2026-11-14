import { expect, test, type Locator, type Page } from "@playwright/test";

import {
  apiRequests,
  expectSafeScreen,
  gutter,
  watch,
  type Watched,
} from "./screen";

// The landing hero and the About page (`src/landing.tsx`), the features below the hero
// (`src/features.tsx`), the About page's onboarding chat (`src/chat.tsx`), and the grid the main
// page's four sections and the Account page (`src/login.tsx`) hold at every window size. The
// headline's words are checked to rise in reading order from 0.8 s, so a reworded line keeps the
// check.

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function hero(page: Page) {
  return page.getByRole("main");
}

function features(page: Page) {
  return page.getByRole("region", { name: "Features", exact: true });
}

function chat(page: Page) {
  return page.getByRole("region", { name: "Chat", exact: true });
}

function log(page: Page) {
  return page.getByRole("log", { name: "Conversation" });
}

function suggestions(page: Page) {
  return page.getByRole("group", { name: "Suggestions" });
}

function question(page: Page) {
  return page.getByRole("textbox", { name: "Your question" });
}

// How many of the hero's elements are fixed to the window, as a glow under the pointer would be.
function fixedCount(page: Page) {
  return hero(page).evaluate(
    (main) =>
      [...main.querySelectorAll("*")].filter(
        (element) => getComputedStyle(element).position === "fixed",
      ).length,
  );
}

test("the app opens on the TradeDSS hero, in English and under the menu", async ({
  page,
}) => {
  await page.goto("/");
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading).toContainText(
    "Every market close, stocks checked rule by rule",
  );
  // the second line's first sentence ends a row, and "What passed, what stopped, and why." stands
  // alone below it: its words grouped by their row, in reading order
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
  expect(rows.at(-1)).toBe("What passed, what stopped, and why.");
  expect(rows.at(-2)).toMatch(/\.$/);
  // no setup is called proven and none is for sale: the hero and the features, both in the page
  await expect(page.locator("#root")).not.toContainText(
    /proven|monetize|sell/i,
  );
  // the title alone, in bold, ends right on the guide line a fifth of the way down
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
    "No orders · no guessed data · decision support, not advice.",
  );
  // below the heading, a link to the newest evening
  await expect(
    hero(page).getByRole("link", { name: "Sign in" }),
  ).toHaveAttribute("href", "#/evening");
  // and beside it a quieter one to About
  await expect(
    hero(page).getByRole("link", { name: "Learn more" }),
  ).toHaveAttribute("href", "#/about");
  // the hero is English, so its capitals are English: "DECISION", never the page's Turkish
  // "DECİSİON"
  await expect(hero(page)).toHaveAttribute("lang", "en");
  await expect(hero(page)).toContainText("TRADE DECISION SUPPORT SYSTEM", {
    useInnerText: true,
  });
  // no evening and no chat on the landing: neither the pipeline nor the results
  for (const name of ["Akşam akışı", "Piyasa kapısı"])
    await expect(page.getByRole("region", { name, exact: true })).toHaveCount(
      0,
    );
  await expect(chat(page)).toHaveCount(0);
  // and the menu over it
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await expectSafeScreen(page, watched);
  await menu.click();
  await expect(
    page.getByRole("navigation", { name: "Bölümler" }).getByRole("link"),
  ).toHaveText(["About", "Terms", "Dashboard", "Login"]);
  // About opens its own page, holding the chat, the menu closed
  await page
    .getByRole("navigation", { name: "Bölümler" })
    .getByRole("link", { name: "About" })
    .click();
  await expect(page).toHaveURL(/#\/about$/);
  await expect(log(page)).toBeVisible();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  // both pages end on the glass footer: the copyright, then a link to every page but Login
  await expect(page.locator("footer")).toHaveCSS("backdrop-filter", /blur/);
  await expect(page.locator("footer p")).toHaveText("© TradeDSS");
  await expect(
    page.getByRole("navigation", { name: "Site" }).getByRole("link"),
  ).toHaveText(["Home", "About", "Terms", "Dashboard"]);
  // on About its link reads Home and leads back to the hero
  await menu.click();
  await expect(
    page.getByRole("navigation", { name: "Bölümler" }).getByRole("link"),
  ).toHaveText(["Home", "Terms", "Dashboard", "Login"]);
  await page
    .getByRole("navigation", { name: "Bölümler" })
    .getByRole("link", { name: "Home" })
    .click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(heading).toBeVisible();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await expect(page.locator("footer")).toHaveCSS("backdrop-filter", /blur/);

  // an unknown address lands on the hero too
  await page.goto("/#/no-such-view");
  await expect(heading).toBeVisible();
  await expect(menu).toHaveCount(1);
  await expectSafeScreen(page, watched);

  // none of them asked the API for anything: the evening data is the evening views' alone
  expect(await apiRequests(page, watched)).toEqual([]);
});

test("the hero's words rise one by one, nothing follows the pointer, and a click leaves a fading dot", async ({
  page,
}) => {
  await page.goto("/");
  const delays = await page
    .getByRole("heading", { level: 1 })
    .locator("span span")
    .evaluateAll((all) =>
      all.map((word) => parseFloat(getComputedStyle(word).animationDelay)),
    );
  expect(delays[0]).toBe(0.8);
  expect(delays.slice(1).every((delay, index) => delay > delays[index]!)).toBe(
    true,
  );

  // no glow under the pointer
  await page.mouse.move(200, 300);
  expect(await fixedCount(page)).toBe(0);

  await page.mouse.click(300, 500);
  const dot = page.locator("body > span");
  await expect(dot).toHaveCount(1);
  const box = await dot.boundingBox();
  expect(box!.x + box!.width / 2).toBeCloseTo(300, 0);
  expect(box!.y + box!.height / 2).toBeCloseTo(500, 0);
  await expect(dot).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("below the hero the English features stand still until they come into view, and draw in part by part as they do", async ({
  page,
}) => {
  await page.goto("/");
  const section = features(page);
  await expect(section).toHaveAttribute("lang", "en");
  // right below the hero; below them the pricing and the contact form, each holding a window's
  // height until it comes into view, then the glass footer
  const [hero, below, footer] = await Promise.all(
    [page.getByRole("main"), section, page.locator("footer")].map((part) =>
      part.boundingBox(),
    ),
  );
  expect(below!.y).toBeCloseTo(hero!.y + hero!.height, 0);
  expect(footer!.y).toBeCloseTo(
    below!.y + below!.height + 2 * page.viewportSize()!.height,
    0,
  );
  // below the fold every line and word in it stands paused at its start
  const states = (part: Locator) =>
    part.evaluate((element) => [
      ...new Set(
        element
          .getAnimations({ subtree: true })
          .map((animation) => animation.playState),
      ),
    ]);
  expect(await states(section)).toEqual(["paused"]);
  await expectSafeScreen(page, watched);

  // the first cell in view draws in, and a cell still below the window waits
  const cells = section.getByRole("heading", { level: 3 }).locator("..");
  await cells.first().scrollIntoViewIfNeeded();
  await expect.poll(() => states(cells.first())).not.toContain("paused");
  for (const cell of await cells.all())
    if ((await cell.boundingBox())!.y >= page.viewportSize()!.height)
      expect(await states(cell)).toEqual(["paused"]);
  // scrolled through to the footer, all of it has drawn in, the closing rule below the last
  // cell too
  for (const cell of await cells.all()) await cell.scrollIntoViewIfNeeded();
  await page.locator("footer").scrollIntoViewIfNeeded();
  await expect.poll(() => states(section)).not.toContain("paused");
  await expectSafeScreen(page, watched);
});

test("the features sit between the guide lines, two cells, three and two a row from lg and one a row on a phone, the last links to About, ruled across the window above and below them and from guide line to guide line between, with a square wherever two lines meet, and stand still under reduced motion", async ({
  page,
}) => {
  // under reduced motion nothing is in mid-draw, so every box stands where it stays
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const section = features(page);
  await section.scrollIntoViewIfNeeded();
  expect(
    await section.evaluate(
      (element) => element.getAnimations({ subtree: true }).length,
    ),
  ).toBe(0);
  // each part's place from the section's left edge: the cells' edges and the squares' centres
  // by row, the rules' and the dividers' boxes
  const place = await section.evaluate((element) => {
    const box = (part: Element) => part.getBoundingClientRect();
    const origin = box(element).left;
    // items grouped by their rounded top, the rows top to bottom
    const byRow = <T>(items: [number, T][]) => {
      const rows = new Map<number, T[]>();
      for (const [top, item] of items)
        rows.set(Math.round(top), [...(rows.get(Math.round(top)) ?? []), item]);
      return [...rows].sort(([a], [b]) => a - b);
    };
    const cells = [
      ...element.querySelectorAll(":scope > div > div:not([aria-hidden])"),
    ].map(box);
    const lines = [...element.querySelectorAll("span")]
      .map(box)
      .filter((line) => line.width > 0 && line.height > 0);
    return {
      width: box(element).width,
      guides: [...element.querySelectorAll("line")].map(
        (line) => box(line).left - origin,
      ),
      cells: byRow(
        cells.map((cell) => [
          cell.top,
          [cell.left - origin, cell.right - origin],
        ]),
      ),
      bottom: Math.max(...cells.map((cell) => cell.bottom)),
      squares: byRow(
        [...element.querySelectorAll("div[aria-hidden] > span")]
          .map(box)
          .filter((square) => square.width > 1 && square.height > 1)
          .map((square) => [
            square.top + square.height / 2,
            square.left + square.width / 2 - origin,
          ]),
      ),
      rules: lines
        .filter((line) => line.height === 1)
        .map((line) => [line.left - origin, line.right - origin, line.top]),
      dividers: lines
        .filter((line) => line.width === 1)
        .map((line) => [line.left - origin, line.top, line.bottom]),
    };
  });
  const near = (actual: number, expected: number) =>
    expect(Math.abs(actual - expected)).toBeLessThanOrEqual(1);
  const at = (fraction: number) => fraction * place.width;
  const g = gutter(place.width) / place.width;

  // the hero's vertical guide lines carry on, a gutter in from either side
  expect(place.guides).toHaveLength(2);
  place.guides.forEach((x, index) => near(x, at([g, 1 - g][index]!)));
  // the cells by row, each by its left and right edge as fractions of the width: between the
  // guide lines, from lg two cells (one third and two thirds), then three, then two (two thirds
  // and one third)
  const wide = page.viewportSize()!.width >= 1024;
  const cells = wide
    ? [
        [
          [g, 0.4],
          [0.4, 1 - g],
        ],
        [
          [g, 0.4],
          [0.4, 0.6],
          [0.6, 1 - g],
        ],
        [
          [g, 0.6],
          [0.6, 1 - g],
        ],
      ]
    : Array.from({ length: 7 }, () => [[g, 1 - g]]);
  expect(place.cells.map(([, row]) => row.length)).toEqual(
    cells.map((row) => row.length),
  );
  place.cells.forEach(([, row], r) =>
    row.forEach((edges, c) =>
      edges.forEach((x, e) => near(x, at(cells[r]![c]![e]!))),
    ),
  );
  // a rule right above each row and right below the last, the first and the last across the
  // whole width and the ones between from guide line to guide line, and a square centred
  // wherever a line meets one: the guide lines on every rule and from lg each divider's ends
  const tops = [...place.cells.map(([top]) => top - 1), place.bottom];
  expect(place.rules).toHaveLength(tops.length);
  place.rules.forEach(([left, right, top], index) => {
    const across = index === 0 || index === tops.length - 1;
    near(left!, across ? 0 : at(g));
    near(right!, across ? place.width : at(1 - g));
    near(top!, tops[index]!);
  });
  const squares = wide
    ? [
        [g, 0.4, 1 - g],
        [g, 0.4, 0.6, 1 - g],
        [g, 0.4, 0.6, 1 - g],
        [g, 0.6, 1 - g],
      ]
    : Array.from({ length: 8 }, () => [g, 1 - g]);
  expect(place.squares.map(([, row]) => row.length)).toEqual(
    squares.map((row) => row.length),
  );
  place.squares.forEach(([y, row], r) => {
    near(y, tops[r]!);
    row.forEach((x, c) => near(x, at(squares[r]![c]!)));
  });
  // from lg a divider runs down the left edge of every cell after a row's first, top to bottom
  const dividers = wide
    ? place.cells.flatMap(([top, row], r) =>
        row.slice(1).map(([left]) => [left!, top, tops[r + 1]!]),
      )
    : [];
  expect(place.dividers).toHaveLength(dividers.length);
  place.dividers.forEach((divider, index) =>
    divider.forEach((value, part) => near(value, dividers[index]![part]!)),
  );
  // the last cell, without a title, links to About, an arrow ending its text
  const about = section.getByRole("link");
  await expect(about).toHaveText("Questions? Ask on the About page");
  await expect(about).toHaveAttribute("href", "#/about");
  await expect(about.locator(":scope > span:last-child > svg")).toHaveClass(
    /lucide-arrow-right/,
  );
  await expectSafeScreen(page, watched);
});

test("on a phone each plan's heading and features stand as one block in the middle of its cell, at least 2rem in from either side, the bullets and the heading on one left edge", async ({
  page,
}) => {
  test.skip(test.info().project.name === "desktop", "a phone's layout");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  // the pricing mounts once half in view
  const pricing = page.getByRole("region", { name: "Pricing", exact: true });
  await expect(async () => {
    await page.evaluate(() => window.scrollBy(0, innerHeight / 2));
    await expect(pricing).toBeAttached({ timeout: 100 });
  }).toPass();
  for (const width of [320, 375, 440]) {
    await page.setViewportSize({ width, height: 900 });
    const plans = await pricing.locator("section").evaluateAll((plans) =>
      plans.map((plan) => {
        const box = (element: Element) => element.getBoundingClientRect();
        return {
          cell: box(plan),
          heading: box(plan.querySelector("h3")!).left,
          bullets: [
            ...plan.querySelectorAll("li > span[aria-hidden]:not(.bg-border)"),
          ].map((bullet) => box(bullet).left),
          // a feature's text fills the column the widest one sets
          right: Math.max(
            ...[...plan.querySelectorAll("li > span:not([aria-hidden])")].map(
              (text) => box(text).right,
            ),
          ),
        };
      }),
    );
    expect(plans).toHaveLength(2);
    for (const { cell, heading, bullets, right } of plans) {
      expect(bullets).toHaveLength(6);
      for (const left of bullets)
        expect(Math.abs(left - bullets[0]!)).toBeLessThanOrEqual(0.5);
      expect(Math.abs(heading - bullets[0]!)).toBeLessThanOrEqual(0.5);
      const [before, after] = [bullets[0]! - cell.left, cell.right - right];
      expect(Math.abs(before - after), `${width} px`).toBeLessThanOrEqual(1);
      expect(Math.min(before, after), `${width} px`).toBeGreaterThanOrEqual(
        31.5,
      );
    }
  }
});

test('the About page shows the hero\'s dots but no guide line, says "Ask about us" and, once that is gone, the chat rises in', async ({
  page,
}) => {
  await page.goto("/#/about");
  // an English page holding the hero's dots and none of its guide lines; "Ask about us" rises,
  // out of the accessibility tree
  const about = page.getByRole("main");
  await expect(about).toHaveAttribute("lang", "en");
  await expect(about.locator("line")).toHaveCount(0);
  await expect(about.locator("circle")).toHaveCount(4);
  // it fills the window, as the hero does, the glass footer 10% as tall right below it, a
  // scroll down
  const [aboutBox, footerBox] = await Promise.all(
    [about, page.locator("footer")].map((part) => part.boundingBox()),
  );
  expect(footerBox!.y).toBeCloseTo(aboutBox!.y + aboutBox!.height, 0);
  expect(footerBox!.y).toBeGreaterThanOrEqual(page.viewportSize()!.height);
  expect(footerBox!.height).toBeCloseTo(aboutBox!.height * 0.1, 0);
  const started = about.locator("p[data-gone]");
  await expect(started).toHaveText("Ask about us");
  await expect(started).toHaveAttribute("aria-hidden", "true");

  // in sync: the text's last word has sunk at its `data-gone`; the chat's first line, hidden
  // until then, starts decrypting at that moment, each next line later, and its suggestions and
  // question box rise once it is done
  const gone = Number(await started.getAttribute("data-gone")) / 1000;
  const sunk = await started.locator("span").evaluateAll((words) =>
    Math.max(
      ...words.map((word) => {
        const style = getComputedStyle(word);
        return (
          parseFloat(style.animationDelay.split(", ")[1]!) +
          parseFloat(style.animationDuration.split(", ")[1]!)
        );
      }),
    ),
  );
  expect(sunk).toBeCloseTo(gone, 3);
  const lines = log(page).locator("p[data-at]");
  const starts = await lines.evaluateAll((all) =>
    all.map((line) => Number((line as HTMLElement).dataset.at) / 1000),
  );
  expect(starts[0]).toBeCloseTo(gone, 3);
  expect(starts.slice(1).every((at, index) => at > starts[index]!)).toBe(true);
  for (const after of [suggestions(page), chat(page).locator("form")])
    expect(
      await after.evaluate((element) =>
        parseFloat(getComputedStyle(element).animationDelay),
      ),
    ).toBeGreaterThan(starts.at(-1)!);
  await expect(lines.first().locator(":scope > span")).toBeHidden();
  await expectSafeScreen(page, watched);
  // then its letters flicker, digit-free, and settle into the words
  await expect(lines.first().locator("[aria-hidden]")).toHaveText(
    "Welcome to TradeDSS.",
    { timeout: 15_000 },
  );
  await expectSafeScreen(page, watched);

  // no background of its own, so the page's Aurora shows through it as behind the hero, and
  // the lines and dots in the hero's colour, on either screen
  const schemes = ["light", "dark"] as const;
  const colour = () =>
    page
      .locator("main svg")
      .first()
      .evaluate((svg) => getComputedStyle(svg).color);
  const onAbout: string[] = [];
  for (const colorScheme of schemes) {
    await page.evaluate(
      (dark) => document.documentElement.classList.toggle("dark", dark),
      colorScheme === "dark",
    );
    await expect(page.locator("html")).toHaveClass(
      colorScheme === "dark" ? "dark" : "",
    );
    await expect(about).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
    onAbout.push(await colour());
  }
  await page.goto("/");
  for (const [index, colorScheme] of schemes.entries()) {
    await page.evaluate(
      (dark) => document.documentElement.classList.toggle("dark", dark),
      colorScheme === "dark",
    );
    await expect(page.locator("html")).toHaveClass(
      colorScheme === "dark" ? "dark" : "",
    );
    expect(await colour()).toBe(onAbout[index]);
  }
});

test("under reduced motion the hero, the About page and its chat stand still: every word at once, no dot on a click", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  // nothing in the hero or the About page animates, so every word, line and dot shows from the
  // start
  const animated = () =>
    page.evaluate(
      () =>
        [...document.querySelectorAll("main *")].filter(
          (element) => getComputedStyle(element).animationName !== "none",
        ).length,
    );
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.mouse.click(200, 300);
  await expect(page.locator("body > span")).toHaveCount(0);
  expect(await animated()).toBe(0);
  // on About, "Ask about us" never shows and the chat is there at once, its answers too
  await page.goto("/#/about");
  await expect(log(page)).toContainText("Welcome to TradeDSS.");
  await expect(page.locator("p[data-gone]")).toBeHidden();
  await suggestions(page)
    .getByRole("button", { name: "What doesn't it do?" })
    .click();
  await expect(log(page)).toContainText("It places no orders");
  expect(await animated()).toBe(0);
  await expectSafeScreen(page, watched);
});

// Opens the About page and with it the chat.
async function openChat(page: Page) {
  await page.goto("/#/about");
  await expect(log(page)).toBeVisible();
}

test("the chat greets in English with two questions to pick and the way to the newest evening", async ({
  page,
}) => {
  // under reduced motion its words stand as they are, so the log reads the opening once
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openChat(page);
  await expect(chat(page)).toHaveAttribute("lang", "en");
  await expect(log(page)).toHaveText(
    "Welcome to TradeDSS.What would you like to know?",
  );
  await expect(suggestions(page).getByRole("button")).toHaveText([
    "How does it work?",
    "What doesn't it do?",
  ]);
  const evening = suggestions(page).getByRole("link", {
    name: "Open the latest evening",
  });
  await expect(evening).toHaveAttribute("href", "#/evening");
  await expect(question(page)).toBeVisible();
  await expectSafeScreen(page, watched);

  await evening.click();
  await expect(page).toHaveURL(/#\/evening$/);
  // the market gate shows once the report is in, so the screen check reads the served data
  await expect(
    page.getByRole("region", { name: "Piyasa kapısı", exact: true }),
  ).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("the chat's opening ends just above the upper dots, its suggestions stand over a narrower question box centred midway between the dots, and from the md width up it spans the dots' columns", async ({
  page,
}) => {
  // under reduced motion nothing is in mid-rise, so every box stands where it stays
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openChat(page);
  const measure = () =>
    page.evaluate(() => {
      const box = (element: Element | null | undefined) =>
        element!.getBoundingClientRect();
      // the dots' centres: upper left, upper right, lower left, lower right
      const dots = [...document.querySelectorAll("main circle")].map((dot) => {
        const { left, top, width, height } = box(dot);
        return [left + width / 2, top + height / 2] as const;
      });
      const chips = document.querySelectorAll("section fieldset > *");
      // each row of suggestions as its leftmost and rightmost edge
      const rows = new Map<number, [number, number]>();
      for (const chip of chips) {
        const { top, left, right } = box(chip);
        const [from, to] = rows.get(Math.round(top)) ?? [left, right];
        rows.set(Math.round(top), [Math.min(from, left), Math.max(to, right)]);
      }
      return {
        upper: dots[0]![1],
        middle:
          box(document.querySelector("main")).top +
          box(document.querySelector("main")).height / 2,
        lower: dots[2]![1],
        left: dots[0]![0],
        centre: (dots[0]![0] + dots[1]![0]) / 2,
        right: dots[1]![0],
        opening: box(
          [...document.querySelectorAll("[role=log] > :first-child p")].at(-1),
        ),
        form: box(document.querySelector("section form")),
        rows: [...rows.values()],
        lowest: box(chips[chips.length - 1]).bottom,
      };
    });
  const place = await measure();
  expect(place.upper - place.opening.bottom).toBeGreaterThanOrEqual(0);
  expect(place.upper - place.opening.bottom).toBeLessThanOrEqual(16);
  expect(
    Math.abs((place.form.top + place.form.bottom) / 2 - place.middle),
  ).toBeLessThanOrEqual(2);
  expect(place.form.top - place.lowest).toBeGreaterThanOrEqual(8);
  expect(place.form.top - place.lowest).toBeLessThanOrEqual(16);
  if (page.viewportSize()!.width >= 768) {
    expect(place.opening.left - place.left).toBeGreaterThanOrEqual(12);
    expect(place.opening.left - place.left).toBeLessThanOrEqual(32);
    const width = place.form.width / (place.right - place.left);
    expect(width).toBeGreaterThanOrEqual(0.6);
    expect(width).toBeLessThanOrEqual(0.7);
    for (const [from, to] of [
      [place.form.left, place.form.right],
      ...place.rows,
    ])
      expect(Math.abs((from! + to!) / 2 - place.centre)).toBeLessThanOrEqual(1);
  }
  await expectSafeScreen(page, watched);

  // after the visitor's first question the box moves down to centre on the lower dots, midway
  // between them, the suggestions just above it
  await suggestions(page)
    .getByRole("button", { name: "How does it work?" })
    .click();
  await expect(log(page)).toContainText("Each gate gives a verdict");
  const asked = await measure();
  expect(
    Math.abs((asked.form.top + asked.form.bottom) / 2 - asked.lower),
  ).toBeLessThanOrEqual(2);
  expect(
    Math.abs((asked.form.left + asked.form.right) / 2 - asked.centre),
  ).toBeLessThanOrEqual(1);
  expect(asked.form.top - asked.lowest).toBeGreaterThanOrEqual(8);
  expect(asked.form.top - asked.lowest).toBeLessThanOrEqual(16);
  await expectSafeScreen(page, watched);
});

test("a suggestion asks its question, the answer brings the next suggestions, the keyboard carries on, and the page never moves", async ({
  page,
}) => {
  await openChat(page);
  // the page's height, the window's scroll and the place of its dots' box, which a growing
  // conversation must leave as they are
  const background = () =>
    page.evaluate(() => [
      document.documentElement.scrollHeight,
      window.scrollY,
      document.querySelector("main svg")!.getBoundingClientRect().top,
    ]);
  const before = await background();
  await suggestions(page)
    .getByRole("button", { name: "How does it work?" })
    .click();
  await expect(
    log(page).getByText("How does it work?", { exact: true }),
  ).toBeVisible();
  await expect(log(page)).toContainText("Each gate gives a verdict");
  await expect(suggestions(page).getByRole("button")).toHaveText([
    "What is a setup?",
    "What does unknown mean?",
    "What doesn't it do?",
  ]);
  // the clicked suggestion is gone, so the focus moves to the first new one
  const setup = suggestions(page).getByRole("button", {
    name: "What is a setup?",
  });
  await expect(setup).toBeFocused();
  // the rows' slide to the lower dots ends before the next click: a click on a moving
  // suggestion makes Playwright retry it, scrolled to the window's middle, which moves the page
  // as no visitor's click would
  await expect
    .poll(() =>
      chat(page).evaluate((section) => section.getAnimations().length),
    )
    .toBe(0);
  await page.keyboard.press("Enter");
  await expect(log(page)).toContainText("Each version lives in its own file");

  // a third answer: the conversation scrolls inside its box, to its end, and nothing else moves
  await suggestions(page)
    .getByRole("button", { name: "What does unknown mean?" })
    .click();
  await expect(log(page)).toContainText("its verdict is unknown");
  await expect
    .poll(() =>
      log(page).evaluate(
        (box) => box.scrollHeight - box.clientHeight - box.scrollTop,
      ),
    )
    .toBeLessThanOrEqual(1);
  expect(await background()).toEqual(before);
  // it scrolls without a scrollbar: taller than its box, its bar switched off; the headless
  // browser's bars take no width, so the style is what shows it
  expect(
    await log(page).evaluate((box) => box.scrollHeight > box.clientHeight),
  ).toBe(true);
  await expect(log(page)).toHaveCSS("scrollbar-width", "none");
  await expectSafeScreen(page, watched);

  // the answer's letters flicker and settle into the text a screen reader reads at once
  const answer = log(page).locator("p[data-at]").last();
  await expect
    .poll(
      () =>
        answer.evaluate(
          (line) =>
            line.querySelector("[aria-hidden]")?.textContent ===
            line.querySelector(".sr-only")?.textContent,
        ),
      { timeout: 15_000 },
    )
    .toBe(true);
  await expectSafeScreen(page, watched);
});

test("the chat writes in the hero title's type, a size smaller on a phone: the suggestions and the question box in its weight, the bot's lines and the visitor's in the regular one", async ({
  page,
}) => {
  // under reduced motion the bot's lines are plain text at once
  await page.emulateMedia({ reducedMotion: "reduce" });
  const type = (element: Element) => {
    const style = getComputedStyle(element);
    return [
      style.fontWeight,
      style.fontFamily,
      style.fontSize,
      style.letterSpacing,
      style.textTransform,
    ].join(" | ");
  };
  await page.goto("/");
  const title = await hero(page)
    .locator("p", { hasText: "Trade Decision Support System" })
    .evaluate(type);
  expect(title).toMatch(/^600 \| /);
  // below md the chat's size is 10px, its tracking 0.2em of that: 2px
  const chat =
    page.viewportSize()!.width < 768
      ? title.replace(/ \| [\d.]+px \| [\d.]+px \| /, " | 10px | 2px | ")
      : title;
  await openChat(page);
  await question(page).fill("Does it place orders?");
  await question(page).press("Enter");
  await expect(log(page)).toContainText("It places no orders");
  const words = chat.replace(/^600/, "400");
  for (const line of await log(page).locator("p[data-at]").all())
    expect(await line.evaluate(type)).toBe(words);
  expect(await log(page).locator(":scope > p").first().evaluate(type)).toBe(
    words,
  );
  for (const part of [
    suggestions(page).getByRole("button").first(),
    question(page),
  ])
    expect(await part.evaluate(type)).toBe(chat);
  await expectSafeScreen(page, watched);
});

test("a typed question finds its answer by keyword, and one it cannot place gets an honest unknown", async ({
  page,
}) => {
  await openChat(page);
  const turns = log(page).locator(":scope > *");
  await expect(turns).toHaveCount(1);

  await question(page).fill("Does it place orders for me?");
  await question(page).press("Enter");
  await expect(
    log(page).getByText("Does it place orders for me?", { exact: true }),
  ).toBeVisible();
  await expect(log(page)).toContainText(
    "It places no orders and holds no broker keys.",
  );
  await expect(question(page)).toHaveValue("");
  await expect(question(page)).toBeFocused();

  // what to buy is no question for decision support
  await question(page).fill("Should I buy NVDA tomorrow?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(log(page)).toContainText(
    "TradeDSS gives no advice and promises no returns.",
  );

  // off topic: no guess
  await question(page).fill("What's the weather like?");
  await question(page).press("Enter");
  await expect(log(page)).toContainText("I don't know that one yet");
  await expect(turns).toHaveCount(7);

  // blank sends nothing; the box holds two hundred characters, and a long word wraps
  await question(page).fill("   ");
  await question(page).press("Enter");
  await expect(turns).toHaveCount(7);
  await question(page).fill("x".repeat(250));
  await expect(question(page)).toHaveValue("x".repeat(200));
  await question(page).press("Enter");
  await expect(turns).toHaveCount(9);
  await expectSafeScreen(page, watched);
});

// The owner's reference for the main page: four screenshots of `#/`, a window each, one a
// section, taken at 2048 × 1037 with two device px a CSS px. Each row is a text block: how it is
// found (a selector and the start of its text), how its place in its cell is read, and, in the
// screenshot's px, its ink (the box of the pixels lifting over their row's surroundings) and its
// cell (the centres of the 2 px lines around it).
// - x: the ink's left edge, or its centre, from the cell's left line, a fraction of the width;
// - y: the ink's top below the cell's top, or its bottom above the cell's bottom, a fraction of
//   the height. A section's heading stands in a band open above, which runs on from the section
//   before, so its "gap", its bottom above the rule below it, is a fraction of the width.
// The reference's browser set each glyph on whole device px, so its lines run up to 4 % wider or
// narrower than Chromium's here: a block's place is never read from its width. A block reworded
// since the screenshots keeps the row of the text that stood in its place, ink and all: an edge
// or a centre is where words of the same type in the same cell stand too.
type Box = [left: number, top: number, right: number, bottom: number];
type Place = [
  find: [selector: string, text: string],
  x: "left" | "centre",
  y: "top" | "bottom" | "gap",
  ink: Box,
  cell: Box,
];
// prettier-ignore
const reference: Place[] = [
  // hero.png, 4094 × 2066: guide lines at x 816.5 and 3274.5, and at y 424.5 and 1668.5, a fifth
  // and four fifths of the way down the hero, which so runs from y 9.8 to 2083.2
  [["main p", "Trade Decision Support System"], "centre", "bottom", [1682, 365, 2404, 388], [816.5, 9.8, 3274.5, 424.5]],
  [["main h1 > span", "Every market close"], "centre", "top", [1047, 579, 3048, 868], [816.5, 424.5, 3274.5, 1668.5]],
  [["main h1 > span", "A written swing setup"], "centre", "top", [1303, 970, 2775, 1174], [816.5, 424.5, 3274.5, 1668.5]],
  [["main a", "Sign in"], "centre", "top", [1770, 1358, 2024, 1388], [816.5, 424.5, 3274.5, 1668.5]],
  [["main a", "Learn more"], "centre", "top", [2155, 1360, 2357, 1386], [816.5, 424.5, 3274.5, 1668.5]],
  [["main p", "No orders"], "centre", "top", [1305, 1806, 2776, 1834], [816.5, 1668.5, 3274.5, 2083.2]],
  // features.png, 4070 × 2048: guide lines at x 814.5 and 3272.5, dividers at 1634.8 and 2454,
  // rules at y 385.5, 808.3, 1260.5 and 1745.5
  [["section h2", "Features"], "centre", "gap", [1946, 206, 2137, 229], [814.5, NaN, 3272.5, 385.5]],
  [["h3", "Every market close"], "left", "top", [888, 505, 1132, 528], [814.5, 385.5, 1634.8, 808.3]],
  [["section p", "TradeDSS runs US stocks"], "left", "top", [888, 590, 1501, 669], [814.5, 385.5, 1634.8, 808.3]],
  [["h3", "The setup"], "left", "top", [1708, 505, 2127, 528], [1634.8, 385.5, 3272.5, 808.3]],
  [["section p", "A setup is a complete method"], "left", "top", [1708, 590, 3050, 692], [1634.8, 385.5, 3272.5, 808.3]],
  [["h3", "When nothing passes"], "left", "top", [890, 928, 1332, 951], [814.5, 808.3, 1634.8, 1260.5]],
  [["section p", "Some evenings no stock"], "left", "top", [888, 1012, 1520, 1092], [814.5, 808.3, 1634.8, 1260.5]],
  [["h3", "Rule by rule"], "left", "top", [1708, 928, 2001, 951], [1634.8, 808.3, 2454, 1260.5]],
  [["section p", "It shows which stocks"], "left", "top", [1707, 1012, 2352, 1143], [1634.8, 808.3, 2454, 1260.5]],
  [["h3", "On the record"], "left", "top", [2527, 928, 2846, 951], [2454, 808.3, 3272.5, 1260.5]],
  [["section p", "Every setup has a timestamped"], "left", "top", [2527, 1012, 3176, 1143], [2454, 808.3, 3272.5, 1260.5]],
  [["h3", "More than a screener"], "left", "top", [888, 1380, 1383, 1404], [814.5, 1260.5, 2454, 1745.5]],
  [["section p", "A screener gives you filters"], "left", "top", [888, 1465, 2358, 1621], [814.5, 1260.5, 2454, 1745.5]],
  [["h3", "Learn More"], "left", "top", [2528, 1380, 2769, 1404], [2454, 1260.5, 3272.5, 1745.5]],
  [["section p", "Questions? Ask on the About page"], "left", "top", [2527, 1465, 3122, 1546], [2454, 1260.5, 3272.5, 1745.5]],
  // pricing.png, 4078 × 2060: guide lines at x 816.5 and 3274.5, the divider at 2046.3, rules at
  // y 401, 870, 987, 1103.5, 1220.5, 1337, 1454, 1571.5 and 1776.5; a feature's ink leaves out
  // its bullet
  [["section p", "Pricing"], "centre", "gap", [1960, 122, 2127, 145], [816.5, NaN, 3274.5, 401]],
  [["section h2", "Free at every close."], "centre", "gap", [1634, 229, 2447, 302], [816.5, NaN, 3274.5, 401]],
  [["h3", "Free"], "left", "top", [969, 567, 1165, 633], [816.5, 401, 2046.3, 870]],
  [["section p", "No card needed"], "left", "top", [963, 690, 1307, 713], [816.5, 401, 2046.3, 870]],
  [["h3", "Pro"], "left", "top", [2197, 567, 2343, 633], [2046.3, 401, 3274.5, 870]],
  [["section p", "Price to come"], "left", "top", [2193, 690, 2509, 713], [2046.3, 401, 3274.5, 870]],
  [["[aria-labelledby=plan-Free] li > span", "Evening result at every close"], "left", "top", [1013, 915, 1501, 944], [816.5, 870, 2046.3, 987]],
  [["[aria-labelledby=plan-Free] li > span", "Why-not funnel"], "left", "top", [1011, 1032, 1538, 1061], [816.5, 987, 2046.3, 1103.5]],
  [["[aria-labelledby=plan-Free] li > span", "Public forward record"], "left", "top", [1013, 1149, 1406, 1173], [816.5, 1103.5, 2046.3, 1220.5]],
  [["[aria-labelledby=plan-Free] li > span", "Published setups"], "left", "top", [1013, 1266, 1311, 1294], [816.5, 1220.5, 2046.3, 1337]],
  [["[aria-labelledby=plan-Free] li > span", "Evening email, to come"], "left", "top", [1013, 1385, 1311, 1412], [816.5, 1337, 2046.3, 1454]],
  [["[aria-labelledby=plan-Free] li > span", "Your watchlist, to come"], "left", "top", [1013, 1501, 1140, 1524], [816.5, 1454, 2046.3, 1571.5]],
  [["[aria-labelledby=plan-Pro] li > span", "Evening result at every close"], "left", "top", [2242, 915, 2748, 944], [2046.3, 870, 3274.5, 987]],
  [["[aria-labelledby=plan-Pro] li > span", "Why-not funnel"], "left", "top", [2240, 1032, 2767, 1061], [2046.3, 987, 3274.5, 1103.5]],
  [["[aria-labelledby=plan-Pro] li > span", "Watchlist and evening email"], "left", "top", [2242, 1149, 2635, 1173], [2046.3, 1103.5, 3274.5, 1220.5]],
  [["[aria-labelledby=plan-Pro] li > span", "Alerts on your watchlist"], "left", "top", [2241, 1266, 2672, 1294], [2046.3, 1220.5, 3274.5, 1337]],
  [["[aria-labelledby=plan-Pro] li > span", "Your watchlist's history"], "left", "top", [2242, 1384, 2483, 1413], [2046.3, 1337, 3274.5, 1454]],
  [["[aria-labelledby=plan-Pro] li > span", "Chat, monthly allowance"], "left", "top", [2241, 1501, 2672, 1529], [2046.3, 1454, 3274.5, 1571.5]],
  [["[aria-labelledby=plan-Free] a", "Start free"], "centre", "top", [1278, 1658, 1585, 1691], [816.5, 1571.5, 2046.3, 1776.5]],
  [["[aria-labelledby=plan-Pro] p", "Not open yet"], "centre", "top", [2442, 1658, 2878, 1691], [2046.3, 1571.5, 3274.5, 1776.5]],
  // contact.png, 4060 × 1954: guide lines at x 816.5 and 3274.5, the divider at 1636.7, rules at
  // y 500.5, 710.5, 919, 1236 and 1444.5
  [["section p", "Contact"], "centre", "gap", [1959, 222, 2127, 245], [816.5, NaN, 3274.5, 500.5]],
  [["section h2", "Question before the close?"], "centre", "gap", [1444, 327, 2647, 399], [816.5, NaN, 3274.5, 500.5]],
  [["label", "Name"], "left", "top", [891, 594, 982, 618], [816.5, 500.5, 1636.7, 710.5]],
  [["label", "Email"], "left", "top", [892, 804, 1007, 827], [816.5, 710.5, 1636.7, 919]],
  [["label", "Message"], "left", "top", [890, 1012, 1057, 1035], [816.5, 919, 1636.7, 1236]],
  [["section button", "Send"], "centre", "top", [1970, 1324, 2122, 1357], [816.5, 1236, 3274.5, 1444.5]],
];

// A block's place in its cell, read as `x` and `y` say.
function placeIn(x: Place[1], y: Place[2], ink: Box, cell: Box) {
  const [left, top, right, bottom] = ink;
  const [cellLeft, cellTop, cellRight, cellBottom] = cell;
  const width = cellRight - cellLeft;
  const height = cellBottom - cellTop;
  return [
    ((x === "left" ? left : (left + right) / 2) - cellLeft) / width,
    y === "top"
      ? (top - cellTop) / height
      : (cellBottom - bottom) / (y === "bottom" ? height : width),
  ] as const;
}

// Each block found, in page px: its text box (its words' line boxes), its ink and the cell
// around it (the centres of the nearest lines on each side, among the lines running past it;
// the hero's top and bottom count as lines), its distance from each of those lines' boxes, left,
// top, right and bottom, and the lines crossing it. Each word stands in an inline block of its
// own (`Words`), so its text node is one line box, and its ink is measured on a canvas in its
// font, from its baseline.
function gridPlaces(page: Page, finds: Place[0][]) {
  return page.evaluate((finds) => {
    type Edges = { left: number; top: number; right: number; bottom: number };
    const onPage = ({ left, top, right, bottom }: Edges): Box => [
      left + scrollX,
      top + scrollY,
      right + scrollX,
      bottom + scrollY,
    ];
    // a line by its centre and the box it paints across it, `lo` to `hi`, and by how far it
    // runs along it, `from` to `to`
    type Line = {
      vertical: boolean;
      at: number;
      lo: number;
      hi: number;
      from: number;
      to: number;
    };
    const lines: Line[] = [];
    const add = (vertical: boolean, lo: number, hi: number, box: Box) =>
      lines.push({
        vertical,
        at: (lo + hi) / 2,
        lo,
        hi,
        from: vertical ? box[1] : box[0],
        to: vertical ? box[3] : box[2],
      });
    const hero = onPage(
      document.querySelector("main")!.getBoundingClientRect(),
    );
    add(false, hero[1], hero[1], hero);
    add(false, hero[3], hero[3], hero);
    // an SVG line's box is its geometry, its stroke a px wide about it
    for (const line of document.querySelectorAll(
      "main svg line, section > svg line",
    )) {
      const box = onPage(line.getBoundingClientRect());
      const vertical = box[2] - box[0] < box[3] - box[1];
      const at = vertical ? box[0] : box[1];
      add(vertical, at - 0.5, at + 0.5, box);
    }
    for (const rule of document.querySelectorAll(
      "main span.bg-border, section span.bg-border",
    )) {
      const box = onPage(rule.getBoundingClientRect());
      // hidden at this width
      if (box[2] === box[0] || box[3] === box[1]) continue;
      const vertical = box[2] - box[0] < box[3] - box[1];
      add(
        vertical,
        vertical ? box[0] : box[1],
        vertical ? box[2] : box[3],
        box,
      );
    }
    const canvas = document.createElement("canvas").getContext("2d")!;
    return finds.map(([selector, start]) => {
      const element = [...document.querySelectorAll(selector)].find(
        (candidate) =>
          candidate.textContent!.replace(/\s+/g, " ").trim().startsWith(start),
      );
      if (!element) return null;
      const text: Box = [Infinity, Infinity, -Infinity, -Infinity];
      const ink: Box = [Infinity, Infinity, -Infinity, -Infinity];
      const grow = (box: Box, [left, top, right, bottom]: Box) => {
        box[0] = Math.min(box[0], left);
        box[1] = Math.min(box[1], top);
        box[2] = Math.max(box[2], right);
        box[3] = Math.max(box[3], bottom);
      };
      const words = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
      for (let word = words.nextNode(); word; word = words.nextNode()) {
        const shown = word.textContent!;
        if (!shown.trim()) continue;
        const range = document.createRange();
        range.selectNodeContents(word);
        const box = onPage(range.getBoundingClientRect());
        const style = getComputedStyle(word.parentElement!);
        canvas.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
        canvas.letterSpacing =
          style.letterSpacing === "normal" ? "0px" : style.letterSpacing;
        const glyphs = canvas.measureText(
          style.textTransform === "uppercase" ? shown.toUpperCase() : shown,
        );
        const baseline = box[1] + glyphs.fontBoundingBoxAscent;
        grow(text, box);
        grow(ink, [
          box[0] - glyphs.actualBoundingBoxLeft,
          baseline - glyphs.actualBoundingBoxAscent,
          box[0] + glyphs.actualBoundingBoxRight,
          baseline + glyphs.actualBoundingBoxDescent,
        ]);
      }
      // an icon in the line, as the About link's closing arrow: its box stands for it among the
      // lines, and its ink is the shapes it draws with half their stroke about them, since the
      // screenshots' ink is pixels and the box's edges hold none
      for (const icon of element.querySelectorAll("svg"))
        if (getComputedStyle(icon).position === "static") {
          const box = icon.getBoundingClientRect();
          grow(text, onPage(box));
          const half =
            (parseFloat(getComputedStyle(icon).strokeWidth) * box.width) /
            icon.viewBox.baseVal.width /
            2;
          for (const shape of icon.children) {
            const [left, top, right, bottom] = onPage(
              shape.getBoundingClientRect(),
            );
            grow(ink, [left - half, top - half, right + half, bottom + half]);
          }
        }
      const past = lines.filter((line) =>
        line.vertical
          ? line.from < text[3] && line.to > text[1]
          : line.from < text[2] && line.to > text[0],
      );
      const crossing = past.filter((line) =>
        line.vertical
          ? line.hi > text[0] && line.lo < text[2]
          : line.hi > text[1] && line.lo < text[3],
      );
      // the nearest line before the text along an axis (the largest centre) or after it
      const nearest = (vertical: boolean, before: boolean) => {
        const [start, end] = vertical ? [text[0], text[2]] : [text[1], text[3]];
        const side = past.filter(
          (line) =>
            line.vertical === vertical &&
            (before ? line.hi <= start : line.lo >= end),
        );
        side.sort((a, b) => (before ? b.at - a.at : a.at - b.at));
        return side[0];
      };
      const walls = [
        nearest(true, true),
        nearest(false, true),
        nearest(true, false),
        nearest(false, false),
      ];
      return {
        text,
        ink,
        cell: walls.map((wall) => wall?.at ?? NaN) as Box,
        gaps: [
          text[0] - (walls[0]?.hi ?? -Infinity),
          text[1] - (walls[1]?.hi ?? -Infinity),
          (walls[2]?.lo ?? Infinity) - text[2],
          (walls[3]?.lo ?? Infinity) - text[3],
        ],
        crossing: crossing.map(
          (line) => `${line.vertical ? "x" : "y"} ${line.at.toFixed(1)}`,
        ),
      };
    });
  }, finds);
}

// What keeps a block from standing clear inside its cell: a line crossing it, or one less than a
// px from it.
function unclear(
  place: NonNullable<Awaited<ReturnType<typeof gridPlaces>>[number]>,
  block: string,
) {
  const sides = ["left", "top", "right", "bottom"];
  return [
    ...place.crossing.map((line) => `${block}: crossed by the line at ${line}`),
    ...place.gaps.flatMap((gap, side) =>
      gap < 1
        ? [`${block}: ${gap.toFixed(1)} px from the line ${sides[side]} of it`]
        : [],
    ),
  ];
}

// The window sizes the grid holds at, the reference's own last. From 1920 px wide the
// reference's layout shows with no text held at its smallest size, so there each block keeps the
// reference's place in its cell too.
const windows = [
  [375, 812],
  [768, 1024],
  [1024, 768],
  [1280, 800],
  [1440, 900],
  [1920, 1080],
  [812, 375],
  [2048, 1037],
] as const;

test("at every window size each text block of the main page's four sections stays inside its cell of the grid, a px or more clear of the lines around it and crossed by none, and from 1920 px wide keeps the reference's place in that cell; on a window taller than wide and over 500 px the hero's buttons stand where the reference has them, on one 500 px wide or less the closing tagline stands above the last guide line, and the footer keeps to one row", async ({
  page,
}) => {
  test.skip(
    test.info().project.name === "mobile",
    "it sets each window size itself",
  );
  test.setTimeout(120_000);
  // under reduced motion every part stands where it stays
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const failures: string[] = [];
  for (const [width, height] of windows) {
    await page.setViewportSize({ width, height });
    await page.reload();
    await page.evaluate(() => document.fonts.ready);
    // each section scrolled into view, half a window at a time: the ones below the features
    // mount once half in view
    await expect(async () => {
      await page.evaluate(() => window.scrollBy(0, innerHeight / 2));
      await expect(
        page.getByRole("region", { name: "Contact", exact: true }),
      ).toBeAttached({ timeout: 100 });
    }).toPass();
    const places = await gridPlaces(
      page,
      reference.map(([find]) => find),
    );
    places.forEach((place, index) => {
      const [[, start], x, y, ink, cell] = reference[index]!;
      const block = `${width} × ${height}, "${start}"`;
      if (place === null) {
        failures.push(`${block}: not found`);
        return;
      }
      failures.push(...unclear(place, block));
      if (width < 1920) return;
      const expected = placeIn(x, y, ink, cell);
      const actual = placeIn(x, y, place.ink, place.cell);
      // within 2 % of the cell, or 3 px where that is more: on the very page the reference
      // shows (unchanged, at 2048 × 1037) the pricing rows' text stands up to 2.5 px off the
      // reference's, which another browser drew
      const [left, top, right, bottom] = place.cell;
      const extents = [right - left, y === "gap" ? right - left : bottom - top];
      expected.forEach((value, axis) => {
        const room = Math.max(0.02, 3 / extents[axis]!);
        if (!(Math.abs(actual[axis]! - value) <= room))
          failures.push(
            `${block}: ${axis === 0 ? x : y} ${actual[axis]!.toFixed(3)} of its cell, the reference's ${value.toFixed(3)}`,
          );
      });
    });
    // on a window taller than wide and over 500 px the hero's buttons stand as far down the
    // cell between its guide lines as in the reference, the parts above them spread over it;
    // hero.png: the frame's top crosses from y 1306, the cell from 424.5 to 1668.5
    if (height > width && width > 500) {
      const buttons = await page
        .locator("main a[href='#/evening']")
        .evaluate((link) => {
          const frame = link.parentElement!.getBoundingClientRect();
          const hero = link.closest("main")!.getBoundingClientRect();
          return (
            (frame.top - hero.top - 0.2 * hero.height) / (0.6 * hero.height)
          );
        });
      const expected = (1306 - 424.5) / (1668.5 - 424.5);
      if (!(Math.abs(buttons - expected) <= 0.02))
        failures.push(
          `${width} × ${height}: the hero's buttons ${buttons.toFixed(3)} down their cell, the reference's ${expected.toFixed(3)}`,
        );
    }
    // on a window 500 px wide or less the closing tagline closes the cell above the last guide
    // line
    if (width <= 500) {
      const above = await page
        .locator("main p", { hasText: "No orders" })
        .evaluate((tagline) => {
          const hero = tagline.closest("main")!.getBoundingClientRect();
          return (
            hero.top +
            0.8 * hero.height -
            tagline.getBoundingClientRect().bottom
          );
        });
      if (!(above >= 1))
        failures.push(
          `${width} × ${height}: the closing tagline ends ${(-above).toFixed(1)} px below the last guide line`,
        );
    }
    // the footer stands on one row, its copyright level with its links
    const footer = await page
      .locator("footer")
      .evaluate((element) =>
        [...element.querySelectorAll("p, a")].map(
          (item) =>
            item.getBoundingClientRect().top +
            item.getBoundingClientRect().height / 2,
        ),
      );
    if (Math.max(...footer) - Math.min(...footer) > 1)
      failures.push(`${width} × ${height}: the footer runs over two rows`);
    await expectSafeScreen(page, watched);
  }
  expect(failures).toEqual([]);
});

test("at every window size the Account page's text, signing in or up, stays inside its cell of the grid, a px or more clear of the lines around it and crossed by none", async ({
  page,
}) => {
  test.skip(
    test.info().project.name === "mobile",
    "it sets each window size itself",
  );
  test.setTimeout(120_000);
  await page.emulateMedia({ reducedMotion: "reduce" });
  const failures: string[] = [];
  const forms: [string, Place[0][]][] = [
    [
      "/#/login",
      [
        ["h2", "Sign in"],
        ["main p", "Back for the close"],
        ["main a", "No account yet?"],
        ["label", "Email"],
        ["label", "Password"],
        ["form button", "Sign in"],
      ],
    ],
    [
      "/#/login?signup",
      [
        ["h2", "Sign up"],
        ["main p", "Start at the next close"],
        ["main a", "Have an account?"],
        ["label", "Name"],
        ["label", "Email"],
        ["label", "New password"],
        ["label", "Repeat password"],
        ["legend", "Plan"],
        ["fieldset label", "Free"],
        ["fieldset label", "Pro"],
        ["label", "I understand TradeDSS"],
        ["form button", "Sign up"],
      ],
    ],
  ];
  for (const [address, fields] of forms) {
    await page.goto(address);
    for (const [width, height] of windows) {
      await page.setViewportSize({ width, height });
      await page.reload();
      await page.evaluate(() => document.fonts.ready);
      const finds: Place[0][] = [
        ["main p", "Account"],
        ["main h1", "Your setups"],
        ...fields,
      ];
      (await gridPlaces(page, finds)).forEach((place, index) => {
        const block = `${address} at ${width} × ${height}, "${finds[index]![1]}"`;
        if (place === null) failures.push(`${block}: not found`);
        else failures.push(...unclear(place, block));
      });
      await expectSafeScreen(page, watched);
    }
  }
  expect(failures).toEqual([]);
});
