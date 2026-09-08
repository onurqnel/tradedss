# MVP iskelet kararları

Kaynak: `swingtrade-system-design.md` dosyasının tamamı, özellikle 1, 2, 5, 8 ve
9. bölümler. Bu çalışma geliştirme temelini oluşturur; 9. bölümdeki çalışan demo
bir sonraki uygulama hedefidir, tamamlanmış teslimat değildir.

## Tasarımın sabitledikleri

**Hesaplama motorunun dili/çalışma zamanı Python'dır.** 1. ve 5. bölümler, güncel
değerlendirme ile tarihsel replay'in paylaştığı tek bir Python sayısal paketi
tanımlar; 9. bölüm Python CLI belirtir. Bu bir varsayım değil, sabit tasarım
kararıdır. Belge Python uygulamasını veya minör sürümü sabitlemez.

Modüler uygulamayı, PostgreSQL'i, sürümlü ham veriyi, çalıştırma manifestlerini ve
deterministik HTML/JSON açıklamalarını koruyun. LLM'ler güvenilmeyen iddiaları
çıkarabilir; gösterge hesaplayamaz veya işlem kararı veremez. Kaynak yorumunun
başlangıçtaki sıralama ağırlığı sıfırdır. İşlem kararı insan kullanıcılarda kalır.

FastAPI ve React/TypeScript, 5. bölümde API/sunum katmanı için önerilir.
9. bölümdeki erteleme kararı ilk iskelette korunmuştu. Kullanıcının sonraki açık
isteğiyle yalnız sunum iskeleti öne alındı; aşağıdaki sunum kararı bu dar kapsamı
tanımlar. Gerçek sonuç endpoint'leri çekirdek MVP'yi bekler. TypeScript hesaplama
motorunun dili değildir.

## Tasarımın açık bırakıldığı araç seçimleri

| Seçim | Gerekçe ve sınır |
|---|---|
| CPython 3.14 | Mevcut yerel çalışma zamanı ile uyumlu. Minör sürüm uygulama seçimidir; Python'un kendisi tasarımla sabittir. |
| uv 0.12.10 ve Hatchling | Tasarım zaten `pyproject.toml` ve `uv.lock` ister; küçük, kurulabilir bir `src/` paketi kullanılır ve bağımlılıklar kilitlenir. |
| PostgreSQL 17 ve psycopg 3 | Tek veritabanı ve sade SQL adapter'ları; numaralı SQL migration'ları bu aşamada ORM veya migration framework'ü eklemeyi önler. |
| Standart kütüphane sayısal tipleri | `Decimal` kullanılır; context ve quantize politikası aşağıdaki `decimal-v1` kararıyla sabittir. Array kütüphanesi seçilmedi. |
| Ruff ve strict mypy | Yalnız statik doğrulama. DTZ kuralları zaman dilimsiz saat üretimini denetler; negatif tip fixture'ı LLM iddialarıyla hesaplanmış sonuçların ayrımını korur. |
| FastAPI, Pydantic ve Uvicorn | `src/swing/api/` altında HTTP sözleşmesi ve yerel sunucu; bağımlılıklar Python ortamındadır. API liveness, veritabanı veya hesaplama doğrulaması değildir. |
| React/TypeScript ve Vite | `web/` altında ayrı npm paketi; göreli `/api` istekleri geliştirme proxy'sinden geçer. Web sayısal motor içermez. |
| Zod, Oxlint ve Prettier | HTTP yanıt doğrulaması, web lint ve biçimlendirme; TypeScript strict kontrolünü tamamlar. |
| Playwright | Gerçek yerel API/proxy ile masaüstü ve mobil test yapılandırması. Güncel çalışma ağacında `web/tests/` senaryoları yoktur; önceki test kaydı mevcut kapsamın yerine geçmez. |
| Yerel ham dosyalar | 9. bölüm fixture'ları için yeterli. Parquet, DuckDB ve nesne deposu gerçek veri hacmini bekler. |
| Loopback statik geliştirme sunucusu | Eski `make dev`, Python'un `http.server` modülüyle rapor yer tutucusunu sunar. React/API sunucularından bağımsızdır; iş yürütmesini doğrulamaz. |

