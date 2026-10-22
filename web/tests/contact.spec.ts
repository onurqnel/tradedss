import { expect, test, type Locator, type Page } from "@playwright/test";

import {
  apiRequests,
  expectSafeScreen,
  gutter,
  watch,
  type Watched,
} from "./screen";

// The contact form below the pricing (`src/contact.tsx`).

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

// Opens the landing and scrolls to its foot, where the section mounts once half in view.
async function openContact(page: Page) {
  await page.goto("/");
  const section = page.getByRole("region", { name: "Contact", exact: true });
  await expect(async () => {
    await page.locator("footer").scrollIntoViewIfNeeded();
    await expect(section).toBeAttached({ timeout: 250 });
  }).toPass();
  await section.scrollIntoViewIfNeeded();
  return section;
}

// The rules, top to bottom.
function rules(section: Locator) {
  return section.locator("form > div[aria-hidden]");
}

// Each rule's colour.
function colours(section: Locator) {
  return rules(section).evaluateAll((all) =>
    all.map(
      (line) => getComputedStyle(line.querySelector("span")!).backgroundColor,
    ),
  );
}

test("below the pricing, the English contact form stands a field a row between the guide lines, ruled across the window above it and from one guide line to the other below, with a square wherever two lines meet, the labels left of a divider from lg, and the guide lines end on its last rule", async ({
  page,
}) => {
  // under reduced motion nothing is in mid-draw, so every box stands where it stays
  await page.emulateMedia({ reducedMotion: "reduce" });
  const section = await openContact(page);
  await expect(section).toHaveAttribute("lang", "en");
  await expect(
    section.getByRole("form", { name: "Question before the close?" }),
  ).toBeVisible();
  for (const label of ["Name", "Email", "Message"])
    await expect(section.getByLabel(label)).toBeVisible();
  const place = await section.evaluate((element) => {
    const box = (part: Element) => part.getBoundingClientRect();
    const { left: origin, width } = box(element);
    const fraction = (x: number) => (x - origin) / width;
    const rows = [
      ...element.querySelectorAll("form > :not([aria-hidden])"),
    ].map(box);
    return {
      guides: [...element.querySelectorAll(":scope > svg line")].map((line) => [
        fraction(box(line).left),
        box(line).bottom,
      ]),
      rules: [...element.querySelectorAll("form > div[aria-hidden]")].map(
        (line) => {
          const rule = box(line.querySelector("span")!);
          return {
            from: fraction(rule.left),
            to: fraction(rule.right),
            top: rule.top,
            // each square's centre
            squares: [...line.querySelectorAll(":scope > span")]
              .map(box)
              .filter((square) => square.width > 1 && square.height > 1)
              .map((square) => fraction(square.left + square.width / 2)),
          };
        },
      ),
      rows: rows.map((row) => [row.top, row.bottom]),
      // the labels, the boxes and the button by their left and right edges
      edges: [...element.querySelectorAll("label, input, textarea, button")]
        .map(box)
        .map((part) => [fraction(part.left), fraction(part.right)]),
      width,
    };
  });
  const near = (actual: number, expected: number, slack = 1) =>
    expect(Math.abs(actual - expected)).toBeLessThanOrEqual(slack);
  const pixel = 1 / place.width;
  const g = gutter(place.width) / place.width;

  // a field a row, then the send row; a rule right above each and right below the last, the
  // first across the window and the rest from one guide line to the other
  expect(place.rows).toHaveLength(4);
  expect(place.rules).toHaveLength(5);
  place.rules.forEach(({ from, to, top }, index) => {
    near(from, index === 0 ? 0 : g, pixel);
    near(to, index === 0 ? 1 : 1 - g, pixel);
    near(top, index < 4 ? place.rows[index]![0]! - 1 : place.rows[3]![1]!);
  });
  // the hero's vertical guide lines carry on, a gutter in from either side, and end on the last
  // rule
  expect(place.guides).toHaveLength(2);
  place.guides.forEach(([x, bottom], index) => {
    near(x!, [g, 1 - g][index]!, pixel);
    near(bottom!, place.rules[4]!.top + 1);
  });
  // between the guide lines; from lg the labels end and the boxes start a fifth of the way in,
  // on the divider, and the send row spans both
  const wide = page.viewportSize()!.width >= 1024;
  const field = wide
    ? [
        [g, 0.4],
        [0.4, 1 - g],
      ]
    : [
        [g, 1 - g],
        [g, 1 - g],
      ];
  const edges = [...field, ...field, ...field, [g, 1 - g]];
  expect(place.edges).toHaveLength(edges.length);
  place.edges.forEach((part, index) =>
    part.forEach((x, side) => near(x, edges[index]![side]!, pixel)),
  );
  // a square centred where a line meets a rule: the guide lines on every rule, and from lg the
  // divider on the rules it runs between
  const squares = wide
    ? [...Array.from({ length: 4 }, () => [g, 0.4, 1 - g]), [g, 1 - g]]
    : Array.from({ length: 5 }, () => [g, 1 - g]);
  expect(place.rules.map((rule) => rule.squares.length)).toEqual(
    squares.map((row) => row.length),
  );
  place.rules.forEach((rule, r) =>
    rule.squares.forEach((x, c) => near(x, squares[r]![c]!, pixel)),
  );
  // Send stands in the middle of its row
  const centred = await section
    .getByRole("button", { name: "Send →" })
    .evaluate((button) => {
      const range = document.createRange();
      range.selectNodeContents(button);
      const text = range.getBoundingClientRect();
      const box = button.getBoundingClientRect();
      return text.left + text.width / 2 - (box.left + box.width / 2);
    });
  near(centred, 0);
  await expectSafeScreen(page, watched);
});

