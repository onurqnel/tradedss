import { expect, test, type Page } from "@playwright/test";

import { expectSafeScreen, watch, type Watched } from "./screen";

// The landing hero at the app's address (`src/landing.tsx`): reuno-ui's hero section from
// 21st.dev, pasted by the owner and rebuilt over the Aurora with the owner's English copy, the
// newest evening moved to `#/evening` (2026-10-18). Its timing is the paste's at twice the
// speed (the owner, the same day: every animation faster): the headline's words rise in reading
// order from 0.8 s, so a reworded line keeps the check. Below it a page
// draws in the same lines and dots, "Let's get started" rises and sinks on its middle line, and
// once that is gone the onboarding chat rises in (`src/chat.tsx`), scripted, with no model
// call; the menu (`src/menu.tsx`) stands over it as over every view (the owner, the same day).

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function hero(page: Page) {
  return page.getByRole("main");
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

test("the app opens on the TradeDSS hero, in English and under the menu, whose logo leads back to it", async ({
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
  // and the menu over it, as over every view (the owner, 2026-10-18), its links leading into
  // the evening
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await expectSafeScreen(page, watched);
  await menu.click();
  await expect(
    page.getByRole("navigation", { name: "Bölümler" }).getByRole("link"),
  ).toHaveText(["Results", "Stocks", "History"]);
  await menu.click();
  await expect(menu).toHaveAttribute("aria-expanded", "false");

  // the menu's logo goes home, to the hero, from any other view, the menu closed; an unknown
  // address lands there too
  await page.goto("/#/history");
  await page.getByRole("link", { name: "Home" }).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(heading).toBeVisible();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await page.goto("/#/no-such-view");
  await expect(heading).toBeVisible();
  await expect(menu).toHaveCount(1);
  await expectSafeScreen(page, watched);
});

test("the hero's words rise one by one, nothing follows the pointer, and a click leaves a fading dot", async ({
  page,
}) => {
  await page.goto("/");
  // the headline's words rise in reading order, the first at 0.8 s, each later than the last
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
    if (element?.closest("main + div")) return "below";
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

test("below the hero a page draws in the hero's lines, says \"Let's get started\" and, once that is gone, the chat rises in", async ({
  page,
}) => {
  await page.goto("/");
  // one page below the hero, holding the hero's guide lines and dots and nothing else until it
  // comes into view, so they draw in as the hero's do when the app opens (the owner,
  // 2026-10-18: every item of the paste removed, a white page tried and dropped)
  const below = page.locator("main ~ div");
  await expect(below).toHaveCount(1);
  const running = () =>
    below
      .locator("line")
      .first()
      .evaluate((line) => getComputedStyle(line).animationPlayState);
  await expect(below).toHaveText("");
  await expect(below.locator("line")).toHaveCount(6);
  await expect(below.locator("circle")).toHaveCount(5);
  expect(await running()).toBe("paused");
  expect(await pageAt(page, 0.75)).toBe("hero");

  // a quarter in, below the hero, its lines still wait; at the bottom it fills the window and
  // they draw in, "Let's get started" rises, out of the accessibility tree, and the chat with it
  await scrollBelowTo(page, 0.75);
  await expect.poll(() => pageAt(page, 0.9)).toBe("below");
  expect(await pageAt(page, 0.5)).toBe("hero");
  expect(await running()).toBe("paused");
  await expect(chat(page)).toHaveCount(0);
  await scrollBelowTo(page, 0);
  await expect.poll(() => pageAt(page, 0.25)).toBe("below");
  await expect.poll(running).toBe("running");
  const started = below.locator("p[data-gone]");
  await expect(started).toHaveText("Let's get started");
  await expect(started).toHaveAttribute("aria-hidden", "true");

  // in sync (the owner, 2026-10-18: "everything should be in sync"): the text's last word has
  // sunk at its `data-gone`; the chat's first line, hidden until then, starts decrypting at
  // that moment, each next line later, and its suggestions and question box rise once it is
  // done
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

test("under reduced motion the hero, the page below and its chat stand still: every word at once, no dot on a click", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.mouse.click(200, 300);
  await expect(page.locator("body > span")).toHaveCount(0);
  // below, "Let's get started" never shows and the chat is there at once, its answers too
  await scrollBelowTo(page, 0);
  await expect(log(page)).toContainText("Welcome to TradeDSS.");
  await expect(page.locator("p[data-gone]")).toBeHidden();
  await suggestions(page)
    .getByRole("button", { name: "What doesn't it do?" })
    .click();
  await expect(log(page)).toContainText("It places no orders");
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
  await expectSafeScreen(page, watched);
});

// Opens the landing and brings the page below, and with it the chat, into view.
async function openChat(page: Page) {
  await page.goto("/");
  await scrollBelowTo(page, 0);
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
  // the pipeline is static text; the market gate shows once the report is in, so the screen
  // check reads the served data
  for (const name of ["Akşam akışı", "Piyasa kapısı"])
    await expect(page.getByRole("region", { name, exact: true })).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("the chat's opening ends just above the upper guide line, its suggestions stand over a narrower question box centred where the middle lines cross, and from the md width up it spans the outer guide lines", async ({
  page,
}) => {
  // under reduced motion nothing is in mid-rise, so every box stands where it stays
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openChat(page);
  // the owner, 2026-10-18: a wider chat; its opening right above the upper line, a little off
  // the vertical one; the question box a third narrower and centred on the middle lines'
  // crossing, the suggestions just above it
  const measure = () =>
    page.evaluate(() => {
      const lines = document.querySelectorAll("main + div line");
      const box = (element: Element | null | undefined) =>
        element!.getBoundingClientRect();
      const chips = document.querySelectorAll("section fieldset > *");
      // each row of suggestions as its leftmost and rightmost edge
      const rows = new Map<number, [number, number]>();
      for (const chip of chips) {
        const { top, left, right } = box(chip);
        const [from, to] = rows.get(Math.round(top)) ?? [left, right];
        rows.set(Math.round(top), [Math.min(from, left), Math.max(to, right)]);
      }
      return {
        upper: box(lines[0]).top,
        middle: box(lines[5]).top,
        lower: box(lines[1]).top,
        left: box(lines[2]).left,
        centre: box(lines[4]).left,
        right: box(lines[3]).left,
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

  // after the visitor's first question the box moves down to centre on the crossing of the
  // lower guide line and the middle vertical one, the suggestions just above it (the owner,
  // 2026-10-18)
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
  // the page's height, the window's scroll and the page below's middle guide line, which a
  // growing conversation must leave as they are (the owner, 2026-10-18: the background stays
  // as it is, only the messages appear)
  const background = () =>
    page.evaluate(() => [
      document.documentElement.scrollHeight,
      window.scrollY,
      document.querySelectorAll("main + div line")[5]!.getBoundingClientRect()
        .top,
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
  // the rows' slide to the lower guide line ends before the next click: a click on a moving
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
  // it scrolls without a scrollbar (the owner, 2026-10-18: "it's looking bad"): taller than
  // its box, its bar switched off; the headless browser's bars take no width, so the style
  // is what shows it
  expect(
    await log(page).evaluate((box) => box.scrollHeight > box.clientHeight),
  ).toBe(true);
  await expect(log(page)).toHaveCSS("scrollbar-width", "none");
  await expectSafeScreen(page, watched);

  // the answer's letters flicker and settle into the text a screen reader reads at once
  // (the owner, 2026-10-18: the encrypted-text effect for the bot's answers)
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

test("the chat writes in the hero title's type: the suggestions and the question box in its weight, the bot's lines and the visitor's in the regular one", async ({
  page,
}) => {
  // under reduced motion the bot's lines are plain text at once
  await page.emulateMedia({ reducedMotion: "reduce" });
  await openChat(page);
  await question(page).fill("Does it place orders?");
  await question(page).press("Enter");
  await expect(log(page)).toContainText("It places no orders");
  // the owner, 2026-10-18: the chat in the same font as "Trade Decision Support System"; the
  // bot's lines first in the closing line's light weight, then bold like the rest, then the two
  // sides' words not bold, only the suggestions and the question box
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
  const title = await hero(page)
    .locator("p", { hasText: "Trade Decision Support System" })
    .evaluate(type);
  expect(title).toMatch(/^600 \| /);
  const words = title.replace(/^600/, "400");
  for (const line of await log(page).locator("p[data-at]").all())
    expect(await line.evaluate(type)).toBe(words);
  expect(await log(page).locator(":scope > p").first().evaluate(type)).toBe(
    words,
  );
  for (const part of [
    suggestions(page).getByRole("button").first(),
    question(page),
  ])
    expect(await part.evaluate(type)).toBe(title);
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
