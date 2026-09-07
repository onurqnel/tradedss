# Veritabanı migration'ları

PostgreSQL 17 ve açık bir psycopg migration çalıştırıcısı ile `0001_core.sql`
gibi numaralı, incelenmiş SQL dosyaları kullanın. Çalıştırıcı ve ilk migration
ilk MVP uygulama issue'suna aittir; boş bir migration uygulanmış gibi sunulmaz.

Enstrümanlar, seanslar, ham nesneler, değişmez bar revizyonları, setup sürümleri,
veri kümesi/çalıştırma manifestleri ve sonuç/olay kökeniyle başlayın. Bölüm 2'deki
diğer tabloları yalnız ilgili MVP işi gerektirdiğinde ekleyin.

Uygulanan sürüm/checksum çiftlerini kaydedin, daha önce uygulanmış migration
değişirse reddedin ve desteklenen yerlerde transaction kullanın. Import sırasında
veya veritabanı başlangıcında otomatik migration çalıştırmaktan kaçının.
`compose.yaml` herhangi bir uygulama tablosu oluşturmaz.

Sunum iskeletindeki FastAPI henüz PostgreSQL'e bağlanmaz ve migration çalıştırmaz.
`/api/health` yanıtının başarılı olması bu dizinin veya veritabanının hazır
olduğunu göstermez. Yerel kurulum komutları [ana README'dedir](../README.md).
