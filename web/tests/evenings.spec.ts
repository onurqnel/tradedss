import { expect, test, type Locator, type Page } from "@playwright/test";

import { expectSafeScreen, watch, type Watched } from "./screen";

// The four sets `scripts/make_evening_test_sets.py` writes from `fixtures/leader_reclaim`
// before Playwright starts the API. Every expected value is the README's hand table: the
// watchlist, the market legs, the stage counts, LR-1's event and LR-3's expiry; for the
// market-closed set, MKT-IDX's 600 against its EMA50 (2 * 600 + 49 * 623.50) / 51 =
// 622.57843137; LR-1's raw inputs are the manifest's file names, its event's closing revision
// the key of design 02's bar identity for the interval's last minute. Report sentences are
// the templates of `src/swing/reporting/`.

const REFUSED_RECORD =
  "the record names 7a16b6327307dde2fe35e22479675301835907749b041a875a63a727cfe40c3b";

let watched: Watched;
test.beforeEach(({ page }) => {
  watched = watch(page);
});

function region(page: Page, name: string) {
  return page.getByRole("region", { name, exact: true });
}

async function expectLines(locator: Locator, lines: string[]) {
  for (const line of lines) {
    await expect(locator).toContainText(line, { useInnerText: true });
  }
}

// The funnel's sankey (#54) is drawn in SVG; on the desktop project its node labels read each
// node with its served count, and a phone draws it without labels.
async function expectSankey(stages: Locator, labels: string[]) {
  await expect(stages.locator("svg path").first()).toBeVisible();
  await expect(stages.locator("svg text")).toHaveText(
    test.info().project.name === "desktop" ? labels : [],
  );
}

test("the newest evening shows its outcome, market gate, stages, candidates and instruments", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşam listesi",
  );
  await expectLines(region(page, "Akşam bilgisi"), [
    "Set 4-candidates",
    "İzlenecek seans 2026-08-14",
    "Günlük kesim 2026-08-13T20:20:00.000000Z",
    "Altıncı aşama kesimi 2026-08-14T20:05:00.000000Z",
    "Çalıştırma run-test-candidates",
    "Veri seti leader_reclaim 1",
    "Kurulum leader_reclaim v1",
  ]);
  await expectLines(region(page, "Sonuç"), [
    "İzleme listesinde aday var",
    "Rapor metni: 2 candidate(s) on the watchlist at the daily cutoff 2026-08-13T20:20:00.000000Z.",
  ]);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Endeks Değer market_index_close 649.00000000 Koşul kesinlikle üstünde olmalı Referans market_index_ema_50 624.50000000",
    "Oynaklık Değer volatility_close 15.50000000 Koşul kesinlikle altında olmalı Referans max_volatility_close 17.00000000",
    "Piyasa nedeni kaydedilmedi",
    "Rapor metni: No stage-5 evaluation records a market reason",
  ]);
  // report-v4's gate funnel (#54): every instrument reaches Evren, LR-1 to LR-5 Lider, the two
  // leaders the open market gate and Kurulum; the context stages are named, never steps
  const stages = region(page, "Aşamalar");
  await expect(stages.getByRole("listitem")).toHaveText([
    /^Evren/,
    /^Lider/,
    /^Piyasa kapısı/,
    /^Kurulum/,
  ]);
  await expectLines(stages, [
    "Evren Ulaştı 10 · Kaldı 5 · Bilinmiyor 0",
    "Lider Ulaştı 5 · Kaldı 3 · Bilinmiyor 0",
    "Piyasa kapısı Ulaştı 2 · Kaldı 0 · Bilinmiyor 0",
    "Kurulum Ulaştı 2 · Kaldı 0 · Bilinmiyor 0",
    "Bağlam (eleme yapmaz) Sektör Taban Birikim",
  ]);
  await expectSankey(stages, [
    "Evren 10",
    "Lider 5",
    "Kaldı 5",
    "Piyasa kapısı 2",
    "Kaldı 3",
    "Kurulum 2",
    "Geçti 2",
  ]);
  const candidates = region(page, "Adaylar");
  await expect(candidates.getByRole("listitem")).toHaveCount(2);
  await expectLines(candidates, [
    "LR-1 Sıra 1 Sektör T Pivot 131.00000000 Geçersizlik sınırı 99.00000000 ε 0.34500000 Süre sonu 2026-08-14T20:00:00.000000Z",
    "LR-3 Sıra 2 Sektör T Pivot 106.00000000 Geçersizlik sınırı 99.00000000 ε 0.22000000",
  ]);
  const instruments = region(page, "Bütün enstrümanlar");
  await expect(instruments.getByRole("link")).toHaveText([
    "BENCH",
    "LR-1",
    "LR-2",
    "LR-3",
    "LR-4",
    "LR-5",
    "LR-X",
    "MKT-IDX",
    "MKT-VOL",
    "PROXY-T",
  ]);
  await expectLines(instruments, [
    "BENCH Evren: Kaldı",
    "LR-2 Evren: Geçti Sektör: Kaldı (bağlam) Lider: Kaldı",
    "LR-X Evren: Kaldı",
  ]);
  await expectSafeScreen(page, watched);
});

