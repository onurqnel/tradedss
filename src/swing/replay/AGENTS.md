# Replay kısıtları

- `swing.calculation` paketini yeniden kullanın; burada ikinci bir sayısal motor
  uygulamayın.
- Özgün çalıştırmanın replay'i kaydedilmiş veri revizyonlarını, setup'ı, bağımlılık
  kilidini, kod revizyonunu ve saklanan doğrulanmış çıkarım çıktısını kullanır.
  LLM'yi tekrar çağırmayın.
- Özgün replay'i, yeni kuralla geçmiş deneyini ve yeni indirilmiş geçmiş veriye
  dayalı araştırmayı ayrı tutun. Son ikisini özgün canlı çalıştırma gibi sunmayın.
- `as_of` değerine karşı olay zamanlarının yanında alınma/hazır olma zamanlarını
  da kontrol edin.
- Kanonik sonuçları yeni UUID'ler veya yürütme zaman damgaları olmadan karşılaştırın.
- Replay sırasında canlı bildirim göndermeyin, broker'a bağlanmayın veya kaynak
  geçmişini onarmayın. Saklanmış kanıt eksikse bunu açıkça raporlayın.
