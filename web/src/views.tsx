import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import {
  memo,
  useEffect,
  useId,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  EChartsSankeyChart,
  type ChartConfig,
  type SankeyLink,
  type SankeyNode,
} from "@/components/evilcharts/charts/echarts-sankey-chart";
import { cn } from "@/lib/utils";

import {
  fetchEvening,
  fetchEvenings,
  keptEvening,
  type EveningResult,
} from "./api/client";
import type {
  Candidate,
  EveningEntry,
  Evenings,
  GateFunnel,
  Instrument,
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
  contextStatusLabels,
  stageOrder,
  indexLegLabels,
  statusLabels,
  stepLabels,
  unitLabels,
  unreachedLabel,
  volatilityLegLabels,
} from "./labels";
import { caps } from "./rules";

// Every value below is the served report's own text; a code is shown by its Turkish label
// and, where the report holds one, beside the report's English sentence.

// A context stage's badge stays grey, since it decides nothing, with a faint edge of its
// status colour; Ulaşmadı, a stage never reached, takes Bilinmiyor's amber.
const statusColours: Record<string, string> = {
  pass: "bg-primary/15 text-primary",
  fail: "bg-destructive/15 text-destructive",
  unknown: "bg-amber-500/15 text-amber-700 dark:text-amber-400",
};

const contextEdges: Record<string, string> = {
  pass: "border-primary/40",
  fail: "border-destructive/40",
  unknown: "border-amber-500/40",
};

function statusColour(cell: StageCell) {
  return (cell.context === undefined ? statusColours : contextEdges)[
    cell.status
  ];
}

function statusText(cell: StageCell) {
  return label(
    cell.context === undefined ? statusLabels : contextStatusLabels,
    cell.status,
  );
}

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

