import { ChartNoAxesCombined, ListFilter, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";

import { fetchHealth } from "./api/client";

type Connection = "checking" | "connected" | "unavailable";

const connectionLabels: Record<Connection, string> = {
  checking: "Bağlantı kontrol ediliyor",
  connected: "API bağlantısı açık",
  unavailable: "API bağlantısı kurulamadı",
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
          <span className="environment">Yerel çalışma alanı</span>
        </div>
      </header>

      <main className="workspace">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Günlük değerlendirme</p>
            <h1>İzleme listesi</h1>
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
              aria-label="Bağlantıyı yenile"
              title="Bağlantıyı yenile"
            >
              <RefreshCw
                size={17}
                className={connection === "checking" ? "spinning" : undefined}
                aria-hidden="true"
              />
            </button>
          </div>
        </div>

        <dl className="run-context" aria-label="Son değerlendirme">
          <div>
            <dt>Son hesaplama</dt>
            <dd>Henüz yok</dd>
          </div>
          <div>
            <dt>Veri zamanı</dt>
            <dd>Bilinmiyor</dd>
          </div>
          <div>
            <dt>Kural sürümü</dt>
            <dd>Belirlenmedi</dd>
          </div>
        </dl>

        <section className="watchlist" aria-labelledby="candidates-heading">
          <div className="section-heading">
            <h2 id="candidates-heading">Aday hisseler</h2>
            <span className="data-status">Veri bekleniyor</span>
          </div>
          <div className="empty-state">
            <ListFilter size={36} strokeWidth={1.4} aria-hidden="true" />
            <h3>Henüz bir izleme listesi yok</h3>
            <p>Piyasa verisi ve hesaplama sonucu bulunmuyor.</p>
          </div>
        </section>
        <footer className="workspace-footer">
          <span>Hesaplama bekleniyor</span>
          <span>Veri kaynağı bağlı değil</span>
        </footer>
      </main>
    </div>
  );
}
