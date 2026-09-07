# Bağımsız sayısal referanslar

MVP uygulanırken elle kontrol edilmiş küçük girdiler ve beklenen sonuçlar
oluşturun. Fiyat esaslarını, bilgi kesimlerini, seansları, bilinmeyen veriyi, ilk
breakout ile reclaim ayrımını, değişmez revizyonları, sıralamayı ve kanonik replay
hash'lerini kapsayın.

Beklenen sonuçları test edilen aynı uygulamayla üretmeyin. Bu dizinde henüz
sayısal motor veya replay için iş davranışı testi yoktur.

Doğrulama sorumlulukları ayrı yerlerdedir:

- [`tests/typecheck/`](../typecheck/), ham/hesaplanmış tip sınırını `make check`
  içindeki strict mypy kontrolüyle doğrular.
- [`web/playwright.config.ts`](../../web/playwright.config.ts), `make web-test`
  için gerçek FastAPI/proxy ve masaüstü/mobil ortamını tanımlar. Beklediği
  `web/tests/` dizini şu anda yoktur; test listeleme sıfır senaryo döndürür.

Bu kontroller getiri, gösterge, aday sıralaması veya replay doğruluğunu kanıtlamaz.
Sayısal uygulama geldiğinde bağımsız referans değerleri yine bu dizinde tutulur.
