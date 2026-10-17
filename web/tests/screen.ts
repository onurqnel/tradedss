import { expect, type Page } from "@playwright/test";

// What a test's page has done so far: every request and WebSocket it opened, the document
// included, and the body of every evening response it received, real or routed. The bodies
// are the served data the screen may show.
export type Watched = { requested: string[]; bodies: Promise<string>[] };

export function watch(page: Page): Watched {
  const watched: Watched = { requested: [], bodies: [] };
  page.on("request", (request) => watched.requested.push(request.url()));
  page.on("websocket", (socket) => watched.requested.push(socket.url()));
  page.on("response", (response) => {
    if (new URL(response.url()).pathname.startsWith("/api/evenings")) {
      watched.bodies.push(response.text().catch(() => ""));
    }
  });
  return watched;
}

// A word without the punctuation around it, as on screen.
function trim(word: string) {
  return word.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
}

// The served data as words: each word of every text value and every number, keys left out.
// A body that is not JSON (an aborted request) holds none.
function servedWords(bodies: string[]) {
  const words = new Set<string>();
  const visit = (value: unknown): void => {
    if (typeof value === "string") {
      for (const word of value.split(/\s+/)) words.add(trim(word));
    } else if (typeof value === "number") {
      words.add(String(value));
    } else if (Array.isArray(value)) {
      value.forEach(visit);
    } else if (value !== null && typeof value === "object") {
      Object.values(value).forEach(visit);
    }
  };
  for (const body of bodies) {
    try {
      visit(JSON.parse(body));
    } catch {
      continue;
    }
  }
  return words;
}

// Every state: no horizontal overflow, and no element whose content is wider than its box
// (a card clips what overflows it, so a cut-off hash would not widen the page); every
// request so far went to the loopback host, so an external font, stylesheet, image or script
// fails the state it appears in; and every word on screen that holds a digit is a whole word
// or number of the served data, so the page shows no price, count or time of its own (the
// scaffold's no-digit assertion, replaced with real results).
export async function expectSafeScreen(page: Page, watched: Watched) {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  const cut = await page.locator("#root").evaluate((root) =>
    [...root.querySelectorAll("*")]
      // an SVG element has no CSS box of its own (the funnel's sankey, #54)
      .filter((element) => !(element instanceof SVGElement))
      .filter((element) => element.scrollWidth > element.clientWidth + 1)
      .map((element) => element.outerHTML.slice(0, 120)),
  );
  expect(cut).toEqual([]);
  expect(
    watched.requested.filter((url) => new URL(url).hostname !== "127.0.0.1"),
  ).toEqual([]);
  const served = servedWords(await Promise.all(watched.bodies));
  const words = (await page.locator("#root").innerText())
    .split(/\s+/)
    .map(trim)
    .filter((word) => /\d/.test(word));
  expect(words.filter((word) => !served.has(word))).toEqual([]);
}
