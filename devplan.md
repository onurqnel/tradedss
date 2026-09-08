# Swing Trade — MVP geliştirme planı

Kaynaklar: [sistem tasarımı](swingtrade-system-design.md),
[mimari kararlar](docs/architecture-decisions.md),
[çalışma kaydı](docs/worklog.md) ve aşağıdaki geliştirme issue’ları.
Bu dosya kısa yol haritasıdır; ayrıntılı kabul ölçütleri ilgili issue’dadır.

## Hedef ve mevcut durum

İlk hedef, yapay test verileriyle yerelde çalışan bir demo: hisseleri elemek,
izleme listesi oluşturmak, pivot seviyesinin yeniden kazanılmasını (reclaim)
tespit etmek ve gerekçeleri HTML/JSON raporunda göstermek. İşlem kararını insan verir.

İskelet hazır; veritabanı migration’ı, veri yükleme, hesaplama, replay ve gerçek
raporlar henüz yok. Kullanıcının ek isteğiyle React/FastAPI sunum iskeleti kuruldu;
UI yalnız API bağlantısını ve veri bulunmadığını gösterir. Yeni geliştirme
oturumlarına `main` dalındaki Python/API/web iskeletini içeren bir checkout ile
başlayın; bu issue'lar için yeni bir proje iskeleti oluşturmayın.

| Hazır temel | Kapsam |
|---|---|
| Python iskeleti | Paket sınırları, ham/hesaplanmış tip ayrımı, `decimal-v1`/`utc-v1` politika modülleri, `tests/reference/` sözleşme testleri (`make test`) ve yerel kontroller |
| Minimum CI | Push/PR için tek workflow; kurulum sonrası `make check` ve `make test` |
| API iskeleti | `src/swing/api/`, `/api/health`, OpenAPI ve API dokümanı; veritabanı bağlantısı yok |
| Web iskeleti | `web/`, React/TypeScript, Vite proxy'si, bağlantı ve veri yokluğu durumları |
| Sunum doğrulama araçları | Web derlemesi, strict TypeScript ve masaüstü/mobil Playwright yapılandırması |

