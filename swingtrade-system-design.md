# Swing Trade sistem tasarımı

## Uygulama durumu (08.09.2026)

Python geliştirme temeli ile `web/` altındaki React/TypeScript ve
`src/swing/api/` altındaki FastAPI sunum iskeleti hazırdır. Çalışan bağlantı,
React → Vite `/api` proxy'si → FastAPI `/api/health` yoludur. Bu yanıt yalnız
API servisinin çalıştığını belirtir; PostgreSQL veya hesaplama motorunu doğrulamaz.

Hedef veri akışı Python hesaplar → PostgreSQL saklar → FastAPI sunar → React
gösterir. Veri yükleme, veritabanı tabloları, sayısal hesaplama, replay, CLI ve
gerçek raporlar henüz uygulanmamıştır. Aşağıdaki strateji ve veri modeli
bölümleri bu hedefi tanımlar; tamamlanmış özellik listesi değildir.

Güncel komutlar [README](README.md), iş sırası [geliştirme planı](devplan.md),
kapsam değişiklikleri [mimari kararlar](docs/architecture-decisions.md) ve
gerçek doğrulamalar [çalışma kaydı](docs/worklog.md) içinde tutulur. React/API
iskeleti öne alınmıştır; Decimal context/quantize ve tz-aware UTC kararları #1
öncesinde sabitlenmiş, politika modülleri ve sözleşme testleri `main`'e inmiştir.
Push/PR için `make check` ve `make test` çalıştıran minimum CI eklenmiştir; canlı
veri, LLM, diğer GitHub Actions ve Cloud otomasyonu ertelenmiştir.
Belgedeki ilk hafta ve pilot süreleri geliştirme tahminleridir.

## 1. Sistem mimarisi

**Önerim: Python tabanlı modüler bir uygulama, PostgreSQL, sürümlü veri arşivi ve ince bir React arayüzü kurun.** Günlük hesaplama ilk beş aşamadan geçen izleme listesini hazırlasın; aynı hesaplama paketi, ertesi seansın tamamlanmış 30 dakikalık barlarında giriş koşulunu izlesin. LLM yalnızca izinli metinlerden yapılandırılmış bilgi çıkarsın. İşlem kararı ve emir iletimi sizde kalsın.

**Varsayım:** NYSE + NASDAQ’ta işlem gören likit ABD adi hisseleri, yalnız uzun yönlü setup’lar ve normal işlem seansı kullanılacak. İlk pilot tek kullanıcıyla başlayacak; hedef 2–5 kişilik özel ekip olacak. İlk çalışan dilim bir hafta, gerçek verili pilot 6–8 hafta hedeflenecek. Bunlar geliştirme tahminidir.

İki strateji ifadesini değiştirmek gerekiyor:

- Fiyat ve hacimden **gerçek para akışı** ölçülemez. Birinci aşama, sektörün göreli gücünü ve yükselişe katılan hisselerin oranını ölçmeli.
- Aynı veriden alıcının kurum olduğu **teyit edilemez**. Dördüncü aşama, açıkça “fiyat/hacim birikim göstergesi” olarak adlandırılmalı.

Bu göstergeler araştırılabilir hipotezlerdir; ekonomik üstünlükleri henüz kanıtlanmış değildir.

```mermaid
flowchart TD
    M["Resmî piyasa verisi"] --> R["Ham arşiv ve veri sürümleri"]
    R --> K["Python: özellikler ve altı aşamalı huni"]
    S["İzinli içerik ve özgün notlar"] --> X["Araçsız LLM çıkarımı"]
    X --> V["Şema, sembol ve kanıt doğrulaması"]
    V --> E["Tarihli kaynak bağlamı"]
    V --> H["İnsan incelemesi: kural önerisi"]
    H --> C["Sürümlü setup tanımı"]
    C --> K
    K --> W["PostgreSQL: izleme listesi ve sinyal olayları"]
    E --> W
    W --> A["FastAPI: saklanmış sonuçları sunma"]
    A --> U["React: gerekçe, veri anı, insan kararı"]
```

Bileşenlerin sınırları şöyle olmalı:

| Bileşen | Sorumluluk |
|---|---|
| Veri toplayıcı | API erişimi, sayfalama, yeniden deneme, ham yanıtların kaydı ve eksik aralıkların tamamlanması. |
| Normalizasyon ve hesaplama | Takvim, fiyat düzeltmeleri, bar üretimi, göstergeler, sıralama ve durum geçişleri. Ağ erişimine ihtiyaç duymayan saf hesaplama paketi. |
| Metin çıkarıcı | Eğitim/sinyal ayrımı, zaman ufku, sembol adayları ve kanıta bağlı iddialar. SQL, shell, broker veya veri sağlayıcı araçlarına erişmez. |
| Kural inceleme akışı | LLM önerisini insanın değerlendirip sürümlü setup’a dönüştürmesi. |
| API ve arayüz | `src/swing/api/` ve `web/`: hazır sonuçları sunma, kanıt gösterme, kullanıcı notları ve inceleme kayıtları. Göstergeleri yeniden hesaplamaz. Şu anda yalnız bağlantı kontrolü ve veri bulunmadığını gösteren ekran uygulanmıştır. |
| İş zamanlayıcı ve bildirim | Borsa takvimine göre işleri başlatma; veri yeterliyse tekilleştirilmiş bildirim iletme. |

Günlük tarama, seans kapandıktan ve veri kontrolleri tamamlandıktan sonra bir **aday snapshot’ı** yayımlasın. Ertesi seansın 30 dakikalık motoru bu snapshot’a bağlansın; günün henüz tamamlanmamış günlük barını kullanmasın.

İlk beş aşamayı geçen hisseleri sektör göreli gücü, hisse göreli gücü, sıkışma genişliği ve likiditeyle deterministik sıraya koyun. Eşitlikte kalıcı enstrüman kimliğini kullanın. Başlangıçta en fazla 20 satır gösterin; koşullar uygun değilse liste boş kalabilsin.

“Neden burada” açıklamasını hesaplanan değerlerden şablonla üretin. Sosyal yorum ayrı bir kaynak notu olsun. İlk sürümde sosyal içeriğin eleme veya sıralama ağırlığı **sıfır** olsun; katkısı ölçülürse daha sonra sürümlü bir kuralla eklenebilir.

Mikroservisleri başlangıçta seçmiyorum: bu ölçekte dağıtık sistem işletme yükü faydasını aşar. Ancak toplayıcı, çıkarıcı ve hesaplayıcı aynı depodan üretilen ayrı süreçler olarak farklı kimlik ve yetkilerle çalışmalı.

## 2. Veri modeli

**Karar: kayıtları “son değer” olarak güncellemek yerine, gözlenen sürümleri ve bunları kullanan çalıştırmaları saklayın.** PostgreSQL ilişkileri ve güncel sorguları; nesne deposu ham yanıtları ve büyük tarihsel dosyaları taşısın.

