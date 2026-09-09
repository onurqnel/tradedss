# Hesaplama kısıtları

- Bu motoru Python ile uygulayın. Canlı değerlendirme ve replay bu paketi kullanır.
- Sayısal sonuçlar, doğrulanmış piyasa verisi üzerinde çalışan deterministik
  koddan gelir. LLM ham iddiaları, hesaplanmış özelliklerin veya piyasa barlarının
  yerine geçmez.
- Ham ve hesaplanmış dataclass'ları nominal olarak ayrı tutun. Bu sınırı aşmak
  için coercion, dönüştürücü constructor, `Any` veya cast eklemeyin.
- Hesaplamayı ağ, veritabanı, dosya sistemi ve örtük saat I/O'sundan bağımsız
  tutun. Veriyi, kuralları ve bilgi kesimini açıkça geçirin.
- Yalnız kesim zamanında mevcut olan kapalı, hazır barları ve revizyonları
  kullanın. Eksik girdiler için `UNKNOWN` değerini koruyun ve çıktılara
  çalıştırma/veri/setup kökenini ekleyin.
- Split, toplam getiri ve ham dolar hacmi fiyat esaslarını ayrı tutun. Hassasiyeti,
  yuvarlamayı ve eşitlik bozmayı sürümlü hesaplama sözleşmelerinde sabitleyin.
- `numeric.py` (`decimal-v1`) ve `timebase.py` (`utc-v1`) bu sözleşmelerin tek
  uygulamasıdır; ikinci bir Decimal context veya zaman ayrıştırıcısı yazmayın,
  bunları çağırın.
- Gelecekteki kuralları prompt'larda veya bu dosyada değil, sürümlü setup
  dosyalarında saklayın.
