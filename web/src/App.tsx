import { ChartNoAxesCombined, ListFilter, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";

import { fetchHealth } from "./api/client";

type Connection = "checking" | "connected" | "unavailable";

const connectionLabels: Record<Connection, string> = {
  checking: "Checking connection",
  connected: "API connection active",
  unavailable: "API connection failed",
};

// Badge variants: the primary colour (the accent) marks a working connection, the
// destructive colour a failed one.
const connectionVariants = {
  checking: "secondary",
  connected: "default",
  unavailable: "destructive",
} as const satisfies Record<Connection, string>;

const runContext = [
  ["Last calculation", "Not yet available"],
  ["Data timestamp", "Unknown"],
  ["Rule version", "Not determined"],
] as const;

export function App() {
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
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex min-h-16 max-w-5xl items-center justify-between gap-3 px-4 sm:px-8">
          <div className="flex items-center gap-3 text-lg font-semibold">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary">
              <ChartNoAxesCombined className="size-5" aria-hidden="true" />
            </span>
            <span>Swing Trade</span>
          </div>
          <Badge variant="outline">Local workspace</Badge>
        </div>
      </header>

      <main className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8 sm:px-8 sm:py-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm text-muted-foreground">Daily review</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">
              Watchlist
            </h1>
          </div>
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
              aria-label="Refresh connection"
              title="Refresh connection"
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
        </div>

        <Card>
          <CardContent>
            <dl
              aria-label="Latest review"
              className="grid gap-4 sm:grid-cols-3"
            >
              {runContext.map(([term, value]) => (
                <div
                  key={term}
                  className="flex flex-wrap justify-between gap-x-4 gap-y-1 sm:flex-col sm:justify-start"
                >
                  <dt className="text-muted-foreground">{term}</dt>
                  <dd className="font-medium">{value}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>

        <section aria-labelledby="candidates-heading">
          <Card>
            <CardHeader className="border-b">
              <CardTitle>
                <h2 id="candidates-heading">Candidate stocks</h2>
              </CardTitle>
              <CardAction>
                <Badge variant="outline">Awaiting data</Badge>
              </CardAction>
            </CardHeader>
            <CardContent className="flex min-h-64 flex-col items-center justify-center gap-2 text-center">
              <ListFilter
                className="size-9 text-muted-foreground"
                strokeWidth={1.4}
                aria-hidden="true"
              />
              <h3 className="mt-3 text-base font-medium">No watchlist yet</h3>
              <p className="text-muted-foreground">
                No market data or calculation results available.
              </p>
            </CardContent>
          </Card>
        </section>

        <footer className="flex flex-wrap justify-between gap-2 text-xs text-muted-foreground">
          <span>Awaiting calculation</span>
          <span>Data source not connected</span>
        </footer>
      </main>
    </div>
  );
}
