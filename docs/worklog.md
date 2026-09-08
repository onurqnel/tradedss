# İskelet çalışma kaydı

Bu dosya kronolojik doğrulama kaydıdır. Önceki bölümlerdeki komutlar, araç
sürümleri ve sayılar ilgili çalıştırmayı anlatır; güncel kurulum yönergesi
[README](../README.md), mevcut kapsam [mimari kararlar](architecture-decisions.md)
ve [geliştirme planı](../devplan.md) içindedir.

## 2026-09-07

- Dosyaları değiştirmeden önce tasarımın 481 satırının tamamı okundu; README,
  mevcut prompt, depo durumu ve geçerli talimatlar incelendi.
- Mevcut framework/yapılandırma çakışması bulunmadı. Tasarım ve prompt önceden
  var olan izlenmeyen kullanıcı dosyalarıydı; korundular.
- Python paket sınırları, ham/hesaplanmış tip sözleşmeleri, yerel PostgreSQL
  yapılandırması ve geliştirici kontrol yapısı oluşturuldu.

### Doğrulama

- Başta boş olan `.venv` içine CPython 3.14.7 ve uv 0.12.10 ile kurulum yapıldı.
  `uv.lock` çözümlenen ortamı kaydeder. `uv lock --check --offline` geçti;
  `uv pip check` kurulu 16 paketin tamamını uyumlu bildirdi. Belgelenen donmuş
  kurulum komutu `make UV=.tools/bootstrap/bin/uv install` da geçti.