test("the field in use lights the rules either side of it and turns their squares a quarter; the next field takes them over, and leaving the form puts them out", async ({
  page,
}) => {
  const section = await openContact(page);
  const rest = await colours(section);
  expect(new Set(rest).size).toBe(1);
  // each rule's colour and the turn of its squares
  const state = () =>
    rules(section).evaluateAll((all) =>
      all.map(
        (line) =>
          [
            getComputedStyle(line.querySelector("span")!).backgroundColor,
            [...line.querySelectorAll(":scope > span:not(:first-child)")].map(
              (square) => getComputedStyle(square).rotate,
            ),
          ] as const,
      ),
    );
  const expected = (lit: number) =>
    rest.map((colour, index) =>
      index === lit || index === lit + 1 ? "lit" : colour,
    );
  const order = [
    section.getByLabel("Name"),
    section.getByLabel("Email"),
    section.getByLabel("Message"),
    section.getByRole("button", { name: "Send →" }),
  ];
  await order[0]!.focus();
  for (const [row, part] of order.entries()) {
    if (row > 0) await page.keyboard.press("Tab");
    await expect(part).toBeFocused();
    await expect
      .poll(async () =>
        (await state()).map(([colour, turns]) =>
          colour !== rest[0]! && turns.every((turn) => turn === "90deg")
            ? "lit"
            : turns.every((turn) => turn === "none")
              ? colour
              : "turning",
        ),
      )
      .toEqual(expected(row));
    await expectSafeScreen(page, watched);
  }
  await order[3]!.blur();
  await expect.poll(() => colours(section)).toEqual(rest);
});

test("an empty submit names what each field misses in English and takes the focus to the first; a wrong address is named; a valid message says nothing was sent and asks the API for nothing", async ({
  page,
}) => {
  const section = await openContact(page);
  const send = section.getByRole("button", { name: "Send →" });
  const [name, email, message] = ["Name", "Email", "Message"].map((label) =>
    section.getByLabel(label),
  );
  await send.click();
  await expect(name!).toBeFocused();
  await expect(name!).toHaveAccessibleDescription("Enter your name.");
  await expect(email!).toHaveAccessibleDescription("Enter your email address.");
  await expect(message!).toHaveAccessibleDescription("Write your message.");
  for (const field of [name, email, message])
    await expect(field!).toHaveAttribute("aria-invalid", "true");
  await expectSafeScreen(page, watched);

  // a shown error follows the typing
  await name!.fill("Ada Lovelace");
  await expect(name!).toHaveAttribute("aria-invalid", "false");
  await email!.fill("ada");
  await send.click();
  await expect(email!).toBeFocused();
  await expect(email!).toHaveAccessibleDescription(
    "Enter an email address like name@example.com.",
  );
  await email!.fill("ada@example.com");
  await message!.fill("Which setups are in the library?");
  await send.click();
  await expect(section.locator("output")).toHaveText(
    "Messages are not open yet. Nothing was sent.",
  );
  await expect(section.locator("[aria-invalid='true']")).toHaveCount(0);
  await expect(page).toHaveURL(/\/$/);
  await expectSafeScreen(page, watched);
  expect(await apiRequests(page, watched)).toEqual([]);
});

test("the message box grows with its text and the rules below move down with it, and under reduced motion nothing in the section moves, in use or not", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const section = await openContact(page);
  const animated = () =>
    section.evaluate(
      (element) => element.getAnimations({ subtree: true }).length,
    );
  expect(await animated()).toBe(0);
  const below = () =>
    rules(section)
      .nth(3)
      .evaluate((line) => line.getBoundingClientRect().top);
  const before = await below();
  const message = section.getByLabel("Message");
  await message.fill(Array.from({ length: 8 }, () => "A line.").join("\n"));
  expect(await animated()).toBe(0);
  // its rules lit at once
  expect(new Set(await colours(section)).size).toBe(2);
  expect(await below()).toBeGreaterThan(before);
  // the whole text shows, nothing scrolls inside the box
  expect(
    await message.evaluate((box) => box.scrollHeight - box.clientHeight),
  ).toBeLessThanOrEqual(1);
  await expectSafeScreen(page, watched);
});