// Five bars rising in turn; the words are for a screen reader. The negative delays start each
// bar mid-wave, so none sits empty at the first paint.
function Loading({ title }: { title: string }) {
  return (
    <Card>
      <CardContent className="flex min-h-48 items-center justify-center">
        <output className="flex gap-2">
          <span className="sr-only">{title}</span>
          {[0, 1, 2, 3, 4].map((bar) => (
            <span
              key={bar}
              aria-hidden="true"
              className="h-22.5 w-2.5 origin-bottom animate-bars bg-foreground motion-reduce:animate-none"
              style={{ animationDelay: `${bar * 0.2 - 1}s` }}
            />
          ))}
        </output>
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

// A bare section has no card of its own: it shares one with another (`Joined`). An anchor is
// the id a link scrolls to, clear of the section menu. An untitled section shows no heading;
// its title stays its region's name.
function Section({
  title,
  children,
  bare = false,
  untitled = false,
  anchor,
}: {
  title: string;
  children: ReactNode;
  bare?: boolean;
  untitled?: boolean;
  anchor?: string;
}) {
  const id = useId();
  const name = untitled ? { "aria-label": title } : { "aria-labelledby": id };
  const body = (
    <>
      {!untitled && (
        <CardHeader className="border-b">
          <CardTitle>
            <h2 id={id}>{title}</h2>
          </CardTitle>
        </CardHeader>
      )}
      <CardContent className="flex flex-col gap-4">{children}</CardContent>
    </>
  );
  if (bare)
    return (
      <section
        {...name}
        id={anchor}
        className="flex scroll-mt-24 flex-col gap-(--card-spacing)"
      >
        {body}
      </section>
    );
  return (
    <section {...name} id={anchor} className="scroll-mt-24">
      <Card>{body}</Card>
    </section>
  );
}

function Joined({ children }: { children: ReactNode }) {
  return (
    <Card className="[&>section+section]:border-t [&>section+section]:pt-(--card-spacing)">
      {children}
    </Card>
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

// --- the evenings' answers and one report, each through its own states ----------------------

export function WithEvenings<T>({
  load,
  retry,
  children,
}: {
  load: Load<T>;
  retry: () => void;
  children: (value: T) => ReactNode;
}) {
  if (load.state === "loading") return <Loading title="Akşamlar yükleniyor" />;
  if (load.state === "failed")
    return <Failed title="Akşamlar alınamadı" retry={retry} />;
  return children(load.value);
}

function WithReport({
  id,
  children,
}: {
  id: string;
  children: (report: Report, session: string | null) => ReactNode;
}) {
  // a kept report is there at the first render, with no loading state however short
  const kept = keptEvening(id);
  const [asked, retry] = useLoad(fetchEvening, kept ? null : id);
  const result: Load<EveningResult> = kept
    ? { state: "done", value: kept }
    : asked;
  if (result.state === "loading") return <Loading title="Rapor yükleniyor" />;
  if (result.state === "failed")
    return <Failed title="Rapor alınamadı" retry={retry} />;
  const evening = result.value;
  if (evening.kind === "missing")
    return (
      <Notice title="Böyle bir akşam yok">
        <a className="underline" href="#/history">
          Geçmiş kapanışlara git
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
  return children(evening.report, evening.session);
}

// --- the evening list -------------------------------------------------------------------

export function EveningView({
  id,
  paging,
  newest = false,
}: {
  id: string;
  paging: URLSearchParams;
  newest?: boolean;
}) {
  return (
    <WithReport id={id}>
      {(report, session) => (
        <EveningReport
          id={id}
          report={report}
          session={session}
          paging={paging}
          base={newest ? "#/evening" : eveningHref(id)}
        />
      )}
    </WithReport>
  );
}

function EveningReport({
  id,
  report,
  session,
  paging,
  base,
}: {
  id: string;
  report: Report;
  session: string | null;
  paging: URLSearchParams;
  base: string;
}) {
  // a section menu link opens one section by its anchor (`?bolum=sonuc`, `?bolum=enstrumanlar`)
  const section = paging.get("bolum");
  useEffect(() => {
    if (section) document.getElementById(section)?.scrollIntoView();
  }, [section]);
  return (
    <>
      <Joined>
        <CardContent>
          <p className={cn(caps, "text-foreground")}>
            AKŞAM · {session ?? "BİLİNMİYOR"}
          </p>
        </CardContent>
        <MarketGate report={report} />
        <Funnel report={report} />
        <Candidates id={id} candidates={report.candidates} />
      </Joined>
      <Instruments
        id={id}
        rows={report.instruments.filter(isStock)}
        paging={paging}
        base={base}
      />
    </>
  );
}

const pageSizes = [10, 20, 50, 100];

function PageLink({
  href,
  label,
  children,
}: {
  href: string | null;
  label: string;
  children: ReactNode;
}) {
  if (href === null)
    return (
      <Button
        type="button"
        variant="ghost"
        size="icon"
        disabled
        aria-label={label}
      >
        {children}
      </Button>
    );
  return (
    <Button asChild variant="ghost" size="icon">
      <a href={href} aria-label={label}>
        {children}
      </a>
    </Button>
  );
}

// A number as the report's text with the zeros past its cents dropped ("130.00000000" reads
// "130.00"; a non-zero digit always stays).
function cents(text: string) {
  return text.replace(/(\.\d\d\d*?)0+$/, "$1");
}

// The cutoff session's raw close the universe stage records, in cents; undefined where the
// report lists it as missing.
function rawClose(row: Instrument) {
  const close = row.stages
    .find((cell) => cell.stage === "universe")
    ?.values.find((value) => value.name === "raw_close")?.value;
  return close === undefined ? undefined : cents(close);
}

// A row the universe excludes on its type (a sector fund, the benchmark, the market's index or
// volatility) is an input of the scan, not a stock: the table leaves it out, its page stays.
function isStock(row: Instrument) {
  return !row.stages.some(
    (cell) =>
      cell.stage === "universe" &&
      cell.reason_code === "universe_instrument_type_excluded",
  );
}

// The page and its size live in the address (`?sayfa=2&satir=50`), so the back button and a
// reload keep them; the search is the view's own, which both drop. The range is the page's
// first and last instrument, words of the report, never a count. A column per stage any row
// holds, in the funnel's order and an unknown stage last; Ulaşmadı where a row holds no cell.
function Instruments({
  id,
  rows,
  paging,
  base,
}: {
  id: string;
  rows: Instrument[];
  paging: URLSearchParams;
  base: string;
}) {
  const held = new Set(
    rows.flatMap((row) => row.stages.map((cell) => cell.stage)),
  );
  const columns = [
    ...stageOrder.filter((stage) => held.has(stage)),
    ...[...held].filter(
      (stage) => !(stageOrder as readonly string[]).includes(stage),
    ),
  ];
  const asked = Number(paging.get("satir"));
  const size = pageSizes.includes(asked) ? asked : 20;
  const [query, setQuery] = useState("");
  const found = rows.filter((row) =>
    row.instrument_id.toUpperCase().includes(query.trim().toUpperCase()),
  );
  const pages = Math.max(1, Math.ceil(found.length / size));
  const page = Math.min(
    Math.max(Number.parseInt(paging.get("sayfa") ?? "", 10) || 1, 1),
    pages,
  );
  const href = (to: number, perPage = size) =>
    `${base}?sayfa=${to}&satir=${perPage}`;
  const shown = found.slice((page - 1) * size, page * size);
  const first = shown[0];
  const last = shown[shown.length - 1];
  const sizeId = useId();
  return (
    <Section untitled title="Stocks" anchor="enstrumanlar">
      {rows.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-muted-foreground">
            <label htmlFor={sizeId}>Satır</label>
            <Select
              value={String(size)}
              // the new page keeps the current first row on screen
              onValueChange={(value) => {
                const perPage = Number(value);
                window.location.hash = href(
                  Math.floor(((page - 1) * size) / perPage) + 1,
                  perPage,
                );
              }}
            >
              {/* data-page-size: the screen check excuses the size it shows (web/tests/screen.ts) */}
              <SelectTrigger
                id={sizeId}
                data-page-size
                className="text-foreground"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {pageSizes.map((option) => (
                  <SelectItem key={option} value={String(option)}>
                    {option}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="relative min-w-40 flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <input
              type="search"
              aria-label="Stock"
              placeholder="Stock"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                if (page !== 1) window.location.hash = href(1);
              }}
              // the Select trigger's border, height and focus ring
              className="h-8 w-full rounded-lg border border-input bg-transparent pr-2.5 pl-8 text-sm transition-colors outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/30"
            />
          </div>
          {first !== undefined && last !== undefined && (
            <div className="flex items-center gap-2">
              <span className="text-muted-foreground">
                {first.instrument_id} – {last.instrument_id}
              </span>
              <nav aria-label="Sayfalar" className="flex gap-1">
                <PageLink
                  href={page > 1 ? href(page - 1) : null}
                  label="Önceki sayfa"
                >
                  <ChevronLeft />
                </PageLink>
                <PageLink
                  href={page < pages ? href(page + 1) : null}
                  label="Sonraki sayfa"
                >
                  <ChevronRight />
                </PageLink>
              </nav>
            </div>
          )}
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b">
            <tr>
              {[
                "Stock",
                "Fiyat",
                ...columns.map((stage) => label(stageLabels, stage)),
              ].map((name) => (
                <th
                  key={name}
                  className="h-10 px-2 text-left font-medium text-muted-foreground"
                >
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          {/* keyed by the page and its size, so a new page or size slides every row in again */}
          <tbody key={`${page}/${size}`} className="[&_tr:last-child]:border-0">
            {shown.map((row, index) => (
              <tr
                key={row.instrument_id}
                // a click anywhere on the row opens its page; the stock's link stays for the
                // keyboard, a screen reader and a new tab, and opens it on its own, so a
                // modified click on it leaves this tab where it is
                onClick={(event) => {
                  if (
                    event.target instanceof Element &&
                    event.target.closest("a")
                  )
                    return;
                  window.location.hash = rowHref(id, row.instrument_id);
                }}
                // the hover tints the row with the Aurora's indigo, not a grey over the glass
                className="animate-row-in cursor-pointer border-b transition-colors hover:bg-indigo-500/3 motion-reduce:animate-none dark:hover:bg-indigo-400/5"
                // the stagger spreads 500 ms over the page's size, so a long list is not kept
                // waiting and no rows slide in as one block
                style={{ animationDelay: `${(index * 500) / size}ms` }}
              >
                <td className="p-2 align-middle">
                  <a
                    className="font-medium"
                    href={rowHref(id, row.instrument_id)}
                  >
                    {row.instrument_id}
                  </a>
                </td>
                <td className="p-2 align-middle tabular-nums">
                  {rawClose(row) ?? (
                    <span className="text-muted-foreground">eksik</span>
                  )}
                </td>
                {columns.map((stage) => {
                  const cell = row.stages.find((held) => held.stage === stage);
                  return (
                    <td key={stage} className="p-2 align-middle">
                      {cell === undefined ? (
                        <Badge
                          variant="secondary"
                          className={statusColours.unknown}
                        >
                          {unreachedLabel}
                        </Badge>
                      ) : (
                        <Badge
                          variant="secondary"
                          className={statusColour(cell)}
                        >
                          {statusText(cell)}
                        </Badge>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
            {found.length === 0 && (
              <tr>
                <td
                  colSpan={columns.length + 2}
                  className="p-2 text-muted-foreground"
                >
                  {rows.length === 0
                    ? "Bu raporda stock yok"
                    : "Aramayla eşleşen stock yok"}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

// A number in cents over its value name, or "eksik" over the names the report lists missing.
function LegValue({
  cell,
  missing,
}: {
  cell: ValueCell | null;
  missing: string[];
}) {
  return (
    <td className="p-2 align-top">
      <div className="font-medium tabular-nums wrap-anywhere">
        {cell === null ? (
          <span className="text-muted-foreground">eksik</span>
        ) : (
          cents(cell.value)
        )}
      </div>
      <div className="text-xs text-muted-foreground wrap-anywhere">
        {cell === null ? missing.join(", ") : cell.name}
      </div>
    </td>
  );
}

// A leg's edge is the condition its value must meet, not an observed fact.
function Leg({ name, leg }: { name: string; leg: MarketLeg | null }) {
  return (
    <tr className="border-b">
      <th scope="row" className="p-2 text-left align-top font-medium">
        {name}
      </th>
      {leg === null ? (
        <td colSpan={3} className="p-2 align-top">
          Kaydedilmedi
        </td>
      ) : (
        <>
          <LegValue cell={leg.value} missing={leg.missing} />
          <td className="p-2 align-top">{label(edgeLabels, leg.edge)}</td>
          <LegValue cell={leg.reference} missing={[]} />
        </>
      )}
    </tr>
  );
}

// The market reasons that close the gate, whose verdict reads in Kaldı's red; an unknown leg's
// reason and an open gate keep the plain text.
const closingReasons = new Set([
  "market_index_not_above_ema",
  "market_volatility_not_below_max",
]);

// A leg's served verdict in the badges' colours; the page compares no value with its threshold.
const legColours: Record<string, string> = {
  pass: "text-primary",
  fail: "text-destructive",
  unknown: "text-amber-700 dark:text-amber-400",
};

// One market leg's served verdict as its fixed sentence, large as the gate's verdict; nothing
// for a report without one.
function LegSentence({
  labels,
  status,
}: {
  labels: Record<string, string>;
  status: string | null | undefined;
}) {
  if (status === undefined || status === null) return null;
  return (
    <p className={cn("text-lg font-medium", legColours[status])}>
      {label(labels, status)}
    </p>
  );
}

// The verdict first: each leg's served verdict as a large sentence, the index first; without a
// served leg verdict (a report-v4 or older, or an early report-v5 for an evening with no
// stage-5 row) the market reason's Turkish label alone and the report's statement; then the
// two legs in one table.
function MarketGate({ report }: { report: Report }) {
  const market = report.market;
  if (market === undefined || market === null) {
    return (
      <Section untitled bare title="Piyasa kapısı" anchor="sonuc">
        <p>Bu raporda piyasa kapısı yok.</p>
      </Section>
    );
  }
  const served = [market.index?.status, market.volatility?.status].some(
    (status) => status !== undefined && status !== null,
  );
  return (
    <Section untitled bare title="Piyasa kapısı" anchor="sonuc">
      {served ? (
        <>
          <LegSentence labels={indexLegLabels} status={market.index?.status} />
          <LegSentence
            labels={volatilityLegLabels}
            status={market.volatility?.status}
          />
        </>
      ) : (
        <>
          {market.reason_code === null ? (
            <p className="text-lg font-medium">Piyasa nedeni kaydedilmedi</p>
          ) : (
            <p
              className={cn(
                "text-lg font-medium",
                closingReasons.has(market.reason_code) && "text-destructive",
              )}
            >
              {label(reasonLabels, market.reason_code)}
            </p>
          )}
          {market.statement !== null && <ReportText text={market.statement} />}
        </>
      )}
      <table className="w-full text-sm">
        <thead className="border-b">
          <tr>
            <th aria-label="Gösterge" />
            {["Değer", "Koşul", "Referans"].map((name) => (
              <th
                key={name}
                className="h-10 px-2 text-left font-medium text-muted-foreground"
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="[&_tr:last-child]:border-0">
          <Leg name="Endeks" leg={market.index} />
          <Leg name="Oynaklık" leg={market.volatility} />
        </tbody>
      </table>
    </Section>
  );
}

function Funnel({ report }: { report: Report }) {
  // a report-v4 or report-v5 draws its gate funnel; report-v2 and report-v3 keep the stage list
  if (report.funnel) return <FunnelChart funnel={report.funnel} />;
  const stages = [
    ...stageOrder,
    ...Object.keys(report.stage_counts).filter(
      (stage) => !(stageOrder as readonly string[]).includes(stage),
    ),
  ];
  return (
    <Section untitled bare title="Aşamalar">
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

// The sankey's flows: a step's `passed` into the next step (the last step's into "Geçti"), its
// `failed` and `unknown` into its own "Elenen" and "Bilinmiyor" nodes ("Elenen" in the chart
// only, the table keeping "Kaldı"). Every flow and every label's number is a served count, a
// zero flow and a node no flow touches are left out, and the chart sums nothing it shows. A
// phone's label puts each word on its own line.
function funnelSankey(funnel: GateFunnel, wide: boolean) {
  const config: ChartConfig = {};
  const nodes: SankeyNode[] = [];
  const links: SankeyLink[] = [];
  const node = (name: string, text: string, color: string) => {
    if (!(name in config)) {
      config[name] = {
        label: wide ? text : text.replaceAll(" ", "\n"),
        colors: { light: [color] },
      };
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
        `Elenen ${step.failed}`,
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

// Outside labels take 120 px a side; below Tailwind's `sm` a phone's labels are 11 px, a word a
// line, beside 6 px nodes, with only the room the outer words need ("Evren" 29 px, "Bilinmiyor"
// 48 px), which leaves 43 px beside a middle column at 375 px ("Kurulum" 41 px).
const WIDE = "(min-width: 40rem)";
const PHONE_LABEL = { space: { left: 34, right: 54 }, fontSize: 11 };

function subscribeWide(onChange: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

function useWide() {
  return useSyncExternalStore(
    subscribeWide,
    () => window.matchMedia(WIDE).matches,
  );
}

// memo: a page turn re-renders the evening with the same served funnel, and the chart redraws
// whenever its data, config or parts are new objects
const FunnelChart = memo(function FunnelChart({
  funnel,
}: {
  funnel: GateFunnel;
}) {
  const wide = useWide();
  const { data, config } = funnelSankey(funnel, wide);
  // the step counts, zeros included, and the context stages are no text on screen, so the
  // chart is a figure named with them for a screen reader
  const name = [
    ...funnel.steps.map(
      (step) =>
        `${label(stepLabels, step.step)}: Ulaştı ${step.reached}, Elenen ${step.failed}, Bilinmiyor ${step.unknown}`,
    ),
    `Bağlam (eleme yapmaz): ${funnel.context.map((stage) => label(stageLabels, stage)).join(", ")}`,
  ].join("; ");
  return (
    <Section untitled bare title="Aşamalar">
      <figure aria-label={name}>
        <div aria-hidden="true">
          <EChartsSankeyChart
            className="h-72 w-full"
            data={data}
            config={config}
            renderer="svg"
            align="left"
            nodeWidth={wide ? 10 : 6}
          >
            <EChartsSankeyChart.Node isClickable>
              <EChartsSankeyChart.NodeLabel
                position="outside"
                {...(wide ? {} : PHONE_LABEL)}
              />
            </EChartsSankeyChart.Node>
            <EChartsSankeyChart.Link variant="source" />
          </EChartsSankeyChart>
        </div>
      </figure>
      {/* the last step's served `passed`, the chart's "Geçti" node */}
      {funnel.steps.at(-1)?.passed === 0 && (
        <p className="rounded-lg border border-destructive/40 bg-destructive/10 py-4 text-center text-2xl font-semibold text-destructive">
          Geçen Hisse Olmadı
        </p>
      )}
    </Section>
  );
});

function Candidates({
  id,
  candidates,
}: {
  id: string;
  candidates: Candidate[];
}) {
  // no candidate, no section: the funnel above shows where every stock stopped
  if (candidates.length === 0) return null;
  return (
    <Section untitled bare title="Adaylar">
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
        <Badge variant="secondary" className={statusColour(cell)}>
          {statusText(cell)}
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
    <WithEvenings load={listing} retry={retry}>
      {(page) => (
        <>
          <h1 className="text-3xl font-semibold tracking-tight">
            Geçmiş kapanışlar
          </h1>
          {page.evenings.length === 0 ? (
            <p>Henüz akşam seti yok.</p>
          ) : (
            <EveningsPage page={page} />
          )}
        </>
      )}
    </WithEvenings>
  );
}

// One page of evenings and, under it, the way to the next, asked only when pressed.
function EveningsPage({ page }: { page: Evenings }) {
  const [opened, setOpened] = useState(false);
  const last = page.evenings.at(-1)?.id;
  return (
    <>
      <ol aria-label="Akşamlar" className="flex flex-col gap-4">
        {page.evenings.map((entry) => (
          <li key={entry.id}>
            <PastEvening entry={entry} />
          </li>
        ))}
      </ol>
      {page.more &&
        last !== undefined &&
        (opened ? (
          <OlderEvenings key={last} before={last} />
        ) : (
          <Button
            type="button"
            variant="outline"
            className="self-start"
            onClick={() => setOpened(true)}
          >
            Daha eski akşamlar
          </Button>
        ))}
    </>
  );
}

function OlderEvenings({ before }: { before: string }) {
  const [older, retry] = useLoad(fetchEvenings, before);
  return (
    <WithEvenings load={older} retry={retry}>
      {(page) => <EveningsPage page={page} />}
    </WithEvenings>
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
