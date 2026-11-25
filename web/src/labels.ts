// Fixed Turkish labels for the codes a report holds, each translating the code's English
// sentence in `src/swing/reporting/templates.py`. No label holds a digit (a window the rule
// names is written in words), so every digit on screen is served data. A code without a label
// shows the report's text alone.

export const outcomeLabels: Record<string, string> = {
  candidates: "İzleme listesinde aday var",
  valid_empty: "Geçerli boş sonuç: aday yok",
  insufficient_data: "Veri yetersiz: adaylık karara bağlanamadı",
  data_failure: "Veri hatası: sonuç üretilmedi",
};

// The engine's stage order, so the funnel reads top down.
export const stageOrder = [
  "universe",
  "sector",
  "leader",
  "consolidation",
  "accumulation",
  "setup",
] as const;

export const stageLabels: Record<string, string> = {
  universe: "Evren",
  sector: "Sektör",
  leader: "Lider",
  consolidation: "Taban",
  accumulation: "Birikim",
  setup: "Kurulum",
};

// The gate funnel's steps: the gating stages and, between them, the market gate the run
// decides once, so the setup step is the setup alone.
export const stepLabels: Record<string, string> = {
  universe: "Evren",
  leader: "Lider",
  market: "Piyasa kapısı",
  move: "Yükseliş",
  base: "Taban",
  setup: "Kurulum",
};

export const statusLabels: Record<string, string> = {
  pass: "Geçti",
  fail: "Kaldı",
  unknown: "Bilinmiyor",
};

// A stage a row never reached, having stopped at an earlier one: a word of its own, so
// Bilinmiyor stays the engine's unknown, which the funnel's Bilinmiyor node counts.
export const unreachedLabel = "Ulaşmadı";

// Each market leg's served verdict as a sentence shaped like the reason labels: an evening with
// no leader records no market reason, so the legs say which one closed the gate.
export const indexLegLabels: Record<string, string> = {
  pass: "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanıyor.",
  fail: "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
  unknown: "Piyasa endeksinin kapanışı ya da ortalaması bilinmiyor.",
};

export const volatilityLegLabels: Record<string, string> = {
  pass: "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanıyor.",
  fail: "Oynaklık endeksi (VIX), kurulumun üst sınırının altında kapanmıyor.",
  unknown: "Oynaklık endeksinin (VIX) kapanışı bilinmiyor.",
};

// A context stage decides nothing, so its status reads as no verdict.
export const contextStatusLabels: Record<string, string> = {
  pass: "Olumlu",
  fail: "Olumsuz",
  unknown: "Bilinmiyor",
};

export const reclaimStateLabels: Record<string, string> = {
  wait_above: "Pivot üstü bekleniyor",
  above: "Pivotun üstünde",
  lost: "Pivot kaybedildi",
  reclaimed: "Pivot geri alındı",
  invalid: "Geçersiz",
  expired: "Süresi doldu",
};

export const eventLabels: Record<string, string> = {
  reclaim_observed: "Geri alım gözlendi",
};

export const finalityLabels: Record<string, string> = {
  stored: "kayıtlı",
  "derived, not stored": "türetildi, kayıtlı değil",
};

export const edgeLabels: Record<string, string> = {
  // the condition a market leg's value must meet; a no-break space holds the sign to its word
  "strictly above": "> üstünde olmalı",
  "strictly below": "< altında olmalı",
};

export const unitLabels: Record<string, string> = {
  price: "fiyat",
  ratio: "oran",
  usd: "USD",
  sessions: "seans",
  count: "adet",
  flag: "işaret",
  rank: "sıra",
  date: "tarih",
};

