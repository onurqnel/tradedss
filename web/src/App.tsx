import { useInView } from "motion/react";
import {
  useEffect,
  useEffectEvent,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { AuroraBackground } from "@/components/ui/aurora-background";
import { Button } from "@/components/ui/button";

import {
  fetchEvening,
  fetchEvenings,
  fetchNewest,
  session,
  signOut,
} from "./api/client";
import type { Evenings } from "./api/schemas";
import { Contact } from "./contact";
import { Features } from "./features";
import { About, Landing } from "./landing";
import { useLoad, type Load } from "./load";
import { Login } from "./login";
import { column, MenuLayout, pages } from "./menu";
import { Pricing } from "./pricing";
// import { EveningRules } from "./rules"; (out for now, with its place in the page below)
import { DashboardSkeleton, SignInSkeleton } from "./skeleton";
import { Terms } from "./terms";
import {
  EveningView,
  HistoryView,
  Notice,
  RowView,
  WithEvenings,
} from "./views";

// Hash routes, so the back button works without a router package: `#/evening` the newest
// evening, `#/evening/<id>`, `#/evening/<id>/row/<instrument>`, `#/history`, `#/about`,
// `#/terms`, `#/login` (Sign up at `#/login?signup`), any other address the landing; the
// instrument table keeps its page in a query (`#/evening?sayfa=2&satir=50`).
type Route =
  | { view: "landing" }
  | { view: "about" }
  | { view: "terms" }
  | { view: "login"; signUp: boolean }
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
  if (view === "about") return { view: "about" };
  if (view === "terms") return { view: "terms" };
  if (view === "login") return { view: "login", signUp: paging.has("signup") };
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

// A section below the features mounts once half in view, so its animations start when it is
// seen; until then it holds a window's height.
function OnceInView({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useInView(ref, { once: true, amount: 0.5 });
  return (
    <div ref={ref} className={seen ? undefined : "min-h-svh"}>
      {seen && children}
    </div>
  );
}

// Ends this browser's session and opens the Login page (a production build's evening views).
function LogOut() {
  return (
    <div className="flex justify-end">
      <Button
        type="button"
        variant="outline"
        lang="en"
        onClick={() =>
          void signOut().then(() => {
            window.location.hash = "#/login";
          })
        }
      >
        Log out
      </Button>
    </div>
  );
}

function View({
  route,
  newest,
  retryNewest,
  listing,
  retryListing,
}: {
  route: Exclude<Route, { view: "landing" | "about" | "terms" | "login" }>;
  newest: Load<string | null>;
  retryNewest: () => void;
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
    <WithEvenings load={newest} retry={retryNewest}>
      {(id) =>
        id === null ? (
          <Notice title="Henüz akşam seti yok">
            <p className="text-muted-foreground">
              Akşam rutini bir set yazdığında burada görünür.
            </p>
          </Notice>
        ) : (
          <EveningView key={id} id={id} paging={route.paging} newest />
        )
      }
    </WithEvenings>
  );
}

// How long the newest name's answer stands: a tab left open across an evening's publish asks again
// at its next view or return, and moves on to that evening.
const NEWEST_KEPT_MS = 5 * 60 * 1000;

export function App() {
  const hash = useHash();
  const route = parseRoute(hash);
  const publicPage =
    route.view === "landing" ||
    route.view === "about" ||
    route.view === "terms" ||
    route.view === "login";
  // the newest evening's name is the evening views': asked at the first of them and kept, so a
  // return to one asks nothing again. A public page asks the API for nothing, unless the browser's
  // last answer found a session: then it asks ahead, so an evening view opens with its data, from
  // any public page but the Login page, whose one question is the session
  const [newestAsked, setNewestAsked] = useState(
    !publicPage || (route.view !== "login" && session.hinted()),
  );
  if (!publicPage && !newestAsked) setNewestAsked(true);
  const [newest, retryNewest, refreshNewest] = useLoad(
    fetchNewest,
    newestAsked ? "newest" : null,
  );
  // its report, asked once the name has answered, so a due session is renewed by one request alone
  const newestId = newest.state === "done" ? newest.value : null;
  useEffect(() => {
    if (newestId !== null) void fetchEvening(newestId);
  }, [newestId]);
  // the listing is History's, which reads whole sets: asked at its first view and kept
  const [listed, setListed] = useState(route.view === "history");
  if (route.view === "history" && !listed) setListed(true);
  const [listing, retryListing, refreshListing] = useLoad(
    fetchEvenings,
    listed ? "" : null,
  );
  // a new evening moves a loaded History's first page: names sort by time, and each answer of the
  // newest name looks again, so a refresh that failed comes round
  const listedHead =
    listing.state === "done" ? (listing.value.evenings[0]?.id ?? "") : null;
  const refreshHistory = useEffectEvent(refreshListing);
  useEffect(() => {
    if (newest.state !== "done" || newest.value === null) return;
    if (listedHead !== null && listedHead < newest.value) refreshHistory();
  }, [newest, listedHead]);
  // On the production site the evening views need a session: while the API says the browser
  // holds none, the Login page takes their place, the address kept, and a sign-in loads them.
  const signedOut = useSyncExternalStore(session.subscribe, session.signedOut);
  const login =
    route.view === "login" ||
    (import.meta.env.PROD && signedOut === true && !publicPage);
  // until the API first answers, the evening views load out of sight, so a browser without a
  // session never sees them before the Login page; a skeleton of the page this browser last had
  // stands in for them
  const unanswered =
    import.meta.env.PROD && signedOut === null && newest.state === "loading";
  function signedIn() {
    retryNewest();
    retryListing();
    if (route.view === "login") window.location.replace("#/evening");
  }

  // a new view starts at the top; turning a table page does not, and "", "#" and "#/" are
  // one view, as in `parseRoute`
  const path = hash.replace(/^#\/?/, "").split("?")[0];
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [path]);

  const askedAt = useRef(0);
  const askAgain = useEffectEvent(() => {
    if (!newestAsked || signedOut === true) return;
    const now = Date.now();
    // the first ask is the load's own, in this same commit, whether the tab shows or not
    if (askedAt.current === 0) askedAt.current = now;
    if (document.visibilityState !== "visible") return;
    if (now - askedAt.current < NEWEST_KEPT_MS) return;
    askedAt.current = now;
    refreshNewest();
  });
  useEffect(() => {
    askAgain();
  }, [path]);
  useEffect(() => {
    const onVisibility = () => askAgain();
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  return (
    <div className="min-h-svh">
      <AuroraBackground />
      <MenuLayout path={path}>
        {publicPage || login ? (
          // cancels the sheet's pt-14 and pt-9 (`menu.tsx`), so the page fills the window from
          // its top, under the floating header, and the footer is a scroll down
          <div className="-mt-23">
            {route.view === "about" ? (
              <About />
            ) : route.view === "terms" ? (
              <Terms />
            ) : login ? (
              <Login
                signUp={route.view === "login" && route.signUp}
                askSession={route.view === "login"}
                onSignedIn={signedIn}
              />
            ) : (
              <>
                <Landing />
                <Features />
                <OnceInView>
                  <Pricing />
                </OnceInView>
                <OnceInView>
                  <Contact />
                </OnceInView>
              </>
            )}
          </div>
        ) : (
          <>
            {unanswered &&
              (session.hinted() ? <DashboardSkeleton /> : <SignInSkeleton />)}
            <main
              hidden={unanswered}
              lang="tr"
              className={`${column} flex w-full flex-col gap-6 pt-6 pb-8 sm:pb-10`}
            >
              {import.meta.env.PROD && <LogOut />}
              {/* out for now: {route.view === "evening" && <EveningRules />} */}
              <View
                route={route}
                newest={newest}
                retryNewest={retryNewest}
                listing={listing}
                retryListing={retryListing}
              />
            </main>
          </>
        )}
        <footer className="glass mt-auto flex h-[10svh] items-center">
          <div
            className={`${column} flex w-full flex-wrap items-center gap-x-4 gap-y-2 text-sm text-foreground/70 sm:gap-x-6 sm:text-base`}
          >
            <p>© TradeDSS</p>
            <nav aria-label="Site" className="ml-auto flex gap-x-4 sm:gap-x-6">
              {[
                ["", "Home"] as const,
                ...pages.flat().filter(([page]) => page !== "login"),
              ].map(([page, name]) => (
                <a
                  key={page}
                  href={`#/${page}`}
                  className="transition hover:text-foreground"
                >
                  {name}
                </a>
              ))}
            </nav>
          </div>
        </footer>
      </MenuLayout>
    </div>
  );
}
