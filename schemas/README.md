# Şemalar

`extraction.schema.json`, `LLMExtractedRawData` tipine karşılık gelen taslak bir
ham iddia zarfıdır. Sayısal iddialar string olarak kalır ve bilinmeyen alanlar
reddedilir. Bu dosya henüz tam bir çıkarım servisi sözleşmesi veya çalıştırılabilir
setup değildir.

`make config-check`, yerel kurulu JSON Schema uygulamasıyla şema söz dizimini
doğrular; `$schema` URL'lerini indirmez. Ingestion uygulanırken açık tarih/saat
kontrolleri, kaynağa göre kanıt sınırları, hak kontrolleri ve sembol çözümleme
eklenmelidir. JSON biçimi tek başına doğruluk kanıtlamaz.

HTTP yanıtları bu dizindeki çıkarım şemasından ayrıdır:
[API şemaları](../src/swing/api/schemas.py) Pydantic ile,
[web istemcisi](../web/src/api/client.ts) Zod ile tanımlanır. Mevcut HTTP
sözleşmesi yalnız `/api/health` yanıtıdır; LLM iddiasını hesaplanmış sonuca
dönüştürmez. OpenAPI, çalışan FastAPI servisinin `/api/openapi.json` yolundadır.
