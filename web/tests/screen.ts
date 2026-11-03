import { expect, type Page } from "@playwright/test";

// How far in from either side of a page `width` px wide the vertical guide lines stand
// (`--gutter`, `src/styles.css`): 16 px on a phone, under 640 px, and a fifth of the width from
// there up.
export const gutter = (width: number) => (width < 640 ? 16 : width / 5);

// What a test's page has done so far: every request and WebSocket it opened, the document
// included, and the body of every evening response it received, real or routed, with its session
// header and the name of the set it answers for. Those are the served data the screen may show.
export type Watched = { requested: string[]; bodies: Promise<string>[] };

export function watch(page: Page): Watched {
  const watched: Watched = { requested: [], bodies: [] };
  page.on("request", (request) => watched.requested.push(request.url()));
  page.on("websocket", (socket) => watched.requested.push(socket.url()));
  page.on("response", (response) => {
    const { pathname } = new URL(response.url());
    if (pathname.startsWith("/api/evenings")) {
      watched.bodies.push(response.text().catch(() => ""));
      watched.bodies.push(
        Promise.resolve(
          JSON.stringify(decodeURIComponent(pathname.split("/").at(-1)!)),
        ),
      );
      const session = response.headers()["x-session-date"];
      if (session)
        watched.bodies.push(Promise.resolve(JSON.stringify(session)));
    }
  });
  return watched;
}

// The page's requests to the API once it has settled, so one made at mount counts too.
export async function apiRequests(page: Page, watched: Watched) {
  await page.waitForLoadState("networkidle");
  return watched.requested.filter((url) =>
    new URL(url).pathname.startsWith("/api"),
  );
}

// What a return to the tab tells the page; a headless tab is always visible.
export function returnToTab(page: Page) {
  return page.evaluate(() => {
    document.dispatchEvent(new Event("visibilitychange"));
  });
}

// Marks the document once a loading state enters the page: one may last a single frame, too short
// for an assertion on the screen.
export async function markLoading(page: Page) {
  await page.addInitScript(() => {
    new MutationObserver((changes) => {
      for (const change of changes)
        for (const node of change.addedNodes)
          if (/yükleniyor|Loading your evenings/.test(node.textContent ?? ""))
            document.documentElement.setAttribute("data-saw-loading", "");
    }).observe(document, { childList: true, subtree: true });
  });
}

export function sawLoading(page: Page) {
  return page.locator("html").getAttribute("data-saw-loading");
}

// A word without the punctuation around it, as on screen.
function trim(word: string) {
  return word.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
}

// The served data as words: each word of every text value and every number, keys left out,
// and each word with the zeros past its cents dropped, as the price column and the market
// gate show it ("130.00000000" as "130.00"). A body that is not JSON (an aborted request)
// holds none.
function servedWords(bodies: string[]) {
  const words = new Set<string>();
  const visit = (value: unknown): void => {
    if (typeof value === "string") {
      for (const word of value.split(/\s+/)) {
        words.add(trim(word));
        words.add(trim(word).replace(/(\.\d\d\d*?)0+$/, "$1"));
      }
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
// (a card clips what overflows it, so a cut-off hash would not widen the page), a box that
// scrolls sideways excepted, since what it holds is reached by scrolling; every request so far
// went to the loopback host, so an external font, stylesheet, image or script fails the state
// it appears in; and every word on screen that holds a digit is a whole word or number of the
// served data, so the page shows no price, count or time of its own.
export async function expectSafeScreen(page: Page, watched: Watched) {
  const overflow = await page.evaluate(
    () =>
      document.documentElement.scrollWidth -
      document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  const cut = await page.locator("#root").evaluate((root) =>
    [...root.querySelectorAll("*")]
      // an SVG element has no CSS box of its own (the funnel's sankey)
      .filter((element) => !(element instanceof SVGElement))
      // text for screen readers only, clipped to nothing on purpose (the chat's answers)
      .filter((element) => !element.classList.contains("sr-only"))
      // a text field scrolls its own value: a long address or password is not cut
      .filter((element) => !(element instanceof HTMLInputElement))
      .filter(
        (element) =>
          element.scrollWidth > element.clientWidth + 1 &&
          !["auto", "scroll"].includes(getComputedStyle(element).overflowX),
      )
      .map((element) => element.outerHTML.slice(0, 120)),
  );
  expect(cut).toEqual([]);
  expect(
    watched.requested.filter((url) => new URL(url).hostname !== "127.0.0.1"),
  ).toEqual([]);
  const served = servedWords(await Promise.all(watched.bodies));
  const digitWords = (text: string) =>
    text
      .split(/\s+/)
      .map(trim)
      .filter((word) => /\d/.test(word));
  // The page's text and its fixed texts with digits in one read, so a view that changes
  // between two reads cannot split them: the size the page-size select shows and the evening
  // pipeline's rules text (`src/rules.tsx`, held to its setup's definition hash). Each of their
  // words is excused once, so the same number anywhere else still fails.
  const [text, fixed] = await page
    .locator("#root")
    .evaluate((root: HTMLElement): [string, string] => [
      root.innerText,
      [...root.querySelectorAll<HTMLElement>("[data-page-size], [data-rules]")]
        .map((element) => element.innerText)
        .join("\n"),
    ]);
  const words = digitWords(text);
  for (const word of digitWords(fixed)) {
    const at = words.indexOf(word);
    if (at >= 0) words.splice(at, 1);
  }
  expect(words.filter((word) => !served.has(word))).toEqual([]);
}