Sunum testlerinin geçmesi aşağıdaki çekirdek MVP işlerinin tamamlandığı anlamına
gelmez. Sonraki uygulama işi hâlâ **#1**.
Mevcut çalışma ağacında `web/tests/` senaryoları bulunmadığından tarayıcı
doğrulaması açık bir eksiktir ve [#8](https://github.com/onurqnel/swing-trade/issues/8) ile izlenir; önceki test sonuçları
çalışma kaydında korunur.

## Korunacak kararlar

- Hesap motorunun dili **Python**; bu, tasarımın sabit kararıdır. İskelet CPython 3.14 kullanır.
- Tek hesap motoru `src/swing/calculation/` altında kalır. Güncel değerlendirme ve geçmiş çalışmayı tekrar yürütme (replay) aynı kodu kullanır.
- PostgreSQL 17, psycopg 3 ve numaralı SQL migration’ları kullanılır. Ham dosyalar yerelde tutulur; Python bağımlılıkları `uv.lock`, web bağımlılıkları `web/package-lock.json` ile sabitlenir.
- Sayısal sonuçları kod hesaplar. `LLMExtractedRawData` ve `ComputedNumericResult` ayrı tipler olarak korunur; dış metin komut olarak çalıştırılmaz.
- Decimal context/quantize (`decimal-v1`) ve tz-aware UTC (`utc-v1`) kararları #1 öncesinde [mimari kararlar](docs/architecture-decisions.md) içinde sabitlendi; politika modülleri ve sözleşme testleri #1 öncesinde `main`'e indi, #1 bunları giriş sınırına bağlar. Sürümlü seans takvimi ve `tzdata` sürümlemesi [#7](https://github.com/onurqnel/swing-trade/issues/7) içindedir.
- İlk hesaplama çıktıları komut satırı ve statik HTML/JSON raporlarıyla doğrulanır.
- FastAPI ve React hazır sonuçları sunar; gösterge, sıralama veya sinyal hesaplamaz. API health yanıtı veritabanı veya motor hazırlığı belirtmez.

## Geliştirme sırası

| Sıra / issue | Yapılacak iş ve bitiş ölçütü | Ön koşul |
|---|---|---|
| 1 — [Veritabanı ve ortak veri kuralları](https://github.com/onurqnel/swing-trade/issues/1) | `calculation/types.py` genişletilir; kararlaştırılmış `decimal-v1` ve `utc-v1` sözleşmeleri doğrulama ve bağımsız testlerle uygulanır, veri sürümü sözleşmesi kurulur. `migrations/` içine ilk gerçek SQL migration’ı eklenir. `infrastructure/database.py`, mevcut Compose veritabanına bağlanır. Küçük CLI kurulur; pytest altyapısı ile `decimal-v1`/`utc-v1` politika modülleri (ISO 8601 metin ayrıştırıcısı `parse_instant_text` dahil) ve sözleşme testleri #1 öncesinde indi, #1 bunları giriş sınırına bağlar. Migration ikinci çalıştırmada tekrar değişiklik yapmaz. | İskeletin erişilebilir olması; Decimal ve tz-aware kararlarının kayıtlı olması. |
| 2 — [Örnek veri ve güvenli yükleme](https://github.com/onurqnel/swing-trade/issues/2) | `fixtures/demo/`: 12 yapay hisse, iki sektör göstergesi, bir piyasa göstergesi, 260 günlük seans ve küçük dakikalık örnekler. `ingestion/` ve ham arşiv bağlantısı tamamlanır. Metin örneği `schemas/extraction.schema.json` ile doğrulanır. Aynı veri iki kez yüklenince çoğalmaz; düzeltmeler eski sürümü silmez. | #1 |
| 3 — [Günlük eleme ve tek işlem kuralı](https://github.com/onurqnel/swing-trade/issues/3) | `calculation/` içinde sektör → lider hisse → sıkışma → fiyat/hacim birikim göstergesi → işlem koşulları uygulanır. `setups/base_reclaim_v1.json` oluşturulur. Sonraki seansın pivotu ve eşikleri sabitlenir. Sonuçlar bağımsız referans değerlerle doğrulanır; eksik veri açıkça belirtilir. | #1–#2 |
| 4 — [Kapanmış mumlar ve replay](https://github.com/onurqnel/swing-trade/issues/4) | Aynı motor dakikalık veriden 30 dakikalık mumları üretir. Pivot üstü → altı → yeniden üstü sırası tek reclaim olayı oluşturur; ilk kırılım tek başına yetmez. `replay/`, kayıtlı veri ve kural sürümleriyle aynı sonucu üretir. Açık veya eksik mum tetikleme yapamaz. | #1–#3, #7 |
| 5 — [Çalışan demo ve raporlar](https://github.com/onurqnel/swing-trade/issues/5) | #1'de kurulacak CLI’ya gerçek `demo`, `replay`, `verify` komutları eklenir. `reporting/`, hesaplanan sonuçlardan HTML/JSON üretir; yeniden hesaplama yapmaz. Her sonuç veri kaynağına, kural sürümüne ve çalıştırma kaydına bağlanır. | #1–#4 |
| 6 — [Uçtan uca MVP doğrulaması](https://github.com/onurqnel/swing-trade/issues/6) | Gerçek yerel PostgreSQL üzerinde kurulumdan rapora tüm akış test edilir. Tekrar yükleme kayıt çoğaltmaz; sonradan gelen veri veya düzeltme, eski kaydın replay sonucunu değiştirmez. 2 vCPU / 4 GB ortamda kurulum sonrası demo için ≤10 saniye hedefi ölçülür; ölçülmeyen sonuç başarılı sayılmaz. | #1–#5 |
| 7 — [Sürümlü seans takvimi ve saat dilimi verisi](https://github.com/onurqnel/swing-trade/issues/7) | `tzdata` kilitli bağımlılık olur ve IANA sürümü okunur. Sürümlü takvim verisi (tatil, erken kapanış, yerel açılış/kapanış) ve saf seans fonksiyonu eklenir: normal seans 13, erken kapanış 7, tatil 0 aralık; belirsiz veya var olmayan DST saati reddedilir. Manifest `calendar_version` ve `tzdata_version` taşır. | #1 |
| 8 — [Playwright tarayıcı senaryoları](https://github.com/onurqnel/swing-trade/issues/8) | `web/tests/` altında masaüstü/mobil health görünümü, API hatası ve yeniden deneme, bozuk yanıt ve 5 sn zaman aşımı senaryoları yazılır; `make web-test` gerçek sonuç üretir ve `No tests found` biter. Sunum testleri motoru doğrulamaz. | Sunum iskeleti; #1–#6'dan bağımsız |

Tablodaki kısa modül yolları `src/swing/` altındadır. Replay, veri sürümleri ve
hesap motorunu bekler; raporlamanın tamamlanması da çalışan replay’e bağlıdır.
Yukarıdaki yeni dosya ve komutlar hedef çıktılardır; migration, setup dosyası, CLI ve
takvim verisi henüz mevcut değildir. Politika modülleri ve `make test` bugün çalışır.

## Her adımın tamamlanma koşulu

- İlgili testler aynı issue içinde `tests/reference/` altına eklenir. Testler #6’ya bırakılmaz; beklenen sayılar üretim motorundan kopyalanmaz.
- `make check` yerelde ve tek CI workflow'unda Python/web statik kontrollerini kapsar; DTZ ve negatif tip fixture'ı denetlenir. `make test`, `tests/reference/` altındaki pytest testlerini ayrı bir adımda çalıştırır.
- Sunum veya API sözleşmesi değişirse `make web-build` ve `make web-test` çalıştırılır. Eksik test dizini veya `No tests found` sonucu başarı sayılmaz; [#8](https://github.com/onurqnel/swing-trade/issues/8) senaryoları gelene kadar `make web-test` bu sonucu verir. Playwright sonuçları sayısal referans testlerinin yerine geçmez.
- Bağımlılık değişirse ilgili `uv.lock` veya `web/package-lock.json` güncellenir ve `make install` doğrulanır. Compose ayarları değişirse `make compose-check` geçer; bu kontrol gerçek veritabanı testinin yerine geçmez.
- Kullanılabilir komutlar `README.md` dosyasına, yeni kararlar mimari karar belgesine, yapılan kontroller çalışma kaydına yazılır.

## Bu aşamanın dışında

Canlı veri ve LLM bağlantıları, gerçek sonuç API'leri, bildirimler, bulut/üretim servisleri,
minimum CI dışındaki GitHub Actions ve Codex Cloud otomasyonu ertelendi. Otomatik
alım-satım emirleri ürün kapsamında değil. İlk uygulama işi **#1**; yeni özellik
eklemeden önce bu yerel demo tamamlanacak.

React `web/`, FastAPI `src/swing/api/` altında hazırlanmıştır. Bu iskelet #1-#6
kabul ölçütlerini tamamlamaz; gerçek sonuçların API ve UI'a bağlanması çekirdek
hesaplama ve depolama uygulamasını bekler.

Çekirdek MVP doğrulandıktan sonra API, `infrastructure/` adapter'ından saklanmış
sonuçları okuyacak; React bunları veri zamanı ve çalıştırma/kural referanslarıyla
gösterecek. Bu bağlantı mevcut altı issue'nun tamamlandığı varsayılarak öne alınmaz.
Yerel çalıştırma ve portlar için [README](README.md) kullanılır.