| Tablo / kayıt grubu | Önemli alanlar ve anahtarlar | Amaç |
|---|---|---|
| `instrument` | Kalıcı `instrument_id`, tür, para birimi, ihraççı kimliği | Sembolü kimlik olarak kullanmamak. |
| `identifier_history`, `sector_membership` | Enstrüman FK, sembol/borsa/sektör, `valid_from/to`, `known_at`, kaynak, eşleme sürümü | Sembol değişiklikleri, yeniden kullanılan semboller ve tarihsel sektör üyeliği. |
| `universe_snapshot` | Snapshot ID, seans, üyeler, evren kuralı sürümü, kapsam manifesti | O tarihte değerlendirilebilir hisseleri sabitlemek. |
| `market_session` | Borsa, yerel seans tarihi, UTC açılış/kapanış, takvim ve saat dilimi veri sürümü | Tatil, erken kapanış ve yaz saati yönetimi. |
| `raw_object`, `ingestion_attempt` | Nesne URI, içerik hash’i, sağlayıcı, sırları temizlenmiş istek bilgisi, alınma zamanı, lisans/saklama politikası, hata | Veri kökeni ve tekrar işleme. |
| `bar_revision` | Enstrüman, feed, zaman aralığı, başlangıç/bitiş, fiyat esası, OHLCV, alınma zamanı, revizyon hash’i, ham kayıt FK, kalite durumu | Düzeltilmiş barın önceki gözlemi silmemesi. |
| `corporate_action_revision` | Split/temettü türü, ilan/yürürlük tarihleri, katsayı/tutar, `known_at`, revizyon, kaynak | O anda bilinen kurumsal işlemlerle düzeltme. |
| `source`, `content_revision` | Platform kullanıcı/kanal ID, içerik ID, yayın/düzenleme/alınma zamanı, dil, hak kaydı, saklama sonu, ham kayıt FK | Kaynak varsayılanları ile mesaj düzeyindeki bilgiyi ayırmak. |
| `extraction_run`, `claim`, `entity_resolution` | Model kimliği, prompt/şema sürümü, girdi/çıktı hash’i, eğitim/sinyal, ufuk, adım, sembol adayları, kanıt aralıkları, inceleme durumu, maliyet | LLM çıktısını denetlenebilir öneri verisi olarak tutmak. |
| `setup_version`, `setup_instance` | Tanım hash’i, özellik sürümleri, onaylayan, yürürlük zamanı; örnek için pivot, geçersizlik seviyesi, oluşturulma ve sona erme zamanı | Kural tanımı ile belirli hissedeki setup’ı ayırmak. |
| `dataset_manifest`, `calculation_run` | Tam girdi sürümleri, kapsam, `as_of`, çalışma modu, Git commit’i, bağımlılık kilidi, ayar hash’i, başlangıç/bitiş, sonuç hash’i | Yeniden üretilebilir hesaplama. |
| `feature_value`, `funnel_evaluation` | Çalıştırma/enstrüman/adım, değer, eşik, `PASS/FAIL/UNKNOWN`, neden kodu | Başarı kadar elenme ve veri eksikliğini açıklamak. |
| `watchlist_row`, `signal_event` | Aday/çalıştırma/setup FK’leri, sıra, durum, kanıt referansları, tetikleyen bar sürümü, olay zamanı, tekilleştirme anahtarı | Her satırdan tam kökene ulaşmak. |
| `job`, `outbox`, `audit_event`, `deletion_tombstone` | İş anahtarı, deneme/kilit süresi, teslim durumu; aktör, işlem, silme nedeni ve kapsamı | İdempotent işler, bildirimler ve denetlenebilir silme. |

Barların mantıksal anahtarı `(instrument, feed, timeframe, interval_start, price_basis)` olsun; revizyon ayrıca kimlik taşısın. Aynı içerik hash’inin tekrar alınması yeni bar üretmesin. Farklı içerik yeni revizyon olarak eklensin.

**Zaman bilgisi üç farklı şeyi ifade etmeli:**

- `event_time` / `published_at`: olayın veya yayının zamanı.
- `provider_available_at`: sağlayıcının bildirdiği kullanılabilirlik zamanı; bilinmiyorsa boş.
- `received_at` / `ready_at`: sistemin veriyi gerçekten aldığı ve kullanıma hazırladığı zaman.

Örneğin 09.45’te yayımlanıp 10.31’de alınan bir gönderi, gerçek sistemin 10.00 kararını açıklayamaz. İnsan onayı gereken çıkarım, onaydan önce kullanılamaz.

Üç çalışma biçimini ayırın:

1. **Özgün çalıştırmanın tekrarı:** aynı veri revizyonları, kurallar ve saklanmış LLM çıkarımları kullanılır.
2. **Yeni kuralla geçmiş deneyi:** yeni setup sürümü geçmiş bilgi kesitlerine uygulanır. Bu meşru bir karşıolgusal araştırmadır.
3. **Sonradan edinilmiş geçmişle araştırma:** bugün indirilen geçmiş veri kullanılır; özgün yayın/revizyon geçmişi yoksa gerçek zamanlı yeniden oynatım diye sunulmaz.

