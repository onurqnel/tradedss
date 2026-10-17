import { useId, useSyncExternalStore, type ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  EChartsSankeyChart,
  type ChartConfig,
  type SankeyLink,
  type SankeyNode,
} from "@/components/evilcharts/charts/echarts-sankey-chart";

import { fetchEvening } from "./api/client";
import type {
  Candidate,
  EveningEntry,
  Evenings,
  GateFunnel,
  MarketLeg,
  Provenance,
  ReclaimRow,
  Report,
  StageCell,
  ValueCell,
} from "./api/schemas";
import { useLoad, type Load } from "./load";
import {
  edgeLabels,
  eventLabels,
  finalityLabels,
  outcomeLabels,
  reasonLabels,
  reclaimStateLabels,
  stageLabels,
  stageOrder,
  statusLabels,
  stepLabels,
  unitLabels,
} from "./labels";

// Every value below is the served report's own text; a code is shown by its Turkish label
// and, where the report holds one, beside the report's English sentence.

const statusVariants: Record<string, "default" | "outline" | "secondary"> = {
  pass: "default",
  fail: "outline",
  unknown: "secondary",
};

function label(labels: Record<string, string>, code: string) {
  return labels[code] ?? code;
}

function yesNo(value: boolean) {
  return value ? "evet" : "hayır";
}

// The session the evening's list is for: no stage-6 section, or a session the session list
// did not hold at the cutoff.
function watchedSession(stage6: { session_date: string | null } | null) {
  if (stage6 === null) return "Yok";
  return stage6.session_date ?? "bilinmiyor";
}

function eveningHref(id: string) {
  return `#/evening/${encodeURIComponent(id)}`;
}

function rowHref(id: string, instrument: string) {
  return `${eveningHref(id)}/row/${encodeURIComponent(instrument)}`;
}

export function ReportText({ text }: { text: string }) {
  return (
    <p className="text-xs text-muted-foreground wrap-anywhere">
      Rapor metni: <span lang="en">{text}</span>
    </p>
  );
}

function Reason({ code, text }: { code: string | null; text: string | null }) {
  if (code === null) return null;
  const turkish = reasonLabels[code];
  return (
    <div className="flex flex-col gap-1">
      {turkish !== undefined && <p>{turkish}</p>}
      <ReportText text={text ?? code} />
    </div>
  );
}

export function Notice({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex min-h-48 flex-col items-center justify-center gap-3 text-center">
        <h1 className="text-xl font-semibold">{title}</h1>
        {children}
      </CardContent>
    </Card>
  );
}

function Failed({ title, retry }: { title: string; retry: () => void }) {
  return (
    <Notice title={title}>
      <p className="text-muted-foreground">
        API yanıt vermedi ya da yanıtı geçersizdi.
      </p>
      <Button type="button" variant="outline" onClick={retry}>
        Yeniden dene
      </Button>
    </Notice>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <Card>
        <CardHeader className="border-b">
          <CardTitle>
            <h2 id={id}>{title}</h2>
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">{children}</CardContent>
      </Card>
    </section>
  );
}