`LLMExtractedRawData` ve `ComputedNumericResult` ayrı, final ve frozen
dataclass'lardır. Ham sayısal iddia metin olarak kalır; dönüşüm fonksiyonu,
aritmetik metot veya ortak sayısal taban sınıfı yoktur. Bunlar statik sözleşmelerdir;
çalışma zamanı güvenlik sınırı veya gelecekteki doğrulamanın yerine geçmez.

## Dizin eşlemesi

| Tasarım sorumluluğu | İskelet yolu |
|---|---|
| Piyasa ve izinli metin toplama | `src/swing/ingestion/` |
| Tek saf sayısal paket | `src/swing/calculation/` |
| Aynı motorla tarihsel replay | `src/swing/replay/` |
| Açıklamalar ve HTML/JSON raporları | `src/swing/reporting/` |
| PostgreSQL ve ham arşiv adapter'ları | `src/swing/infrastructure/` |
| HTTP sunum katmanı | `src/swing/api/` |
| React/TypeScript arayüzü | `web/` |
| Sürümlü veritabanı, çıkarım ve setup sözleşmeleri | `migrations/`, `schemas/`, `setups/` |
| Sentetik demo ve bağımsız beklenen sonuçlar | `fixtures/demo/`, `tests/reference/` |

Kullanıcı açıkça `calculation/` istediği için bu ad, ilk taslaktaki `engine/`
yolunun yerini aldı; tasarım belgesinin dizinleri de güncellendi. İkinci bir motor
yoktur. Çekirdek kaynak dosyalar yer tutucu
veya tiptir. Çalıştırılabilir strateji, ingestion yolu, şema migration'ı veya CLI
komutu varmış gibi gösterilmez. Geliştirici belgeleri bu isteğe uygun olarak
Türkçeye çevrilmiştir; özgün Türkçe tasarım korunur.

## Altyapı ve Codex

Compose yalnız PostgreSQL, adlandırılmış yerel volume, internal network ve
loopback'e bağlı port içerir. Yerel olarak sağlanan parola gerektirir. İskelet
doğrulamasının parçası olarak veritabanı bağlantısı kurulmaz ve container
başlatılmaz.

İstenen `.codex/config.toml`, `workspace-write` ve `on-request` kullanır. GitHub
MCP bloğu devre dışıdır; ayrılmış `.invalid` URL yer tutucusu ve
`bearer_token_env_var = "GITHUB_MCP_TOKEN"` kullanır. Etkinleştirmeden önce URL'yi
doğrulanmış bir GitHub MCP endpoint'iyle değiştirin ve token'ı Codex sürecinin
ortamından sağlayın. Diske token yazılmaz ve MCP bağlantısı test edilmez.
`context7` bloğu (2026-09-08) yalnız kütüphane dokümanı sorgular ve anahtarsız
çalışır; gerekirse anahtar Codex ortamından verilir. Aynı endpoint Claude Code
plugin'i üzerinden doğrulandı, Codex bağlantısı ayrıca test edilmedi.
Veritabanı veya piyasa verisi MCP sunucusu yoktur.

