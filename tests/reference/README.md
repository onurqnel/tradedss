# Bağımsız sayısal referanslar

MVP uygulanırken elle kontrol edilmiş küçük girdiler ve beklenen sonuçlar
oluşturun. Fiyat esaslarını, bilgi kesimlerini, seansları, bilinmeyen veriyi, ilk
breakout ile reclaim ayrımını, değişmez revizyonları, sıralamayı ve kanonik replay
hash'lerini kapsayın.

Beklenen sonuçları test edilen aynı uygulamayla üretmeyin. Bu kural mevcut
dosyalar için de geçerlidir: beklenen değerler yarım-çift yuvarlama kuralından,
UTC offset aritmetiğinden ve ISO 8601 metin kurallarından elle türetilmiştir; yalnız
tek bir test `datetime.fromisoformat` davranışını CPython'un kendisi için sabitler.

Bu dizin şu anda yalnız sözleşme politikalarını sabitler:

- `test_decimal_v1_contract.py`, `decimal-v1` context'ini, sekiz basamaklı quantize
  sınırını, kanonik metni, `NaN`/sonsuz reddini ve işaretli sıfırı doğrular.
- `test_utc_v1_contract.py`, `utc-v1` naive reddini, UTC normalizasyonunu, kanonik
  zaman metnini, bilinmeyen zamanın `None` kalmasını, `parse_instant_text` için
  kesir/offset/dilbilgisi retlerini ve kanonik metin round-trip'ini, ayrıca
  `datetime` aralığını aşan offset'in `TimePolicyError` olmasını doğrular.

Sayısal motor veya replay için iş davranışı testi hâlâ yoktur; bu politika
testleri getiri, gösterge, sıralama veya replay doğruluğunu kanıtlamaz.

Doğrulama sorumlulukları ayrı yerlerdedir:

- [`tests/typecheck/`](../typecheck/), ham/hesaplanmış tip sınırını `make check`
  içindeki strict mypy kontrolüyle doğrular.
- [`web/playwright.config.ts`](../../web/playwright.config.ts), `make web-test`
  için gerçek FastAPI/proxy ve masaüstü/mobil ortamını tanımlar. Beklediği
  `web/tests/` dizini şu anda yoktur; test listeleme sıfır senaryo döndürür.

Bu kontroller getiri, gösterge, aday sıralaması veya replay doğruluğunu kanıtlamaz.
Sayısal uygulama geldiğinde bağımsız referans değerleri yine bu dizinde tutulur.
