import { expect, test, type Locator, type Page } from "@playwright/test";

import {
  apiRequests,
  expectSafeScreen,
  markLoading,
  returnToTab,
  sawLoading,
  watch,
  type Watched,
} from "./screen";

// The four sets `scripts/make_evening_test_sets.py` writes from `fixtures/leader_reclaim`
// before Playwright starts the API. Every expected value is the README's hand table: the
// watchlist, the market legs, the stage counts, LR-1's event and LR-3's expiry; for the
// market-closed set, MKT-IDX's 600 against its EMA50 (2 * 600 + 49 * 623.50) / 51 =
// 622.57843137; LR-1's raw inputs are the manifest's file names, its event's closing revision
// the bar identity key of the interval's last minute. Report sentences are the templates of
// `src/swing/reporting/`.

const REFUSED_RECORD =
  "the record names 7a16b6327307dde2fe35e22479675301835907749b041a875a63a727cfe40c3b";

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function region(page: Page, name: string) {
  return page.getByRole("region", { name, exact: true });
}

// The colour of the Stocks table's first status badge reading `text`, which the market legs'
// sentences share.
async function badgeColour(page: Page, text: string) {
  return region(page, "Stocks")
    .locator("[data-slot=badge]", { hasText: new RegExp(`^${text}$`) })
    .first()
    .evaluate((badge) => getComputedStyle(badge).color);
}

// A loading view shows five rising bars and no heading; its words are a screen reader's alone.
async function expectLoading(page: Page, words: string) {
  const status = page.getByRole("status").filter({ hasText: words });
  await expect(status).toBeVisible();
  await expect(page.getByText(words)).toHaveClass(/\bsr-only\b/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(0);
  const bars = status.locator("[aria-hidden=true]");
  await expect(bars).toHaveCount(5);
  await expect(bars.first()).toHaveCSS("animation-name", "bars");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(bars.first()).toHaveCSS("animation-name", "none");
  await page.emulateMedia({ reducedMotion: "no-preference" });
}

async function expectLines(locator: Locator, lines: string[]) {
  for (const line of lines) {
    await expect(locator).toContainText(line, { useInnerText: true });
  }
}

// The newest evening's report with a copy of each instrument, named with "-B": twelve stocks
// where the sets hold six, so a second page at ten rows and a page long enough to bring the
// Stocks section to the top.
async function copyInstruments(page: Page) {
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.instruments.push(
      ...report.instruments.map((row: { instrument_id: string }) => ({
        ...row,
        instrument_id: `${row.instrument_id}-B`,
      })),
    );
    await route.fulfill({ response, json: report });
  });
}

// The funnel's sankey is drawn in SVG; its node labels read each node with its served count, a
// phone's a word a line, each line its own text, and no label reaches past the drawing.
async function expectSankey(stages: Locator, labels: string[]) {
  await expect(stages.locator("svg path").first()).toBeVisible();
  await expect(stages.locator("svg text")).toHaveText(
    test.info().project.name === "desktop"
      ? labels
      : labels.flatMap((text) => text.split(" ")),
  );
  const cut = await stages.locator("svg").evaluate((svg) => {
    const edge = svg.getBoundingClientRect();
    return [...svg.querySelectorAll("text")]
      .filter((text) => {
        const box = text.getBoundingClientRect();
        return (
          box.left < edge.left ||
          box.right > edge.right ||
          box.top < edge.top ||
          box.bottom > edge.bottom
        );
      })
      .map((text) => text.textContent);
  });
  expect(cut).toEqual([]);
}

// The funnel's head in each of the three engine-written sets, by the README's table: the six
// stocks reach Evren, where LR-X fails (the etf rows, which the setup's types exclude, reach no
// step), and of LR-1 to LR-5 the two leaders reach the market gate; as the figure's name
// begins and as the sankey's first nodes.
const FUNNEL_HEAD =
  "Evren: Ulaştı 6, Elenen 1, Bilinmiyor 0; Lider: Ulaştı 5, Elenen 3, Bilinmiyor 0; ";
const SANKEY_HEAD = [
  "Evren 6",
  "Lider 5",
  "Elenen 1",
  "Piyasa kapısı 2",
  "Elenen 3",
];

test("the newest evening shows its market gate, stages, candidates and instruments", async ({
  page,
}) => {
  await page.goto("/#/evening");
  // the evening views are Turkish in an English document
  await expect(page.getByRole("main")).toHaveAttribute("lang", "tr");
  // the evening view shows no evening information but its session (set, cutoffs, run, data,
  // setup); the row's Kaynaklar keeps it
  await expect(region(page, "Akşam bilgisi")).toHaveCount(0);
  await expect(page.getByText("run-test-candidates")).toHaveCount(0);
  // the market gate, the stage funnel and the candidates share one card, the gate on top
  const results = page
    .locator("[data-slot=card]")
    .filter({ has: region(page, "Piyasa kapısı") })
    .locator(":scope > section");
  const names = ["Piyasa kapısı", "Aşamalar", "Adaylar"];
  await expect(results).toHaveCount(names.length);
  for (const [index, name] of names.entries())
    await expect(results.nth(index)).toHaveAccessibleName(name);
  // no section shows a heading; each keeps its name as its region's
  await expect(page.getByRole("heading", { level: 2 })).toHaveCount(0);
  // Above the evening sit only the section menu: no pipeline, title, connection badge or heading.
  await expect(region(page, "Akşam akışı")).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(0);
  await expect(page.getByRole("status")).toHaveCount(0);
  await expect(page.getByText("Swing Trade")).toHaveCount(0);
  // the evening view shows no outcome card; the history keeps each evening's outcome
  await expect(region(page, "Sonuç")).toHaveCount(0);
  await expect(page.getByText("İzleme listesinde aday var")).toHaveCount(0);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
    "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
    "Değer Koşul Referans",
    "Endeks 649.00 market_index_close > üstünde olmalı 624.50 market_index_ema_50",
    "Oynaklık 15.50 volatility_close < altında olmalı 17.00 max_volatility_close",
  ]);
  // report-v5's leg verdicts are the gate's verdict: two sentences larger than the
  // table's text, the index first, each in the table's Geçti green, and neither a reason
  // label nor the report's statement
  await expect(region(page, "Piyasa kapısı")).toContainText(
    /üstünde kapanıyor\.\s+Oynaklık endeksi \(VIX\), kurulumun üst sınırının altında kapanıyor\.\s+Değer/,
    { useInnerText: true },
  );
  const headerSize = parseFloat(
    await region(page, "Piyasa kapısı")
      .getByRole("columnheader", { name: "Değer" })
      .evaluate((header) => getComputedStyle(header).fontSize),
  );
  for (const sentence of [
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
    "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
  ]) {
    const line = region(page, "Piyasa kapısı").getByText(sentence, {
      exact: true,
    });
    await expect(line).toHaveCSS("color", await badgeColour(page, "Geçti"));
    expect(
      parseFloat(await line.evaluate((p) => getComputedStyle(p).fontSize)),
    ).toBeGreaterThan(headerSize);
  }
  await expect(
    region(page, "Piyasa kapısı").getByText("Piyasa nedeni kaydedilmedi"),
  ).toHaveCount(0);
  await expect(
    region(page, "Piyasa kapısı").getByText("Rapor metni"),
  ).toHaveCount(0);
  // report-v4's gate funnel: the six stocks reach Evren (the etf rows, which the setup's types
  // exclude, reach no step, as the table lists none of them), LR-1 to LR-5 Lider, the
  // two leaders the open market gate and Kurulum; the context stages are named, never steps. The
  // step counts and the context stages are no text on screen: the sankey's figure name holds
  // them for a screen reader
  const stages = region(page, "Aşamalar");
  await expect(stages.getByRole("list")).toHaveCount(0);
  await expect(stages.getByText("Bağlam")).toHaveCount(0);
  await expect(stages.getByRole("figure")).toHaveAccessibleName(
    FUNNEL_HEAD +
      "Piyasa kapısı: Ulaştı 2, Elenen 0, Bilinmiyor 0; Kurulum: Ulaştı 2, Elenen 0, " +
      "Bilinmiyor 0; Bağlam (eleme yapmaz): Sektör, Taban, Birikim",
  );
  // two stocks passed
  await expect(page.getByText("Geçen Hisse Olmadı")).toHaveCount(0);
  await expectSankey(stages, [...SANKEY_HEAD, "Kurulum 2", "Geçti 2"]);
  const candidates = region(page, "Adaylar");
  await expect(candidates.getByRole("listitem")).toHaveCount(2);
  await expectLines(candidates, [
    "LR-1 Sıra 1 Sektör T Pivot 131.00000000 Geçersizlik sınırı 99.00000000 ε 0.34500000 Süre sonu 2026-08-14T20:00:00.000000Z",
    "LR-3 Sıra 2 Sektör T Pivot 106.00000000 Geçersizlik sınırı 99.00000000 ε 0.22000000",
  ]);
  const instruments = region(page, "Stocks");
  // the price, each row's close at `d` (the universe stage's raw_close); then a column per
  // stage, named alone (a context stage shows in its cells); Ulaşmadı where a row that failed
  // the universe holds no cell. The etf rows (BENCH, PROXY-T, MKT-IDX, MKT-VOL), which the
  // universe excludes on type, are inputs of the scan, not stocks, and are left out
  await expect(instruments.getByRole("columnheader")).toHaveText([
    "Stock",
    "Fiyat",
    "Evren",
    "Sektör",
    "Lider",
    "Taban",
    "Birikim",
    "Kurulum",
  ]);
  // the header row and one row per stock
  await expect(instruments.getByRole("row")).toHaveCount(7);
  await expect(instruments.getByRole("link")).toHaveText([
    "LR-1",
    "LR-2",
    "LR-3",
    "LR-4",
    "LR-5",
    "LR-X",
  ]);
  await expectLines(instruments, [
    "LR-1 130.00 Geçti Olumsuz Geçti Olumsuz Olumlu Geçti",
    "LR-2 317.90 Geçti Olumsuz Kaldı Olumsuz Olumlu Kaldı",
    "LR-X 150.00 Kaldı Ulaşmadı Ulaşmadı Ulaşmadı Ulaşmadı Ulaşmadı",
  ]);
  // a context stage is grey whatever its status (LR-1's Sektör Olumsuz, its Birikim Olumlu),
  // its edge a faint red (Olumsuz) or green (Olumlu); a deciding stage's Geçti (LR-1's Lider) and Kaldı
  // (LR-2's Lider) are coloured
  const style = (instrument: string, column: number) =>
    instruments
      .getByRole("row")
      .filter({
        has: page.getByRole("link", { name: instrument, exact: true }),
      })
      .getByRole("cell")
      .nth(column)
      .locator("[data-slot=badge]")
      .evaluate((badge) => {
        const computed = getComputedStyle(badge);
        return {
          fill: computed.backgroundColor,
          edge: computed.borderTopColor,
          text: computed.color,
        };
      });
  const negative = await style("LR-1", 3);
  const positive = await style("LR-1", 6);
  const pass = await style("LR-1", 4);
  const fail = await style("LR-2", 4);
  expect(positive.fill).toBe(negative.fill);
  expect(new Set([negative.fill, pass.fill, fail.fill]).size).toBe(3);
  expect(pass.text).not.toBe(fail.text);
  // a stage a row never reached (LR-X's Sektör) has a fill of its own, neither a context
  // stage's grey nor Geçti's or Kaldı's: Bilinmiyor's amber (the data shortage compares them)
  const unreached = await style("LR-X", 3);
  expect(
    new Set([negative.fill, pass.fill, fail.fill, unreached.fill]).size,
  ).toBe(4);
  // an open gate's index sentence is not in Kaldı's red
  expect(
    await region(page, "Piyasa kapısı")
      .getByText(
        "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
        { exact: true },
      )
      .evaluate((element) => getComputedStyle(element).color),
  ).not.toBe(fail.text);
  // the edge is faint: Kaldı's or Geçti's own colour, part transparent
  const opaque = (colour: string) => colour.replace(/ \/ [\d.]+\)$/, ")");
  expect(opaque(negative.edge)).toBe(opaque(fail.fill));
  expect(opaque(positive.edge)).toBe(opaque(pass.fill));
  expect(negative.edge).toMatch(/ \/ 0\.\d+\)$/);
  expect(positive.edge).toMatch(/ \/ 0\.\d+\)$/);
  await expectSafeScreen(page, watched);
});