- `make UV=.tools/bootstrap/bin/uv check` geçti: Ruff 0.16.6 lint/format
  kontrolleri, 13 kaynak dosyasının mypy 1.20.2 ile strict kontrolü (negatif tip
  sınırı fixture'ı dahil) ve üç TOML dosyası ile JSON şemasının yerel ayrıştırması.
- `make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check`, Compose 5.5.0
  ile geçti. İndirilen binary, yayınlanan SHA-256 checksum ile eşleşti. Docker
  image çekilmedi, container başlatılmadı ve veritabanına bağlanılmadı.
- `make UV=.tools/bootstrap/bin/uv dev` loopback üzerinde açıldı.
  `http://127.0.0.1:8000/` için GET isteği HTTP 200 ve açık iskelet yer tutucusu
  döndürdü. Sunucu kontrolden sonra durduruldu; bu bir uygulama/API testi değildir.
- `git diff --check` geçti. Ignore kontrolleri yerel ortam dosyalarını, kimlik
  bilgilerini, yerel Codex yapılandırmasını, virtual environment'ları, cache'leri
  ve üretilen çıktıları kapsadı. Kök `AGENTS.md` 45 satırdır.
- Yalnız yapılandırma ve geliştirici araçları çalıştı; iş mantığı veya sağlayıcı
  API çağrısı çalışmadı. Commit, push, PR, Actions veya Cloud otomasyonu
  oluşturulmadı.

uv ve Compose ortamda yoktu. Geçici araçlar yok sayılan `.tools/` dizinindedir;
global kurulum değiştirilmedi. Paket indirmeleri, korumalı `.codex` şablon yazımı,
loopback doğrulaması ve GitHub erişimi platformun sandbox onaylarını gerektirdi.
Compose indirme konumu [resmî kurulum kılavuzunu](https://docs.docker.com/compose/install/linux/)
izler; kontrol tarihi 2026-09-07. Kalıcı kurulum için alışılmış geliştirici
araçlarını kurun veya bu çalışma alanında yukarıdaki açık `UV`/`COMPOSE` ezmelerini
kullanın.

### Oluşturulan GitHub issue'ları

`origin` değerinin `onurqnel/swing-trade` olduğu, issue'ların açık olduğu, deponun
arşivlenmediği ve mevcut kimliğin yazma erişimine sahip olduğu doğrulandı.
Oluşturma öncesinde mevcut issue dönmedi. Altı issue gövdesinin tamamı kapsam,
kabul ölçütleri, bağımlılıklar ve açık sınırlar içerir; yerel fallback taslaklara
gerek kalmadı. Altı issue da yeniden okundu; başlıkları, bölümleri ve ön koşul
bağlantıları doğrulandı.

| Öncelik | Issue | Bağımlılıklar |
|---|---|---|
| P0 | [#1 — Veri/zaman sözleşmeleri ve çekirdek PostgreSQL şeması](https://github.com/onurqnel/swing-trade/issues/1) | Yok |
| P0 | [#2 — Sentetik fixture'lar ve idempotent yerel ingestion](https://github.com/onurqnel/swing-trade/issues/2) | #1 |
| P0 | [#3 — Günlük Python hunisi ve sürümlü setup](https://github.com/onurqnel/swing-trade/issues/3) | #1, #2 |
| P0 | [#4 — Kapalı bar toplama ve reclaim replay](https://github.com/onurqnel/swing-trade/issues/4) | #2, #3 |
| P1 | [#5 — Çevrimdışı demo CLI ve köken bağlantılı raporlar](https://github.com/onurqnel/swing-trade/issues/5) | #3, #4 |
| P1 | [#6 — Point-in-time replay ve çevrimdışı kabul seti](https://github.com/onurqnel/swing-trade/issues/6) | #2, #3, #4, #5 |

## 2026-09-07: React/FastAPI sunum iskeleti

- Kullanıcının açık isteğiyle `web/` ve `src/swing/api/` oluşturuldu. Mimari
  kararlar, geliştirme planı, README ve kapsam talimatları güncellendi.
- FastAPI uygulama fabrikası, ayrı HTTP şeması ve `/api/health` eklendi.
  API'nin çalışması veritabanı veya hesaplama hazırlığı olarak sunulmaz.
- React/TypeScript ekranı, Vite `/api` proxy'si, Zod yanıt doğrulaması ve
  bağlantı kontrolü/yeniden deneme/zaman aşımı durumları eklendi. Eksik veriye
  fiyat, adet, tarih, aday veya sinyal uydurulmadı.
- `make install` iki kilit dosyasından kurulum yapar. `make check` web statik
  kontrollerini de içerir. `api-dev`, `web-dev`, `web-build`, `web-test` eklendi;
  eski statik `make dev` ve Compose yapılandırması korundu.

### Doğrulama

- `make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install`
  geçti. `uv.lock` 29 paket çözümler; `npm ci` 36 web paketi kurdu.
- Mevcut Node 20.20.2 ile sistem npm 12 uyumsuz olduğundan npm 10.9.4 yalnız
  yok sayılan `.tools/npm/` altına kuruldu; global Node/npm değiştirilmedi.
- Aynı araç ezmeleriyle `make check` geçti: Ruff lint/format, 17 Python kaynak
  dosyasında strict mypy, TOML/JSON kontrolleri, strict TypeScript, Oxlint ve
  Prettier. `uv lock --check --offline` geçti.
- `make web-build` geçti; React 19, Vite 8.2.2 ve TypeScript 6 ile `web/dist/`
  üretildi. Bağımlılıklar `web/package-lock.json` ile sabittir.
- `make web-test` geçti: Playwright 1.63.0 / Chromium 1243 ile 8 test, 11,3 saniye.
  Masaüstü ve mobilde gerçek API/proxy, bilinmeyen veri görünümü, hatadan dönüş,
  yanlış HTTP sözleşmesi ve 5 saniyelik zaman aşımı doğrulandı. Ekran görüntüleri
  incelendi; yatay taşma veya içerik çakışması görülmedi.
- Başlangıçtaki tarayıcı testi sandbox port kısıtı nedeniyle çalışmadı; izinli
  çalıştırmada eksik Chromium tespit edildi ve standart Playwright kurulumu
  tamamlandıktan sonra testler geçti. Test sunucuları test sonunda kapandı.
- `make api-dev` ve `make web-dev` araç ezmeleriyle başlatıldı. Geliştirme
  sunucuları yalnız `127.0.0.1:8001` ve `127.0.0.1:5173` dinliyor. Web üzerinden
  `/api/health` isteği `status=ok`, `scope=api`, `mode=scaffold` döndürdü.
- `git diff --check` geçti. Web bağımlılıkları, build/test çıktıları ve geçici
  araçların Git dışında kaldığı doğrulandı. Kök `AGENTS.md` 49 satırdır.

Paket/tarayıcı indirmeleri ve loopback sunucuları platform sandbox izinleriyle
çalıştırıldı. PostgreSQL başlatılmadı; gerçek veri, sayısal hesaplama, ingestion,
replay, broker veya harici sağlayıcı çağrısı yapılmadı. Bu doğrulama çekirdek
MVP'nin uçtan uca kabulü değildir. Commit, push veya harici otomasyon eklenmedi.

## 2026-09-07: Dokümantasyon eşitleme

- README, geliştirme planı, sistem tasarımı, mimari kararlar ve kök talimatlar
  React/FastAPI iskeletinin mevcut kapsamıyla eşleştirildi. Şema, migration ve
  sayısal referans belgeleri sunum katmanının sınırlarıyla güncellendi.
- Tasarımdaki eski dizin örnekleri `src/swing/calculation/` ve
  `docs/architecture-decisions.md` ile eşleştirildi. İlk operasyon önerileri
  tarihsel bağlamıyla işaretlendi; mevcut otomasyon ertelemeleri açıklandı.
- Hazır sunum bağlantısı ile uygulanmamış veri yükleme, PostgreSQL adapter'ı,
  hesaplama, replay ve gerçek sonuç API'leri ayrı belirtildi. Kod değiştirilmedi.
- İnceleme sırasında `web/tests/` dizini bulunmadı. Playwright test listeleme
  komutu `No tests found`, 0 dosya ve 0 test bildirdi. Yapılandırma ve Make hedefi
  hâlâ mevcut; önceki 8 başarılı testin kaydı bugünkü kapsam olarak sunulmadı.
- `make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' check`
  geçti. Markdown değişiklikleri için tarayıcı testleri veya web derlemesi yeniden
  çalıştırılmadı; `make check` eksik tarayıcı senaryolarını denetlemez.
- Markdown ayrıştırıcısıyla 16 belgedeki 24 yerel bağlantı hedefi doğrulandı;
  `git diff --check` geçti. Kök `AGENTS.md` 50 satırla sınırın altındadır.

## 2026-09-07: GitHub yayını hazırlığı

- Kullanıcı issue açıklamalarının güncellenmesini ve yerel iskeletin commit/push
  ile `onurqnel/swing-trade` deposuna aktarılmasını onayladı. `main` ile
  `origin/main` aynı başlangıç commit'indeydi; `git fetch origin` sonrasında
  ayrışma yoktu.
- Altı açık issue'nun güncel metinleri okundu. Yeni metinler React/FastAPI
  iskeletini, iki kilit dosyasını, kurulum/geliştirme komutlarını ve eksik
  `web/tests/` senaryolarını açıklayacak şekilde hazırlandı. Çekirdek kabul
  ölçütleri ve issue bağımlılıkları birebir korundu.
- `make check` (yerel UV/NPM araç ezmeleriyle), `make web-build`,
  `make compose-check` ve `uv lock --check --offline` geçti. Tarayıcı senaryoları
  mevcut olmadığı için bu yayında tarayıcı testi başarısı iddia edilmedi.
- Gönderim adayı 56 dosyada yaygın kimlik bilgisi desenleri bulunmadı. GitHub
  MCP şablonunun kapalı olduğu ve yalnız ortam değişkenine başvurduğu doğrulandı.
  `.env`, geçici araçlar, bağımlılıklar, cache ve derleme/test çıktıları yok sayılır.
- `devplan.md` başlangıç yönergesi, depodaki mevcut iskelet üzerinden geliştirme
  yapılacak şekilde güncellendi. İş davranışı veya yeni entegrasyon eklenmedi.

## 2026-09-07: GitHub eşitlemesi tamamlandı

- `5b1f1fd` (`Add Python, FastAPI and React scaffold with development docs`)
  commit'i 56 dosyayla `origin/main` dalına gönderildi. GitHub API üzerinden
  `devplan.md`, `src/`, `web/`, kilit dosyaları ve diğer iskelet yollarının
  varsayılan dalda bulunduğu doğrulandı.
- #1-#6 issue açıklamaları mevcut Python/API/web yapısı, iki paket ortamı,
  güncel Make komutları ve tarayıcı testi eksiğiyle eşitlendi. Yalnız yerelde
  bulunan, gönderilmemiş bir iskelet varsayımı kaldırıldı.
- Güncellemeden önce issue metinlerinin hazırlık sırasında okunan sürümlerle
  aynı olduğu kontrol edildi. Sonrasında altı gövdenin tamamı tekrar okunup
  hazırlanan metinlerle karşılaştırıldı; başlıklar ve açık durumlar korundu.
- Çekirdek kabul ölçütleri ve bağımlılıklar değiştirilmedi. Sunum iskeleti
  çekirdek MVP'nin tamamlanması olarak sayılmadı; sıradaki uygulama işi #1.
- `web/tests/` eksikliği hem yayımlanan belgelerde hem issue bağlamında açıktır.
  Bu işlem sırasında yeni test sonucu, veritabanı bağlantısı veya sayısal
  hesaplama başarısı iddia edilmedi.

## 2026-09-08: #1 öncesi sayısal/zaman kararları ve minimum CI

- `decimal-v1`: 28 anlamlı basamak, açık context/trap listesi, `ROUND_HALF_EVEN`,
  sözleşme sınırında sekiz ondalık basamak ve kanonik JSON/hash gösterimi
  kararlaştırıldı. `utc-v1`: tz-aware zorunluluğu, naive reddi, UTC normalizasyonu,
  sabit mikrosaniye gösterimi ve DST sınırı kaydedildi. Çalışma zamanı uygulaması
  ile bağımsız referans kontrolleri #1'in motor öncesi kabul koşuludur.
- Ruff'a `DTZ` eklendi. Tek `.github/workflows/ci.yml`, push/PR üzerinde
  kilitli `make install` sonrası yalnız `make check` çalıştıracak şekilde eklendi.
  Kök kurallar, geliştirme planı ve sistem tasarımı bu dar CI kapsamıyla eşitlendi.
- `make UV=.tools/bootstrap/bin/uv NPM='node .tools/npm/node_modules/npm/bin/npm-cli.js' install`
  geçti. İlk deneme sandbox DNS kısıtıyla PyPI'a ulaşamadı; onaylı ağ erişimiyle
  tekrar çalıştırma başarılı oldu. Kilit dosyaları değişmedi.
- Aynı UV/NPM araç ezmeleriyle `make check` geçti: Ruff lint/format, 17 kaynak
  dosyasında strict mypy, TOML/şema ve TypeScript/Oxlint/Prettier kontrolleri.
  Yerel Node.js sürümü 20.20.2'dir; CI yapılandırması Node.js 24 kullanır.
- Ruff'a stdin üzerinden verilen üç naive örnek beklenen `DTZ001`, `DTZ005`,
  `DTZ003` hatalarını üretti; `datetime.now(UTC)` örneği geçti. Bunlar linter
  yapılandırmasının kontrolleridir, veri tiplerinin çalışma zamanı testi değildir.
- `node web/node_modules/prettier/bin/prettier.cjs --check .github/workflows/ci.yml`
  YAML ayrıştırma/biçimlendirme kontrolünü geçti. `git diff --check` geçti;
  kök `AGENTS.md` 54 satırla sınırın altındadır.
- GitHub runner'ında workflow çalıştırılmadı; commit/push veya issue güncellemesi
  yapılmadı. #1'in uygulamasına başlanmadı. Mevcut README değişikliği ve
  `.obsidian/` korundu. Web/Compose değişmediğinden derleme, tarayıcı ve Compose
  kontrolleri yeniden çalıştırılmadı.

## 2026-09-08: `decimal-v1` ve `utc-v1` politika kodu, pytest altyapısı

- İki karar koda çevrildi. `src/swing/calculation/numeric.py`: `numeric_context()`
  (prec 28, `ROUND_HALF_EVEN`, beş trap), `numeric_localcontext()`,
  `to_policy_decimal()`, `quantize_contract_value()`, `canonical_numeric_text()`.
  `src/swing/calculation/timebase.py`: `to_utc_instant()`,
  `to_optional_utc_instant()`, `canonical_instant_text()`,
  `reject_ambiguous_local_time()`. `types.py` değiştirilmedi.
- Kodu yazmadan önce CPython 3.14.7 üzerinde ölçülen ve tasarımı belirleyen üç
  davranış: (1) `Decimal("NaN").quantize(...)` politika context'inde **hata
  vermez**, sessizce `NaN` döndürür — bu yüzden `is_finite()` reddi açık yazıldı;
  (2) `decimal.InvalidOperation` bir `ArithmeticError`'dır, `ValueError` değildir —
  bu yüzden her `DecimalException` `NumericPolicyError`'a çevrilir; (3)
  `astimezone(UTC)`, belirsiz veya var olmayan yerel saatleri sessizce `fold=0`
  ile çözer — bu yüzden PEP 495 kontrolü ayrı bir fonksiyona alındı.
- pytest 8.4.2 `[dependency-groups] dev` içine eklendi. `uv lock` 34 paket çözdü
  ve `colorama`, `iniconfig`, `pluggy`, `pygments`, `pytest` ekledi.
  `[tool.pytest.ini_options]`: `minversion = "8.4"`, `testpaths = ["tests"]`,
  `addopts = ["--strict-markers", "--strict-config"]`. Maskeleme kullanılmadı.
- `make test` hedefi eklendi ve `.PHONY` listesine yazıldı. `check` hedefine
  **bağlanmadı**: `check` bu depoda statik kontrol kapısı olarak belgelenmiştir ve
  çalışma zamanı testlerini içine gizlemek CI log'unda hata atfını kaybettirir.
  `.github/workflows/ci.yml` ayrı bir `Test` adımı aldı.
- `[tool.mypy] files` listesine `tests/reference` eklendi. `warn_unused_ignores`
  sayesinde iki `# type: ignore[arg-type]` satırı canlı statik iddia oldu:
  `to_policy_decimal(1.5)` ve `to_policy_decimal(raw.raw_value_text)`. İkincisi
  `tests/typecheck/trust_boundary.py`'a eklendi; mevcut üç negatif satır
  değiştirilmedi. Bu ret, `MarketDecimalText` `NewType`'ı sayesinde çalışıyor.

### Doğrulama (yerel UV/NPM araç ezmeleriyle, çıkış kodlarıyla)

| Komut | Çıkış kodu | Sonuç |
|---|---|---|
| `make install` | 0 | pytest 8.4.2 dahil 5 paket kuruldu; `npm ci` 36 paket |
| `make check` | 0 | Ruff lint + format, **21 kaynak dosyasında** strict mypy `Success`, TOML/şema, web statik kontrolleri |
| `make test` | 0 | `collected 58 items` → `58 passed in 0.09s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | Boşluk hatası yok |

- Kabul ölçütü olarak boş toplama bir kez fiilen denendi: iki test dosyası geçici
  olarak taşındıktan sonra `make test` çıktısı `collected 0 items` /
  `no tests ran` ve `make: *** [Makefile:24: test] Error 5` oldu; `make` çıkış
  kodu 2, ham pytest çıkış kodu 5 ölçüldü. Dosyalar hemen geri konuldu ve
  `make test` yeniden 58 test topladı. Yani boş test ağacı CI'da başarısızlıktır.
- Sürümler: CPython 3.14.7, uv 0.12.10, pytest 8.4.2, Ruff 0.16.6, mypy 1.20.2,
  yerel Node.js 20.20.2 (CI Node.js 24 kullanır).
- İlk `make check` denemesi iki `E501` ve bir `ruff format` farkıyla başarısız
  oldu; düzeltildikten sonra geçti. Bu kayıt yalnız ilk geçen çalıştırmayı değil,
  gerçekte olan sırayı gösterir.
- Web, Compose ve tarayıcı tarafı değişmediğinden `make web-build`,
  `make web-test` ve `make compose-check` yeniden çalıştırılmadı. GitHub
  runner'ında workflow çalıştırılmadı; commit veya push yapılmadı.
- Bu testler politika sözleşmesini sabitler. Sayısal motor, ingestion, veritabanı,
  replay ve rapor davranışı hâlâ yoktur; `tests/reference/` içinde iş davranışı
  testi bulunmuyor.

## 2026-09-08: `utc-v1` ISO 8601 ayrıştırıcısı, ertelenmiş kontroller, commit ve CI

- `src/swing/calculation/timebase.py` iki değişiklik aldı. (1) `parse_instant_text()`:
  `YYYY-MM-DDThh:mm:ss[.f](Z|±hh:mm)` metnini tek bir çapalı düzenli ifadeyle
  (`re.fullmatch`) denetler, sonra `datetime.fromisoformat` ile takvimi doğrular ve
  `to_utc_instant()` ile UTC'ye normalize eder. Altıdan fazla kesir basamağı,
  offset taşımayan metin ve dilbilgisi dışı her biçim `TimePolicyError` verir;
  `fromisoformat`'ın `ValueError`'ı da aynı tipe çevrilir (`from error`).
  (2) `to_utc_instant()` içindeki `astimezone(UTC)` çağrısı `OverflowError`'ı
  `TimePolicyError`'a çevirir. `types.py`, `tests/typecheck/trust_boundary.py` ve
  ADR'nin `decimal-v1`/`utc-v1` metinleri değiştirilmedi. Fonksiyon henüz hiçbir
  yerden çağrılmıyor; ingestion sınırına bağlanması #1'in işi.
- Kodu yazmadan önce CPython 3.14.7 üzerinde ölçülen ve tasarımı belirleyen
  davranışlar: (1) `fromisoformat("…30.1234567Z")` ve dokuz basamaklı kesir sessizce
  `microsecond=123456` verir — bu yüzden kesir basamağı `fromisoformat`'tan önce
  sayılır; (2) boşluk ayırıcı, virgül kesri (`,123456`), saniyesiz `T13:45Z`, temel
  biçim `20260908T134530Z`, hafta tarihi `2026-W37-2T…`, `+0530`, `+05` ve
  `+05:30:15` offset'leri kabul edilir — hepsi dilbilgisi dışı sayılıp reddedildi;
  (3) `+05:60` sessizce `+06:00`, `T24:00:00Z` sessizce ertesi gün `00:00` olur —
  düzenli ifade saati 00–23, offset dakikasını 00–59 ile sınırlar; (4)
  `9999-12-31T23:59:59.999999-01:00` ve `0001-01-01T00:00:00+01:00` ayrışır ama
  `astimezone(UTC)` `OverflowError` fırlatır; `OverflowError` bir
  `ArithmeticError`'dır, `ValueError` değil — mevcut `to_utc_instant()` bunu
  sızdırıyordu, bu oturumda kapatıldı; (5) `-00:00` UTC olarak okunur ve kabul
  edildi, çünkü an belirlidir (RFC 3339 yalnız yerel offset'in bilinmediğini söyler).
- Boşluk ayırıcı kararı: **reddedilir**. `utc-v1` tek bir değişim dilbilgisi tanımlar;
  boşluk kanonik biçim değildir ve ISO 8601'in kendisinde yoktur (yalnız RFC 3339
  tolere eder), ham metin korunduğu için reddetmek kayıpsızdır. Testle sabitlendi.
  Altıdan az kesir basamağı ondalık kesir olarak kabul edilir (`.1` → 100000 µs);
  bu kesme değil, kesrin anlamıdır.
- Testler TDD sırasıyla yazıldı ve her adım fiilen izlendi. Kırmızı 1: taşma testi
  mevcut kodla `OverflowError: date value out of range` ile düştü (`2 failed, 17
  passed`). Yeşil 1: koruma eklendi, `19 passed`. Kırmızı 2: ayrıştırıcı testleri
  `ImportError: cannot import name 'parse_instant_text'` ile toplanamadı. Yeşil 2:
  fonksiyon yazıldı, dosyada `70 passed`. Toplam 58 → 111 (utc 17 → 70; decimal 41
  değişmedi). Beklenen değerler elle yazıldı; yalnız tek bir test `fromisoformat`'ın
  kesme davranışını CPython için sabitler ve bunu docstring'inde söyler.
- Kullanıcı kararları (AskUserQuestion ile alındı): C1 `types.py` giriş doğrulaması
  #1'de kalır — bu oturumda dataclass'lar ve statik sınır değişmedi. C2 sürümlü seans
  takvimi ve tzdata sürümlemesi ayrı göreve bırakıldı; bu oturumdaki ölçüm: `tzdata`
  PyPI paketi kurulu değil, `zoneinfo.TZPATH == ('/usr/share/zoneinfo',)`, `+VERSION`
  dosyası yok, `ZoneInfo("America/New_York")` yükleniyor ama IANA sürümü yerelde
  keşfedilemiyor. C3 birkaç mantıklı commit + push seçildi; `.obsidian/` `.gitignore`'a
  eklendi (`git check-ignore` doğruladı).
- README'ye `parse_instant_text` davranışı ve `COMPOSE` ezme örneği eklendi; dosya
  sonunda önceki oturumdan kalan, girintili ve satır sonu olmayan üç satırlık tekrar
  parçası silindi. `tests/reference/README.md` utc maddesi ve `devplan.md` #1 satırı
  güncellendi. `.codex/config.toml` içindeki `context7` bloğu ADR'de belgelenmiş
  önceki oturum işi olarak commit setine alındı.

### Ertelenmiş kontroller (bu oturumda ilk kez çalıştırıldı, çıkış kodlarıyla)

| Komut | Çıkış kodu | Sonuç |
|---|---|---|
| `make NPM=… web-build` | 0 | `tsc --noEmit` + Vite 8.2.2; 1824 modül, `dist/assets/index-*.js` 254.32 kB |
| `make NPM=… web-test` | 2 (Playwright 1) | Playwright uvicorn'u 18001'de başlattı, sonra `Error: No tests found`; `web/tests/` yok. **Başarı sayılmaz**; senaryo yazılmadı, yazılması kullanıcıya soruldu |
| `make COMPOSE=.tools/docker-compose-linux-x86_64 compose-check` | 0 | Compose v5.5.0 `config --quiet` sessiz geçti |
| `make compose-check` (varsayılan `docker compose`) | 2 (docker 125) | `docker: unknown command: docker compose`; Docker 29.7.2 kurulu, Compose eklentisi yok |

### Doğrulama (yerel UV/NPM araç ezmeleriyle, çıkış kodlarıyla)

| Komut | Çıkış kodu | Sonuç |
|---|---|---|
| `make install` | 0 | `Checked 32 packages`; `npm ci` 36 paket |
| `make check` | 0 | Ruff lint + format (37 dosya değişmedi), **21 kaynak dosyasında** strict mypy `Success`, TOML/şema, web statik kontrolleri |
| `make test` | 0 | `collected 111 items` → `111 passed in 0.06s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | Boşluk hatası yok |

- Sürümler: CPython 3.14.7, uv 0.12.10, pytest 8.4.2, Ruff 0.16.6, mypy 1.20.2,
  yerel Node.js 20.20.2 (CI Node.js 24 kullanır), Vite 8.2.2, Playwright 1.63.0,
  Docker 29.7.2, Compose v5.5.0.
- Yapılmayanlar: `web/tests/` senaryoları yazılmadı ve tarayıcı testi başarı
  sayılmadı; `types.py` giriş doğrulaması #1'e bırakıldı; sürümlü seans takvimi ve
  tzdata sürümlemesi ayrı göreve bırakıldı; `docker compose` eklentisi kurulmadı,
  yerel Compose ikilisiyle ezildi. Politika fonksiyonlarını çağıran üretim kodu
  hâlâ yok.

### Commit, push ve ilk GitHub Actions çalışması

- Çalışma ağacı dosya bazında beş commit'e bölündü (`git add -A` kullanılmadı;
  `.obsidian/` `.gitignore` ile dışarıda kaldı): `ac89209` Ignore Obsidian editor
  state; `90575f6` Record decimal-v1, utc-v1 and minimum CI decisions; `2f23115`
  Add decimal-v1 and utc-v1 policy modules with an ISO 8601 parser; `c2044d8` Add
  pytest reference tests for the decimal-v1 and utc-v1 contracts; `7c0df93` Add a
  minimal CI test step and document the policy work. Tam doğrulama protokolü yalnız
  son durumda çalıştırıldı; ara commit'ler tek tek doğrulanmadı (3. commit'te
  `make test` hedefi henüz yoktur).
- `git push origin main` çıkış kodu 0 (`f264f53..7c0df93`). İlk gerçek CI
  çalışması: <https://github.com/onurqnel/swing-trade/actions/runs/34268012035>,
  `conclusion: success`, iş `make check` 19:16:42Z–19:17:12Z (30 s). Adımlar
  `Install dependencies`, `Check`, `Test` ayrı ayrı `success`. Runner log'u:
  `Using CPython 3.14.7`, `Success: no issues found in 21 source files`,
  `collected 111 items`, `111 passed in 0.44s`. Yani ayrı `Test` adımı GitHub
  runner'ında ilk kez çalıştı ve yerel sayıyla aynı 111 testi topladı.
- Bu kayıt push'tan sonra yazıldığı için ayrı bir commit olarak eklendi ve ikinci
  bir CI çalışması tetikledi; o çalışmanın sonucu bu girişe eklenmemiştir, bir
  sonraki kayıt sahibi Actions sayfasından okumalıdır.

## 2026-09-08: Compose eklentisi, #7/#8 issue'ları, doküman ve issue senkronu

- Kullanıcı kararları (AskUserQuestion ile alındı): `docker compose` eklentisi kullanıcı
  düzeyi CLI eklentisi olarak kurulur; B2 (Playwright senaryoları) `[MVP P1]` issue olur;
  önceki turda ertelenen takvim/tzdata işi `[MVP P0]` issue olur (#1'e bağlı, #4'ün ön
  koşulu); issue #1 gövdesi düzenlenir ve #1–#6'ya tek bir durum yorumu bırakılır.
- Compose: Arch Linux'ta `extra/docker-compose` 5.5.1-1 paketi kurulu değildi ve `sudo`
  parola istediği için bu oturumda kurulamadı. sha256'sı `.tools/` içindeki kayıtla
  doğrulanan `.tools/docker-compose-linux-x86_64` (v5.5.0) dosyası
  `~/.docker/cli-plugins/docker-compose` yoluna kopyalandı (mod 755); kopyanın sha256'sı
  `c57ab918…efafcd4b` ile aynı. `docker compose version` artık `v5.5.0` verir ve
  varsayılan `make compose-check` `COMPOSE` ezmesi olmadan geçer. İleride
  `sudo pacman -S docker-compose` kurulursa kullanıcı düzeyi dosya kaldırılmalıdır;
  Docker CLI kullanıcı dizinini sistem dizinlerinden önce arar.
- Açılan issue'lar (bu sırayla, P0 önce): [#7 — Version the session calendar and
  time-zone data for America/New_York sessions](https://github.com/onurqnel/swing-trade/issues/7)
  ve [#8 — Restore Playwright browser scenarios under web/tests/](https://github.com/onurqnel/swing-trade/issues/8).
  Gövdeler mevcut altı issue'nun İngilizce şablonuyla yazıldı. #7 ölçülen engeli taşır
  (`tzdata` paketi yok, `zoneinfo.TZPATH == ('/usr/share/zoneinfo',)`, `+VERSION` yok);
  #8 bu oturumdaki `make web-test` ölçümünü taşır (`Error: No tests found`, çıkış 2).
- Issue #1 gövdesinde dört eski cümle düzenlendi: iskelet bağlamındaki `make check`
  maddesine `make test` eklendi; "`pyproject.toml` has no pytest dependency … `tests/reference/`
  contains only a README" maddesi güncel durumla değiştirildi (`[project.scripts]` hâlâ yok);
  In scope'taki pytest maddesi üstü çizilerek "landed on `main` (c2044d8)" notu ve #1'in
  gerçek işi (politika fonksiyonlarını giriş sınırına bağlama, DB/migration testleri)
  yazıldı; Definition of done'daki "#1's separate local pytest target" → `make test`.
  #1–#6'ya "Scaffold state as of `main` cde09ba" yorumu bırakıldı; #4'teki yorum #7'yi yeni
  ön koşul olarak belirtir. Yorumlar: `issuecomment-5590848043` (#1), `…8269` (#2),
  `…8530` (#3), `…9488` (#4), `…8849` (#5), `…9152` (#6).
- Doküman taraması 16 `.md` dosyasını kapsadı. Düzeltilen eski ifadeler:
  `swingtrade-system-design.md` durum başlığı, operasyon notu ve teslimat listesindeki üç
  "yalnız `make check`" ifadesi → `make check` ve `make test`; güncel komut listesine
  `make test`; "bağımsız sayısal testler henüz yoktur" → politika sözleşme testleri var,
  motor/replay iş davranışı testi yok; "pytest altyapısı henüz uygulanmış değildir" →
  yalnız `swing` komutları için. `docs/architecture-decisions.md`: "Henüz uygulanmayanlar"
  içindeki "yalnız `make check`" (aynı dosyanın Minimum CI bölümüyle çelişiyordu)
  düzeltildi; `decimal-v1`/`utc-v1` bölümlerinin metni **değiştirilmedi**, bunun yerine
  "Politika kodunun durumu ve utc-v1 metin dilbilgisi (2026-09-08)" ek bölümü eklendi
  (kodun #1 öncesi indiği, `parse_instant_text` dilbilgisi ve ret kuralları, #7/#8
  bağlantıları). `devplan.md`: "#1 bunları kod ve bağımsız kontrollerle uygular" → indi /
  #1 bağlar; hazır temel tablosuna politika modülleri ve `make test`; #8 bağlantıları;
  4. satır ön koşulu `#1–#3, #7`; 7 ve 8 satırları; "henüz mevcut değiller" cümlesi
  daraltıldı. `README.md`: giriş sayımı, durum tablosu, `make test` paragrafına CI cümlesi,
  `web-test` paragrafı (fiilen çalıştırıldı, #8), Compose eklenti kurulum notu ve ezme
  bloğunda "eklenti yoksa" yorumu. `src/swing/calculation/AGENTS.md`: `numeric.py` ve
  `timebase.py`'ın tek uygulama olduğunu söyleyen madde. Doğru kalan ifadeler (tüm
  "`web/tests/` yok" cümleleri, README'deki bağlama #1'in işi notu, ADR'deki nominal
  sözleşme cümleleri, UV/NPM ezmeleri) bilerek korundu; eski worklog girişleri değişmedi.
- Önceki girişin açık bıraktığı ikinci CI çalışması:
  <https://github.com/onurqnel/swing-trade/actions/runs/34268195530> (`cde09ba`), `success`.

### Doğrulama (çıkış kodlarıyla)

| Komut | Çıkış kodu | Sonuç |
|---|---|---|
| `sha256sum ~/.docker/cli-plugins/docker-compose` | 0 | `c57ab918…efafcd4b`, `.tools/docker-compose-linux-x86_64.sha256` ile aynı |
| `docker compose version` | 0 | `Docker Compose version v5.5.0` |
| `make compose-check` (varsayılan `docker compose`) | 0 | `config --quiet` sessiz geçti |
| `make install` | 0 | `Checked 32 packages`; `npm ci` 36 paket |
| `make check` | 0 | Ruff lint + format, **21 kaynak dosyasında** strict mypy `Success`, TOML/şema, web statik kontrolleri |
| `make test` | 0 | `collected 111 items` → `111 passed in 0.06s` |
| `uv lock --check --offline` | 0 | `Resolved 34 packages` |
| `git diff --check` | 0 | Boşluk hatası yok |

- Yapılmayanlar: `docker-compose` sistem paketi kurulmadı (sudo parolası bu oturumda
  girilemez; komut yukarıda); `web/tests/` senaryoları yazılmadı (#8); takvim/tzdata
  uygulaması yapılmadı (#7); `types.py` giriş doğrulaması #1'de. Bu girişten sonraki
  commit/push'un tetiklediği CI çalışmasının sonucu, önceki desenle, bir sonraki girişe
  yazılır.

### Compose sistem paketi ve üçüncü CI çalışması

- Kullanıcı `sudo pacman -S docker-compose` çalıştırdı: `docker-compose 5.5.1-1` kuruldu
  (`/usr/lib/docker/cli-plugins/docker-compose` ve `/usr/bin/docker-compose`). Kurulumdan
  hemen sonra `docker compose version` hâlâ `v5.5.0` verdi, çünkü Docker CLI
  `~/.docker/cli-plugins/` dizinini sistem dizininden önce arar; bu oturumda kopyalanan
  kullanıcı düzeyi dosya ve boşalan `~/.docker/cli-plugins/`, `~/.docker/` dizinleri
  kaldırıldı (`rm`, `rmdir`; `~/.docker` oturum öncesinde de yoktu). Sonra
  `docker compose version` → `Docker Compose version 5.5.1`, varsayılan `make compose-check`
  çıkış 0, `/usr/bin/docker-compose version` → 5.5.1. `.tools/docker-compose-linux-x86_64`
  yerinde duruyor; `COMPOSE` ezmesi bu makinede artık gerekmiyor.
- Bir önceki bölümün açık bıraktığı CI çalışması:
  <https://github.com/onurqnel/swing-trade/actions/runs/34270949964> (`585c991`), `success`.
  Bu kayıt commit'inin tetikleyeceği çalışmanın sonucu bir sonraki girişe yazılır.