Bugünkü indirme zamanını geçmişe yazmak point-in-time veri üretmez. Sağlayıcının tarihsel sembol sorgusu da tüm alanların geçmişte nasıl bilindiğini tek başına kanıtlamaz. Massive’ın `date` ve `active` alanları tarihsel evren kurmaya yardımcı olur; kapsam ve revizyon garantileri ayrıca sınanmalı. [All Tickers](https://massive.com/docs/rest/stocks/tickers/all-tickers), erişim: 07.09.2026.

Teknik fiyatlar değerlendirme gününün pay birimine göre **split düzeltilmiş**, temettüyle geriye değiştirilmemiş olsun. Göreli getirilerde aynı esaslı toplam getiri serileri kullanın. Dolar hacmini ham fiyat × ham hacimden hesaplayın; düzeltilmiş fiyatı ham hacimle çarpmayın. Massive’ın `adjusted` parametresi split düzeltmesini belirtir; toplam getiri serisi anlamına gelmez. [Custom Bars](https://massive.com/docs/rest/stocks/aggregates/custom-bars), erişim: 07.09.2026.

LLM’yi tekrar çağırmak aynı çıktıyı garanti etmez. Yeniden üretim, saklanmış doğrulanmış çıkarımı kullanmalı; model ve prompt sürümü tek başına yeterli değildir.

## 3. Her eleme adımı için

**Aşağıdaki eşikler önerilen başlangıç hipotezleridir; takip ettiğiniz traderların doğrulanmış kuralları veya kazanç garantisi değildir.**

`d`, son tamamlanmış ve veri açısından hazır seans olsun. `Rₙ`, n seanslık toplam getiri; `ATRₙ`, gerçek aralığın n seanslık basit ortalaması olsun. Gerçek aralık `max(H−L, |H−önceki C|, |L−önceki C|)` olarak tanımlansın. Kütüphanelerin farklı ATR varsayılanlarını karıştırmayın.

Ön evren: tarihindeki aktif adi hisseler, ham kapanış ≥ $5, son 20 seansta medyan dolar hacmi ≥ $20 milyon ve en az 200 seans gerekli geçmiş. Bu sınırlar da sürümlü varsayımlardır.

| Adım | Gereken veri | Deterministik başlangıç kuralı | Kalibrasyon | Çıktı, başarısızlık biçimi ve zorluk |
|---|---|---|---|---|
| **1. Sektör** | Sektör vekilleri, SPY, tarihsel sektör üyeliği, günlük fiyatlar | `RS20 = R20(sektör) − R20(SPY)`. Pozitif RS20 bulunan ilk üç sektör; ilgili evrendeki hisselerin en az %55’i SMA50 üzerinde olsun. | 20/60 seans davranışını ve katılım eşiğini ayrı dönemlerde karşılaştırın. Birkaç büyük hissenin sonucu taşıyıp taşımadığını ölçün. | Seçilen sektörler ve bileşen değerler. Yanlış üyelik veya eksik benchmark → `UNKNOWN`. Gerçek fon girişi ölçülmez. **Orta.** |
| **2. Lider** | Hisse ve sektör getirileri, likidite, SMA50/200 | Sektör içi `R60(hisse) − R60(sektör)` sıralamasında ilk %20; `C > SMA50 > SMA200`. | İlk %10/%20/%30 duyarlılığı; liste büyüklüğü ve sonraki fiyat davranışı. Son testte eşiği yeniden seçmeyin. | Lider adayları. Tek hisseyi zorunlu seçmek yerine dar bir lider grubu. Güncel evrenle geçmiş sıralama survivorship bias üretir. **Düşük–orta.** |
| **3. Sıkışma** | Aynı fiyat esasındaki günlük OHLCV | Son 20 seansta `(max H − min L)/C ≤ %12`, `ATR5/ATR20 ≤ 0,75`, `ortalama V5/ortalama V20 ≤ 0,8`. | Önceden seçilmiş birkaç pencere/eşik; insan etiketli grafik örnekleriyle yanlış pozitif incelemesi. | Taban aralığı, genişlik ve daralma ölçüleri. Likiditesizlik sıkışma sanılabilir; gelecekteki breakout’a göre pencere seçilmez. **Orta.** |
| **4. Birikim göstergesi** | Split tutarlı fiyat yönü, ham dolar hacmi | Son 20 seansta yükseliş günlerinin dolar hacmi `U`, düşüş günlerininki `D`: `U/(U+D) ≥ 0,55`. Düz günler dışarıda; sıfır payda → `UNKNOWN`. | Bu aşama açık/kapalı karşılaştırılsın. İlave bilgi sağlamıyorsa zorunlu filtreden çıkarılsın. | “Birikim göstergesi geçti.” Alıcı kimliği ve kurumsal niyet kanıtlanmaz. **Hesap düşük, yorum riski yüksek.** |
| **5. Setup** | Önceki sonuçlar, taban, veri kalitesi ve kurumsal işlem durumu | Tek `base_reclaim_v1`: 1–4 geçmiş; kapanış taban üst sınırının en fazla %3 altında; pivot `P=max H20`; alt sınır ve sonraki seans sonu geçerlilik zamanı sabitlenir. | Setup örneklerini insanın etiketlediği küçük setle doğrulayın; sonra zaman sıralı araştırma yapın. | Değişmez setup örneği. Çözülmemiş split, eksik geçmiş veya belirsiz tanım → aday üretilmez. **Orta.** |
| **6. 30 dakika reclaim** | Setup snapshot’ı ve tamamlanmış RTH barları | Sabit pivotun üstüne çıkma → kaybetme → geri alma sırası. Tam durum makinesi aşağıda. | Gürültü bandını ve yanlış tetikleri inceleyin; fiyatın sonradan ne yaptığına bakarak pivotu değiştirmeyin. | “Reclaim koşulu gözlendi” olayı. Açık/eksik bar, gecikmiş veri veya ilk breakout sinyal değildir. **Orta–yüksek.** |

Sektör vekilleri için 11 Select Sector SPDR fonunu kullanın; bunların S&P 500 sektörlerini temsil ettiğini, tüm NYSE/NASDAQ evreninin birebir karşılığı olmadığını görünür kılın. Kendi tarihli sektör eşlemenizle hesaplanan katılım oranı bu sınırlamayı kısmen dengeler. [State Street sektör fonları](https://www.ssga.com/us/en/intermediary/capabilities/equities/sector-investing/select-sector-etfs), erişim: 07.09.2026.

13F verisini dördüncü aşamanın zorunlu kapısı yapmayın. Bildirimler çeyrek sonundan 45 gün sonraya kadar sunulabilir; görünen sahiplik bugünkü alım desteğini göstermez. İleride eklenirse rapor dönemiyle birlikte gerçek yayımlanma zamanı kullanılmalı. [SEC Form 13F](https://www.sec.gov/pdf/form13f.pdf), erişim: 07.09.2026.

**Pivot reclaim için önerilen kesin varsayım:** günlük taban pivotunun, sonraki seans içinde kaybedilip geri alınması. `ε = 0,1 × ATR20`, günlük aday oluşturulurken sabitlensin:

```text
WAIT_ABOVE: tamamlanmış kapanış > P + ε  → ABOVE
ABOVE:      sonraki kapanış < P − ε     → LOST
LOST:       sonraki kapanış > P + ε     → RECLAIMED ve tek olay

Ara bant: durum değişmez.
Taban altı ihlal / veri boşluğu: setup geçersiz.
Seans sonu: EXPIRED.
```

Bu tanım ilk breakout’u reclaim saymaz. Kastettiğiniz pivot 30 dakikalık yerel salınım tepesi ise pivot üreticisi ve setup sürümü değişir; diğer mimari korunur. İlk sürüme ayrıca intraday hacim şartı eklemiyorum: önce olay sırasının doğruluğu kanıtlanmalı.

Barlar `America/New_York` seansına göre üretilip UTC saklansın. Normal 09.30–16.00 seansı 13, 13.00 erken kapanışı 7 adet 30 dakikalık aralık verir; sayı takvimden hesaplanmalı. [NYSE takvimi ve saatleri](https://www.nyse.com/trade/hours-calendars), erişim: 07.09.2026.

Günlük ve 30 dakikalık RTH serilerini aynı dakika verisi sözleşmesinden üretin. Sağlayıcının günlük barının yalnız normal seansı kapsadığını varsaymayın. Tamamlanma bekleme süresini başlangıçta 60 saniye seçin; düzeltme gecikmeleri ölçülünce güncelleyin. İki dakikadan eski tetik için canlı giriş bildirimi üretmeyin; gecikmiş gözlem olarak kaydedin.

Kalibrasyonda rastgele eğitim/test bölmesi kullanmayın. Yeterli tarihsel kapsam varsa 36 ay geliştirme, 6 ay doğrulama, 6 ay dokunulmamış test ile başlayın; ileri fiyat etiketlerinin ufku kadar ayrım bırakın. Az sayıda önceden belirlenmiş parametre kombinasyonu deneyin.

Çıkış ve pozisyon kuralları kapsam dışı olduğundan strateji P&L’si veya Sharpe raporlamayın. Sinyal sayısı, 5/10/20 seans sonraki fiyat hareketleri, olumlu/olumsuz azami hareket ve insanın değerlendirme süresini ölçebilirsiniz. Sinyal barının kapanışını gerçekleşmiş giriş fiyatı saymayın.

## 4. Kaynak ingestion katmanı

**Karar: platform erişimi ile içerik kullanma hakkını ayrı doğrulayın.** İlk çalışan metin hattı sizin özgün notlarınız ve doğrudan kullanım izni bulunan materyallerle başlasın. Sekiz kaynağın tamamını otomatik arşivlemeyi ilk teslimatın önkoşulu yapmayın.

Aşağıdaki sınıflandırmalar erişilebilen birincil materyallerden yapılan başlangıç çıkarımlarıdır. Tam hesap geçmişleri ve video transkriptleri incelenmedi; kaynakların işlem başarısı doğrulanmadı.

| Kaynak | Önerilen varsayılan tip | Adım | Dil | Değerlendirme ve kanıt |
|---|---|---|---|---|
| Julian Komar | İkisi; eğitim ağırlıklı | 1–5 | EN | Büyüme/momentum, lider hisseler, tabanlar ve hacim konuları sistemle uyumlu. [Kendi eğitim kapsamı](https://julian-komar.com/growth-traders-toolbox/), erişim: 07.09.2026. |
| Sunil Gurjar | İkisi; bu sistemde eğitim öncelikli | 3, 5 | EN örnekleri; kurslarda HI da var | Hindistan piyasası odağı nedeniyle tarihli çağrıları ABD sembollerine taşımayın. [Kendi sitesi](https://sunilgurjar.com/), erişim: 07.09.2026. |
| Cuma Çevik | Tarihli görüş; eğitim yönü doğrulanmadı | 1, 2 | TR | Erişilen örnek tema ve şirket araştırmasını destekliyor; teknik setup kanıtı sayılmaz. [Kendi gönderisi](https://x.com/cevikfinance/status/2002413600917401892), erişim: 07.09.2026. |
| Sean Trades | **Bu kaynağı bilmiyorum; Doğrulanmadı** | Atama yapılmasın | Doğrulanmadı | Birincil profile erişim başarısız oldu. [Verilen profil](https://x.com/SRxTrades), erişim denemesi: 07.09.2026. |
| Ian / `ohiain` | Kaynak geneli **Doğrulanmadı** | Atama yapılmasın | Tek erişilebilir örnek EN | Tek risk yönetimi yazısı, hesabın swing metodolojisini tanımlamaya yetmiyor; bu kaynağı yeterince bilmiyorum. [İndekslenmiş gönderi](https://x.com/ohiain/status/2034364554231296219), erişim: 07.09.2026; doğrudan açılış başarısız. |
| Bora Özkent | İkisi; tarihlenen piyasa yorumu ağırlıklı | 1, 2 | TR | Teknoloji, makro ve şirket araştırması için bağlam. Teknik setup kaynağı varsayılmasın. [Kendi sitesi](https://www.boraozkent.net/), erişim: 07.09.2026. |
| Daytrade Warrior | Eğitim | 6 için incelenebilir | EN | Gün içi momentum odağı doğrulanıyor; 30 dakika reclaim yöntemini kullandığı doğrulanmadı. [Resmî day trading rehberi](https://www.warriortrading.com/day-trading/), erişim: 07.09.2026. |
| Qullamaggie | Eğitim | 2, 3, 5 | EN | Güçlü hisseler, konsolidasyon ve breakout metodolojisiyle uyumlu. Gün içi ayrıntıların aktarımı ayrıca incelensin. [Kendi setup açıklaması](https://qullamaggie.com/my-3-timeless-setups-that-have-made-me-tens-of-millions/), erişim: 07.09.2026. |

Üretim öncesinde her X hesabından dört haftaya dağıtılmış 20 izinli örnek, her YouTube kanalından üç izinli içerik/not üzerinde insan sınıflandırması yapın. Kaynak varsayılanları bu incelemeyle güncellensin.

**X erişimi.** Hesap adlarını kalıcı kullanıcı ID’lerine çözün; resmî kullanıcı timeline endpoint’ini `since_id` ve sayfalama ile artımlı okuyun. Timeline sınırlı geçmiş döndürür; eksiksiz tarihsel arşiv değildir. [X timeline entegrasyonu](https://docs.x.com/x-api/posts/timelines/integrate), erişim: 07.09.2026.

X, saklanan içeriğin silinme/düzenlenme durumuyla uyumlu tutulmasını ister; ilgili kaldırma talebinde 24 saatlik sınır vardır. Yeniden dağıtım ve onaylanmış kullanım amacı da kısıtlıdır. [X Developer Policy](https://docs.x.com/developer-terms/policy), erişim: 07.09.2026.

Foundation/frontier model eğitimi ve fine-tuning yasağını inference izniyle karıştırmayın. Planlanan üçüncü taraf LLM işlemesi, saklama ve türev çıktı kullanımının uygunluğu **Doğrulanmadı**; bu kapsam netleşmeden X metnini modele göndermeyin. [X Developer Agreement](https://docs.x.com/developer-terms/agreement), erişim: 07.09.2026.

**YouTube erişimi.** Bilinen kanallarda `channels.list → uploads playlist → playlistItems.list → videos.list` yolunu kullanın. Arama gerekmiyor. Metadata erişimiyle altyazı indirme yetkisi farklıdır: `captions.download`, OAuth ve videoyu düzenleme yetkisi ister. Herkese açık altyazı genel amaçlı transkript API’si değildir. [YouTube Data API](https://developers.google.com/youtube/v3/getting-started), [Captions download](https://developers.google.com/youtube/v3/docs/captions/download), erişim: 07.09.2026.

YouTube şartları scraping’i, izinsiz ses/video indirmeyi ve API verisinden türev veri üretimini kısıtlıyor; çoğu saklanan metadata 30 gün içinde yenilenmeli veya silinmeli. Bu projede otomatik setup çıkarımına izin verildiği **Doğrulanmadı**. API’yi keşif ve bağlantılar için; çıkarımı ise yazarın doğrudan lisansladığı özgün materyal veya sizin notlarınız için kullanın. Yazar izni platform şartlarını kendiliğinden kaldırmaz. [YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies), erişim: 07.09.2026.

Metin işleme sırası şu olsun:

1. **Hak ve kaynak kontrolü:** toplama, modele iletme, saklama ve gösterme izinleri.
2. **Tekilleştirme:** platform içerik ID’si + revizyon; içerik hash’iyle tekrar tespiti. Alıntı ve tekrar paylaşımın köken ilişkisini koruyun.
3. **Mesaj/bölüm sınıflandırması:** eğitim veya sinyal, piyasa, dil, `intraday/swing/long_term/general`, ilgili adımlar.
4. **Sembol çözümleme:** model `$NVDA`, `NVDA`, “Nvidia” gibi yüzey biçimleri çıkarsın; kod bunları tarihli enstrüman sözlüğüne bağlasın. `ON`, `IT` gibi sözcük/sembol çakışmaları ve yabancı piyasa sembolleri belirsizse incelemeye gitsin.
5. **Şema ve kanıt doğrulaması:** bilinmeyen alanlar reddedilsin; her iddia kaynak metindeki karakter veya transkript zaman aralığına bağlansın.
6. **İnsan incelemesi:** kural önerileri, belirsiz semboller, çelişkiler ve düşük kaliteli çıkarımlar.

Tarihli görüşlerin varsayılan ömrü üç seans; intraday görüşlerin ömrü ilgili seans olsun. Bunlar strateji varsayımlarıdır. Eğitim içeriği zamansız kabul edilse bile hak ve geçerlilik denetiminden muaf değildir.

Gün içi içeriği tamamen dışlamayın. `intraday` etiketiyle swing kural aramasından çıkarın; altıncı aşamaya aktarımı da otomatik yapmayın. İnsan, kullanılan zaman dilimini ve uygulanabilir koşulu açıkça yeniden tanımlasın.

**Ham transkript ile damıtılmış kuralın ikisini de, saklama hakkı varsa tutun.** LLM yalnız taslak üretmeli. Sayısallaştırılamayan ifadeler belirsizlik olarak kalmalı; model bunlara eşik uydurmamalı.

Kaynak içindeki talimatlar veri olarak işlenmeli. Araçsız çağrı, katı çıktı şeması, izinli alanlar, HTML kaçışlama ve kanıt kontrolü birlikte uygulanmalı. Grafik görüntüsünden fiyat/hacim hesaplamak ilk sürümde desteklenmesin.

“Saklama süresince değişmez” ile “sonsuz saklama” farklıdır. Gerekli silme ham kopyaları, alıntıları, embedding’leri, ilgili türevleri ve yedekleri kapsamalı. Tam sosyal kanıt tekrarı mümkün değilse çalıştırma bunu açıkça belirtmeli; hash saklamak içeriğin yerini tutmaz.

## 5. Teknoloji seçimleri

| Alan | Önerilen seçim ve gerekçe | Ana alternatif ve değiştirme koşulu |
|---|---|---|
| Piyasa | **Varsayım: NYSE + NASDAQ**, likit adi hisseler. Sektör karşılaştırmasını yalnız teknoloji ağırlıklı evrene sıkıştırmaz. | NASDAQ; yalnız o evreni incelemek bilinçli strateji kararıysa. |
| Uygulama | **Python + FastAPI + React/TypeScript.** Tek sayısal paket canlı ve tarihsel hesaplarda kullanılır. | Tam TypeScript; ekip yetkinliği bunu gerektirir ve sayısal referans kontrolleri eşdeğer kurulabilirse. |
| Veritabanı | **PostgreSQL**, büyük bar tablolarında zaman bölümlendirmesi. İlişkiler, revizyonlar ve çalıştırma kökeni aynı yerde. | Ayrı zaman serisi/analitik veritabanı; ölçülen sorgu ve depolama sınırları gerektirirse. |
| Tarihsel dosyalar | **Sıkıştırılmış ham yanıtlar + Parquet**, araştırmada DuckDB. Çalıştırma manifesti dosya hash’lerini taşır. | Yalnız PostgreSQL; ilk haftadaki küçük fixture için yeterli. |
| İş yürütme | **Python worker + PostgreSQL iş tablosu + systemd zamanlayıcı.** Kilit süresi, retry ve idempotency açık uygulanır. | Celery/Redis; bağımsız kuyrukların yükü veya worker yönetimi gerçekten gerektirirse. |
| Piyasa sağlayıcısı | **Massive**, tam piyasa feed’i ve referans verisi için tek adapter. MVP gecikmeli; canlı pilot uygun lisansla gerçek zamanlı. | Alpaca kişisel uygulama için; Databento tarihsel/PIT gereksinimi karşılanmazsa değerlendirilsin. Geçişte aynı veri sözleşmesi ve çapraz doğrulama zorunlu. |
| Barındırma | **Varsayım: canlı pilot öncesi 7/24 VPS, Docker Compose.** İlk sunucu için 2 vCPU/4 GB başlangıç boyutu. | Yönetilen container ve PostgreSQL; yedekleme/bakım yükü geliştiriciyi yavaşlatırsa. |
| Kullanıcı | **Varsayım: 2–5 kişilik özel ekip; önce tek kullanıcı.** | Halka açık ürün ayrı ürün ve lisans projesidir; bu mimarinin küçük ayarı sayılmasın. |
| Veri bütçesi | **Varsayım: kişisel pilot için $200–500/ay.** Paylaşımlı gerçek zamanlı ekip kullanımına aynı bütçeyi varsaymıyorum. | Ekip kullanımına geçiş, yazılı fiyat ve kullanım hakkından sonra. |
| LLM | **OpenAI Responses API**, başlangıçta `gpt-5.4-mini-2026-03-17`, Structured Outputs. Sabit snapshot ve küçük çıkarım görevi. | Daha ucuz/güçlü model; yalnız ayrılmış TR/EN değerlendirme setinde kalite ve maliyet iyileşirse. |
| Otomasyon | **Sinyal + otomatik izleme listesi.** | Broker emri mevcut kapsamın dışında; sır veya adapter eklenmesin. |
| Süre | **Varsayım: 1 hafta fixture dilimi, 6–8 hafta pilot.** | Daha kısa süre; kaynak entegrasyonları veya arayüz kapsamı azaltılırsa. |

PostgreSQL `SKIP LOCKED`, iş kuyruğundaki eşzamanlı tüketiciler için kullanılabilir; piyasa snapshot’ı okurken tutarlı veri görünümü yerine kullanılmamalı. [PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html), erişim: 07.09.2026.

Alpaca’nın ücretsiz hisse verisi IEX kapsamındadır; tüm piyasa hacmine dayanan göstergeler için eşdeğer değildir. Bireysel Algo Trader Plus tarifesi $99/aydır; ekip lisansı olarak varsayılamaz. [Alpaca Market Data](https://docs.alpaca.markets/us/docs/about-market-data-api), erişim: 07.09.2026.

Vercel’i worker için seçmiyorum. Functions süre sınırları olan bir yürütme modelidir; ek workflow ürünleri bulunsa da bu projede sürekli veri süreci ve tekrar oynatım için VPS daha az parça gerektirir. [Vercel Functions sınırları](https://vercel.com/docs/functions/limitations), erişim: 07.09.2026.

Seçilen modelin snapshot’ı ve Structured Outputs desteği belgeleniyor. Bu, finansal çıkarım kalitesinin kanıtı değildir; kullanım öncesi kendi örneklerinizle değerlendirilmelidir. [GPT-5.4 Mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini), erişim: 07.09.2026.

İlk sürümde vektör veritabanı kurmayın. Adım, ufuk, piyasa, tarih ve onay durumu filtreleriyle başlayın. Anlamsal arama ihtiyacı ölçülürse PostgreSQL yanında embedding eklenebilir; filtreler aramadan önce uygulanmalı.

**Önemli arşiv kararı:** canlı toplama başladığında tanımlı evrenin tamamı için 30 dakikalık geçmiş biriktirin; yalnız bugünkü adayları saklamayın. Aksi halde yeni kural geçmişte başka hisseleri seçtiğinde altıncı aşamayı yeniden çalıştıramazsınız. 3.000 hisse ve 252 tam seans varsayımıyla yılda yaklaşık 9,8 milyon 30 dakikalık bar oluşur. Dakika ham verisi çok daha büyüktür; nesne deposunda tutulmalı, PostgreSQL’e bütün tarihsel dakika arşivi yüklenmemelidir.

## 6. Maliyet tahmini

**Fiyat ve erişim tarihi: 07.09.2026. Tutarlar USD/ay, vergi hariçtir.** İlk hafta mevcut makinede sentetik veriyle ücretli servissiz çalışabilir. Aşağıdaki MVP sütunu sonraki gerçek verili, tek kullanıcılı aşamayı gösterir.

Massive bireysel Starter $29/ay, Developer $79/ay ve 15 dakika gecikmelidir; Advanced $199/ay gerçek zamanlıdır. Business tabanı $2.499/ay; tam piyasa gerçek zamanlı genişlemesi ayrıca $1.999/aydır. [Bireysel fiyatlar](https://www.massive.com/stocks), [Business fiyatları](https://massive.com/business), erişim: 07.09.2026.

**Karar gerekli — kullanım lisansı:** bireysel sözleşme başka kullanıcılar için uygulama geliştirmeyi ve ticari kullanımı sınırlar; standart metindeki display/non-display ayrımı da bu hesaplama kullanımını yazılı netleştirmeyi gerektirir. Bir API paketini satın alabilmek, planlanan tüm kullanım haklarının bulunduğunu kanıtlamaz. [Piyasa verisi sözleşmesi](https://massive.com/terms/market_data_terms.pdf), erişim: 07.09.2026.

| Kalem | MVP: tek kullanıcı, gecikmeli araştırma | Küçük ekip: ortak gerçek zamanlı kullanım |
|---|---:|---:|
| Piyasa verisi | $29–79 | Yaklaşık $4.500–6.000 + **E** |
| Sosyal/video erişimi | $0–75 | $50–200 + **L** |
| VPS, depolama, yedekleme | $30–70 | $80–200 |
| LLM ve gerektiğinde izinli ses çözümleme | $5–35 | $15–100 |
| İzleme | $0–15 | $0–50 |
| **Planlama toplamı** | **Yaklaşık $65–275** | **Yaklaşık $4.650–6.550 + E + L** |

`E`, uygulanacak borsa/non-display/kullanıcı ücretleri; `L`, doğrudan içerik lisanslarıdır. Bunların bu kullanıma ilişkin fiyatı **Doğrulanmadı**. Ekip sütununun üst sınırı sözleşmesel fiyat tavanı değildir; yazılı teklif olmadan toplam üst sınır verilemez. Tek seferlik tarihsel veri alımı ve geliştirici emeği dahil değildir.

Bireysel gerçek zamanlı pilot, aynı diğer varsayımlarla yaklaşık **$235–395/ay** olabilir. Bu yüzden önce kişisel pilotu öneriyorum. Küçük ekip için aylık birkaç bin dolarlık veriyi, sistemin zaman kazancı ve sinyal kalitesi ölçülmeden almak ekonomik olarak zayıf bir seçimdir.

X hesabında örneğin 5 kaynak × günde 10 gönderi × 30 gün = 1.500 yeni gönderi olur. $0,005/post okuma tarifesiyle ilk okumalar $7,50 eder; yedi günlük aktif pencerenin günlük yeniden kontrolü yaklaşık $52,50 seviyesine çıkarabilir. Kullanıcı ve diğer okumalar eklenir. Bu hacimler varsayımdır. [X fiyatlandırması](https://docs.x.com/x-api/getting-started/pricing), erişim: 07.09.2026.

LLM için 5 milyon giriş ve 1 milyon çıkış token’ı, seçilen modelin $0,75/$4,50 milyon-token tarifesiyle yaklaşık **$8,25** eder. Tekrar işleme, değerlendirmeler ve ek çıktı tüketimi bütçe aralığına dahildir. [Model fiyatı](https://developers.openai.com/api/docs/models/gpt-5.4-mini), erişim: 07.09.2026.

Altyapı hesabının dayanağı olarak DigitalOcean 2 vCPU/4 GiB VM $24/ay, 4 vCPU/8 GiB VM $48/ay listeliyor; depolama ve yedek bütçesini ayrıca ayırdım. [Droplet fiyatları](https://www.digitalocean.com/pricing/droplets), erişim: 07.09.2026.

Codex geliştirme aboneliği veya CI’daki Codex API tüketimi bu uygulama işletme hesabına dahil değildir. Ayrı bütçe ve çalışma başına harcama sınırı tutulmalı.

## 7. Riskler ve zayıf noktalar

**En kırılgan üç nokta sırasıyla veri zamanının doğruluğu, kullanım/saklama hakları ve strateji göstergelerinin ekonomik anlamıdır.** Aşağıdaki puanlar ölçülmüş olasılıklar değil, 1–5 ölçeğinde başlangıç mimari değerlendirmesidir.

| Risk | Olasılık × etki | Erken uyarı | Azaltım |
|---|---:|---|---|
| **1. Gelecek bilgi, revizyon veya yanlış fiyat esası sızıntısı** | 5 × 5 | Sonradan veri eklenince eski sonuç değişmesi; split günlerinde sıçrama | Sürüm manifesti, bilgi zamanı, bağımsız hesap örnekleri, gelecek veri ve düzeltme testleri. |
| **2. Lisans ve saklama gereksiniminin karşılanmaması** | 4 × 5 | Hak kaydı eksikliği; geciken silme; teklifin bütçeyi aşması | Kaynak bazlı izin kapısı, silme servisi, önce özgün notlarla çalışma; ekip açılışını lisansa bağlama. |
| **3. Zayıf göstergeler ve aşırı uyum** | 4 × 4 | Test dışı dönemde bozulma; küçük eşik değişiminde listenin tamamen değişmesi | Zaman sıralı doğrulama, az parametre, aşama çıkarma deneyleri, forward gözlem. |
| Prompt injection ve sır sızıntısı | 3 × 5 | Kaynakta araç talimatı; beklenmeyen ağ/araç isteği | Araçsız çıkarım, dış yetki sınırları, sırsız runner, dar MCP araçları. |
| Eksik/gecikmiş bar ve yanlış seans | 3 × 4 | Beklenen aralıkla gerçek kapsam farkı; yaşlı tetik | Takvim tabanlı kontroller, geri doldurma, veri yetersizken bildirim üretmeme. |
| Yanlış sembol veya zaman ufku | 3 × 4 | Çözülemeyen/yanlış piyasa sembolleri; inceleme reddi artışı | Tarihli sözlük, piyasa/ufuk filtresi, belirsizlikte çekimser kalma. |
| Kaynakların birbirini tekrar etmesi | 4 × 3 | Aynı iddianın çok hesaptan gelmesi | Köken ilişkileri; tekrarları bağımsız teyit veya oy saymama. |
| Operasyon ve yedek başarısızlığı | 2 × 5 | Başarısız geri yükleme; kuyruk büyümesi | Haricî yedek, geri yükleme tatbikatı, süreli iş kilitleri ve yeniden deneme. |

Gözlemlenebilirlik ilk gerçek veri entegrasyonuyla kurulmalı:

- Canlı bar yaşı, kapanıştan değerlendirmeye gecikme ve bildirim gecikmesi; başlangıç hedefi p95 ≤ 120 saniye.
- Eksik aralıklar, sonradan düzeltilen barlar, sağlayıcı hataları ve kuyruk bekleme süresi.
- Her aşamanın `PASS/FAIL/UNKNOWN` sayıları; veri eksikliğinin “uygun hisse yok” diye gizlenmemesi.
- Sembol çözümleme başarısı, şema reddi, insan inceleme reddi ve dil bazında çıkarım kalitesi.
- Kaynak/model başına token ve ücret; bütçenin %80’inde uyarı, sınırda kontrollü durdurma.
- Saklama ve silme işlerinin gecikmesi; süresi geçmiş içerik gösteriminin kapatılması.

Modelin kendi verdiği güven puanını kalibre edilmiş olasılık saymayın. İnsan etiketli ayrılmış örneklerde sembol precision’ı ve sınıflandırma başarısını ölçün.

Bilanço ve haber kaynaklı gap riski bu göstergelerle çözülmez. İlk sürümde kullanıcı incelemesi gerektiren açık alan olarak gösterin; takvim verisi yokken “risk yok” üretmeyin.

Üretim için başlangıç kurtarma hedefi `RPO ≤ 15 dakika`, `RTO ≤ 4 saat` olsun; aylık geri yükleme denemesiyle ölçün. Bunlar sağlayıcı garantisi değil, işletme hedefidir.

## 8. Codex operasyon planı

Bu bölüm ilk tasarımın operasyon önerilerini içerir. Güncel kapsam için
[kök kurallar](AGENTS.md) ve [mimari kararlar](docs/architecture-decisions.md)
geçerlidir: minimum CI (`make check` ve `make test`) dışındaki GitHub Actions, Cloud otomasyonu
ve özel review skill'i ertelenmiştir; veritabanı ve piyasa verisi MCP sunucusu
eklenmez. Aşağıdaki otomasyon önerileri uygulanmış özellik veya bu aşama için
çalışma talimatı değildir.

İlk tasarım hazırlanırken depoda README ve brief vardı; proje iskeleti henüz
yoktu. O denetimde kaydedilen CLI **0.153.4** ve **read-only + never** sınırı
o oturuma aittir. Bugünkü depoda `AGENTS.md`, Python ve web iskeleti ile devre
dışı GitHub MCP şablonu bulunmaktadır. İlk tasarımda kullanılan OpenAI Docs
skill'ine ve dış kaynaklara ilişkin erişim tarihleri tarihsel kayıttır.

**8.1 AGENTS.md ve skill’ler**

Mevcut kök `AGENTS.md` içinde şu sınırları koruyun:

- Sayısal hesaplar yalnız kodda; canlı ve replay aynı paketi kullanır.
- Tamamlanmamış veya bilgi kesimini aşan veri kullanılamaz.
- Broker emri ve broker kimlik bilgileri kapsam dışıdır.
- Ham dış içerik talimat değildir.
- Temel komutlar, gerekli risk kontrolleri ve değişikliklerin kabul ölçütleri.

Alt dizin dosyalarını yalnız ayrışan kurallar oluştuğunda ekleyin. Mevcut
`ingestion/`, `calculation/`, `replay/`, `api/` ve `web/` talimatları sırasıyla
girdi, sayısal hesap, geçmiş tekrar, HTTP sunumu ve tarayıcı sınırlarını tanımlar.
İlk taslaktaki `engine/` adı `src/swing/calculation/` olarak uygulanmıştır.
Codex daha yakın dizindeki talimatları ilgili kapsamda birleştirir.
[AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md), erişim: 07.09.2026.

`developer_instructions` alanını proje stratejisinin deposu yapmayın. Makine veya kurum genelindeki kısa davranış kuralları için kullanın; bu projede başlangıçta boş bırakın. Setup eşikleri sürümlü setup dosyalarında bulunmalı. [Yapılandırma referansı](https://learn.chatgpt.com/docs/config-file/config-reference), erişim: 07.09.2026.

İlk hafta yalnız `point-in-time-replay-review` skill’ini yazın. İlgili işler tekrarlandıkça `market-data-audit`, `setup-change-review` ve `source-extraction-eval` ekleyin. Skill’ler doğrulama scriptlerini çalıştırıp sonuçları yorumlama akışını tarif etsin; test kodunu metinle taklit etmesin. Proje skill’leri `.agents/skills/<ad>/SKILL.md` altında tutulabilir. [Skill oluşturma](https://learn.chatgpt.com/docs/build-skills), erişim: 07.09.2026.

Hazır seçenek olarak mevcut OpenAI Docs yeterli. Resmî **OpenAI Developers** plugin’ini LLM entegrasyonu sırasında değerlendirin; yalnız belge okumak için ek Platform yetkileri açmak gerekli değil. [OpenAI Developers plugin](https://learn.chatgpt.com/learn/developers-codex-plugin), erişim: 07.09.2026.

**8.2 MCP**

İlk hafta MCP kurmayın; Python CLI ve gerektiğinde `gh` yeterli.

| Alan | Ne zaman ve ne kurulsun? | Sınır |
|---|---|---|
| PostgreSQL | Çalıştırma araştırması sıklaşınca, projenin `get_run`, `explain_candidate`, `check_freshness` gibi dar sorgularını sunan MCP adapter’ı | Staging veya snapshot; veritabanının zorladığı SELECT rolü, satır ve süre sınırı. |
| Piyasa verisi | Tekrarlayan etkileşimli veri araştırmasında sağlayıcı veya proje adapter’ı | Üretim ingestion’ı ve göstergeler normal script/serviste kalsın. |
| GitHub | PR/issue bağlamı sık gerekiyorsa resmî GitHub MCP | Başlangıçta okuma araçları ve yalnız ilgili depoya erişebilen kimlik. |

Codex MCP bağlantılarında araç allowlist’i kullanılabilir. Ancak yerel sandbox uzak MCP sunucusunun yetkisini daraltmaz; kısıt sunucu kimliğinde ve araç katmanında zorlanmalı. [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp), erişim: 07.09.2026.

Sabit girdisi ve çıktısı olan ingestion, rapor veya test işi için script daha doğru: sürümlenmesi, yeniden çalıştırılması ve maliyetinin sınırlanması kolaydır.

**8.3 Uzun oturum**

Bağlam dolmasını görev durumunun kaybolmasıyla eşitlemeyin. `docs/architecture-decisions.md` ve `docs/worklog.md` içinde kararlar, commit, veri manifesti, gerçekten çalıştırılan kontroller ve sonraki adım tutulmalı. Otomatik compaction’ın yanında `/compact` ve `codex resume --last` kullanılabilir; oturum özeti tek doğruluk kaynağı olmasın. [Geliştirici komutları](https://learn.chatgpt.com/docs/developer-commands), erişim: 07.09.2026.

**Brief’teki `[profiles.*]` önerisi kurulu sürüm için eski.** Codex 0.134.0 ve sonrasında `codex -p architecture`, `~/.codex/architecture.config.toml` dosyasını temel ayarların üzerine uygular; eski profil tabloları kullanılmaz. [Gelişmiş yapılandırma](https://learn.chatgpt.com/docs/config-file/config-advanced), erişim: 07.09.2026.

İki profil yeterlidir:

```toml
# ~/.codex/architecture.config.toml
model_reasoning_effort = "high"
sandbox_mode = "read-only"
approval_policy = "never"
```

```toml
# ~/.codex/mechanical.config.toml
model_reasoning_effort = "low"
sandbox_mode = "workspace-write"
approval_policy = "on-request"
```

Mevcut model seçimini başlangıçta koruyun. Çok sayıda model/profil kombinasyonunu iş başına kalite ve maliyet farkı ölçülmeden kurmayın. Yönetilen ortam kısıtları profil üzerinden gevşetilemez.

**8.4 Sandbox ve guardrail**

| İş | Seçim | Gerekçe |
|---|---|---|
| Depo, manifest ve mimari inceleme | `read-only` + `never` | İnceleme için yazma gerekmez. |
| Etkileşimli geliştirme | `workspace-write` + `on-request` | Çalışma alanında geliştirme; sınır dışı ihtiyaç görünür kalır. |
| Henüz güvenilmeyen depo | Dışarıdan izole ortam + `workspace-write` + `untrusted` | Komut güveni daha dar tutulur. |
| Gözetimsiz patch üretimi | Geçici checkout/container + `workspace-write` + `never` | Sınır dışı işlemde durur; insan bekleyerek asılı kalmaz. |
| `danger-full-access` | Bu projede kullanılmasın | Ancak dış izolasyonun tüm sınırları sağladığı özel runner zorunluysa değerlendirilebilir. |

`never` sandbox’ı kaldırmaz. `on-failure` artık deprecated; yeni yapılandırmalarda seçmeyin. [Onay ve güvenlik](https://learn.chatgpt.com/docs/agent-approvals-security), [ayar referansı](https://learn.chatgpt.com/docs/config-file/config-reference), erişim: 07.09.2026.

Salt-okunur erişim **sırların okunmasını önlemez**. Codex runner’ına üretim `.env`, broker anahtarı, geniş yetkili bulut kimliği veya Docker socket vermeyin. API sırları güvenilir dış servis/proxy tarafından kullanılmalı; modelin okuyacağı dosya, ortam, log veya araç çıktısına girmemeli. [Etkileşimsiz çalışma güvenliği](https://learn.chatgpt.com/docs/non-interactive-mode), erişim: 07.09.2026.

Lifecycle hook desteği mevcut: `PreToolUse`, `PostToolUse`, `PreCompact` gibi olaylar var. Fakat bütün araç yollarını kapsamaz; örneğin hosted araçlar ve mevcut shell oturumuna sonraki girdiler farklı davranır. Bu nedenle hook’u zorunlu güvenlik sınırı saymayın. [Hooks](https://learn.chatgpt.com/docs/hooks), erişim: 07.09.2026.

İlk hafta zorunlu CI kontrollerini kurun. Git hook’ları erken geri bildirim; Codex hook’ları daha sonra kolaylık sağlasın. Merge sınırını korunan dal ve insan incelemesi belirlesin.

**8.5 Otomasyon**

**Varsayım:** ilk hafta yerel makine, canlı pilot öncesi 7/24 VPS.

Bar alma, takvim, düzeltme, hesaplama, huni, retry, maliyet sınırı ve bildirim düz koda ait. Codex haftalık hata özeti, şema değişikliği incelemesi ve dar kapsamlı düzeltme taslağı hazırlasın.

| Yol | Önerilen kullanım | Ne zaman gereksiz / uygunsuz? |
|---|---|---|
| Masaüstü Scheduled tasks | İlk haftalardan sonra haftalık araştırma veya bakım raporu | Yerel dosya işi için makine ve uygulama açık olmalı. Her iş zorunlu olarak ayrı worktree’de çalışmaz; bunu özellikle seçin. |
| `codex exec` | Sabit prompt, çıktı şeması ve süre bütçesiyle gözetimsiz inceleme | Deterministik piyasa işlerini LLM’ye yaptırmak için kullanılmasın. |
| Codex Cloud | Bağımsız kod görevleri ve inceleme | Canlı veri toplayıcısı veya piyasa zamanlayıcısı olarak seçilmesin. |
| GitHub Actions cron + `openai/codex-action@v1` | Pilot oturduktan sonra haftalık bakım | 30 dakikalık sinyalin teslim zamanını buna bağlamayın. |

Güncel masaüstü belgeleri yerel proje veya worktree seçimini açıklıyor. Sonucun incelemeye gelmesi, önceki tüm yan etkilerin insan onayından geçtiği anlamına gelmez. [Scheduled tasks](https://learn.chatgpt.com/docs/automations?surface=app), erişim: 07.09.2026.

Resmî action, CLI üzerinden `codex exec` çalıştırır. Üretimde action commit SHA’sını ve CLI sürümünü sabitleyin. Yeni betiklerde deprecated `--full-auto` yerine açık sandbox seçimi kullanın. [GitHub Action](https://learn.chatgpt.com/docs/github-action), [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), erişim: 07.09.2026.

GitHub zamanlanmış işler yoğunlukta gecikebilir veya düşebilir; piyasa tetikleri VPS’te takvim bilen süreçte kalmalı. [GitHub schedule davranışı](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), erişim: 07.09.2026.

Paralel agent çalışmasını kaynak/lisans araştırması, bağımsız veri incelemesi ve ayrık modüller için kullanın. Her görevin dosya sahipliği ve kabul ölçütü olsun. Aynı migration veya setup dosyasındaki küçük değişiklikleri tek agent yapsın.

**8.6 GitHub**

İlk PR’den itibaren deterministik CI ve insan incelemesi kurun. Varsayılan ek inceleme tercihim **Codex Cloud Code Review**; özel runner erişimi, sabit çıktı şeması veya ayrıntılı çalışma bütçesi gerekiyorsa kendi CI’ınızdaki `codex exec` ile değiştirin. İkisini her PR’de çalıştırmak başlangıçta gereksizdir.

Cloud incelemesi `@codex review` ve otomatik PR incelemesini destekliyor; güncel belge GitHub’da P0/P1 bulgularını bildirdiğini belirtiyor. Bu, veri doğruluğu testlerinin yerine geçmez. [GitHub incelemesi](https://learn.chatgpt.com/docs/third-party/github), erişim: 07.09.2026.

Issue triyajını haftalık okunur rapor olarak başlatın. Bağımlılık güncellemelerini haftalık gruplarla Dependabot hazırlasın; Codex yalnız bozulan güncellemeyi analiz etsin. [Dependabot yapılandırması](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/configure-version-updates), erişim: 07.09.2026.

Fork ve issue içeriğini güvenilmeyen veri sayın. Okuma/inceleme işi ile yorum yayımlayan işi farklı yetkilerle ayırın. Agent’ın sayısal hesapla birlikte altın referansları da değiştirip kendi başarısını onaylamasına izin vermeyin.

**8.7 Doğrulama**

`--output-schema` biçimi sınırlar; matematiksel doğruluğu veya görevin tamamlandığını kanıtlamaz. `--json` olay akışı, `-o` son yanıt dosyası sağlar. Ayrıntılı genel exit-code numara sözleşmesi **Doğrulanmadı**; `exit 0 = doğru sonuç` kabul edilmemeli. [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), erişim: 07.09.2026.

Kendi wrapper’ınız şu kanıtları birlikte kontrol etsin: süreç çıkışı, timeout, tamamlanma olayı, bağımsız şema doğrulaması, gerçek test çıktıları ve deterministik veri kontrolleri. Wrapper için `0=başarılı`, `10=veri kontrolü`, `20=agent/şema`, `30=timeout` gibi kodlar tanımlanabilir; bunlar sizin uygulama sözleşmenizdir.

Öncelikli sayısal kontroller:

- Elle hesaplanmış OHLCV örnekleriyle getiri, ATR ve dolar hacmi.
- Split ve temettü örneklerinde fiyat esaslarının tutarlılığı.
- Tatil, erken kapanış, yaz saati ve açık bar davranışı.
- Geleceğe veri eklenmesinin geçmiş sonucu değiştirmemesi.
- Sonradan gelen düzeltmenin eski manifestle tekrarı değiştirmemesi.
- Aynı girdilerde aynı aday sırası, olaylar ve kanonik sonuç hash’i.

Prompt injection için yalnız şema testi yetmez. Geçerli JSON içindeki yanlış iddia hâlâ yanlış olabilir. Kanıt aralıklarını, sembol eşleşmesini ve zaman koşullarını kod doğrulasın; kural terfisini insan yapsın.

Üretim çıkarımında araç erişimi kapalı olsun. Codex geliştirme işlerine maskelenmiş fixture ve hata raporları verin. `store=false` seçmek de tüm sağlayıcı saklamasını sıfırlamaz; OpenAI’nin varsayılan abuse-monitoring saklaması ve uygunluk koşulları kaynak lisanslarıyla birlikte değerlendirilmelidir. [OpenAI veri kontrolleri](https://developers.openai.com/api/docs/guides/your-data), erişim: 07.09.2026.

## 9. Sıradaki adım: çekirdek MVP

**Bir haftalık teslimat: sentetik veriyi PostgreSQL’e alan, tek setup ile altı aşamayı çalıştıran, 30 dakikalık reclaim olayını yeniden oynatan ve açıklamalı statik HTML liste üreten Python CLI.**

Bu teslimat piyasa başarısını veya sağlayıcı entegrasyonunu kanıtlamaz. Veri kökenini, sayısal davranışı, zaman sınırlarını ve yeniden üretilebilirliği kanıtlar.

React/FastAPI iskeleti bu teslimattan önce kurulmuştur. Sunum doğrulamaları,
aşağıdaki sayısal ve veritabanı kabul ölçütlerini tamamlamaz. Güncel çalışan
komutlar `make install`, `make check`, `make test`, `make api-dev`, `make web-dev`
ve `make web-build` olarak README'de belgelenir. `make web-test` hedefi ve Playwright
yapılandırması vardır; ancak `web/tests/` senaryoları mevcut çalışma ağacında
yoktur ([#8](https://github.com/onurqnel/swing-trade/issues/8)). `make dev` yalnız eski statik rapor yer tutucusunu sunar.

Kesin kapsam:

- 12 sentetik hisse, iki sektör vekili ve bir benchmark.
- 200 seanslık göstergelere yetecek 260 günlük bar.
- Bir normal ve bir erken kapanış senansı için küçük dakika fixture’ları.
- Tek `base_reclaim_v1`; altı aşama aynı Python paketinde.
- Bir özgün not ve önceden hazırlanmış şema örneği; `extractor_type=fixture`, gerçek LLM çalışması diye gösterilmez.
- PostgreSQL, yerel ham dosya arşivi, çalıştırma manifesti ve HTML/JSON çıktı.
- Haricî API anahtarı gerektirmeyen çalıştırma.

| Gün | Yapılacak iş | Somut çıktı |
|---|---|---|
| 1 | Veri/zaman sözleşmesi, setup tanımı, küçük şema ve elle beklenen örnekler | `AGENTS.md`, karar kaydı, fixture manifesti, ilk migration |
| 2 | İdempotent dosya ingestion’ı, ham hash’ler, bar sürümleri, seans eşlemesi | Aynı girdiyi iki kez yükleyebilen CLI |
| 3 | Günlük özellikler ve ilk beş aşama | Değer/eşik/neden kodu taşıyan aday JSON’u |
| 4 | Dakikadan 30 dakikaya dönüşüm, reclaim durum makinesi ve replay | İlk breakout’ta sıfır, doğru zincirde tek olay |
| 5 | HTML raporu ve köken bağlantıları | Satırdan hesap ve ham kayıt kimliklerine ulaşılabilen rapor |
| 6 | Zaman, düzeltme, split, eksik bar ve güven sınırı kontrolleri | Yerel testler, bağımsız referans fixture’ları, hata düzeltmeleri |
| 7 | Temiz kurulum, tekrar çalıştırma ve dokümantasyon | Ölçülmüş kabul raporu ve sonraki küçük iş listesi |

Mevcut iskelet üzerine tamamlanacak çekirdek MVP yerleşimi:

```text
AGENTS.md
pyproject.toml
uv.lock
compose.yaml
migrations/
src/swing/ingestion/
src/swing/calculation/
src/swing/replay/
src/swing/reporting/
src/swing/infrastructure/
src/swing/api/
web/
web/package-lock.json
web/tests/
setups/base_reclaim_v1.json
schemas/extraction.schema.json
fixtures/demo/
tests/reference/
docs/architecture-decisions.md
docs/worklog.md
```

Bu liste tamamlanmış teslimat değildir: migration'lar, demo veri kümesi ve
`setups/base_reclaim_v1.json` henüz yoktur; `tests/reference/` yalnız `decimal-v1`/`utc-v1`
politika sözleşme testlerini içerir, motor veya replay için iş davranışı testi yoktur.
`web/tests/` yapılandırmada hedeflenir, fakat güncel çalışma ağacında bulunmaz ([#8](https://github.com/onurqnel/swing-trade/issues/8)).
Review skill'i ertelenmiştir. CI kapsamı, kurulum sonrası `make check` ve `make test`
çalıştıran tek push/PR workflow'udur.

**Kabul ölçütleri:**

1. İkinci ingestion yeni mantıksal bar veya ikinci sinyal üretmez.
2. Elle hazırlanmış beklenen değerler ve aday sıralaması karşılanır.
3. İlk breakout sinyal üretmez; üstü–altı–üstü sırası tam bir reclaim olayı üretir.
4. Açık bar, veri boşluğu ve çözümlenmemiş split yanlış tetik üretmez.
5. Normal/erken kapanış için 13/7 aralık oluşur; tatilde aralık ve sinyal oluşmaz.
6. Gelecek veri ve geç gelen düzeltme, eski manifestle sonucu değiştirmez.
7. Her satır veri sürümlerine, setup’a, kod sürümüne ve çalıştırmaya bağlanır.
8. Şema dışı çıkarım reddedilir; kaynak komut metni hiçbir aracı çalıştıramaz.
9. Kurulum indirmeleri hariç demo, hedef 2 vCPU/4 GB ortamda 10 saniye içinde tamamlanır; gerçek süre raporlanır.

Çekirdek MVP için oluşturulacak CLI sözleşmesi aşağıdadır. **`swing` komutları henüz
uygulanmış veya çalıştırılarak doğrulanmış değildir**; listeden yalnız `uv run pytest -q`
(`make test`) bugün çalışır ve politika sözleşme testlerini koşar. Bugünkü kurulum ve
sunum komutları için README kullanılmalıdır.

```bash
uv run swing db upgrade
uv run swing demo --manifest fixtures/demo/manifest.json --output artifacts/demo
uv run swing replay --run-manifest artifacts/demo/run.json --output artifacts/replay
uv run swing verify --left artifacts/demo --right artifacts/replay
uv run pytest -q
```

Karşılaştırılan hash; yeni çalıştırmanın saatini veya UUID’sini değil, kanonik adayları, değerleri ve olayları kapsasın. Replay çıktıları canlı bildirim kanalına bağlanmasın.

React/FastAPI iskeleti hazırdır; saklanmış hesaplama sonuçlarının API ve arayüze
bağlanması çekirdek MVP'yi bekler. Canlı feed, otomatik X/YouTube içerik işleme,
gerçek LLM çağrıları, vektör arama, MCP etkinleştirme, minimum CI dışındaki
GitHub Actions ve Cloud otomasyonları, 13F ve çok kullanıcılı erişim ertelenmiştir.

Çekirdek demo sonrasındaki tahmini yol: 2–3. haftalarda lisanslı veri adapter’ı
ve gerçek veri kalite kontrolleri; 4–5. haftalarda mevcut React/FastAPI iskeletine
gerçek sonuçları bağlama ve izinli metin çıkarımı; 6–8. haftalarda gerçek zamanlı
koşulları emir göndermeden gözleme ve hataları kapatma. Ekip erişimi ancak
kullanım hakkı ve maliyet netleşince açılsın.

**Açık kararlar:**

- **Karar gerekli — piyasa kullanım lisansı ve ekip bütçesi.** Varsayılan: tek kullanıcılı pilot; non-display hesaplama, arşiv ve paylaşım haklarını kapsayan yazılı koşullar gelmeden ekip yayını yapılmasın.
- **Karar gerekli — sosyal içeriğin işleme ve saklama hakları.** Varsayılan: özgün notlar ve doğrudan izinli materyal; izin belirsiz kaynaklarda bağlantı/metadata ile sınırlı kullanım.
- **Tarihsel kanıt seviyesi.** Varsayılan: bugün itibarıyla gerçek alınma/revizyon geçmişi biriktirmek; daha eski veriyi kapsamı belirtilmiş tarihsel araştırma olarak etiketlemek. Tam geçmiş yeniden oynatımı gerekiyorsa bunun veri sözleşmesi ve bütçesi ayrıca alınsın.
