import { ChartNoAxesCombined, ListFilter, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { fetchHealth } from "./api/client";

type Connection = "checking" | "connected" | "unavailable";

const connectionLabels: Record<Connection, string> = {
  checking: "Checking connection",
  connected: "API connection active",
  unavailable: "API connection failed",
};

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
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <div className="brand">
            <span className="brand-mark">
              <ChartNoAxesCombined size={23} aria-hidden="true" />
            </span>
            <span>Swing Trade</span>
          </div>
          <span className="environment">Local workspace</span>
        </div>
      </header>

      <main className="workspace">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Daily review</p>
            <h1>Watchlist</h1>
          </div>
          <div className="connection-tools">
            <output className={`connection connection-${connection}`}>
              <span className="status-dot" aria-hidden="true" />
              {connectionLabels[connection]}
            </output>
            <button
              type="button"
              className="icon-button"
              onClick={refreshConnection}
              disabled={connection === "checking"}
              aria-label="Refresh connection"
              title="Refresh connection"
            >
              <RefreshCw
                size={17}
                className={connection === "checking" ? "spinning" : undefined}
                aria-hidden="true"
              />
            </button>
          </div>
        </div>

        <dl className="run-context" aria-label="Latest review">
          <div>
            <dt>Last calculation</dt>
            <dd>Not yet available</dd>
          </div>
          <div>
            <dt>Data timestamp</dt>
            <dd>Unknown</dd>
          </div>
          <div>
            <dt>Rule version</dt>
            <dd>Not determined</dd>
          </div>
        </dl>

        <section className="watchlist" aria-labelledby="candidates-heading">
          <div className="section-heading">
            <h2 id="candidates-heading">Candidate stocks</h2>
            <span className="data-status">Awaiting data</span>
          </div>
          <div className="empty-state">
            <ListFilter size={36} strokeWidth={1.4} aria-hidden="true" />
            <h3>No watchlist yet</h3>
            <p>No market data or calculation results available.</p>
          </div>
        </section>
        <footer className="workspace-footer">
          <span>Awaiting calculation</span>
          <span>Data source not connected</span>
        </footer>
      </main>
    </div>
  );
}
