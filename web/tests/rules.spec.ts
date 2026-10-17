import { readdirSync, readFileSync } from "node:fs";

import { expect, test, type Locator, type Page } from "@playwright/test";

import { expectSafeScreen, watch, type Watched } from "./screen";

// The evening pipeline and its rules panels at the top of the evening views (`src/rules.tsx`,
// the owner's text of 2026-10-17). The expected texts are that text, with the wording the
// owner took from the setup and designs 03 and 07; the setup and definition hash the component
// holds (`data-rules`) are read from the one leader_reclaim file under `setups/`, so a changed
// definition or a new version fails here until the rules are rewritten for it (current
// decisions, Web app).

const setups = new URL("../../setups/", import.meta.url);

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function region(page: Page, name: string) {
  return page.getByRole("region", { name, exact: true });
}

test("the evening pipeline opens the evening views below the menu: six cards, step 4 dashed, the setup's hash held", async ({
  page,
}) => {
  await page.goto("/");
  const pipeline = region(page, "Akşam akışı");
  await expect(
    page.locator("main > :first-child").getByRole("region", {
      name: "Akşam akışı",
      exact: true,
    }),
  ).toBeVisible();
  const cards = pipeline.getByRole("listitem");
  await expect(cards).toHaveCount(6);
  await expect(cards).toContainText(
    [
      "ADIM 1 Hisse Evreni Nasdaq-100 · en az 5 $ · 250 günlük geçmiş",
      "ADIM 2 Piyasa Kapısı QQQ > EMA50 · VIX < 17",
      "ADIM 3 Sektör Lideri ve Trend Sektörde ilk 3 · kapanış > EMA50",
      "ADIM 4 Bağlam Bilgileri Yalnızca gösterilir, eleme yapmaz",
      "ADIM 5 Kurulumun Sabitlenmesi Pivot · taban dibi · bant",
      "ADIM 6 Sıralama ve Liste Göreli getiriye göre ilk 33 hisse",
    ],
    { useInnerText: true },
  );
  // a gate's card is solid, the context step's dashed
  for (const [index, style] of [
    "solid",
    "solid",
    "solid",
    "dashed",
    "solid",
    "solid",
  ].entries()) {
    await expect(cards.nth(index).locator("div").first()).toHaveCSS(
      "border-top-style",
      style,
    );
  }
  // the next session's row, the legend and the setup line are gone (the owner, 2026-10-17)
  for (const gone of ["ERTESİ SEANS", "Kapı:", "Kurulum tanımı özeti"]) {
    await expect(pipeline).not.toContainText(gone);
  }

  // the setup and definition hash the text was written for, held off screen
  const files = readdirSync(setups).filter((name) =>
    name.startsWith("leader_reclaim_"),
  );
  expect(files).toEqual(["leader_reclaim_v1.json"]);
  const setup = JSON.parse(
    readFileSync(new URL("leader_reclaim_v1.json", setups), "utf8"),
  );
  await expect(page.locator("[data-rules]")).toHaveAttribute(
    "data-rules",
    `${setup.setup_id} ${setup.setup_version} ${setup.definition_hash}`,
  );
  await expectSafeScreen(page, watched);

  // on a past evening too, and on no other view
  await page.goto("/#/evening/3-market-closed");
  await expect(pipeline).toBeVisible();
  await page.goto("/#/history");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  await expect(pipeline).toHaveCount(0);
  await page.goto("/#/evening/4-candidates/row/LR-1");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LR-1");
  await expect(pipeline).toHaveCount(0);
});

test("each rules panel is closed on load and opens from its summary by a click, Enter or Space", async ({
  page,
}) => {
  await page.goto("/");
  const rules = region(page, "Akşam kuralları");
  const panels = rules.locator("details");
  await expect(panels.locator("summary")).toHaveText(
    [
      "1 Hisse Evreni",
      "2 Piyasa Kapısı Günde bir kez bakılır",
      "3 Sektör Lideri ve Trend Her hisse için",
      "4 Bağlam Bilgileri Her hisse için gösterilir; eleme yapmaz, sıralamayı etkilemez",
      "5 Kurulumun Sabitlenmesi Her hisse için",
    ],
    { useInnerText: true },
  );
  const [universe, market, leader, context, frozen] = [0, 1, 2, 3, 4].map(
    (index) => panels.nth(index),
  ) as [Locator, Locator, Locator, Locator, Locator];
  for (const panel of [universe, market, leader, context, frozen]) {
    await expect(panel).toHaveJSProperty("open", false);
  }
  await expect(rules.getByRole("table")).toHaveCount(0);
  await expectSafeScreen(page, watched);

  await universe.locator("summary").click();
  await expect(universe).toHaveJSProperty("open", true);
  await expect(universe.getByRole("columnheader")).toHaveText([
    "#",
    "Kontrol",
    "Sonuç",
  ]);
  await expect(universe.getByRole("rowheader")).toHaveText([
    "1a",
    "1b",
    "1c",
    "1d",
    "1e",
  ]);
  await expect(
    universe.getByText("Nasdaq-100 üyeliği bunu zaten sağlar"),
  ).toBeVisible();

  await market.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(market).toHaveJSProperty("open", true);
  await expect(market.getByRole("rowheader")).toHaveText(["2a", "2b"]);
  await page.keyboard.press("Space");
  await expect(market).toHaveJSProperty("open", false);
  await page.keyboard.press("Space");
  await expect(market).toHaveJSProperty("open", true);

  await leader.locator("summary").click();
  await expect(leader.getByRole("rowheader")).toHaveText([
    "p + u ≤ 3",
    "p ≤ 3 ama p + u > 3",
    "p > 3",
  ]);
  await expect(leader.locator("tbody td:first-of-type")).toHaveText([
    "geçer",
    "bilinmiyor",
    "elenir",
  ]);

  await context.locator("summary").click();
  await expect(context.getByRole("rowheader").first()).toHaveText(
    "EMA9 ve EMA21'e uzaklık",
  );
  await expect(context.getByRole("columnheader")).toHaveText([
    "Gösterilen",
    "Hesap",
  ]);
  await frozen.locator("summary").click();
  await expect(
    frozen.getByRole("table").first().getByRole("rowheader"),
  ).toHaveText(["5a", "5b", "5c", "5d", "5e"]);
  await expect(frozen.getByText("Sabitlenen Değerler")).toBeVisible();
  // every panel open, at both widths
  await expectSafeScreen(page, watched);
});
