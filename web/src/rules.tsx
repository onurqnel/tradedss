import { ChevronDown, Lock } from "lucide-react";
import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

// The evening pipeline of `leader_reclaim` v1 and a rules panel per step, at the top of the
// evening views (the owner's text of 2026-10-17, worded after `setups/leader_reclaim_v1.json`
// and designs 03 and 07 where it differed; the next session's row, the legend and the setup
// line removed on the owner's ask the same day). Static text, not a result: `data-rules` holds
// the setup and its definition hash, which `tests/rules.spec.ts` pins to the setup file, so a
// changed definition or a new version rewrites this file, and the screen check excuses its
// digits (current decisions, Web app). Step 6 gets a panel once the owner supplies its text.

const SETUP = "leader_reclaim v1";
const DEFINITION_HASH =
  "f49d231ffdac36dca26930c39675b9e6ffd308988447137bb1f76ac3b0b2e4cf";

const green = "text-primary";
const caps = "text-xs font-semibold tracking-[0.2em]";

// [label, title, detail]; step 4 is context, the one dashed card
const steps = [
  ["ADIM 1", "Hisse Evreni", "Nasdaq-100 · en az 5 $ · 250 günlük geçmiş"],
  ["ADIM 2", "Piyasa Kapısı", "QQQ > EMA50 · VIX < 17"],
  ["ADIM 3", "Sektör Lideri ve Trend", "Sektörde ilk 3 · kapanış > EMA50"],
  ["ADIM 4", "Bağlam Bilgileri", "Yalnızca gösterilir, eleme yapmaz"],
  ["ADIM 5", "Kurulumun Sabitlenmesi", "Pivot · taban dibi · bant"],
  ["ADIM 6", "Sıralama ve Liste", "Göreli getiriye göre ilk 33 hisse"],
] as const;
const CONTEXT_STEP = 3;
const LAST_STEP = steps.length - 1;

// `**word**` marks a verdict ("elenir" and "geçmez" red, "bilinmiyor" amber) or a bold lead.
const verdicts: Record<string, string> = {
  elenir: "text-destructive",
  geçmez: "text-destructive",
  bilinmiyor: "text-amber-700 dark:text-amber-400",
};

function rich(text: string) {
  return text.split("**").map((part, i) =>
    i % 2 === 0 ? (
      part
    ) : (
      <strong key={i} className={cn("font-semibold", verdicts[part])}>
        {part}
      </strong>
    ),
  );
}