function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {items.map(([term, value]) => (
        <div key={term} className="min-w-0">
          <dt className="text-xs text-muted-foreground">{term}</dt>
          <dd className="font-medium tabular-nums wrap-anywhere">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Values({ title, cells }: { title: string; cells: ValueCell[] }) {
  if (cells.length === 0) return null;
  return (
    <div className="flex flex-col gap-1">
      <h4 className="text-xs text-muted-foreground">{title}</h4>
      <ul className="flex flex-col gap-1">
        {cells.map((cell) => (
          <li key={cell.name} className="wrap-anywhere">
            <span>{cell.name}</span>{" "}
            <span className="font-medium tabular-nums">{cell.value}</span>{" "}
            <span className="text-muted-foreground">
              {label(unitLabels, cell.unit)}
            </span>
            {cell.label !== undefined && <ReportText text={cell.label} />}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Missing({ names }: { names: string[] }) {
  if (names.length === 0) return null;
  return <p className="wrap-anywhere">Eksik: {names.join(", ")}</p>;
}

// --- the listing and one report, each through its own states ------------------------------

export function WithListing({
  listing,
  retry,
  children,
}: {
  listing: Load<Evenings>;
  retry: () => void;
  children: (evenings: EveningEntry[]) => ReactNode;
}) {
  if (listing.state === "loading")
    return <Notice title="Akşamlar yükleniyor" />;
  if (listing.state === "failed")
    return <Failed title="Akşamlar alınamadı" retry={retry} />;
  return children(listing.value.evenings);
}

function WithReport({
  id,
  children,
}: {
  id: string;
  children: (report: Report) => ReactNode;
}) {
  const [result, retry] = useLoad(fetchEvening, id);
  if (result.state === "loading") return <Notice title="Rapor yükleniyor" />;
  if (result.state === "failed")
    return <Failed title="Rapor alınamadı" retry={retry} />;
  const evening = result.value;
  if (evening.kind === "missing")
    return (
      <Notice title="Böyle bir akşam yok">
        <a className="underline" href="#/history">
          Geçmiş akşamlara git
        </a>
      </Notice>
    );
  if (evening.kind === "refused")
    return (
      <Notice title="Bu akşamın seti doğrulanamadı">
        <p className="wrap-anywhere">
          Set <span className="font-medium">{id}</span>
        </p>
        <p className="text-muted-foreground">
          Set, kaydıyla eşleşmediği ya da eksik olduğu için gösterilmiyor.
        </p>
        <ReportText text={evening.reason} />
      </Notice>
    );
  return children(evening.report);
}

// --- the evening list -------------------------------------------------------------------

export function EveningView({ id }: { id: string }) {
  return (
    <WithReport id={id}>
      {(report) => <EveningReport id={id} report={report} />}
    </WithReport>
  );
}

function EveningReport({ id, report }: { id: string; report: Report }) {
  const { run } = report;
  return (
    <>
      <div>
        <p className="text-sm text-muted-foreground">Akşam taraması</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">
          Akşam listesi
        </h1>
      </div>
      <Section title="Akşam bilgisi">
        <Facts
          items={[
            ["Set", id],
            ["İzlenecek seans", watchedSession(report.stage_6)],
            ["Günlük kesim", run.snapshot_as_of],
            ["Altıncı aşama kesimi", run.as_of],
            ["Çalıştırma", run.calculation_run_id],
            [
              "Veri seti",
              `${run.dataset.dataset_id} ${run.dataset.dataset_version}`,
            ],
            ["Kurulum", `${run.setup.setup_id} ${run.setup.setup_version}`],
          ]}
        />
      </Section>
      <Section title="Sonuç">
        <p className="text-lg font-medium">
          {label(outcomeLabels, report.outcome.kind)}
        </p>
        <ReportText text={report.outcome.headline} />
        {report.outcome.notices.map((notice) => (
          <ReportText key={notice} text={notice} />
        ))}
      </Section>
      <MarketGate report={report} />
      <Funnel report={report} />
      <Candidates id={id} candidates={report.candidates} />
      <Section title="Bütün enstrümanlar">
        <ul className="flex flex-col gap-3">
          {report.instruments.map((row) => (
            <li
              key={row.instrument_id}
              className="flex flex-wrap items-center gap-2"
            >
              <a
                className="font-medium underline"
                href={rowHref(id, row.instrument_id)}
              >
                {row.instrument_id}
              </a>
              {row.stages.map((cell) => (
                <Badge
                  key={cell.stage}
                  variant={
                    cell.context === undefined
                      ? (statusVariants[cell.status] ?? "secondary")
                      : "secondary"
                  }
                >
                  {label(stageLabels, cell.stage)}:{" "}
                  {label(statusLabels, cell.status)}
                  {cell.context !== undefined && " (bağlam)"}
                </Badge>
              ))}
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Rapor notları">
        {report.banner.map((line) => (
          <ReportText key={line} text={line} />
        ))}
      </Section>
    </>
  );
}

// A leg's edge is the condition its value must meet against the reference, not an observed
// fact; whether the gate held is the market reason below it.
function Leg({ name, leg }: { name: string; leg: MarketLeg | null }) {
  return (
    <div className="flex flex-col gap-2">
      <h3 className="font-medium">{name}</h3>
      {leg === null ? (
        <p>Kaydedilmedi</p>
      ) : (
        <Facts
          items={[
            [
              "Değer",
              leg.value === null
                ? `Eksik: ${leg.missing.join(", ")}`
                : `${leg.value.name} ${leg.value.value}`,
            ],
            ["Koşul", label(edgeLabels, leg.edge)],
            [
              "Referans",
              leg.reference === null
                ? "eksik"
                : `${leg.reference.name} ${leg.reference.value}`,
            ],
          ]}
        />
      )}
    </div>
  );
}

function MarketGate({ report }: { report: Report }) {
  const market = report.market;
  if (market === undefined || market === null) {
    return (
      <Section title="Piyasa kapısı">
        <p>Bu raporda piyasa kapısı yok.</p>
      </Section>
    );
  }
  return (
    <Section title="Piyasa kapısı">
      <Leg name="Endeks" leg={market.index} />
      <Leg name="Oynaklık" leg={market.volatility} />
      {market.reason_code === null ? (
        <p>Piyasa nedeni kaydedilmedi</p>
      ) : (
        <Reason code={market.reason_code} text={market.reason_text} />
      )}
      {market.statement !== null && <ReportText text={market.statement} />}
    </Section>
  );
}

function Funnel({ report }: { report: Report }) {
  // a report-v4 draws its gate funnel (#54); report-v2 and report-v3 keep the stage list
  if (report.funnel) return <FunnelChart funnel={report.funnel} />;
  const stages = [
    ...stageOrder,
    ...Object.keys(report.stage_counts).filter(
      (stage) => !(stageOrder as readonly string[]).includes(stage),
    ),
  ];
  return (
    <Section title="Aşamalar">
      <ol className="flex flex-col gap-2">
        {stages.map((stage) => {
          const count = report.stage_counts[stage];
          if (count === undefined) return null;
          return (
            <li
              key={stage}
              className="grid gap-1 sm:grid-cols-[13rem_1fr] sm:items-center"
            >
              <span className="font-medium">{label(stageLabels, stage)}</span>
              <span className="flex flex-wrap items-center gap-x-4 gap-y-1 tabular-nums">
                <span>Geçti {count.pass}</span>
                <span>Kaldı {count.fail}</span>
                <span>Bilinmiyor {count.unknown}</span>
                {count.context !== undefined && (
                  <Badge variant="secondary">Bağlam</Badge>
                )}
              </span>
            </li>
          );
        })}
      </ol>
    </Section>
  );
}

// The sankey's flows (#54, the owner's round of 2026-10-17): a step's `passed` into the next
// step (the last step's into "Geçti"), its `failed` and `unknown` into its own "Kaldı" and
// "Bilinmiyor" nodes. Every flow and every label's number is a served count, a zero flow and
// a node no flow touches are left out, and the chart sums nothing it shows.
function funnelSankey(funnel: GateFunnel) {
  const config: ChartConfig = {};
  const nodes: SankeyNode[] = [];
  const links: SankeyLink[] = [];
  const node = (name: string, text: string, color: string) => {
    if (!(name in config)) {
      config[name] = { label: text, colors: { light: [color] } };
      nodes.push({ name });
    }
    return nodes.findIndex((item) => item.name === name);
  };
  funnel.steps.forEach((step, index) => {
    const next = funnel.steps[index + 1];
    const flows: [string, string, number, string][] = [
      next === undefined
        ? [
            "passed",
            `${label(statusLabels, "pass")} ${step.passed}`,
            step.passed,
            "var(--primary)",
          ]
        : [
            next.step,
            `${label(stepLabels, next.step)} ${next.reached}`,
            step.passed,
            "var(--primary)",
          ],
      [
        `${step.step}-fail`,
        `${label(statusLabels, "fail")} ${step.failed}`,
        step.failed,
        "var(--destructive)",
      ],
      [
        `${step.step}-unknown`,
        `${label(statusLabels, "unknown")} ${step.unknown}`,
        step.unknown,
        "var(--muted-foreground)",
      ],
    ];
    for (const [name, text, value, color] of flows) {
      if (value === 0) continue;
      const source = node(
        step.step,
        `${label(stepLabels, step.step)} ${step.reached}`,
        "var(--primary)",
      );
      links.push({ source, target: node(name, text, color), value });
    }
  });
  return { data: { nodes, links }, config };
}

// A report-v4's gate funnel as EvilCharts' ECharts sankey, drawn in SVG and hidden from
// screen readers: the list under it holds every step's served counts, zeros included, and the
// context stages are named, never drawn as steps.
// Outside labels need the room the sankey keeps beside its outer columns (120 px a side), so
// below Tailwind's `sm` it is drawn without them.
const WIDE = "(min-width: 40rem)";

function useWide() {
  return useSyncExternalStore(
    (onChange) => {
      const query = window.matchMedia(WIDE);
      query.addEventListener("change", onChange);
      return () => query.removeEventListener("change", onChange);
    },
    () => window.matchMedia(WIDE).matches,
  );
}

function FunnelChart({ funnel }: { funnel: GateFunnel }) {
  const { data, config } = funnelSankey(funnel);
  const wide = useWide();
  return (
    <Section title="Aşamalar">
      <div aria-hidden="true">
        <EChartsSankeyChart
          className="h-72 w-full"
          data={data}
          config={config}
          renderer="svg"
          align="left"
        >
          <EChartsSankeyChart.Node isClickable>
            {wide && <EChartsSankeyChart.NodeLabel position="outside" />}
          </EChartsSankeyChart.Node>
          <EChartsSankeyChart.Link variant="source" />
        </EChartsSankeyChart>
      </div>
      <ol className="flex flex-col gap-1">
        {funnel.steps.map((step) => (
          <li key={step.step} className="flex flex-wrap gap-x-2 tabular-nums">
            <span className="font-medium">{label(stepLabels, step.step)}</span>
            <span>
              Ulaştı {step.reached} · Kaldı {step.failed} · Bilinmiyor{" "}
              {step.unknown}
            </span>
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground">Bağlam (eleme yapmaz)</span>
        {funnel.context.map((stage) => (
          <Badge key={stage} variant="secondary">
            {label(stageLabels, stage)}
          </Badge>
        ))}
      </div>
    </Section>
  );
}

function Candidates({
  id,
  candidates,
}: {
  id: string;
  candidates: Candidate[];
}) {
  return (
    <Section title="Adaylar">
      {candidates.length === 0 ? (
        <p>Bu akşam izleme listesinde aday yok.</p>
      ) : (
        <ol className="flex flex-col gap-4">
          {candidates.map((row) => (
            <li key={row.instrument_id} className="flex flex-col gap-2">
              <a
                className="text-lg font-semibold underline"
                href={rowHref(id, row.instrument_id)}
              >
                {row.instrument_id}
              </a>
              <Facts
                items={[
                  ["Sıra", row.rank],
                  ["Sektör", row.sector],
                  ["Pivot", row.setup.pivot],
                  ["Geçersizlik sınırı", row.setup.invalidation_boundary],
                  ["ε", row.setup.epsilon],
                  ["Süre sonu", row.setup.expires_at],
                ]}
              />
            </li>
          ))}
        </ol>
      )}
    </Section>
  );
}

// --- a row's detail -----------------------------------------------------------------------

export function RowView({
  id,
  instrument,
}: {
  id: string;
  instrument: string;
}) {
  return (
    <WithReport id={id}>
      {(report) => (
        <RowReport id={id} instrument={instrument} report={report} />
      )}
    </WithReport>
  );
}

function RowReport({
  id,
  instrument,
  report,
}: {
  id: string;
  instrument: string;
  report: Report;
}) {
  const candidate = report.candidates.find(
    (row) => row.instrument_id === instrument,
  );
  const row =
    candidate ??
    report.instruments.find((item) => item.instrument_id === instrument);
  const back = (
    <a className="text-sm underline" href={eveningHref(id)}>
      Akşam listesine dön
    </a>
  );
  if (row === undefined) {
    return (
      <>
        {back}
        <Notice title="Satır bulunamadı">
          <p>Bu raporda böyle bir satır yok.</p>
        </Notice>
      </>
    );
  }
  const reclaim = report.stage_6;
  return (
    <>
      <div className="flex flex-col gap-2">
        {back}
        <p className="text-sm text-muted-foreground wrap-anywhere">Set {id}</p>
        <h1 className="text-3xl font-semibold tracking-tight">{instrument}</h1>
      </div>
      {candidate !== undefined && <Levels candidate={candidate} />}
      <Section title="Aşama ayrıntıları">
        {row.stages.map((cell) => (
          <Stage key={cell.stage} cell={cell} />
        ))}
      </Section>
      {/* the report gives a candidate, its instrument row and its stage-6 row one provenance,
          its instrument's, so it is shown once */}
      <Sources provenance={row.provenance} />
      <Section title="Altıncı aşama">
        {reclaim === null ? (
          <p>Bu raporda altıncı aşama yok.</p>
        ) : (
          <>
            <Facts
              items={[
                ["Seans", reclaim.session_date ?? "bilinmiyor"],
                ["Kesim", reclaim.as_of],
                ["Veri akışı", reclaim.feed],
                ["Fiyat tabanı", reclaim.price_basis],
                ["Zaman dilimi", reclaim.timeframe],
              ]}
            />
            <Reclaim
              row={reclaim.rows.find(
                (item) => item.instrument_id === instrument,
              )}
            />
          </>
        )}
      </Section>
    </>
  );
}

function Levels({ candidate }: { candidate: Candidate }) {
  const { setup, ranking, context } = candidate;
  return (
    <Section title="Kurulum seviyeleri">
      <Facts
        items={[
          ["Sıra", candidate.rank],
          ["Sektör", candidate.sector],
          ["Pivot", setup.pivot],
          ["Geçersizlik sınırı", setup.invalidation_boundary],
          ["ε", setup.epsilon],
          ["Kurulum anı", setup.as_of],
          ["Süre sonu", setup.expires_at],
          ["Kurulum kimliği", setup.setup_instance_id],
        ]}
      />
      <h3 className="font-medium">Sıralama değerleri</h3>
      <Facts
        items={[
          ["relative_return", ranking.relative_return],
          [
            "sector_relative_strength",
            ranking.sector_relative_strength ?? "eksik",
          ],
          ["base_width", ranking.base_width ?? "eksik"],
          ["median_dollar_volume", ranking.median_dollar_volume],
        ]}
      />
      {context !== undefined && context !== null && (
        <>
          <h3 className="font-medium">Bağlam değerleri</h3>
          <ReportText text={context.label} />
          <ul className="flex flex-col gap-1">
            {context.values.map((cell) => (
              <li key={cell.name} className="wrap-anywhere">
                <span>{cell.name}</span>{" "}
                {cell.value === null ? (
                  <span className="text-muted-foreground">eksik</span>
                ) : (
                  <>
                    <span className="font-medium tabular-nums">
                      {cell.value}
                    </span>{" "}
                    <span className="text-muted-foreground">
                      {label(unitLabels, cell.unit)}
                    </span>
                  </>
                )}
                {cell.label !== undefined && <ReportText text={cell.label} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </Section>
  );
}

function Stage({ cell }: { cell: StageCell }) {
  return (
    <article className="flex flex-col gap-2 border-t pt-4 first:border-t-0 first:pt-0">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-medium">{label(stageLabels, cell.stage)}</h3>
        <Badge variant={statusVariants[cell.status] ?? "secondary"}>
          {label(statusLabels, cell.status)}
        </Badge>
        {cell.context !== undefined && (
          <Badge variant="secondary">Bağlam</Badge>
        )}
      </div>
      {cell.context !== undefined && <ReportText text={cell.context} />}
      <Reason code={cell.reason_code} text={cell.reason_text} />
      <Values title="Değerler" cells={cell.values} />
      <Values title="Eşikler" cells={cell.thresholds} />
      <Missing names={cell.missing} />
    </article>
  );
}

function Sources({ provenance }: { provenance: Provenance }) {
  return (
    <Section title="Kaynaklar">
      <Facts
        items={[
          ["Çalıştırma", provenance.calculation_run_id],
          ["Çalıştırma bildirimi özeti", provenance.run_manifest_hash],
          ["Kurulum", `${provenance.setup_id} ${provenance.setup_version}`],
          ["Kurulum tanımı özeti", provenance.setup_definition_hash],
          [
            "Veri seti",
            `${provenance.dataset_id} ${provenance.dataset_version}`,
          ],
          ["Veri seti bildirimi özeti", provenance.dataset_manifest_hash],
          [
            "Kod sürümü",
            provenance.code_revision_dirty
              ? `${provenance.code_revision} (kirli çalışma ağacı)`
              : provenance.code_revision,
          ],
          ["Bağımlılık kilidi özeti", provenance.dependency_lock_hash],
          ["Yapılandırma özeti", provenance.configuration_hash],
          ["Günlük kesim", provenance.snapshot_as_of],
          ["Altıncı aşama kesimi", provenance.as_of],
          ...(provenance.computed_by === null
            ? []
            : [
                [
                  "Yeniden hesaplayan çalıştırma",
                  provenance.computed_by.calculation_run_id,
                ] as [string, string],
              ]),
        ]}
      />
      <h3 className="font-medium">Ham girdiler</h3>
      {provenance.raw_inputs.length === 0 ? (
        <p>Ham girdi listelenmedi.</p>
      ) : (
        <ul className="flex flex-col gap-1">
          {provenance.raw_inputs.map((input) => (
            <li key={input.content_hash} className="wrap-anywhere">
              {input.input_kind} {input.input_ref} {input.content_hash}
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function Reclaim({ row }: { row: ReclaimRow | undefined }) {
  if (row === undefined) return <p>Bu enstrümanın altıncı aşama satırı yok.</p>;
  return (
    <div className="flex flex-col gap-4">
      <Facts
        items={[
          ["Durum", label(reclaimStateLabels, row.state)],
          ["Sonuç", label(statusLabels, row.status)],
          ["Sıra", row.rank],
          ["Kurulum kimliği", row.setup_instance_id],
          [
            "Aralıklar",
            `beklenen ${row.intervals.expected} mevcut ${row.intervals.available}`,
          ],
          [
            "Kesinlik",
            `${row.final ? "Kesin" : "Kesin değil"}, ${label(finalityLabels, row.finality)}`,
          ],
        ]}
      />
      <Reason code={row.reason_code} text={row.reason_text} />
      <Missing names={row.missing} />
      {row.bars.length > 0 && (
        <div className="flex flex-col gap-1">
          <h3 className="font-medium">Aralık çubukları</h3>
          <ol className="flex flex-col gap-1 tabular-nums">
            {row.bars.map((bar) => (
              <li key={bar.interval_start} className="wrap-anywhere">
                <span>{bar.interval_start}</span>{" "}
                <span>{bar.interval_end}</span>{" "}
                <span className="font-medium">{bar.close}</span>{" "}
                <span>{label(reclaimStateLabels, bar.state)}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {row.events.map((event) => (
        <article key={event.idempotency_key} className="flex flex-col gap-2">
          <h3 className="font-medium">
            {label(eventLabels, event.event_kind)}
          </h3>
          <Facts
            items={[
              ["Olay anı", event.event_time],
              ["Kapanış", event.close],
              ["Aralık başı", event.interval_start],
              ["Aralık sonu", event.interval_end],
              ["Hazır olduğu an", event.ready_at],
              ["Tekillik anahtarı", event.idempotency_key],
              ["Çubuk kaynağı özeti", event.bar_source_hash],
              [
                "Kapanış revizyonu",
                `${event.closing_revision.key} ${event.closing_revision.content_hash}`,
              ],
            ]}
          />
          <ReportText text={event.label} />
          {event.reference_levels !== undefined && (
            <>
              <Facts
                items={[
                  [
                    "Sinyale kadar seans dibi",
                    event.reference_levels.session_low_to_signal ?? "eksik",
                  ],
                  [
                    "Önceki seans dibi",
                    event.reference_levels.previous_session_low ?? "eksik",
                  ],
                  [
                    "Sinyale kadar seans VWAP",
                    event.reference_levels.session_vwap_to_signal ?? "eksik",
                  ],
                ]}
              />
              <ReportText text={event.reference_levels.label} />
              <ReportText text={event.reference_levels.vwap_label} />
              <Missing names={event.reference_levels.missing} />
            </>
          )}
          {event.stored === null ? (
            <p>Bu olayın veritabanı kaydı raporda yok.</p>
          ) : (
            <>
              <h4 className="text-xs text-muted-foreground">
                Veritabanı kaydı
              </h4>
              <Facts
                items={[
                  ["Kayıtlı olay kimliği", event.stored.signal_event_id],
                  ["Kaydeden çalıştırma", event.stored.recorded_by_run],
                  [
                    "Bu çalıştırmada kaydedildi",
                    yesNo(event.stored.recorded_here),
                  ],
                  [
                    "Tetikleyen çubuk revizyonu",
                    event.stored.triggering_bar_revision_id,
                  ],
                  [
                    "Gözlenen çubuk revizyonu",
                    event.stored.observed_bar_revision_id,
                  ],
                  ["Kayıtlı olay anı", event.stored.event_time],
                  ["Tetik çubuğu değişti", yesNo(event.stored.trigger_moved)],
                ]}
              />
            </>
          )}
        </article>
      ))}
    </div>
  );
}

// --- past evenings ------------------------------------------------------------------------

export function HistoryView({
  listing,
  retry,
}: {
  listing: Load<Evenings>;
  retry: () => void;
}) {
  return (
    <WithListing listing={listing} retry={retry}>
      {(evenings) => (
        <>
          <h1 className="text-3xl font-semibold tracking-tight">
            Geçmiş akşamlar
          </h1>
          {evenings.length === 0 ? (
            <p>Henüz akşam seti yok.</p>
          ) : (
            <ol aria-label="Akşamlar" className="flex flex-col gap-4">
              {evenings.map((entry) => (
                <li key={entry.id}>
                  <PastEvening entry={entry} />
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </WithListing>
  );
}

function PastEvening({ entry }: { entry: EveningEntry }) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-3">
        <a
          className="font-semibold underline wrap-anywhere"
          href={eveningHref(entry.id)}
        >
          {entry.id}
        </a>
        {entry.status === "refused" ? (
          <>
            <p>Doğrulanamadı</p>
            <ReportText text={entry.reason} />
          </>
        ) : (
          <>
            <Facts
              items={[
                ["İzlenecek seans", watchedSession(entry.stage_6)],
                ["Günlük kesim", entry.run.snapshot_as_of],
                ["Sonuç", label(outcomeLabels, entry.outcome.kind)],
                ["Aday sayısı", entry.candidate_count],
              ]}
            />
            <ReportText text={entry.outcome.headline} />
          </>
        )}
      </CardContent>
    </Card>
  );
}