Bu yapılandırma alanları ve varsayılan olarak devre dışı şablon OpenAI Docs ile
hazırlandı: [MCP yapılandırması](https://learn.chatgpt.com/docs/extend/mcp) ve
[yapılandırma referansı](https://learn.chatgpt.com/docs/config-file/config-reference),
kontrol tarihi 2026-09-07. Şablon kullanıcının mevcut model seçimini korur.

## Henüz uygulanmayanlar

**Minimum CI dışındaki GitHub Actions ve Codex Cloud otomasyonu ertelendi**:
zamanlanmış review'lar, `codex-action`, Dependabot ve üretim işleri buna dahildir.
Kullanıcının 2026-09-08 tarihli isteğiyle push/PR üzerinde `make check` ve `make test`
çalıştıran tek workflow bu ertelemeden çıkarıldı; aşağıdaki CI kararı kapsamını
tanımlar.

Çalışma zamanı CLI'ı, veritabanı şeması/çalıştırıcısı, fixture üretimi, sayısal kurallar,
reclaim durum makinesi, rapor üretimi, canlı feed'ler, LLM çağrıları, sosyal
ingestion, gerçek sonuç API'leri, systemd/VPS dağıtımı, queue worker'ları, bildirimler,
çok kullanıcılı erişim ve sağlayıcı SDK'ları da ertelenmiştir. Ana yerel demo
uygulaması öncelikli issue backlog'undadır. Broker emirleri ürün kapsamı dışında
kalır.

8. bölümde tanımlanan point-in-time review skill'i, çalıştıracağı gerçek doğrulama
script'leri olana kadar ertelenmiştir; şu anda somut kuralları kapsamlı `AGENTS.md`
dosyaları sağlar. Lisans ve sağlayıcı seçimleri sentetik yerel iskeleti bloke
etmez.

Bağımlılık indirmeleri ve açıkça istenen GitHub issue işlemleri kurulum
etkinlikleridir. Haricî piyasa ve LLM sağlayıcılarına çağrı yapılmaz. Yerel sunum
iskeletinin HTTP bağlantı kontrolleri bu sınırın içindedir. Kontrolleri ve gerçek
sınırlarını `docs/worklog.md` dosyasına kaydedin.

## Sunum iskeleti (2026-09-07)

Kullanıcı aynı depoda `web/` ve `src/swing/api/` oluşturulmasını açıkça istedi.
React/TypeScript arayüzü ve FastAPI HTTP servisi bu nedenle çekirdek demo öncesinde
kuruldu. Sayısal motor, PostgreSQL şeması ve gerçek sonuç okuma akışı bu isteğin
kapsamına alınmadı. Hedef akış Python → PostgreSQL → FastAPI → React olarak kalır;
şimdilik yalnız son iki katmanın HTTP bağlantısı uygulanmıştır.

- FastAPI uygulama fabrikası `create_app`, dış sistemlere bağlanmadan kurulur.
  `/api/health`, `scope=api` ve `mode=scaffold` ile yalnız API liveness bildirir.
  İş endpoint'i ve boş sonuçmuş gibi sunulan sahte izleme listesi yoktur.
- HTTP şemaları `api/schemas.py` altındadır; ham iddia ve hesaplanmış sonuç
  dataclass'ları korunur. API, hesaplama veya ingestion modüllerini çalıştırmaz.
- React, Vite ve strict TypeScript ile kurulur. HTTP istemcisi göreli `/api`
  kullanır ve yanıtı Zod ile doğrular. Sağlıklı bağlantı yalnız doğru HTTP yanıtı
  ve şema doğrulaması sonrası gösterilir; hata ve 5 saniyelik zaman aşımında
  kullanıcı yeniden deneyebilir. Piyasa verisi ve hesaplamalar eksik kalır.
- Geliştirme proxy'si `127.0.0.1:5173` üzerinden `127.0.0.1:8001` adresine
  yönlenir. Geniş CORS izni eklenmez; Vite dosya erişimi `web/` ile sınırlandırılır.
  `SWING_API_PROXY_TARGET` yalnız Vite sürecinin ayarıdır, tarayıcıya aktarılmaz.
  Portlar Makefile üzerinden değiştirilebilir; varsayılanlar loopback'tir.
- `make dev` eski statik rapor yer tutucusu olarak korunur. Yeni komutlar
  `api-dev` ve `web-dev` olur; Compose'a servis veya üretim dağıtımı eklenmez.
- Python bağımlılıkları `uv.lock`, frontend bağımlılıkları `web/package-lock.json`
  ile sabitlenir. `make install` ikisini kurar; `make check` Python kontrollerine
  TypeScript, Oxlint ve Prettier ekler. Ayrı `web-build` ve `web-test` hedefleri
  derleme ve gerçek API/proxy ile Playwright doğrulamasını sağlar.

Güncel doküman kontrolünde `web/tests/` dizini bulunmamıştır; test listeleme
komutu sıfır test ve `No tests found` bildirir. Yapılandırma ve `web-test` hedefi
korunmaktadır. Senaryolar yeniden mevcut olmadan bu hedefin çalışır kabul
seti olduğu söylenemez; önceki 8 test sonucu çalışma kaydında tarihsel kalır.

Vite kurulumu ve proxy modeli resmî [başlangıç](https://vite.dev/guide/) ve
[sunucu seçenekleri](https://vite.dev/config/server-options) belgelerini izler.
Araç seçimi [resmî React/TypeScript şablonuyla](https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts)
uyumludur. Kontrol tarihi: 2026-09-07. UI üretimi yerel varlıklar kullanır;
isteğe bağlı Swagger dokümanı FastAPI'nin varsayılan CDN varlıklarını yükler.

## Decimal context ve quantize politikası (2026-09-08)

**Karar: `decimal-v1`.** #1 başlamadan sabitlenen bu sözleşme, günlük hesap ile
replay'in aynı kanonik sonuç hash'ini üretmesinin ön koşuludur.

- Sayısal girdiler doğrulanmış piyasa verisinin ondalık metninden veya `int`
  değerinden `Decimal` olarak alınır. `float` üzerinden dönüşüm yapılmaz;
  `LLMExtractedRawData.raw_value_text` bu yolla hesaplanmış sonuca çevrilmez.
- Her saf hesap çağrısı aşağıdaki tam context'in yeni bir kopyasını
  `localcontext(...)` ile kullanır. Global `getcontext()` / `DefaultContext`
  değiştirilmez ve çağıranın context'ine güvenilmez:

  ```python
  Context(
      prec=28,
      rounding=ROUND_HALF_EVEN,
      Emin=-999999,
      Emax=999999,
      capitals=1,
      clamp=0,
      flags=[],
      traps=[InvalidOperation, DivisionByZero, Overflow, Underflow, FloatOperation],
  )
  ```

  Yalnız listelenen trap'ler açıktır; `Inexact` ve `Rounded` sonlu hassasiyetli
  bölme ve quantize için hata oluşturmaz. Bayraklar her çağrıda temiz başlar.
- Ham girdiler korunur; ara işlemler 28 anlamlı basamakla yürür ve ara adımlarda
  quantize yapılmaz. Nihai özellik, eşik ve setup değerleri sözleşme sınırında
  `value.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_EVEN, context=ctx)`
  ile sekiz ondalık basamağa sabitlenir. Filtre/sıralama ve saklanan pivot/ε'yi
  sonraki seansa taşıyan hesaplar bu değerleri kullanır. Günlük tarama ve replay
  bu sınırın `src/swing/calculation/` içindeki tek uygulamasını kullanmalıdır.
- JSON/hash gösterimi, quantize edilmiş değerin `format(value, "f")` çıktısıdır:
  üs gösterimi kullanılmaz, sekiz basamak korunur; yalnız sayısal sıfırın eksi
  işareti kaldırılır. Ham kaynak arşivinin metni ve hash'i değiştirilmez.
- `NaN`/sonsuz değerler reddedilir; geçersiz işlem, taşma veya quantize hatası
  başarılı sonuç sayılmaz. Eksik veri `UNKNOWN`/`None` kalır, sıfıra çevrilmez.
- Manifest `numeric_policy_version=decimal-v1` ile bu parametreleri sabitler.
  Hassasiyet, quantum veya yuvarlama değişirse politika sürümü ve bağımsız
  referans gerekçesi de değişir; eski replay eski sözleşmeyi kullanır.

#1'de, motor özelliklerinden önce bu sözleşmenin kodu ve bağımsız referans
kontrolleri kurulmalıdır: değişmiş dış context, pozitif/negatif yarım değerler,
farklı Decimal ölçekleri, işaretli sıfır, sonlu olmayan değerler ve taşma.
Bu kayıt hesaplama motorunun uygulandığı veya referans testlerinin geçtiği
anlamına gelmez. Context/quantize davranışının kaynağı:
[Python 3.14 decimal](https://docs.python.org/3.14/library/decimal.html).

## Zaman dilimi zorunluluğu (2026-09-08)

**Karar: `utc-v1`.** `as_of`, bar başlangıç/bitişi, olay, yayın, alınma ve hazır
olma zamanları dahil bütün anlar tz-aware `datetime` olmak zorundadır.

- `value.tzinfo is None` veya `value.utcoffset() is None` ise girdi reddedilir.
  Opsiyonel zamanın bilinmemesi `None` olarak korunur. Naive değere UTC veya
  makinenin yerel saat dilimi varsayılmaz; `replace(tzinfo=UTC)` ile tamamlanmaz.
- Kaynakta açık offset taşıyan an, giriş sınırında `astimezone(UTC)` ile
  normalleştirilir. Hesaplama karşılaştırmaları, depolama ve hash UTC kullanır.
  Saat okuması gereken adapter `datetime.now(UTC)` kullanır; saf motor saat
  okumaz, `as_of` parametresini alır.
- Seans tarihi ayrı bir `date` alanıdır. Yerel seans hesabı sürümlü takvim ve
  `America/New_York` saat dilimi verisiyle yapılır; belirsiz veya var olmayan
  DST saati kaynakta çözülemiyorsa reddedilir, `fold` değeri tahmin edilmez.
- Kanonik zaman metni `YYYY-MM-DDTHH:MM:SS.ffffffZ` biçimindedir: UTC ve sabit
  altı mikrosaniye basamağı. Daha hassas girdi sessizce kesilmez; v1 sınırında
  reddedilir ve ham kaynak korunur. Aynı anın farklı offset gösterimleri aynı
  hash girdisini üretir. Manifest `time_policy_version=utc-v1` ile takvim ve
  saat dilimi veri sürümlerini taşır. Yeni çalıştırmanın saati/UUID'si sonuç
  hash'ine girmez; tasarımdaki kanonik aday/değer/olay kapsamı korunur.

Ruff'ın `DTZ` ailesi şimdi etkinleştirilmiştir. DTZ ve `datetime` anotasyonu,
dışarıdan gelen bir değerin tz-aware olduğunu çalışma zamanında kanıtlamaz.
Mevcut dataclass'lar nominal sözleşmedir; #1 bunların giriş doğrulamasında naive
reddini ve UTC normalizasyonunu, motor yazılmadan önce uygulamalıdır. #1'in
kabul kontrolleri naive değerleri, offset döndürmeyen `tzinfo` nesnelerini,
eşdeğer offset'leri ve DST sınırlarını kapsar; #4 aynı manifestle replay hash
eşitliğini doğrular.

Kaynaklar: [Python aware/naive tanımı](https://docs.python.org/3.14/library/datetime.html#determining-if-an-object-is-aware-or-naive),
[Ruff DTZ kuralları](https://docs.astral.sh/ruff/rules/#flake8-datetimez-dtz).

## Minimum CI (2026-09-08)

**Karar:** [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), push ve
pull request için tek job çalıştırır. CPython `.python-version` dosyasından,
uv 0.12.10 ve Node.js 24 açık sürüm seçimleriyle kurulur. Action referansları
commit SHA'larına sabittir. `make install` iki kilit dosyasından bağımlılıkları
kurar; doğrulama adımları `make check` ve ardından `make test` olur. Böylece
yereldeki Ruff (DTZ dahil), biçimlendirme, strict mypy, yapılandırma ve web statik
kontrolleri ile `tests/reference/` sözleşme testleri CI'da da aynı giriş
noktalarını kullanır. `make test`, testler başarısız olursa ve hiç test
toplanmazsa (pytest çıkış kodu 5) workflow'u başarısız yapar.

Yetki `contents: read` ile sınırlıdır, checkout kimlik bilgisini saklamaz ve
işin süresi 10 dakikayla sınırlıdır. Servis, üretim işi, zamanlama, LLM çağrısı,
tarayıcı testi veya ayrı build job'u eklenmez. Bu dar workflow önceki genel
GitHub Actions ertelemesinin yerini alır; diğer otomasyonlar ertelenmeye devam
eder. Başarılı `make check`, sayısal doğruluk veya replay kabulü değildir.

Kurulum, resmî [uv GitHub Actions kılavuzunu](https://docs.astral.sh/uv/guides/integration/github/)
ve [setup-node kullanımını](https://github.com/actions/setup-node) izler.
Belge kontrol tarihi: 2026-09-08. Gerçekte çalıştırılan kontroller ve GitHub
çalıştırma durumu [çalışma kaydında](worklog.md) tutulur.

## Politika kodunun durumu ve utc-v1 metin dilbilgisi (2026-09-08)

**Karar:** `decimal-v1` ve `utc-v1` kararlarının kodu ve bağımsız referans testleri
#1 başlamadan `main`'e indi (`2f23115`, `c2044d8`): `src/swing/calculation/numeric.py`,
`src/swing/calculation/timebase.py` ve `tests/reference/` altında elle yazılmış 111 test.
Yukarıdaki iki bölümün "#1'de kurulmalıdır / #1 uygulamalıdır" ifadeleri bu tarihten
sonra yalnız **bağlama** için geçerlidir: #1 politika fonksiyonlarını giriş sınırında
çağırır ve `types.py` nominal sözleşmelerini korur. Politika fonksiyonlarını çağıran
üretim kodu bu kayıt tarihinde yoktur. İki bölümün metni değiştirilmemiştir.

`utc-v1` metin girişi `parse_instant_text()` ile tek dilbilgisine bağlıdır:
`YYYY-MM-DDThh:mm:ss[.f](Z|+hh:mm|-hh:mm)`. Altıdan fazla kesir basamağı, offset taşımayan
metin, boşluk ayırıcı, virgül kesri, temel biçim (`20260908T134530Z`), hafta tarihi,
saniyesiz saat, `24:00` ve `+05:60` gibi `fromisoformat`'ın sessizce yeniden yazacağı
değerler `TimePolicyError` ile reddedilir; altıdan az kesir basamağı ondalık kesir olarak
okunur (`.1` = 100000 µs) ve `-00:00` UTC olarak kabul edilir. Boşluk ayırıcının reddi
bilinçlidir: utc-v1 tek bir değişim biçimi tanımlar ve ham metin korunduğu için ret
kayıpsızdır. `to_utc_instant()`, `astimezone` taşmasını (`OverflowError`, bir
`ArithmeticError`) `TimePolicyError`'a çevirir. Gerekçe olan ölçümler
[çalışma kaydının](worklog.md) 2026-09-08 girişlerindedir.

Sürümlü seans takvimi, `America/New_York` saat dilimi verisi ve manifestteki
`calendar_version`/`tzdata_version` alanlarının uygulaması [#7](https://github.com/onurqnel/swing-trade/issues/7) issue'sundadır;
ölçülen engel (`tzdata` paketi yok, `/usr/share/zoneinfo` içinde `+VERSION` yok) orada
kayıtlıdır. Tarayıcı senaryolarının (`web/tests/`) geri getirilmesi [#8](https://github.com/onurqnel/swing-trade/issues/8)
issue'sundadır.
