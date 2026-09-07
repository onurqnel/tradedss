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
| Standart kütüphane sayısal tipleri | `Decimal` geçici sonuç temsilidir. Hassasiyet/yuvarlama ve herhangi bir array kütüphanesi, uygulama öncesinde bağımsız sayısal testlerle sabitlenmelidir. |
| Ruff ve strict mypy | Yalnız statik doğrulama. Negatif tip fixture'ı, LLM iddialarıyla hesaplanmış sonuçların ayrımını korur. |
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
Veritabanı veya piyasa verisi MCP sunucusu yoktur.

Bu yapılandırma alanları ve varsayılan olarak devre dışı şablon OpenAI Docs ile
hazırlandı: [MCP yapılandırması](https://learn.chatgpt.com/docs/extend/mcp) ve
[yapılandırma referansı](https://learn.chatgpt.com/docs/config-file/config-reference),
kontrol tarihi 2026-09-07. Şablon kullanıcının mevcut model seçimini korur.

## Henüz uygulanmayanlar

**GitHub Actions ve Codex Cloud otomasyonu ertelendi**: zamanlanmış review'lar,
`codex-action`, Dependabot ve üretim işleri buna dahildir. Tasarımın 8. ve 9.
bölümleri ilk hafta CI önerse de bu, kullanıcının açık talimatını izler. İlk
uygulama PR'ından önce deterministik CI'yi yeniden değerlendirin ve o sırada tek
bir inceleme mekanizması seçin. Şu anda workflow veya cloud otomasyon
yapılandırması oluşturulmadı.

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