test("a candidate's detail shows its levels, stages, references and stage 6", async ({
  page,
}) => {
  await page.goto("/");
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
    "Sektör Kaldı Bağlam",
    "Hissenin sektörü seçilen sektörler arasında değil.",
    "Rapor metni: The stock's sector is not among the selected sectors.",
    "Lider Geçti",
    "relative_return_60 0.30000000",
    "ema_50 101.17647059",
    "Taban Kaldı Bağlam",
    "Taban, kurulumun izin verdiğinden geniş.",
    "base_width_20 0.24615385",
    "Kurulum ve piyasa kapısı Geçti",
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
  await expectLines(region(page, "Akşam bilgisi"), ["Set 4-candidates"]);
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
    "Geçmiş akşamlar",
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
  await expectLines(region(page, "Akşam bilgisi"), ["Set 3-market-closed"]);
  await expectLines(region(page, "Sonuç"), [
    "Geçerli boş sonuç: aday yok",
    "Rapor metni: Valid empty result: at the daily cutoff 2026-08-13T20:20:00.000000Z every instrument's candidacy was decided on the available data and no instrument cleared the funnel.",
  ]);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Endeks Değer market_index_close 600.00000000 Koşul kesinlikle üstünde olmalı Referans market_index_ema_50 622.57843137",
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
    "Rapor metni: The market index does not close above its exponential moving average.",
  ]);
  // the closed gate fails both leaders, so the sankey ends in their "Kaldı" node and no flow
  // reaches Kurulum, whose node is left out
  const funnel = region(page, "Aşamalar");
  await expectLines(funnel, [
    "Piyasa kapısı Ulaştı 2 · Kaldı 2 · Bilinmiyor 0",
    "Kurulum Ulaştı 0 · Kaldı 0 · Bilinmiyor 0",
  ]);
  await expectSankey(funnel, [
    "Evren 10",
    "Lider 5",
    "Kaldı 5",
    "Piyasa kapısı 2",
    "Kaldı 3",
    "Kaldı 2",
  ]);
  await expectLines(region(page, "Adaylar"), [
    "Bu akşam izleme listesinde aday yok.",
  ]);
  // the gate stops both leaders; their sector and base are context, never a stop
  for (const leader of ["LR-1", "LR-3"]) {
    await expectLines(
      region(page, "Bütün enstrümanlar")
        .getByRole("listitem")
        .filter({ has: page.getByRole("link", { name: leader, exact: true }) }),
      [
        `${leader} Evren: Geçti Sektör: Kaldı (bağlam) Lider: Geçti`,
        "Kurulum ve piyasa kapısı: Kaldı",
      ],
    );
  }
  await expectSafeScreen(page, watched);
});