export const reasonLabels: Record<string, string> = {
  bars_missing:
    "Bu aşamanın ihtiyaç duyduğu kapanmış ve hazır bir çubuk kesim anında eksik.",
  universe_instrument_type_excluded:
    "Enstrüman türü, kurulumun kabul ettiği evrenin dışında.",
  universe_not_index_member:
    "Hissenin kesim anında geçerli ve bilinen bir endeks üyeliği yok.",
  index_membership_unknown:
    "Çalıştırmanın endeks üyeliği kaynağı yok; evren belirlenemiyor.",
  universe_price_below_min: "Ham kapanış, evrenin en düşük fiyatının altında.",
  universe_dollar_volume_below_min:
    "Medyan ham dolar hacmi, evrenin alt sınırının altında.",
  universe_history_short: "Geçmiş, evrenin istediğinden kısa.",
  sector_rs_not_positive:
    "Sektörün gösterge endekse göre getirisi pozitif değil.",
  sector_breadth_below_min:
    "Hareketli ortalamasının üstünde kapanan sektör üyesi, genişlik kuralı için az.",
  sector_breadth_unknown:
    "Sektörün genişliği kesim anındaki veriden belirlenemiyor.",
  sector_beyond_cap:
    "Sektör koşulları sağlıyor ama kurulumun seçtiği sektör sayısının dışında kalıyor.",
  sector_cut_unknown:
    "Sektör koşulları sağlıyor, ancak verisi bilinmeyen bir sektör önüne geçebileceği için sektör kesimi belirsiz.",
  sector_not_selected: "Hissenin sektörü seçilen sektörler arasında değil.",
  sector_membership_unknown:
    "Kesim anında geçerli tek bir sektör üyeliği bilinmiyor.",
  sector_proxy_missing: "Sektörü ölçecek bir temsilci enstrüman yok.",
  benchmark_missing: "Gösterge endeksin getirisi kesim anında eksik.",
  leader_below_cut:
    "Hissenin sektörüne göre getirisi, lider kesiminin altında kalıyor.",
  leader_cut_unknown:
    "Sektördeki bilinmeyen göreli getiriler, bu sırada lider kesimini belirsiz bırakıyor.",
  trend_close_not_above_sma50:
    "Kapanış, elli seanslık basit ortalamanın (SMA) üstünde değil.",
  trend_sma50_not_above_sma200:
    "Elli seanslık ortalama, iki yüz seanslık ortalamanın üstünde değil.",
  trend_close_not_above_ema:
    "Kapanış, üssel hareketli ortalamanın (EMA) üstünde değil.",
  move_below_min:
    "Yükseliş penceresindeki en büyük yükseliş, kurulumun alt sınırının altında.",
  base_too_wide: "Taban, kurulumun izin verdiğinden geniş.",
  atr_ratio_above_max:
    "Kısa vadeli gerçek aralık (ATR), uzun pencereye göre fazla büyük.",
  volume_ratio_above_max:
    "Son hacim, sakin bir taban için uzun pencereye göre fazla yüksek.",
  lows_not_higher:
    "Tabanın bir parçasının en düşük dibi, önceki parçanınkinin üstünde değil.",
  close_not_above_average:
    "Kapanış, kurulumun basit ortalamalarından birinin üstünde değil.",
  average_not_rising:
    "Bir basit ortalama, kurulumun gecikmesi kadar önceki değerinin üstünde değil.",
  accumulation_below_min:
    "Yükselen günlerin dolar hacmi, tüm yönlü dolar hacmi içinde kurulumun istediği payın altında (bir fiyat/hacim göstergesi).",
  accumulation_no_directional_volume:
    "Pencerede yükselen ya da düşen gün dolar hacmi yok; gösterge tanımsız.",
  prior_stage_failed: "Önceki bir aşama kaldı; kurulum dondurulmadı.",
  prior_stage_unknown: "Önceki bir aşama bilinmiyor; kurulum dondurulmadı.",
  market_index_not_above_ema:
    "Piyasa endeksi, üssel hareketli ortalamasının (EMA) üstünde kapanmıyor.",
  market_volatility_not_below_max:
    "Oynaklık endeksi, kurulumun üst sınırının altında kapanmıyor.",
  close_too_far_below_pivot:
    "Kapanış, pivotun kurulumun izin verdiğinden daha fazla altında.",
  stop_width_not_positive:
    "Kesim seansının dibi tetikte; girişin hiç riski olmazdı.",
  stop_wider_than_adr:
    "Stop, tetiğin ortalama günlük aralıktan (ADR) daha fazla altında.",
  split_unresolved:
    "Bir bölünme dondurulan seviyeleri etkiliyor ve düzeltilmiş seri onunla uyuşmuyor.",
  split_pending:
    "Kurulumun süresi dolmadan bir bölünme yürürlüğe giriyor; dondurulan pay birimi değişir.",
  corporate_actions_unknown:
    "Kurumsal işlem kaynağı verilmedi; bir bölünme dışlanamıyor.",
  next_session_unknown:
    "Kesimden sonraki seans listede yok; süre sonu belirlenemiyor.",
  rank_beyond_limit:
    "Hisse bütün aşamaları geçti ama gösterilen satırların dışında sıralanıyor.",
  base_broken:
    "Kapanmış bir otuz dakikalık çubuk geçersizlik sınırının altında kapandı.",
  interval_missing:
    "Seans kapanışı ve tamamlanma beklemesinden sonra bir otuz dakikalık aralık hâlâ eksik: veri boşluğu.",
  interval_pending:
    "Bir otuz dakikalık aralık henüz hazır değil; sonuç belirsiz.",
  session_ended: "Seans, pivot geri alınmadan bitti.",
  session_unknown:
    "Listede kurulumun süre sonunda kapanan bir seans yok ya da enstrümanın dakikalık çubukları o seansın dışında.",
};
