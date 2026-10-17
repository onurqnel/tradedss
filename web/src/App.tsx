import { ChartNoAxesCombined, RefreshCw } from "lucide-react";
import { useEffect, useState, useSyncExternalStore } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { fetchEvenings, fetchHealth } from "./api/client";
import type { Evenings } from "./api/schemas";
import { useLoad, type Load } from "./load";
import {
  EveningView,
  HistoryView,
  Notice,
  RowView,
  WithListing,
} from "./views";

type Connection = "checking" | "connected" | "unavailable";

const connectionLabels: Record<Connection, string> = {
  checking: "Bağlantı kontrol ediliyor",
  connected: "API bağlantısı etkin",
  unavailable: "API bağlantısı kurulamadı",
};

// Badge variants: the primary colour (the accent) marks a working connection, the
// destructive colour a failed one.
const connectionVariants = {
  checking: "secondary",
  connected: "default",
  unavailable: "destructive",
} as const satisfies Record<Connection, string>;

// Hash routes, so the browser's back button works without a router package:
// `#/` the newest evening, `#/evening/<id>`, `#/evening/<id>/row/<instrument>`, `#/history`.
type Route =
  | { view: "evening"; id: string | null }
  | { view: "row"; id: string; instrument: string }
  | { view: "history" };

function parseRoute(hash: string): Route {
  let parts: string[];
  try {
    parts = hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  } catch {
    return { view: "evening", id: null };
  }
  const [view, id, row, instrument] = parts;
  if (view === "history") return { view: "history" };
  if (view === "evening" && id) {
    if (row === "row" && instrument) return { view: "row", id, instrument };
    return { view: "evening", id };
  }
  return { view: "evening", id: null };
}

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

function useHash() {
  return useSyncExternalStore(subscribe, () => window.location.hash);
}

function ConnectionBadge() {
  const [connection, setConnection] = useState<Connection>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then(() => {
        if (!controller.signal.aborted) setConnection("connected");
      })
      .catch(() => {
        if (!controller.signal.aborted) setConnection("unavailable");
      });
    return () => controller.abort();
  }, [attempt]);

  function refreshConnection() {
    setConnection("checking");
    setAttempt((value) => value + 1);
  }

  return (
    <div className="flex items-center gap-3">
      <Badge asChild variant={connectionVariants[connection]}>
        <output>
          <span
            className="size-1.5 rounded-full bg-current"
            aria-hidden="true"
          />
          {connectionLabels[connection]}
        </output>
      </Badge>
      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={refreshConnection}
        disabled={connection === "checking"}
        aria-label="Bağlantıyı yenile"
        title="Bağlantıyı yenile"
      >
        <RefreshCw
          className={cn(
            connection === "checking" &&
              "animate-spin motion-reduce:animate-none",
          )}
          aria-hidden="true"
        />
      </Button>
    </div>
  );
}

function View({
  route,
  listing,
  retryListing,
}: {
  route: Route;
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
  if (route.id !== null) return <EveningView key={route.id} id={route.id} />;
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
          <EveningView key={newest.id} id={newest.id} />
        )
      }
    </WithListing>
  );
}

export function App() {
  const hash = useHash();
  const [listing, retryListing] = useLoad(fetchEvenings, "evenings");

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [hash]);

  return (
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex min-h-16 max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-2 sm:px-8">
          <div className="flex items-center gap-3 text-lg font-semibold">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
              <ChartNoAxesCombined className="size-5" aria-hidden="true" />
            </span>
            <span>Swing Trade</span>
          </div>
          <ConnectionBadge />
        </div>
        <nav
          aria-label="Bölümler"
          className="mx-auto flex max-w-5xl gap-4 px-4 pb-3 text-sm sm:px-8"
        >
          <a className="underline-offset-4 hover:underline" href="#/">
            Son akşam
          </a>
          <a className="underline-offset-4 hover:underline" href="#/history">
            Geçmiş akşamlar
          </a>
        </nav>
      </header>

      <main className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8 sm:px-8 sm:py-10">
        <View
          route={parseRoute(hash)}
          listing={listing}
          retryListing={retryListing}
        />
      </main>
    </div>
  );
}
