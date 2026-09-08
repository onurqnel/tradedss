# swing-trade

[Tasarım belgesinde](swingtrade-system-design.md) tanımlanan karar destek
sistemi için MVP iskeleti. Hesaplama motoru Python'dır. Bu depo şu anda tipleri,
modül yer tutucularını, `decimal-v1`/`utc-v1` politika modüllerini ve sözleşme
testlerini, yerel altyapıyı, minimum CI'ı, React/FastAPI sunum iskeletini ve
geliştirici kontrollerini içerir. Henüz hesaplama veya veri alma davranışı yoktur.

Sıradaki uygulama hedefi tasarımın 9. bölümüdür: yerel sentetik veri, Python CLI,
PostgreSQL, deterministik replay ve statik HTML/JSON raporları.

## Mevcut durum

| Katman | Hazır olan | Eksik olan |
|---|---|---|
| Sunum | `web/` React ekranı, `src/swing/api/` FastAPI servisi, bağlantı kontrolü ve Playwright yapılandırması | Gerçek izleme listesi/sinyal sonuçları; `web/tests/` senaryoları mevcut çalışma ağacında yok ([#8](https://github.com/onurqnel/swing-trade/issues/8)) |
| Geliştirme altyapısı | Python/npm kilit dosyaları, statik kontroller, `make test` pytest sözleşme testleri, push/PR için `make check` ve `make test` çalıştıran CI, web derlemesi ve PostgreSQL Compose ayarları | Uygulama tabloları ve veritabanı adapter'ı |
| Çekirdek | Modül sınırları, ham/hesaplanmış veri tipleri, `numeric.py` (`decimal-v1`) ve `timebase.py` (`utc-v1`) politika modülleri, çıkarım şeması taslağı | Politika fonksiyonlarının giriş sınırına bağlanması (#1), sürümlü seans takvimi ([#7](https://github.com/onurqnel/swing-trade/issues/7)), veri yükleme, sayısal hesaplama, replay ve rapor üretimi |

İş sırası [geliştirme planında](devplan.md), kararlar
[mimari kararlar belgesinde](docs/architecture-decisions.md) tutulur.

## Yerel geliştirme

CPython 3.14, uv 0.12.10 ve `web/package.json` içindeki
`^20.19.0 || >=22.12.0` aralığını karşılayan Node.js ile uyumlu npm kullanın.
Docker ve Compose yalnız veritabanı yapılandırmasını
doğrulamak veya ileride veritabanı üzerinde çalışmak için gerekir.

```sh
make install
make check
make test
make web-build
```

`make install`, Python için `uv.lock` ile donmuş kurulum, web için
`web/package-lock.json` üzerinden `npm ci` çalıştırır; paket indirebilir.
`make check`, Ruff, strict mypy, yapılandırma, strict TypeScript, Oxlint ve
Prettier kontrollerini kapsar; yalnız statik kontrollerdir.
`make test`, `tests/reference/` altındaki `decimal-v1` ve `utc-v1` sözleşme
testlerini pytest ile çalıştırır. Bu hedef bilerek `make check`'e bağlı değildir;
testler başarısız olursa ya da hiç test toplanmazsa (pytest çıkış kodu 5)
başarısız olur. Geçen testler sayısal motoru, veritabanını veya replay'i
doğrulamaz; yalnız iki politika modülünün sözleşmesini sabitler. Aynı üç adım
(`make install`, `make check`, `make test`) push ve pull request için
`.github/workflows/ci.yml` içinde çalışır.
`make web-build`, `web/dist/` çıktısını üretir.
Kurulumdan sonra bu kontroller harici servislere ihtiyaç duymaz.
Yalnız bir ortamı kurmak için `make python-install` veya `make web-install`
kullanılabilir. `make check` tarayıcı testlerini çalıştırmaz; bunların komutu
`make web-test` olur.

Metinden zaman okuyan tek `utc-v1` girişi `timebase.py` içindeki
`parse_instant_text` fonksiyonudur. Yalnız `YYYY-MM-DDThh:mm:ss[.f](Z|±hh:mm)`
biçimini kabul eder ve sonucu UTC'ye normalize eder. Altıdan fazla kesir basamağı,
offset taşımayan (naive) metin, boşluk ayırıcı, virgül kesri, temel biçim, saniyesiz
saat, `24:00` ve `+05:60` gibi sessizce yeniden yazılacak değerler `TimePolicyError`
ile reddedilir; hiçbir girdi kesilmez, tamamlanmaz veya düzeltilmez ve ham metin
çağıranda kalır. Bu fonksiyon henüz ingestion sınırına bağlanmamıştır; bağlama #1'in
işidir.

İki ayrı terminalde, depo kökünden:

```sh
make api-dev
```

```sh
make web-dev
```

- Arayüz: `http://127.0.0.1:5173/`
- API liveness: `http://127.0.0.1:8001/api/health`
- OpenAPI: `http://127.0.0.1:8001/api/openapi.json`
- API dokümanı: `http://127.0.0.1:8001/api/docs` (Swagger UI varlıkları CDN'den yüklenir)

Sunucuları Ctrl-C ile durdurun. İkisi de yalnız loopback dinler; üretim sunucusu
değildir. Port doluysa `make API_PORT=8002 api-dev` ve
`make API_PORT=8002 WEB_PORT=5174 web-dev` kullanın. Vite dolu porttan otomatik
olarak başka porta geçmez.

React, göreli `/api` isteklerini Vite proxy'si üzerinden FastAPI'ye gönderir.
UI bağlantı kontrolü, hata/yeniden deneme ve gerçek veri bulunmadığını belirten
bir görünüm içerir. API'nin `status=ok`, `scope=api`, `mode=scaffold` yanıtı
yalnız HTTP servisinin çalıştığını belirtir. PostgreSQL, ingestion veya hesaplama
hazır sayılmaz; izleme listesi/sinyal endpoint'i ve uydurma piyasa verisi yoktur.
Tarayıcı yanıtı Zod ile doğrular; bağlantı kontrolünün zaman aşımı 5 saniyedir.

Playwright yapılandırması hazırdır; ancak `web/tests/` dizini yoktur. 2026-09-08'de
`make web-test` fiilen çalıştırıldı: Playwright API sunucusunu başlattı, sonra
`Error: No tests found` ile sıfır dışı çıkış verdi. Senaryoların yazımı
[#8](https://github.com/onurqnel/swing-trade/issues/8) içinde izlenir. Önceki
8 başarılı senaryo [çalışma kaydında](docs/worklog.md) tarihsel sonuç olarak
korunur; bugünkü çalışma ağacının test kapsamı sayılmaz.

Senaryolar `web/tests/` altında tekrar mevcut olduğunda, Chromium kurulumu ve
tarayıcı testi için:

```sh
npm --prefix web exec -- playwright install chromium
make web-test
```

Playwright, `.venv` içindeki Python ile API'yi `18001`, Vite'ı `15173` portunda
başlatıp test bitince kapatacak şekilde yapılandırılmıştır. Senaryoların
masaüstü/mobil görünüm, gerçek proxy/API bağlantısı, hata sonrası yeniden deneme,
yanıt doğrulaması ve zaman aşımını kapsaması beklenir. Çıktı konumu
`web/test-results/` olur; sunum testleri çekirdek motoru doğrulamaz.
Test portlarının ikisi de boş olmalıdır; Playwright mevcut bir sunucuyu yeniden
kullanmaz. `API_PORT` ve `WEB_PORT` yalnız geliştirme komutlarını etkiler.

Eski `make dev` komutu hâlâ `http://127.0.0.1:8000/` üzerinde yalnız
`src/swing/reporting/static/` yer tutucusunu sunar. React veya API'yi başlatmaz.

`make compose-check`, veritabanı yapılandırmasını gizli olmayan bir test değeriyle
doğrular ve container başlatmaz. İleride veritabanı geliştirmesi için
`.env.example` dosyasını izlenmeyen `.env` dosyasına kopyalayın, özel bir yerel
veritabanı parolası girin ve `docker compose up -d db` çalıştırın. Veritabanı
tabloları ve migration çalıştırıcısı henüz uygulanmadı. Yerel veriyi silmek
istemiyorsanız `docker compose down -v` komutundan kaçının. `docker compose`
eklentisi kurulu değilse bağımsız bir Compose ikilisi `COMPOSE` ile verilebilir;
yalnız yapılandırma doğrulanır, container başlatılmaz. Eklenti, sağlama toplamı
doğrulanmış bir Compose ikilisinin `~/.docker/cli-plugins/docker-compose` yoluna
kopyalanmasıyla da kurulabilir; Docker CLI bu kullanıcı dizinini otomatik tanır.

Araç konumlarını `UV`, `NPM`, `COMPOSE` ile ezebilirsiniz. Bu çalışma alanında
geçici araçlarla örnek:

```sh
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install
make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check
make UV=.tools/bootstrap/bin/uv api-dev
make NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' web-dev
# docker compose eklentisi yoksa:
make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check
```

`.tools/` Git'e dahil değildir; yeni bir checkout'ta normal araç kurulumunu kullanın.

## Yerleşim

| Yol | Sorumluluk |
|---|---|
| `src/swing/ingestion/` | Piyasa/metin adapter sınırları; güvenilmeyen girdi kuralları |
| `src/swing/calculation/` | Saf Python motor sınırı, ayrı ham/hesaplanmış tipler, `numeric.py` (`decimal-v1`) ve `timebase.py` (`utc-v1`) politika modülleri |
| `src/swing/replay/` | Gelecekte aynı motorun manifest tabanlı yeniden kullanımı |
| `src/swing/reporting/` | Gelecekte rapor üretimi; statik geliştirme yer tutucusu |
| `src/swing/infrastructure/` | Sade veritabanı ve yerel arşiv adapter sınırları |
| `src/swing/api/` | FastAPI uygulama fabrikası, liveness route'u ve HTTP şemaları |
| `web/` | React/TypeScript, Vite proxy'si, HTTP istemcisi ve Playwright yapılandırması |
| `migrations/`, `schemas/` | Veritabanı migration kuralları ve taslak çıkarım şeması |
| `setups/`, `fixtures/demo/` | Gelecekteki kurallar ve bağımsız fixture'lar için belgelenmiş konumlar |
| `tests/reference/` | Elle yazılmış beklenen değerlerle `decimal-v1`/`utc-v1` sözleşme testleri; motor davranışı testi yok |
| `tests/typecheck/`, `scripts/` | Statik tip sınırı ve yapılandırma kontrolleri |
| `web/tests/` | Playwright yapılandırmasının beklediği senaryo dizini; şu anda mevcut değil |
| `compose.yaml`, `.env.example` | Yerel PostgreSQL ve sır içermeyen yapılandırma şablonu |
| `AGENTS.md`, `.codex/config.toml` | Kapsamlı Codex kuralları ve devre dışı GitHub MCP şablonu |

Sabit tasarım seçimleri, varsayımlar ve ertelenen bileşenler için
[mimari kararlar](docs/architecture-decisions.md) belgesine; gerçek doğrulama
sonuçları için [çalışma kaydına](docs/worklog.md) bakın. Tasarımdaki gelecekteki
`swing demo`, `swing replay` ve `swing verify` CLI komutları henüz kaydedilmedi
ve uygulanmadı.

Hedef veri akışı: Python hesaplar → PostgreSQL saklar → FastAPI sunar → React
gösterir. Şu anda yalnız React → FastAPI bağlantısı çalışır; kalan oklar çekirdek
MVP uygulamasını bekler. API ve web, sayısal motorun ikinci bir uygulamasını içermez.