test("a data shortage is its own outcome, with the unknown market leg", async ({
  page,
}) => {
  await page.goto("/#/evening/2-data-shortage");
  await expectLines(region(page, "Sonuç"), [
    "Veri yetersiz: adaylık karara bağlanamadı",
    "Rapor metni: No candidates, and not a valid empty result: at the daily cutoff 2026-08-13T20:15:59.000000Z 2 instrument(s) lack the data to decide their candidacy.",
    "Rapor metni: 2 instrument evaluation(s) are unknown for want of data; an unknown is never counted as a pass or a fail.",
  ]);
  await expectLines(region(page, "Piyasa kapısı"), [
    "Oynaklık Değer Eksik: volatility_close Koşul kesinlikle altında olmalı Referans max_volatility_close 17.00000000",
    "Bu aşamanın ihtiyaç duyduğu kapanmış ve hazır bir çubuk kesim anında eksik.",
  ]);
  // an unknown gate stops both leaders apart from a fail
  const funnel = region(page, "Aşamalar");
  await expectLines(funnel, [
    "Piyasa kapısı Ulaştı 2 · Kaldı 0 · Bilinmiyor 2",
    "Kurulum Ulaştı 0 · Kaldı 0 · Bilinmiyor 0",
  ]);
  await expectSankey(funnel, [
    "Evren 10",
    "Lider 5",
    "Kaldı 5",
    "Piyasa kapısı 2",
    "Kaldı 3",
    "Bilinmiyor 2",
  ]);
  await expectLines(region(page, "Adaylar"), [
    "Bu akşam izleme listesinde aday yok.",
  ]);
  await expectSafeScreen(page, watched);
});

test("a report-v3 set keeps the stage list", async ({ page }) => {
  // Sets written before #54 are report-v3, with no funnel: the newest set's report in that
  // form, its version and no `funnel` key, is the bytes the code wrote for it before #54.
  await page.route("**/api/evenings/4-candidates", async (route) => {
    const response = await route.fetch();
    const report = await response.json();
    report.report_version = "report-v3";
    delete report.funnel;
    await route.fulfill({ response, json: report });
  });
  await page.goto("/");
  const stages = region(page, "Aşamalar");
  await expect(stages.getByRole("listitem")).toHaveText([
    /^Evren/,
    /^Sektör/,
    /^Lider/,
    /^Taban/,
    /^Birikim/,
    /^Kurulum ve piyasa kapısı/,
  ]);
  await expectLines(stages, [
    "Evren Geçti 5 Kaldı 5 Bilinmiyor 0",
    "Sektör Geçti 0 Kaldı 5 Bilinmiyor 0 Bağlam",
    "Lider Geçti 2 Kaldı 3 Bilinmiyor 0",
    "Kurulum ve piyasa kapısı Geçti 2 Kaldı 3 Bilinmiyor 0",
  ]);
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
  await page.route("**/api/evenings", (route) =>
    route.fulfill({ json: { evenings: [] } }),
  );
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Henüz akşam seti yok",
  );
  await expectSafeScreen(page, watched);
  await page.getByRole("link", { name: "Geçmiş akşamlar" }).click();
  await expect(page.getByText("Henüz akşam seti yok")).toBeVisible();
  await expectSafeScreen(page, watched);
});

test("a listing that is loading, then fails, recovers on a retry", async ({
  page,
}) => {
  let release = () => {};
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/evenings", async (route) => {
    await held;
    await route.fulfill({ status: 500, json: { evenings: [] } });
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar yükleniyor",
  );
  await expectSafeScreen(page, watched);
  release();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşamlar alınamadı",
  );
  await expectSafeScreen(page, watched);

  await page.unroute("**/api/evenings");
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşam listesi",
  );
  await expectLines(region(page, "Akşam bilgisi"), ["Set 4-candidates"]);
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
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Rapor yükleniyor",
  );
  await expectSafeScreen(page, watched);
  release();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Rapor alınamadı",
  );
  await expectSafeScreen(page, watched);

  await page.unroute("**/api/evenings/4-candidates");
  await page.getByRole("button", { name: "Yeniden dene" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Akşam listesi",
  );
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
  await page.goto("/");
  await expectLines(region(page, "Akşam bilgisi"), [
    "İzlenecek seans bilinmiyor",
  ]);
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