// `d` of the fixture's README, which every set shares: the report's session header, named first
// in the results' card, above the market gate's table.
test("an evening names its session above the results", async ({ page }) => {
  await page.goto("/#/evening");
  const market = region(page, "Piyasa kapısı");
  const named = page
    .locator("[data-slot=card]")
    .filter({ has: market })
    .getByText("AKŞAM · 2026-08-13", { exact: true });
  await expect(named).toBeVisible();
  const [above, table] = await Promise.all([
    named.boundingBox(),
    market.getByRole("table").boundingBox(),
  ]);
  expect(above!.y + above!.height).toBeLessThanOrEqual(table!.y);
  await expectSafeScreen(page, watched);
});

// A routed header, so a past evening's session cannot be the newest set's by chance.
test("a past evening names its own session, or says it is unknown", async ({
  page,
}) => {
  await page.route("**/api/evenings/3-market-closed", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      headers: { ...response.headers(), "x-session-date": "2026-08-12" },
    });
  });
  await page.route("**/api/evenings/2-data-shortage", async (route) => {
    const response = await route.fetch();
    const headers = response.headers();
    delete headers["x-session-date"];
    await route.fulfill({ response, headers });
  });
  await page.goto("/#/evening/3-market-closed");
  await expect(
    page.getByText("AKŞAM · 2026-08-12", { exact: true }),
  ).toBeVisible();
  await expectSafeScreen(page, watched);
  await page.goto("/#/evening/2-data-shortage");
  await expect(
    page.getByText("AKŞAM · BİLİNMİYOR", { exact: true }),
  ).toBeVisible();
  await expectSafeScreen(page, watched);
  // a header that is no date is an unknown session, never a failed report
  await page.route("**/api/evenings/1-refused", async (route) => {
    const response = await route.fetch({
      url: route.request().url().replace("1-refused", "4-candidates"),
    });
    await route.fulfill({
      response,
      headers: { ...response.headers(), "x-session-date": "2026-02-30" },
    });
  });
  await page.goto("/#/evening/1-refused");
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  await expect(
    page.getByText("AKŞAM · BİLİNMİYOR", { exact: true }),
  ).toBeVisible();
});

