import { ChartNoAxesCombined } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";

import { AuroraBackground } from "@/components/ui/aurora-background";
import { cn } from "@/lib/utils";

import { fetchEvenings } from "./api/client";
import type { Evenings } from "./api/schemas";
import { Landing } from "./landing";
import { useLoad, type Load } from "./load";
import { EveningRules } from "./rules";
import {
  EveningView,
  HistoryView,
  Notice,
  RowView,
  WithListing,
} from "./views";

// Hash routes, so the browser's back button works without a router package: `#/` the landing
// hero, `#/evening` the newest evening, `#/evening/<id>`, `#/evening/<id>/row/<instrument>`,
// `#/history`, any other address the landing; an evening's instrument table keeps its page in
// a query (`#/evening?sayfa=2&satir=50`).
type Route =
  | { view: "landing" }
  | { view: "evening"; id: string | null; paging: URLSearchParams }
  | { view: "row"; id: string; instrument: string }
  | { view: "history" };

function parseRoute(hash: string): Route {
  const [path = "", query] = hash.replace(/^#\/?/, "").split("?");
  const paging = new URLSearchParams(query);
  let parts: string[];
  try {
    parts = path.split("/").map(decodeURIComponent);
  } catch {
    return { view: "landing" };
  }
  const [view, id, row, instrument] = parts;
  if (view === "history") return { view: "history" };
  if (view !== "evening") return { view: "landing" };
  if (id && row === "row" && instrument) return { view: "row", id, instrument };
  return { view: "evening", id: id || null, paging };
}

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function useHash() {
  return useSyncExternalStore(subscribe, () => window.location.hash);
}

// Where the section menu folds on the way down, and how far back up it opens again (px).
const FOLD_BELOW = 150;
const OPEN_AFTER = 80;

// The pill and the round button share one surface and swap (no animation under reduced
// motion); the hidden one shrinks, fades and lets the pointer through. Only the round button
// overshoots as it pops in: a pill growing past its box is cut content to `tests/screen.ts`.
const surface =
  "rounded-full glass transition duration-300 motion-reduce:transition-none";
const hidden = "pointer-events-none scale-50 opacity-0";
const sectionLink =
  "rounded-full px-3 py-1.5 sm:px-4 sm:py-2 text-muted-foreground transition-colors hover:text-foreground";

// A link to one section of the newest evening, which scrolls it into view (`views.tsx`); on
// that address already, the hash does not change, so the click scrolls.
function EveningLink({ anchor, label }: { anchor: string; label: string }) {
  const href = `#/evening?bolum=${anchor}`;
  return (
    <a
      className={sectionLink}
      href={href}
      onClick={() => {
        if (window.location.hash === href)
          document.getElementById(anchor)?.scrollIntoView();
      }}
    >
      {label}
    </a>
  );
}

// The section links in a floating pill, after 21st.dev's animated navigation rebuilt in
// Tailwind without an animation package (the owner's choice, 2026-10-17). It folds into a
// round button on the way down and opens on the way up or on a click. The links stay in the
// tab order, and one focused from the keyboard shows the pill in either state.
function SectionMenu() {
  const [open, setOpen] = useState(true);

  useEffect(() => {
    let last = window.scrollY;
    let deepest = last; // where the latest scroll down stopped
    function onScroll() {
      const y = window.scrollY;
      if (y > last) {
        deepest = y;
        if (y > FOLD_BELOW) setOpen(false);
      } else if (deepest - y > OPEN_AFTER) {
        setOpen(true);
      }
      last = y;
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <nav
      aria-label="Bölümler"
      data-state={open ? "open" : "closed"}
      className="group fixed inset-x-0 top-4 z-50 mx-auto w-fit"
    >
      {/* A pointer shortcut only, placed first so Tab from it reaches the links; keyboard
          and screen-reader users reach the links themselves. */}
      <div
        aria-hidden="true"
        onClick={() => setOpen(true)}
        className={cn(
          surface,
          "absolute inset-0 m-auto grid size-14 cursor-pointer place-items-center ease-[cubic-bezier(0.34,1.56,0.64,1)] group-has-focus-visible:pointer-events-none group-has-focus-visible:scale-50 group-has-focus-visible:opacity-0",
          open && hidden,
        )}
      >
        <ChartNoAxesCombined className="size-6 text-primary" />
      </div>
      <div
        className={cn(
          surface,
          "relative flex h-14 items-center gap-1 pr-2 pl-3 text-sm font-medium sm:text-base group-has-focus-visible:pointer-events-auto group-has-focus-visible:scale-100 group-has-focus-visible:opacity-100",
          !open && hidden,
        )}
      >
        {/* the open pill's icon goes home, to the top of the landing hero, even on that
            address already; folded, the round button above only opens the pill */}
        <a
          href="#/"
          aria-label="Home"
          onClick={() => window.scrollTo(0, 0)}
          className="grid size-10 shrink-0 place-items-center rounded-full bg-primary/10 text-primary transition-colors hover:bg-primary/20"
        >
          <ChartNoAxesCombined className="size-5" aria-hidden="true" />
        </a>
        <EveningLink anchor="sonuc" label="Results" />
        <EveningLink anchor="enstrumanlar" label="Stocks" />
        <a className={sectionLink} href="#/history">
          History
        </a>
        <span
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 rounded-[inherit] border-beam motion-reduce:hidden"
        />
      </div>
    </nav>
  );
}

function View({
  route,
  listing,
  retryListing,
}: {
  route: Exclude<Route, { view: "landing" }>;
  listing: Load<Evenings>;
  retryListing: () => void;
}) {
  if (route.view === "history")
    return <HistoryView listing={listing} retry={retryListing} />;
  if (route.view === "row")
    return (
      <RowView
        key={`${route.id}/${route.instrument}`}
        id={route.id}
        instrument={route.instrument}
      />
    );
  if (route.id !== null)
    return <EveningView key={route.id} id={route.id} paging={route.paging} />;
  return (
    <WithListing listing={listing} retry={retryListing}>
      {([newest]) =>
        newest === undefined ? (
          <Notice title="Henüz akşam seti yok">
            <p className="text-muted-foreground">
              Akşam rutini bir set yazdığında burada görünür.
            </p>
          </Notice>
        ) : (
          <EveningView
            key={newest.id}
            id={newest.id}
            paging={route.paging}
            newest
          />
        )
      }
    </WithListing>
  );
}

export function App() {
  const hash = useHash();
  const route = parseRoute(hash);
  const [listing, retryListing] = useLoad(fetchEvenings, "evenings");

  // a new view starts at the top; turning a table page does not, and "", "#" and "#/" are
  // one view, as in `parseRoute`
  const path = hash.replace(/^#\/?/, "").split("?")[0];
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [path]);

  return (
    <div className="min-h-svh">
      <AuroraBackground />
      {/* the landing hero shows no menu (the owner, 2026-10-18) */}
      {route.view !== "landing" && <SectionMenu />}
      {route.view === "landing" ? (
        <Landing />
      ) : (
        <main className="mx-auto flex max-w-6xl flex-col gap-6 px-4 pt-24 pb-8 sm:px-8 sm:pb-10">
          {/* an evening view opens with the evening pipeline, right below the menu */}
          {route.view === "evening" && <EveningRules />}
          <View route={route} listing={listing} retryListing={retryListing} />
        </main>
      )}
    </div>
  );
}
