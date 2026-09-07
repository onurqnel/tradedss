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