test("the session comes with the report, so a failed listing does not touch it", async ({
  page,
}) => {
  await page.route("**/api/evenings", (route) =>
    route.fulfill({ status: 500, json: { evenings: [] } }),
  );
  await page.goto("/#/history");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar alınamadı",
  );
  await page.evaluate(() => {
    location.hash = "#/evening/4-candidates";
  });
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  await expect(
    page.getByText("AKŞAM · 2026-08-13", { exact: true }),
  ).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("#/evening asks the newest name and its report, never the listing, which #/history asks at its first view", async ({
  page,
}) => {
  const paths = async () =>
    new Set(
      (await apiRequests(page, watched)).map((url) => new URL(url).pathname),
    );
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  expect(await paths()).toEqual(
    new Set(["/api/evenings/newest", "/api/evenings/4-candidates"]),
  );
  await page.evaluate(() => {
    location.hash = "#/history";
  });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  expect(await paths()).toEqual(
    new Set([
      "/api/evenings/newest",
      "/api/evenings/4-candidates",
      "/api/evenings",
    ]),
  );
  await expectSafeScreen(page, watched);
});

test("the instrument table pages, and the page stays in the address", async ({
  page,
}) => {
  // The synthetic sets hold ten instruments, six of them stocks (the etf rows are left out),
  // one page at any size; the served report gets a copy of each, named with "-B", so ten rows
  // a page make two pages of the twelve stocks: LR-1 to LR-X, then LR-1-B to LR-X-B.
  await copyInstruments(page);
  await page.goto("/#/evening");
  const instruments = region(page, "Stocks");
  const size = instruments.getByLabel("Satır", { exact: true });
  const button = (name: string) => instruments.getByRole("button", { name });
  const link = (name: string) => instruments.getByRole("link", { name });

  // twenty rows a page by default: every row, the header's included, on one page
  await expect(size).toHaveText("20");
  await expect(instruments.getByRole("row")).toHaveCount(13);
  await expectLines(instruments, ["LR-1 – LR-X-B"]);
  await expect(button("Önceki sayfa")).toBeDisabled();
  await expect(button("Sonraki sayfa")).toBeDisabled();
  // the page controls sit above the table
  const controls = await instruments
    .getByRole("navigation", { name: "Sayfalar" })
    .boundingBox();
  const table = await instruments.getByRole("table").boundingBox();
  expect(controls!.y + controls!.height).toBeLessThanOrEqual(table!.y);
  await expectSafeScreen(page, watched);

  // the sizes open in the app's own list, not the browser's
  await size.click();
  await expect(page.getByRole("option")).toHaveText(["10", "20", "50", "100"]);
  await page.getByRole("option", { name: "10", exact: true }).click();
  await expect(page).toHaveURL(/#\/evening\?sayfa=1&satir=10$/);
  await expect(instruments.getByRole("row")).toHaveCount(11);
  await expectLines(instruments, ["LR-1 – LR-4-B"]);
  await expect(button("Önceki sayfa")).toBeDisabled();

  await link("Sonraki sayfa").click();
  await expect(page).toHaveURL(/#\/evening\?sayfa=2&satir=10$/);
  await expect(
    instruments.getByRole("table").getByRole("link").first(),
  ).toHaveText("LR-5-B");
  await expectLines(instruments, ["LR-5-B – LR-X-B"]);
  await expect(button("Sonraki sayfa")).toBeDisabled();
  await expect(link("Önceki sayfa")).toHaveAttribute(
    "href",
    "#/evening?sayfa=1&satir=10",
  );
  await expectSafeScreen(page, watched);

  // a row and back, then a reload: still the second page of ten
  await link("LR-5-B").click();
  await expect(page).toHaveURL(/#\/evening\/4-candidates\/row\/LR-5-B$/);
  await page.goBack();
  await expectLines(instruments, ["LR-5-B – LR-X-B"]);
  await page.reload();
  await expectLines(instruments, ["LR-5-B – LR-X-B"]);
  await expect(size).toHaveText("10");

  // a size outside the list and a page past the end: twenty rows, the last page
  await page.goto("/#/evening?sayfa=9&satir=7");
  await expect(size).toHaveText("20");
  await expectLines(instruments, ["LR-1 – LR-X-B"]);
  await expectSafeScreen(page, watched);
});

test("every page size slides each row in again, staggered down the whole page", async ({
  page,
}) => {
  // the twelve stocks of the paging test; the stagger spreads 500 ms over a page's size, so a
  // row's delay is its index times 50, 25 or 5 ms at ten, twenty or a hundred rows
  await copyInstruments(page);
  await page.goto("/#/evening?sayfa=1&satir=10");
  const instruments = region(page, "Stocks");
  const rows = instruments.locator("tbody tr");
  const delays = () =>
    rows.evaluateAll((all) =>
      all.map((row) => getComputedStyle(row).animationDelay),
    );
  await expect(rows).toHaveCount(10);
  expect(await delays()).toEqual([
    "0s",
    "0.05s",
    "0.1s",
    "0.15s",
    "0.2s",
    "0.25s",
    "0.3s",
    "0.35s",
    "0.4s",
    "0.45s",
  ]);

  for (const [option, expected] of [
    [
      "20",
      [
        "0s",
        "0.025s",
        "0.05s",
        "0.075s",
        "0.1s",
        "0.125s",
        "0.15s",
        "0.175s",
        "0.2s",
        "0.225s",
        "0.25s",
        "0.275s",
      ],
    ],
    [
      "100",
      [
        "0s",
        "0.005s",
        "0.01s",
        "0.015s",
        "0.02s",
        "0.025s",
        "0.03s",
        "0.035s",
        "0.04s",
        "0.045s",
        "0.05s",
        "0.055s",
      ],
    ],
  ] as const) {
    // a row still on screen from the last size is marked; a new element replays its slide-in
    await rows.evaluateAll((all) =>
      all.forEach((row) => row.setAttribute("data-seen", "")),
    );
    await instruments.getByLabel("Satır", { exact: true }).click();
    await page.getByRole("option", { name: option, exact: true }).click();
    await expect(rows).toHaveCount(12);
    await expect(instruments.locator("tbody tr[data-seen]")).toHaveCount(0);
    expect(await delays()).toEqual(expected);
  }
});

test("a search keeps the stocks whose ticker holds it, from the first page", async ({
  page,
}) => {
  // the ten synthetic instruments and a "-B" copy of each, as in the paging test
  await copyInstruments(page);
  await page.goto("/#/evening?sayfa=2&satir=10");
  const instruments = region(page, "Stocks");
  const search = instruments.getByRole("searchbox", {
    name: "Stock",
    exact: true,
  });
  const stocks = instruments.getByRole("table").getByRole("link");
  await expect(stocks.first()).toHaveText("LR-5-B");

  // the box sits above the table, with the page controls
  const box = await search.boundingBox();
  const table = await instruments.getByRole("table").boundingBox();
  expect(box!.y + box!.height).toBeLessThanOrEqual(table!.y);

  // any case, any part of the ticker; the list starts again at the first page
  await search.fill("lr-1");
  await expect(page).toHaveURL(/#\/evening\?sayfa=1&satir=10$/);
  await expect(stocks).toHaveText(["LR-1", "LR-1-B"]);
  await expectLines(instruments, ["LR-1 – LR-1-B"]);
  await expectSafeScreen(page, watched);

  // the etf rows the table leaves out stay out of a search
  await search.fill("mkt");
  await expect(stocks).toHaveCount(0);

  // no match: said plainly, the box stays and the page controls go
  await search.fill("zzz");
  await expect(stocks).toHaveCount(0);
  await expectLines(instruments, ["Aramayla eşleşen stock yok"]);
  await expect(search).toBeVisible();
  await expect(
    instruments.getByRole("navigation", { name: "Sayfalar" }),
  ).toHaveCount(0);
  await expectSafeScreen(page, watched);

  // cleared: every stock again, ten a page
  await search.fill("");
  await expect(stocks).toHaveCount(10);
  await expectLines(instruments, ["LR-1 – LR-4-B"]);
});

test("a price drops only the zeros past its cents, never a digit, and reads eksik where missing", async ({
  page,
}) => {
  // LR-1's served raw close gets digits past the cents (the fixture's closes are whole cents);
  // LR-X's `d` bar is made not ready as the data-shortage set serves MKT-VOL's, an etf row the
  // table leaves out: its raw close and median dollar volume move to `missing`
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    const universe = (instrument: string) =>
      report.instruments
        .find(
          (row: { instrument_id: string }) => row.instrument_id === instrument,
        )
        .stages.find((cell: { stage: string }) => cell.stage === "universe");
    for (const cell of universe("LR-1").values) {
      if (cell.name === "raw_close") cell.value = "130.12340000";
    }
    const shortage = ["raw_close", "median_dollar_volume_20"];
    const lrx = universe("LR-X");
    lrx.values = lrx.values.filter(
      (cell: { name: string }) => !shortage.includes(cell.name),
    );
    lrx.missing.push(...shortage);
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  await expectLines(region(page, "Stocks"), [
    "LR-1 130.1234 Geçti",
    "LR-2 317.90 Geçti",
    "LR-X eksik Kaldı",
  ]);
  await expectSafeScreen(page, watched);
});

test("a click anywhere on a stock's row opens its detail", async ({ page }) => {
  await page.goto("/#/evening");
  // the price cell, away from the row's link
  await region(page, "Stocks")
    .getByRole("cell", { name: "317.90", exact: true })
    .click();
  await expect(page).toHaveURL(/#\/evening\/4-candidates\/row\/LR-2$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LR-2");
  await expectSafeScreen(page, watched);
});

test("a modified click on a stock's link opens it in a new tab and leaves this one on its page", async ({
  page,
}) => {
  await page.goto("/#/evening?sayfa=1&satir=10");
  const opened = page.context().waitForEvent("page");
  await region(page, "Stocks")
    .getByRole("link", { name: "LR-2", exact: true })
    .click({ modifiers: ["ControlOrMeta"] });
  const tab = await opened;
  await tab.waitForURL(/#\/evening\/4-candidates\/row\/LR-2$/);
  await expect(page).toHaveURL(/#\/evening\?sayfa=1&satir=10$/);
  await expect(region(page, "Stocks")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("a report with no stock row says so in the Stocks table", async ({
  page,
}) => {
  // the newest set's report with its etf rows alone, which the table leaves out
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.instruments = report.instruments.filter(
      (row: { instrument_id: string }) =>
        ["BENCH", "PROXY-T", "MKT-IDX", "MKT-VOL"].includes(row.instrument_id),
    );
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  const stocks = region(page, "Stocks");
  await expectLines(stocks, ["Bu raporda stock yok"]);
  await expect(stocks.getByRole("searchbox")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("turning a Stocks page leaves the stage sankey as it is drawn", async ({
  page,
}) => {
  // A redraw resolves the chart's colours through a probe element it adds to its own box, and
  // a media-query listener added on a page turn is a subscription renewed for nothing: the page
  // counts both while the twelve stocks of the paging test turn from the first page of ten to
  // the second. Under reduced motion the sankey has no intro to draw meanwhile.
  type Counts = { added: number; listeners: number };
  await page.addInitScript(() => {
    const counts = window as unknown as Counts;
    counts.added = 0;
    counts.listeners = 0;
    const add = MediaQueryList.prototype.addEventListener;
    MediaQueryList.prototype.addEventListener = function (
      this: MediaQueryList,
      ...args: Parameters<typeof add>
    ) {
      counts.listeners += 1;
      return add.apply(this, args);
    } as typeof add;
  });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await copyInstruments(page);
  await page.goto("/#/evening?sayfa=1&satir=10");
  const figure = region(page, "Aşamalar").getByRole("figure");
  await expect(figure.locator("svg path").first()).toBeVisible();
  const listeners = await page.evaluate(
    () => (window as unknown as Counts).listeners,
  );
  await figure.evaluate((element) => {
    const counts = window as unknown as Counts;
    new MutationObserver((records) => {
      for (const record of records) counts.added += record.addedNodes.length;
    }).observe(element, { childList: true, subtree: true });
  });
  await region(page, "Stocks")
    .getByRole("link", { name: "Sonraki sayfa" })
    .click();
  await expect(page).toHaveURL(/#\/evening\?sayfa=2&satir=10$/);
  await expectLines(region(page, "Stocks"), ["LR-5-B – LR-X-B"]);
  // two frames, so an effect the page turn set off has run
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  const counts = await page.evaluate(() => {
    const { added, listeners } = window as unknown as Counts;
    return { added, listeners };
  });
  expect([counts.added, counts.listeners - listeners]).toEqual([0, 0]);
});

test("a candidate's detail shows its levels, stages, references and stage 6", async ({
  page,
}) => {
  await page.goto("/#/evening");
  await region(page, "Adaylar").getByRole("link", { name: "LR-1" }).click();
  await expect(page).toHaveURL(/#\/evening\/4-candidates\/row\/LR-1$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LR-1");
  await expectLines(region(page, "Kurulum seviyeleri"), [
    "Sıra 1",
    "Pivot 131.00000000",
    "Geçersizlik sınırı 99.00000000",
    "ε 0.34500000",
    "Kurulum anı 2026-08-13T20:20:00.000000Z",
    "Süre sonu 2026-08-14T20:00:00.000000Z",
    "Kurulum kimliği run-test-candidates:LR-1",
  ]);
  await expectLines(region(page, "Aşama ayrıntıları"), [
    "Sektör Olumsuz Bağlam",
    "Hissenin sektörü seçilen sektörler arasında değil.",
    "Rapor metni: The stock's sector is not among the selected sectors.",
    "Lider Geçti",
    "relative_return_60 0.30000000",
    "ema_50 101.17647059",
    "Taban Olumsuz Bağlam",
    "Taban, kurulumun izin verdiğinden geniş.",
    "base_width_20 0.24615385",
    "Kurulum Geçti",
    "pivot 131.00000000",
  ]);
  await expectLines(region(page, "Kaynaklar"), [
    "Çalıştırma run-test-candidates",
    "Kurulum leader_reclaim v1",
    "Veri seti leader_reclaim 1",
    "Günlük kesim 2026-08-13T20:20:00.000000Z",
    "Altıncı aşama kesimi 2026-08-14T20:05:00.000000Z",
    "bar_file bars/daily/LR-1.raw.csv",
    "bar_file bars/minute/LR-1.2026-08-14.csv",
  ]);
  await expectLines(region(page, "Altıncı aşama"), [
    "Seans 2026-08-14",
    "Durum Pivot geri alındı",
    "Aralıklar beklenen 13 mevcut 13",
    "2026-08-14T13:30:00.000000Z 2026-08-14T14:00:00.000000Z 131.50000000 Pivotun üstünde",
    "2026-08-14T14:00:00.000000Z 2026-08-14T14:30:00.000000Z 130.50000000 Pivot kaybedildi",
    "2026-08-14T14:30:00.000000Z 2026-08-14T15:00:00.000000Z 131.40000000 Pivot geri alındı",
    "Geri alım gözlendi",
    "Olay anı 2026-08-14T15:00:00.000000Z",
    "Kapanış 131.40000000",
    "Sinyale kadar seans dibi 130.20000000",
    "Önceki seans dibi 128.00000000",
    "Sinyale kadar seans VWAP 130.97500000",
    "Kapanış revizyonu LR-1|fixture|1m|2026-08-14T14:59:00.000000Z|raw",
    "Bu olayın veritabanı kaydı raporda yok.",
  ]);
  await expectSafeScreen(page, watched);

  await page.getByRole("link", { name: "Akşam listesine dön" }).click();
  await expect(page).toHaveURL(/#\/evening\/4-candidates$/);
  await expect(region(page, "Adaylar")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("an instrument's detail shows its stages and a stage 6 that expired or never ran", async ({
  page,
}) => {
  await page.goto("/#/evening/4-candidates/row/LR-3");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LR-3");
  await expectLines(region(page, "Altıncı aşama"), [
    "Durum Süresi doldu",
    "Seans, pivot geri alınmadan bitti.",
    "Rapor metni: The session ended without a reclaim.",
  ]);
  await expectSafeScreen(page, watched);

  await page.goto("/#/evening/4-candidates/row/LR-X");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("LR-X");
  await expect(region(page, "Kurulum seviyeleri")).toHaveCount(0);
  await expectLines(region(page, "Aşama ayrıntıları"), [
    "Evren Kaldı",
    "Hissenin kesim anında geçerli ve bilinen bir endeks üyeliği yok.",
  ]);
  await expectLines(region(page, "Altıncı aşama"), [
    "Bu enstrümanın altıncı aşama satırı yok.",
  ]);
  await expectSafeScreen(page, watched);

  await page.goto("/#/evening/4-candidates/row/LR-9");
  await expect(page.getByText("Bu raporda böyle bir satır yok.")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("past evenings list every set newest first and open one", async ({
  page,
}) => {
  await page.goto("/#/history");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  const evenings = page
    .getByRole("list", { name: "Akşamlar" })
    .getByRole("listitem");
  await expect(evenings).toHaveText([
    /^4-candidates/,
    /^3-market-closed/,
    /^2-data-shortage/,
    /^1-refused/,
  ]);
  await expectLines(evenings.nth(0), [
    "İzlenecek seans 2026-08-14",
    "Günlük kesim 2026-08-13T20:20:00.000000Z",
    "İzleme listesinde aday var",
    "Aday sayısı 2",
  ]);
  await expectLines(evenings.nth(1), [
    "Geçerli boş sonuç: aday yok",
    "Aday sayısı 0",
  ]);
  await expectLines(evenings.nth(2), [
    "Günlük kesim 2026-08-13T20:15:59.000000Z",
    "Veri yetersiz: adaylık karara bağlanamadı",
    "Aday sayısı 0",
  ]);
  await expectLines(evenings.nth(3), [
    "Doğrulanamadı",
    "Rapor metni: 1-refused/result.json hashes to",
    REFUSED_RECORD,
  ]);
  await expectSafeScreen(page, watched);

  await evenings.nth(1).getByRole("link", { name: "3-market-closed" }).click();
  await expect(page).toHaveURL(/#\/evening\/3-market-closed$/);
  await expect(region(page, "Sonuç")).toHaveCount(0);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
    "Endeks 600.00 market_index_close > üstünde olmalı 622.57843137 market_index_ema_50",
  ]);
  // the market reason's own report sentence is not shown under its Turkish label
  await expect(
    region(page, "Piyasa kapısı").getByText("The market index", {
      exact: false,
    }),
  ).toHaveCount(0);
  // the gate's verdict reads first, the legs' table after it
  await expect(region(page, "Piyasa kapısı")).toContainText(
    /kapanmıyor\.[\s\S]*Endeks\s+600\.00/,
    { useInnerText: true },
  );
  // the closed gate fails both leaders, so the sankey ends in their "Elenen" node and no flow
  // reaches Kurulum, whose node is left out
  const funnel = region(page, "Aşamalar");
  await expect(funnel.getByRole("figure")).toHaveAccessibleName(
    new RegExp(
      `^${FUNNEL_HEAD}Piyasa kapısı: Ulaştı 2, Elenen 2, Bilinmiyor 0; Kurulum: Ulaştı 0, Elenen 0, Bilinmiyor 0;`,
    ),
  );
  await expectSankey(funnel, [...SANKEY_HEAD, "Elenen 2"]);
  // no candidate, so no candidate section; the chart's card says no stock passed, in the
  // table's Kaldı red (LR-1's Kurulum)
  await expect(region(page, "Adaylar")).toHaveCount(0);
  await expect(page.getByText("aday yok", { exact: false })).toHaveCount(0);
  const none = funnel.getByText("Geçen Hisse Olmadı", { exact: true });
  await expect(none).toBeVisible();
  const kaldi = await region(page, "Stocks")
    .getByRole("row")
    .filter({ has: page.getByRole("link", { name: "LR-1", exact: true }) })
    .locator("[data-slot=badge]")
    .last()
    .evaluate((badge) => getComputedStyle(badge).color);
  await expect(none).toHaveCSS("color", kaldi);
  // the closed gate's verdict is the index leg's sentence, in the same red, once
  await expect(
    region(page, "Piyasa kapısı").getByText(
      "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", kaldi);
  await expect(
    region(page, "Piyasa kapısı").getByText("üstünde kapanmıyor."),
  ).toHaveCount(1);
  // the VIX leg holds although the index closes the gate: its sentence next, in the table's
  // Geçti green
  await expect(region(page, "Piyasa kapısı")).toContainText(
    /kapanmıyor\.\s+Oynaklık endeksi \(VIX\), kurulumun üst sınırının altında kapanıyor\.[\s\S]*Endeks\s+600\.00/,
    { useInnerText: true },
  );
  await expect(
    region(page, "Piyasa kapısı").getByText(
      "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", await badgeColour(page, "Geçti"));
  // centred, and larger than the page's text
  await expect(none).toHaveCSS("text-align", "center");
  expect(
    await none.evaluate(
      (element) =>
        parseFloat(getComputedStyle(element).fontSize) >
        parseFloat(getComputedStyle(document.body).fontSize),
    ),
  ).toBe(true);
  // the gate stops both leaders; their sector and base are context, never a stop
  for (const [leader, close] of [
    ["LR-1", "130.00"],
    ["LR-3", "105.00"],
  ] as const) {
    await expectLines(
      region(page, "Stocks")
        .getByRole("row")
        .filter({ has: page.getByRole("link", { name: leader, exact: true }) }),
      [`${leader} ${close} Geçti Olumsuz Geçti Olumsuz Olumlu Kaldı`],
    );
  }
  await expectSafeScreen(page, watched);
});

test("a data shortage shows its unknown market leg and its unknowns in the funnel", async ({
  page,
}) => {
  await page.goto("/#/evening/2-data-shortage");
  await expect(region(page, "Sonuç")).toHaveCount(0);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
    "Oynaklık endeksinin (VIX) kapanışı bilinmiyor.",
    "Oynaklık eksik volatility_close < altında olmalı 17.00 max_volatility_close",
  ]);
  // the index leg holds, in the table's Geçti green; an unknown VIX leg reads in the table's
  // Bilinmiyor amber, never green or red; the gate's bars_missing label is not shown
  const gate = region(page, "Piyasa kapısı");
  await expect(gate.getByText("Bu aşamanın ihtiyaç duyduğu")).toHaveCount(0);
  await expect(
    gate.getByText(
      "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", await badgeColour(page, "Geçti"));
  await expect(
    gate.getByText("Oynaklık endeksinin (VIX) kapanışı bilinmiyor.", {
      exact: true,
    }),
  ).toHaveCSS("color", await badgeColour(page, "Bilinmiyor"));
  // an unknown gate stops both leaders apart from a fail
  const funnel = region(page, "Aşamalar");
  await expect(funnel.getByRole("figure")).toHaveAccessibleName(
    new RegExp(
      `^${FUNNEL_HEAD}Piyasa kapısı: Ulaştı 2, Elenen 0, Bilinmiyor 2; Kurulum: Ulaştı 0, Elenen 0, Bilinmiyor 0;`,
    ),
  );
  await expect(
    funnel.getByText("Geçen Hisse Olmadı", { exact: true }),
  ).toBeVisible();
  await expectSankey(funnel, [...SANKEY_HEAD, "Bilinmiyor 2"]);
  await expect(region(page, "Adaylar")).toHaveCount(0);
  // the unknown gate leaves both leaders' Kurulum Bilinmiyor, the engine's unknown, which the
  // funnel's Bilinmiyor node counts; LR-X's stages it never reached read Ulaşmadı in the same
  // amber. MKT-VOL, whose `d` bar is not ready at this cutoff, is an etf row the table
  // leaves out, its missing close shown in the market gate
  const stocks = region(page, "Stocks");
  await expectLines(stocks, [
    "LR-1 130.00 Geçti Olumsuz Geçti Olumsuz Olumlu Bilinmiyor",
    "LR-3 105.00 Geçti Olumsuz Geçti Olumsuz Olumlu Bilinmiyor",
    "LR-X 150.00 Kaldı Ulaşmadı Ulaşmadı Ulaşmadı Ulaşmadı Ulaşmadı",
  ]);
  await expect(stocks.getByRole("link", { name: "MKT-VOL" })).toHaveCount(0);
  const fill = (instrument: string) =>
    stocks
      .getByRole("row")
      .filter({
        has: page.getByRole("link", { name: instrument, exact: true }),
      })
      .locator("[data-slot=badge]")
      .last()
      .evaluate((badge) => getComputedStyle(badge).backgroundColor);
  expect(await fill("LR-1")).toBe(await fill("LR-X"));
  await expectSafeScreen(page, watched);
});

test("the VIX sentence reads the served verdict, never a comparison", async ({
  page,
}) => {
  // the page compares nothing: the newest set's volatility leg served as "fail", beside its own
  // 15.50 under 17, reads "... altında kapanmıyor." in the table's Kaldı red
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.market.volatility.status = "fail";
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  const gate = region(page, "Piyasa kapısı");
  await expect(
    gate.getByText(
      "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanmıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", await badgeColour(page, "Kaldı"));
  await expect(gate.getByText("altında kapanıyor.")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("a hidden market reason changes nothing on the card: the legs' sentences stand", async ({
  page,
}) => {
  // a report-v5 written before the report served the run's own gate has no market reason on
  // an evening with no leader, since no stage-5 row carries it; the market-closed set served
  // that way still reads the index sentence in Kaldı's red beside the green VIX sentence, each
  // the leg's served verdict, with no "not recorded" label and no report statement
  await page.route("**/api/evenings/3-market-closed", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.market.reason_code = null;
    report.market.reason_text = null;
    report.market.statement =
      "No stage-5 evaluation records a market reason: a passing market records none, and a reason that takes precedence in stage 5 can hide one.";
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening/3-market-closed");
  const gate = region(page, "Piyasa kapısı");
  await expect(gate.getByText("Piyasa nedeni kaydedilmedi")).toHaveCount(0);
  await expect(gate.getByText("Rapor metni")).toHaveCount(0);
  await expect(
    gate.getByText(
      "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", await badgeColour(page, "Kaldı"));
  await expect(
    gate.getByText(
      "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
      { exact: true },
    ),
  ).toHaveCSS("color", await badgeColour(page, "Geçti"));
  await expectSafeScreen(page, watched);
});

test("an evening with no universe member shows the gate the run decided", async ({
  page,
}) => {
  // the report builds its market section from the gate the run's snapshot carries, so an evening where no instrument passes the universe, with no stage-5
  // row, reads like any other: the market-closed set served as such an evening, every row
  // stopped at a failed universe and the funnel passing none, its gate as the report serves it
  await page.route("**/api/evenings/3-market-closed", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    for (const row of report.instruments as {
      stages: { status: string }[];
    }[])
      row.stages = row.stages.slice(0, 1).map((universe) =>
        universe.status === "pass"
          ? {
              ...universe,
              status: "fail",
              reason_code: "universe_price_below_min",
              reason_text:
                "The raw close is below the universe's minimum price.",
            }
          : universe,
      );
    report.funnel.steps = report.funnel.steps.map(
      (step: { step: string; reached: number }) => {
        const first = step.step === "universe";
        return {
          ...step,
          reached: first ? step.reached : 0,
          passed: 0,
          failed: first ? step.reached : 0,
          unknown: 0,
        };
      },
    );
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening/3-market-closed");
  const gate = region(page, "Piyasa kapısı");
  await expectLines(gate, [
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
    "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
    "Endeks 600.00 market_index_close > üstünde olmalı 622.57843137 market_index_ema_50",
    "Oynaklık 15.50 volatility_close < altında olmalı 17.00 max_volatility_close",
  ]);
  for (const text of [
    "Kaydedilmedi",
    "Piyasa nedeni kaydedilmedi",
    "Rapor metni",
  ])
    await expect(gate.getByText(text)).toHaveCount(0);
  await expect(
    region(page, "Aşamalar").getByText("Geçen Hisse Olmadı", { exact: true }),
  ).toBeVisible();
  await expect(region(page, "Adaylar")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("a report-v4 set shows no leg sentence", async ({ page }) => {
  // A report-v4 set has no leg verdicts: the newest set's report in that form, its version, no
  // `status` keys and the passing gate's statement, is the bytes the report-v4 code wrote for it.
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.report_version = "report-v4";
    delete report.market.index.status;
    delete report.market.volatility.status;
    report.market.statement =
      "No stage-5 evaluation records a market reason: a passing market records none, and a reason that takes precedence in stage 5 can hide one.";
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  const gate = region(page, "Piyasa kapısı");
  await expect(
    gate.getByText("Piyasa nedeni kaydedilmedi", { exact: true }),
  ).toBeVisible();
  await expect(gate.getByText("Rapor metni")).toBeVisible();
  await expect(gate.getByText("Oynaklık endeksi")).toHaveCount(0);
  await expect(gate.getByText("üstünde kapanıyor.")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("a report-v3 set keeps the stage list", async ({ page }) => {
  // A report-v3 set has no funnel: the newest set's report in that form, its version and no
  // `funnel` key, is the bytes the report-v3 code wrote for it.
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.report_version = "report-v3";
    delete report.funnel;
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  const stages = region(page, "Aşamalar");
  await expect(stages.getByRole("listitem")).toHaveText([
    /^Evren/,
    /^Sektör/,
    /^Lider/,
    /^Taban/,
    /^Birikim/,
    /^Kurulum(?! &)/,
  ]);
  await expectLines(stages, [
    "Evren Geçti 5 Kaldı 5 Bilinmiyor 0",
    "Sektör Geçti 0 Kaldı 5 Bilinmiyor 0 Bağlam",
    "Lider Geçti 2 Kaldı 3 Bilinmiyor 0",
    "Kurulum Geçti 2 Kaldı 3 Bilinmiyor 0",
  ]);
  // the stage list shares its card with the candidates, as the sankey does
  await expect(
    page
      .locator("[data-slot=card]")
      .filter({ has: stages })
      .getByRole("region", { name: "Adaylar", exact: true }),
  ).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("a refused set shows why, and an unknown evening says so", async ({
  page,
}) => {
  await page.goto("/#/evening/1-refused");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Bu akşamın seti doğrulanamadı",
  );
  await expectLines(page.locator("main"), [
    "Set 1-refused",
    "Rapor metni: 1-refused/result.json hashes to",
    REFUSED_RECORD,
  ]);
  await expectSafeScreen(page, watched);

  await page.goto("/#/evening/no-such-evening");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Böyle bir akşam yok",
  );
  await expectSafeScreen(page, watched);
});

test("no evening set yet is said plainly, on the list and in the history", async ({
  page,
}) => {
  await page.route("**/api/evenings/newest", (route) =>
    route.fulfill({ json: { id: null } }),
  );
  await page.route("**/api/evenings", (route) =>
    route.fulfill({ json: { evenings: [], more: false } }),
  );
  await page.goto("/#/evening");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Henüz akşam seti yok",
  );
  await expectSafeScreen(page, watched);
  await page.goto("/#/history");
  await expect(page.getByText("Henüz akşam seti yok")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("the newest name that is loading, then fails, recovers on a retry", async ({
  page,
}) => {
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/evenings/newest", async (route) => {
    await held;
    await route.fulfill({ status: 500, json: { id: null } });
  });
  await page.goto("/#/evening");
  await expectLoading(page, "Akşamlar yükleniyor");
  await expectSafeScreen(page, watched);
  release();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar alınamadı",
  );
  await expectSafeScreen(page, watched);

  await page.unroute("**/api/evenings/newest");
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(region(page, "Adaylar")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("the listing is asked once: back from a public page, a failed one stays failed until its retry", async ({
  page,
}) => {
  await page.route("**/api/evenings", (route) =>
    route.fulfill({ status: 500, json: { evenings: [] } }),
  );
  await page.goto("/#/history");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar alınamadı",
  );
  const asked = (await apiRequests(page, watched)).length;
  await page.evaluate(() => {
    location.hash = "#/login";
  });
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("Sign in");

  // the API answers again, yet coming back asks it nothing: the failure stays, with its retry
  await page.unroute("**/api/evenings");
  await page.evaluate(() => {
    location.hash = "#/history";
  });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar alınamadı",
  );
  expect(await apiRequests(page, watched)).toHaveLength(asked);
  await expectSafeScreen(page, watched);
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  await expectSafeScreen(page, watched);
});

// The fixture's four sets as two pages: the first answer cut to two with `more`; the API itself
// answers the page below them, once its failure is unrouted.
test("History opens older evenings page by page, each page with its own loading and failed states", async ({
  page,
}) => {
  const past = (name: string) => page.getByRole("link", { name, exact: true });
  await page.route("**/api/evenings", async (route) => {
    const response = await route.fetch();
    const listing = await response.json();
    await route.fulfill({
      response,
      json: { evenings: listing.evenings.slice(0, 2), more: true },
    });
  });
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  const older = /\/api\/evenings\?before=3-market-closed$/;
  await page.route(older, async (route) => {
    await held;
    await route.fulfill({ status: 500, json: { evenings: [], more: false } });
  });
  await page.goto("/#/history");
  await expect(past("3-market-closed")).toBeVisible();
  await expect(past("2-data-shortage")).toHaveCount(0);
  await expectSafeScreen(page, watched);

  const more = page.getByRole("button", { name: "Daha eski akşamlar" });
  await more.click();
  await expect(
    page.getByRole("status").filter({ hasText: "Akşamlar yükleniyor" }),
  ).toBeVisible();
  await expect(past("4-candidates")).toBeVisible();
  await expectSafeScreen(page, watched);
  release();
  await expect(
    page.getByRole("heading", { name: "Akşamlar alınamadı" }),
  ).toBeVisible();
  await expect(past("3-market-closed")).toBeVisible();
  await expectSafeScreen(page, watched);

  await page.unroute(older);
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(past("1-refused")).toBeVisible();
  await expect(past("4-candidates")).toBeVisible();
  await expect(more).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

function askedOf(page: Page, pathname: string) {
  return async () =>
    (await apiRequests(page, watched)).filter(
      (url) => new URL(url).pathname === pathname && new URL(url).search === "",
    ).length;
}

test("the newest name is asked again at a new view or a return to the tab, once five minutes have passed", async ({
  page,
}) => {
  await page.clock.install();
  await markLoading(page);
  const asked = askedOf(page, "/api/evenings/newest");
  const goTo = (hash: string) =>
    page.evaluate((to) => {
      location.hash = to;
    }, hash);
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  let count = await asked();

  // before five minutes, neither asks; were one to, the exact counts below would miss
  await page.clock.fastForward("04:59");
  await goTo("#/history");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  await returnToTab(page);

  // a new view asks once and starts the five minutes again
  await page.clock.fastForward("00:02");
  await goTo("#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  count += 1;
  await expect.poll(asked).toBe(count);
  await returnToTab(page);

  // a table page's turn is no new view, and a hidden tab does not ask; each is counted here, or
  // its ask would stand in for the return's own below
  await page.clock.fastForward("05:01");
  await goTo("#/evening?sayfa=1&satir=20");
  await expect(region(page, "Adaylar")).toBeVisible();
  await page.waitForTimeout(300);
  expect(await asked()).toBe(count);
  await page.evaluate(() => {
    Object.defineProperty(document, "visibilityState", {
      value: "hidden",
      configurable: true,
    });
    document.dispatchEvent(new Event("visibilitychange"));
    Reflect.deleteProperty(document, "visibilityState");
  });
  await page.waitForTimeout(300);
  expect(await asked()).toBe(count);

  // the return does, behind the page: no loading state
  await page.evaluate(() =>
    document.documentElement.removeAttribute("data-saw-loading"),
  );
  await returnToTab(page);
  count += 1;
  await expect.poll(asked).toBe(count);
  await expect(region(page, "Adaylar")).toBeVisible();
  expect(await sawLoading(page)).toBeNull();
  await expectSafeScreen(page, watched);
});

test("an open tab moves to a new evening by itself, its session with it, and a failed check leaves the page as it is", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/#/evening");
  await expect(
    page.getByText("AKŞAM · 2026-08-13", { exact: true }),
  ).toBeVisible();

  await page.route("**/api/evenings/newest", (route) =>
    route.fulfill({ status: 500, json: { id: null } }),
  );
  const failed = page.waitForResponse("**/api/evenings/newest");
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await failed;
  await expect(
    page.getByText("AKŞAM · 2026-08-13", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Akşamlar alınamadı" }),
  ).toHaveCount(0);

  await page.unroute("**/api/evenings/newest");
  await page.route("**/api/evenings/newest", (route) =>
    route.fulfill({ json: { id: "3-market-closed" } }),
  );
  await page.route("**/api/evenings/3-market-closed", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      headers: { ...response.headers(), "x-session-date": "2026-08-14" },
    });
  });
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await expect(
    page.getByText("AKŞAM · 2026-08-14", { exact: true }),
  ).toBeVisible();
  expect(new URL(page.url()).hash).toBe("#/evening");
  await expectSafeScreen(page, watched);
});

test("a tab opened in the background asks at its first return, five minutes on", async ({
  page,
}) => {
  await page.clock.install();
  await page.addInitScript(() => {
    Object.defineProperty(document, "visibilityState", {
      value: "hidden",
      configurable: true,
    });
  });
  const asked = askedOf(page, "/api/evenings/newest");
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  const count = await asked();
  await page.evaluate(() => {
    Reflect.deleteProperty(document, "visibilityState");
  });
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await expect.poll(asked).toBe(count + 1);
});

// The API's listing with a set named 5-new at its head, which a new name then points at.
async function newEvening(page: Page) {
  await page.route("**/api/evenings/newest", (route) =>
    route.fulfill({ json: { id: "5-new" } }),
  );
  await page.route("**/api/evenings/5-new", (route) =>
    route.fulfill({ status: 404, json: { detail: "no evening of that name" } }),
  );
}

test("a new evening asks a loaded History again, and again at the next check when that failed", async ({
  page,
}) => {
  await page.clock.install();
  const listed = askedOf(page, "/api/evenings");
  const past = (name: string) => page.getByRole("link", { name, exact: true });
  await page.goto("/#/history");
  await expect(past("4-candidates")).toBeVisible();
  const count = await listed();
  await newEvening(page);
  let failing = true;
  await page.route("**/api/evenings", async (route) => {
    if (failing) {
      await route.fulfill({ status: 500, json: { evenings: [], more: false } });
      return;
    }
    const response = await route.fetch();
    const listing = await response.json();
    await route.fulfill({
      response,
      json: {
        evenings: [
          { ...listing.evenings[0], id: "5-new" },
          ...listing.evenings,
        ],
        more: false,
      },
    });
  });
  const failed = page.waitForResponse("**/api/evenings");
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await failed;
  await expect.poll(listed).toBe(count + 1);
  await expect(past("4-candidates")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Akşamlar alınamadı" }),
  ).toHaveCount(0);

  failing = false;
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await expect(past("5-new")).toBeVisible();
  await expect.poll(listed).toBe(count + 2);

  // its head is the newest now, so the next check leaves it alone
  const checked = page.waitForResponse("**/api/evenings/newest");
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await checked;
  await page.waitForTimeout(300);
  expect(await listed()).toBe(count + 2);
  await expectSafeScreen(page, watched);
});

test("a listing newer than the kept name is asked once, not read again", async ({
  page,
}) => {
  const listed = askedOf(page, "/api/evenings");
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  await page.route("**/api/evenings", async (route) => {
    const response = await route.fetch();
    const listing = await response.json();
    await route.fulfill({
      response,
      json: {
        evenings: [
          { ...listing.evenings[0], id: "5-new" },
          ...listing.evenings,
        ],
        more: false,
      },
    });
  });
  await page.evaluate(() => {
    location.hash = "#/history";
  });
  await expect(page.getByRole("link", { name: "5-new" })).toBeVisible();
  await page.waitForTimeout(300);
  expect(await listed()).toBe(1);
});

test("a new evening asks an open older page afresh, through its own states", async ({
  page,
}) => {
  await page.clock.install();
  const past = (name: string) => page.getByRole("link", { name, exact: true });
  let moved = false;
  await page.route("**/api/evenings", async (route) => {
    const response = await route.fetch();
    const listing = await response.json();
    const [newest, second] = listing.evenings;
    await route.fulfill({
      response,
      json: {
        evenings: moved
          ? [{ ...newest, id: "5-new" }, newest]
          : [newest, second],
        more: true,
      },
    });
  });
  await page.route(/\/api\/evenings\?before=4-candidates$/, (route) =>
    route.fulfill({ status: 500, json: { evenings: [], more: false } }),
  );
  await page.goto("/#/history");
  await page.getByRole("button", { name: "Daha eski akşamlar" }).click();
  await expect(past("2-data-shortage")).toBeVisible();

  moved = true;
  await newEvening(page);
  await page.clock.fastForward("05:01");
  await returnToTab(page);
  await expect(past("5-new")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Akşamlar alınamadı" }),
  ).toBeVisible();
  await expect(past("2-data-shortage")).toHaveCount(0);
  await expectSafeScreen(page, watched);
});

test("a report that is loading, then not a report, is a failure and recovers", async ({
  page,
}) => {
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/evenings/4-candidates", async (route) => {
    await held;
    await route.fulfill({ json: { report_version: "report-v3" } });
  });
  await page.goto("/#/evening");
  await expectLoading(page, "Rapor yükleniyor");
  await expectSafeScreen(page, watched);
  release();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Rapor alınamadı",
  );
  await expectSafeScreen(page, watched);

  await page.unroute("**/api/evenings/4-candidates");
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(region(page, "Adaylar")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("a served report is asked once: a row of it and the way back open it with no loading state", async ({
  page,
}) => {
  const reportAsked = async () =>
    (await apiRequests(page, watched)).filter(
      (url) => new URL(url).pathname === "/api/evenings/4-candidates",
    ).length;
  await markLoading(page);
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  expect(await reportAsked()).toBe(1);
  // the first load showed one, as it must
  expect(await sawLoading(page)).toBe("");
  await page.evaluate(() =>
    document.documentElement.removeAttribute("data-saw-loading"),
  );

  await region(page, "Adaylar").getByRole("link", { name: "LR-1" }).click();
  await expect(region(page, "Altıncı aşama")).toBeVisible();
  await page.goBack();
  await expect(region(page, "Adaylar")).toBeVisible();
  expect(await reportAsked()).toBe(1);
  expect(await sawLoading(page)).toBeNull();
  await expectSafeScreen(page, watched);
});

test("only a served report is kept: a set refused before is asked again at a return", async ({
  page,
}) => {
  await page.route("**/api/evenings/3-market-closed", (route) =>
    route.fulfill({ status: 409, json: { detail: "the set is incomplete" } }),
  );
  await page.goto("/#/evening/3-market-closed");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Bu akşamın seti doğrulanamadı",
  );
  await page.unroute("**/api/evenings/3-market-closed");
  await page.evaluate(() => {
    location.hash = "#/history";
  });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Geçmiş kapanışlar",
  );
  await page.evaluate(() => {
    location.hash = "#/evening/3-market-closed";
  });
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("a stored event and an unknown watched session show as the report holds them", async ({
  page,
}) => {
  // `swing demo` writes the event the database stored and a null session when the session
  // list ends at the cutoff; the synthetic sets hold neither, so the served report gets both
  // here, with hand values.
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.stage_6.session_date = null;
    report.stage_6.rows[0].events[0].stored = {
      signal_event_id: 41,
      recorded_by_run: "run-earlier-evening",
      recorded_here: false,
      triggering_bar_revision_id: 812,
      observed_bar_revision_id: 813,
      event_time: "2026-08-14T15:00:00.000000Z",
      trigger_moved: false,
    };
    await route.fulfill({ response, json: report });
  });
  await page.goto("/#/evening");
  await expect(region(page, "Adaylar")).toBeVisible();
  await expectSafeScreen(page, watched);

  await region(page, "Adaylar").getByRole("link", { name: "LR-1" }).click();
  await expectLines(region(page, "Altıncı aşama"), [
    "Seans bilinmiyor",
    "Kayıtlı olay kimliği 41",
    "Kaydeden çalıştırma run-earlier-evening",
    "Bu çalıştırmada kaydedildi hayır",
    "Tetikleyen çubuk revizyonu 812",
    "Gözlenen çubuk revizyonu 813",
    "Kayıtlı olay anı 2026-08-14T15:00:00.000000Z",
    "Tetik çubuğu değişti hayır",
  ]);
  await expectSafeScreen(page, watched);
});

// The menu (`src/menu.tsx`): a toggle at the top of the page pulls the page down on its sheet
// to show a panel of links, which a link closes at once.
function menuParts(page: Page) {
  const toggle = page.getByRole("button", { name: "Toggle navigation" });
  return {
    toggle,
    menu: page.getByRole("navigation", { name: "Bölümler" }),
    // the sheet holding the page, two levels above its main
    sheet: page.locator("main").locator("xpath=../.."),
    // the height of the panel the toggle controls, a strip half a root em high while closed;
    // read in one step, as a new view remounts the panel under a new id
    strip: () =>
      toggle.evaluate(
        (button) =>
          document
            .getElementById(button.getAttribute("aria-controls") ?? "")
            ?.getBoundingClientRect().height,
      ),
    // The frames, over the second from `act` on, in which the panel stands between the heights
    // it starts and ends with, counted in the page: a layout animation draws dozens (measured:
    // about 0.6 s), a change at once none, however slow the machine.
    midFrames: async (act: () => Promise<void>) => {
      const id = (await toggle.getAttribute("aria-controls")) ?? "";
      const [frames] = await Promise.all([
        page.evaluate(
          (id) =>
            new Promise<number>((resolve) => {
              const panel = document.getElementById(id);
              const heights: number[] = [];
              const start = performance.now();
              const tick = () => {
                heights.push(panel?.getBoundingClientRect().height ?? NaN);
                if (performance.now() - start < 1000)
                  return requestAnimationFrame(tick);
                const [low = NaN, high = NaN] = [
                  heights[0] ?? NaN,
                  heights.at(-1) ?? NaN,
                ].sort((a, b) => a - b);
                resolve(
                  heights.filter((h) => h > low + 1 && h < high - 1).length,
                );
              };
              requestAnimationFrame(tick);
            }),
          id,
        ),
        act(),
      ]);
      return frames;
    },
  };
}

// Whether the sheet is in a layout animation: motion moves it by a transform, `none` at rest.
function moving(sheet: Locator) {
  return () =>
    sheet.evaluate((element) => getComputedStyle(element).transform !== "none");
}

// Opens the menu by its toggle and waits until the sheet has come to rest.
async function openMenu(page: Page) {
  const { toggle, sheet, strip } = menuParts(page);
  const closed = (await strip()) ?? NaN;
  await toggle.click();
  await expect.poll(strip).toBeGreaterThan(closed + 200);
  await expect.poll(moving(sheet)).toBe(false);
}

test("the menu pulls the page down to show its links and folds back, the focus following its toggle", async ({
  page,
}) => {
  const { toggle, menu, sheet, strip, midFrames } = menuParts(page);
  await page.goto("/#/evening");
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  // closed: one toggle, no links, the page on a sheet with round top corners below the strip
  await expect(sheet).toHaveCSS("border-top-left-radius", "40px");
  // the sheet has no colour of its own, so the page's Aurora is its ground
  await expect(page.locator('[class*="animate-aurora"]')).toHaveCount(1);
  await expect(sheet).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  // the glass footer that ends every view
  await expect(page.locator("main + footer")).toHaveCSS(
    "backdrop-filter",
    /blur/,
  );
  await expect(toggle).toHaveCount(1);
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(menu).toHaveCount(0);
  const closed = await strip();
  expect(closed).toBeLessThanOrEqual(9);
  const closedTop = (await sheet.boundingBox())?.y ?? NaN;

  // a click pulls the sheet down in a layout animation; the panel's toggle takes the focus
  await toggle.click();
  await expect.poll(moving(sheet), { intervals: [20] }).toBe(true);
  await expect.poll(moving(sheet)).toBe(false);
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect(toggle).toBeFocused();
  // on the newest evening its Dashboard link reads Home
  await expect(menu.getByRole("link")).toHaveText([
    "About",
    "Terms",
    "Home",
    "Login",
  ]);
  expect((await sheet.boundingBox())?.y).toBeGreaterThan(closedTop + 200);
  const open = await strip();
  await expectSafeScreen(page, watched);
  // the hidden header holds no stop: Tab goes from the panel's toggle to its first link
  await page.keyboard.press("Tab");
  await expect(menu.getByRole("link", { name: "About" })).toBeFocused();

  // the panel's toggle folds it back up and returns the focus
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(toggle).toBeFocused();
  await expect(menu).toHaveCount(0);
  await expect.poll(moving(sheet)).toBe(false);
  expect((await sheet.boundingBox())?.y).toBe(closedTop);
  // the closed panel holds no stop either: Tab goes on into the page
  await page.keyboard.press("Tab");
  await expect(page.locator("main :focus")).toHaveCount(1);
  await expectSafeScreen(page, watched);

  // back from the page to the toggle, which opens the menu from the keyboard too
  await page.keyboard.press("Shift+Tab");
  await expect(toggle).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect.poll(strip).toBe(open);

  // under reduced motion, which motion reads as a view opens, the panel opens and closes at
  // once
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  expect(await midFrames(() => toggle.click())).toBe(0);
  await expect.poll(strip).toBe(open);
  await expect(toggle).toBeFocused();
  expect(await midFrames(() => page.keyboard.press("Enter"))).toBe(0);
  await expect.poll(strip).toBe(closed);
});

test("Terms and Login in the menu open their pages above the footer, Dashboard the newest evening, the menu closing at once", async ({
  page,
}) => {
  const { toggle, menu, strip } = menuParts(page);
  const links = menu.getByRole("link");
  await page.goto("/#/evening");
  await expect(region(page, "Piyasa kapısı")).toBeVisible();
  const closed = await strip();
  await openMenu(page);
  await menu.getByRole("link", { name: "Terms" }).click();
  await expect(page).toHaveURL(/#\/terms$/);
  await expect.poll(strip).toBe(closed);
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Terms");
  // it fills the window, as the hero does, the glass footer a scroll down
  const footer = page.locator("footer");
  await expect(footer).toHaveCSS("backdrop-filter", /blur/);
  expect((await footer.boundingBox())!.y).toBeGreaterThanOrEqual(
    page.viewportSize()!.height,
  );
  await expectSafeScreen(page, watched);

  // on Terms its link reads Home
  await openMenu(page);
  await expect(links).toHaveText(["About", "Home", "Dashboard", "Login"]);
  await menu.getByRole("link", { name: "Login" }).click();
  await expect(page).toHaveURL(/#\/login$/);
  await expect.poll(strip).toBe(closed);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Your setups, every close.",
  );
  await expect(toggle).toHaveAttribute("aria-expanded", "false");

  // Dashboard opens the newest evening
  await openMenu(page);
  await expect(links).toHaveText(["About", "Terms", "Dashboard", "Home"]);
  await menu.getByRole("link", { name: "Dashboard" }).click();
  await expect(page).toHaveURL(/#\/evening$/);
  await expect.poll(strip).toBe(closed);
  await expect(region(page, "Piyasa kapısı")).toBeVisible();

  // Home leads to the landing hero
  await openMenu(page);
  await menu.getByRole("link", { name: "Home" }).click();
  await expect(page).toHaveURL(/#\/$/);
  await expect(page.getByRole("main")).toHaveAttribute("lang", "en");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
});