// A table whose first column names each row: a check's id in green, else a bold name.
function Table({
  head,
  rows,
  ids = false,
}: {
  head: string[];
  rows: ReactNode[][];
  ids?: boolean;
}) {
  return (
    <table className="w-full border-collapse text-left">
      <thead>
        <tr className="border-b-2 border-foreground/70">
          {head.map((name) => (
            <th
              key={name}
              scope="col"
              className="pr-3 pb-2 text-xs font-medium text-muted-foreground last:pr-0"
            >
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, ...cells]) => (
          <tr key={String(name)} className="border-b">
            <th
              scope="row"
              className={cn(
                "py-2.5 pr-3 align-top font-semibold",
                ids && green,
              )}
            >
              {name}
            </th>
            {cells.map((cell, i) => (
              <td
                key={i}
                className="py-2.5 pr-3 align-top whitespace-pre-line wrap-break-word last:pr-0"
              >
                {typeof cell === "string" ? rich(cell) : cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Note({ children }: { children: string }) {
  return (
    <p className="rounded-lg bg-slate-100 px-4 py-3 dark:bg-slate-800/60">
      {rich(children)}
    </p>
  );
}

const pill = {
  pass: "bg-primary/15 text-primary",
  unknown: "bg-amber-500/15 text-amber-800 dark:text-amber-300",
  fail: "bg-destructive/15 text-destructive",
};

function Panel({
  step,
  title,
  subtitle,
  context = false,
  children,
}: {
  step: string;
  title: string;
  subtitle?: string;
  context?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="group border-b last:border-b-0">
      <summary className="flex cursor-pointer list-none items-center gap-3 py-3 [&::-webkit-details-marker]:hidden">
        <span
          className={cn(
            "grid size-7 shrink-0 place-items-center rounded-full text-sm font-semibold",
            context
              ? "border-2 border-dashed border-primary bg-background text-primary"
              : "bg-primary text-primary-foreground",
          )}
        >
          {step}
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-base font-semibold">{title}</span>
          {subtitle && (
            <span className="text-sm text-muted-foreground">{subtitle}</span>
          )}
        </span>
        <ChevronDown
          aria-hidden="true"
          className="size-4 shrink-0 text-muted-foreground group-open:rotate-180"
        />
      </summary>
      <div className="flex flex-col gap-4 pb-6 sm:pl-10">{children}</div>
    </details>
  );
}

export function EveningRules() {
  return (
    <Card data-rules={`${SETUP} ${DEFINITION_HASH}`}>
      <CardContent className="flex flex-col gap-3">
        <section aria-label="Akşam akışı" className="flex flex-col gap-4">
          <p className={cn(caps, "text-white")}>HER AKŞAM · KAPANIŞTAN SONRA</p>
          {/* a "›" between the cards on a wide screen, each in its own track so no card
              reaches past its box; wrapped without them on a narrow one */}
          <ol className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-[repeat(5,minmax(0,1fr)_1.5rem)_minmax(0,1fr)] lg:gap-0">
            {steps.map(([label, title, detail], i) => (
              <li
                key={label}
                className={cn(
                  "grid",
                  i < LAST_STEP && "lg:col-span-2 lg:grid-cols-subgrid",
                )}
              >
                <div
                  className={cn(
                    "flex flex-col gap-1 rounded-xl border-[1.5px] border-primary/60 p-3 wrap-break-word",
                    i === CONTEXT_STEP && "border-dashed",
                  )}
                >
                  <p className={cn("text-xs font-semibold", green)}>{label}</p>
                  <p className="text-base leading-snug font-semibold">
                    {title}
                  </p>
                  <p className="text-muted-foreground">{detail}</p>
                </div>
                {i < LAST_STEP && (
                  <span
                    aria-hidden="true"
                    className="hidden self-center text-center text-lg text-muted-foreground lg:block"
                  >
                    ›
                  </span>
                )}
              </li>
            ))}
          </ol>
        </section>

        <section aria-label="Akşam kuralları" className="flex flex-col">
          <Panel step="1" title="Hisse Evreni">
            <Table
              ids
              head={["#", "Kontrol", "Sonuç"]}
              rows={[
                [
                  "1a",
                  "Adi hisse mi? (ETF, endeks ya da oynaklık ürünü değil)",
                  "Değilse **elenir**.",
                ],
                [
                  "1b",
                  "Tarama günü Nasdaq-100 üyesi mi?",
                  "Değilse **elenir**. Üyelik listesi yoksa bütün hisseler için sonuç **bilinmiyor**.",
                ],
                [
                  "1c",
                  "Kapanış 5 dolar veya üstünde mi?",
                  "Değilse **elenir**.",
                ],
                [
                  "1d",
                  "En az 250 günlük fiyat geçmişi var mı?",
                  "Yoksa **elenir**.",
                ],
                [
                  "1e",
                  "20 günlük medyan dolar hacmi",
                  "Hesaplanır ve gösterilir; eleme yapmaz.",
                ],
              ]}
            />
            <p>
              Piyasa değerinin 300 milyon doları aşması şartı ayrıca kontrol
              edilmez, çünkü Nasdaq-100 üyeliği bunu zaten sağlar.
            </p>
          </Panel>

          <Panel
            step="2"
            title="Piyasa Kapısı"
            subtitle="Günde bir kez bakılır"
          >
            <Table
              ids
              head={["#", "Kontrol", "Sonuç"]}
              rows={[
                [
                  "2a",
                  "QQQ'nun kapanışı, 50 günlük EMA'sının üstünde mi?",
                  "Değilse o gün hiçbir hisse **geçmez**.",
                ],
                [
                  "2b",
                  "VIX kapanışı 17'nin altında mı?",
                  "Değilse o gün hiçbir hisse **geçmez**.",
                ],
              ]}
            />
            <p>
              {rich(
                'Yalnızca tarama gününün kapanışına bakılır, bir önceki günün kapanışına değil. Kontrollerden biri kesin olarak "hayır" ise öteki bilinmese bile sonuç "hayır"dır. Hiçbiri "hayır" değil ama biri eksikse bütün hisseler için sonuç **bilinmiyor** olur.',
              )}
            </p>
            <Note>
              **Not:** VIX kapanışının New York saatiyle 16:15 civarında
              yayımlandığı henüz doğrulanmadı; tarama bu saatten sonra
              yapılmalıdır.
            </Note>
          </Panel>

          <Panel
            step="3"
            title="Sektör Lideri ve Trend"
            subtitle="Her hisse için"
          >
            <ol className="flex flex-col">
              {[
                rich(
                  "**Göreli getiriyi hesapla:** Hissenin 60 günlük getirisinden sektör ETF'inin 60 günlük getirisini çıkar. Hesaplanamıyorsa sonuç **bilinmiyor**.",
                ),
                <>
                  <p>
                    {rich(
                      "**Sektör içinde sırala:** Aynı sektördeki, Adım 1'den geçmiş hisseleri göreli getiriye göre büyükten küçüğe sırala (eşitlik olursa hissenin sistemdeki kimliğine göre). Hissenin sıradaki yeri **p**, göreli getirisi hesaplanamayan üye sayısı **u** olsun:",
                    )}
                  </p>
                  <Table
                    head={["Durum", "Sonuç", "Neden"]}
                    rows={[
                      [
                        "p + u ≤ 3",
                        <Badge
                          key="pass"
                          variant="secondary"
                          className={pill.pass}
                        >
                          geçer
                        </Badge>,
                        "Hisse ilk üçtedir ve göreli getirisi bilinmeyen üyelerin hepsi önüne geçse bile ilk üçten düşmez.",
                      ],
                      [
                        "p ≤ 3 ama p + u > 3",
                        <Badge
                          key="unknown"
                          variant="secondary"
                          className={pill.unknown}
                        >
                          bilinmiyor
                        </Badge>,
                        "Göreli getirisi bilinmeyen üyeler onu ilk üçün dışına itebilir.",
                      ],
                      [
                        "p > 3",
                        <Badge
                          key="fail"
                          variant="secondary"
                          className={pill.fail}
                        >
                          elenir
                        </Badge>,
                        "—",
                      ],
                    ]}
                  />
                </>,
                rich(
                  "**Trendi kontrol et:** Kapanış 50 günlük EMA'nın üstünde mi? Değilse **elenir**; EMA hesaplanamıyorsa sonuç **bilinmiyor**.",
                ),
              ].map((item, i) => (
                <li
                  key={i}
                  className="flex gap-3 border-b py-3 last:border-b-0"
                >
                  <span className="grid size-6 shrink-0 place-items-center rounded-sm bg-muted text-xs font-medium text-muted-foreground">
                    {i + 1}
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-3">
                    {item}
                  </div>
                </li>
              ))}
            </ol>
            <p>
              Sıralama, trend kontrolünden önce yapılır. Yani ilk üçteki bir
              hisse trend kontrolünden geçemezse dördüncü sıradaki hisse onun
              yerine geçmez.
            </p>
            <p>
              Sektörlerin kendisi elenmez. Güçlü sektörü seçmek insanın işidir;
              sistem sektör gücünü yalnızca gösterir.
            </p>
          </Panel>

          <Panel
            step="4"
            title="Bağlam Bilgileri"
            subtitle="Her hisse için gösterilir; eleme yapmaz, sıralamayı etkilemez"
            context
          >
            <Table
              head={["Gösterilen", "Hesap"]}
              rows={[
                ["EMA9 ve EMA21'e uzaklık", "Kapanış / EMA − 1"],
                ["RVOL50", "Bugünkü hacim / önceki 50 günün ortalama hacmi"],
                [
                  "ADR%20 ve ATR%20",
                  "**ADR%20:** son 20 günün (en yüksek / en düşük − 1) ortalaması.\n**ATR%20:** ATR20 / kapanış.",
                ],
                [
                  "Piyasaya göre güç",
                  "Hissenin 60 günlük getirisi − QQQ'nun 60 günlük getirisi",
                ],
                [
                  "En büyük sıçrama",
                  "Son 60 gündeki en büyük tek günlük yüzde getiri, bu günün tarihi ve o günkü RVOL50 (haberle gelen bir sıçramanın fiyattaki izi)",
                ],
                [
                  "Sektör ETF'inde yükselen günlerin hacim payı",
                  "Sektör ETF'inin son 20 gününde: yükselen günlerin dolar hacmi / (yükselen + düşen günlerin dolar hacmi). Fiyatın değişmediği günler hesaba katılmaz.",
                ],
                [
                  "Sektör gücü ve genişlik",
                  "**Güç:** sektör ETF'inin 20 günlük getirisi − SPY'ın 20 günlük getirisi.\n**Genişlik:** sektördeki hisselerden 50 günlük basit ortalamanın üstünde kapananların oranı.",
                ],
                [
                  "Taban genişliği",
                  "(Son 20 günün en yükseği − en düşüğü) / kapanış",
                ],
                [
                  "Oynaklık daralması ve hacim kuruması",
                  "**Daralma:** ATR5 / ATR20.\n**Kuruma:** son 5 günün ortalama hacmi / son 20 günün ortalama hacmi.",
                ],
                [
                  "Birikim oranı",
                  "Hissenin son 20 gününde: yükselen günlerin dolar hacmi / (yükselen + düşen günlerin dolar hacmi)",
                ],
                ["Pivota uzaklık", "(Pivot − kapanış) / pivot"],
              ]}
            />
            <Note>
              **Sistemin hesaplamadığı, insanın grafikte kendisinin bakacağı
              konular:** Brent petrol, ABD 10 ve 2 yıllık tahvil faizleri,
              formasyonlar, yükselen tepe ve dipler, fiyatın EMA'lara ve VWAP'a
              "saygı" göstermesi, 15 dakikalık grafik.
            </Note>
          </Panel>

          <Panel
            step="5"
            title="Kurulumun Sabitlenmesi"
            subtitle="Her hisse için"
          >
            <Table
              ids
              head={["#", "Kontrol", "Sonuç"]}
              rows={[
                [
                  "5a",
                  "Adım 3'ten geçti mi?",
                  "Elendiyse **elenir**; bilinmiyorsa sonuç **bilinmiyor**.",
                ],
                ["5b", "Adım 2'den geçti mi?", "Aynı şekilde."],
                [
                  "5c",
                  "Bilinen bütün bölünmeler fiyat serisine işlenmiş mi ve ertesi seansa kadar yeni bir bölünme yok mu?",
                  "Değilse **elenir**. Bölünme verisinin kaynağı yoksa sonuç **bilinmiyor**.",
                ],
                [
                  "5d",
                  "Takvimde ertesi seans var mı?",
                  "Yoksa sonuç **bilinmiyor**.",
                ],
                [
                  "5e",
                  "Pivot, taban dibi ve ATR20 hesaplanabiliyor mu?",
                  "Hesaplanamıyorsa sonuç **bilinmiyor**.",
                ],
              ]}
            />
            <p>
              base_reclaim_v1 kurulumunda eleme yapan sektör seçimi, sıkışma
              ölçüleri, birikim oranı ve "pivota en fazla yüzde 3 uzaklık" şartı
              burada eleme yapmaz.
            </p>
            <p className="flex items-center gap-2 font-semibold">
              <Lock aria-hidden="true" className="size-4 text-primary" />
              Sabitlenen Değerler
            </p>
            <p>
              Bütün kontrollerden geçen hisse için aşağıdaki değerler
              sabitlenir. Ertesi gün ne olursa olsun bu değerler değişmez.
            </p>
            <Table
              head={["Değer", "Hesap"]}
              rows={[
                ["Pivot", "Son 20 günün en yükseği"],
                ["Taban dibi", "Son 20 günün en düşüğü"],
                ["Bant", "Pivot ± 0,1 × ATR20"],
                [
                  "Tarama gününün dibi",
                  "Tarama gününün en düşük fiyatı; sinyalle birlikte gösterilir",
                ],
                [
                  "Geçerlilik",
                  "Yalnızca ertesi seans; seansın kapanışında sona erer",
                ],
              ]}
            />
          </Panel>
        </section>
      </CardContent>
    </Card>
  );
}
