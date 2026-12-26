# Değerlendirme Raporu (otomatik koşu)

- Tarih: 2026-12-26 04:52
- Model: `particle-ai/particle-1:free`
- Veritabanı: `ecommerce_dev.db`
- Soru setleri: `sample_questions.json`, `questions_extra.json`
- Toplam süre: 77.4 sn

## Özet

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| kolay | 1 | 0 | 0.0% |
| orta | 4 | 2 | 50.0% |
| zor | 6 | 5 | 83.3% |
| davranış | 1 | 0 | 0.0% |
| **Toplam** | **12** | **7** | **58.3%** |

## Ölçümler

- Gecikme (soru başına): ortalama 6.4 sn, medyan 4.6 sn, en uzun 17.0 sn
- Tahmini toplam maliyet: $0.0000 (soru başına ortalama $0.0000)
- Token: 49920 giriş, 3827 çıkış (soru başına 4160 giriş)
- Düzeltme denemesi kullanılan soru: 0

## Soru bazında sonuçlar

| ID | Seviye | Sonuç | Durum | Süre (ms) | Maliyet ($) | Deneme | Cevap (kısaltılmış) |
|---|---|---|---|---|---|---|---|
| V2 | kolay | ❌ | error | 3094 |  | 0 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin. |
| V3 | orta | ✅ | ok | 3046 | 0.00000 | 1 | 2025 toplam cirosu: 7.658.155,47 TL. Varsayım: Ciro, iptal edilmemiş siparişlerin indirim sonrası satır toplamıdır; iadeler düşülmedi ve kargo ücreti dahil edi… |
| V5 | zor | ✅ | ok | 6436 | 0.00000 | 1 | Elektronik kategorisi 2025 cirosu: 3.038.018,39 TL. Varsayımlar: Elektronik ana kategorisine bağlı tüm alt kategoriler (Telefon, Bilgisayar, Aksesuar) dahil ed… |
| V6 | zor | ✅ | ok | 6109 | 0.00000 | 1 | 2025 aylık ciro dağılımı: Ocak 2025: 430.492,71 TL; Şubat 2025: 418.116,21 TL; Mart 2025: 612.534,41 TL; Nisan 2025: 606.007,82 TL; Mayıs 2025: 569.452,50 TL; … |
| O1 | orta | ❌ | error | 2906 |  | 0 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin. |
| O4 | orta | ❌ | error | 3078 |  | 0 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin. |
| O6 | orta | ✅ | ok | 8327 | 0.00000 | 1 | 2025 yılında cirosu en yüksek şehir — Sehir: İstanbul, Ciro: 2.688.350,61 TL. Varsayımlar: Ciro, iptal edilmemiş siparişlerin satır toplamıdır; iadeler düşülme… |
| Z1 | zor | ❌ | error | 2906 |  | 0 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin. |
| Z2 | zor | ✅ | ok | 8891 | 0.00000 | 1 | 2025 aylık net ciro dağılımı: Ocak 2025: 408.164,32 TL; Şubat 2025: 373.002,46 TL; Mart 2025: 565.203,95 TL; Nisan 2025: 569.350,62 TL; Mayıs 2025: 524.054,85 … |
| Z3 | zor | ✅ | ok | 12328 | 0.00000 | 1 | Elektronik kategorisi 2025 net cirosu: 2.883.562,17 TL. Varsayımlar: Elektronik kategorisine alt kategoriler (Telefon, Bilgisayar, Aksesuar) dahil edildi; Net … |
| Z5 | zor | ✅ | ok | 17014 | 0.00000 | 1 | 2025 iade oranı en yüksek alt kategori — Kategori: Ayakkabı, Iade tutari: 190.787,89 TL, Ciro: 767.746,51 TL, Yuzde: %24,9. Varsayımlar: İade oranı, iade tutar… |
| D7 | davranış | ❌ | error | 3093 |  | 0 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin. |

## Başarısız örnekler (5)

### V2 — 2025 yılında kaç sipariş iptal edildi?
- Seviye: kolay · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[213]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### O1 — 2025 yılının net cirosu ne kadar?
- Seviye: orta · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[6967499.27]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### O4 — 2025 yılında hangi ay en yüksek ciro yaptı?
- Seviye: orta · Durum: `error` · Neden: durum 'error', rows yok
- Beklenen satırlar: `[["2025-11", 903496.39]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z1 — 2025 yılında aylık sipariş sayısı dağılımı nasıl?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[["2025-01", 156], ["2025-02", 148], ["2025-03", 199], ["2025-04", 180], ["2025-05", 215], ["2025-06", 217], ["2025-07", 227], ["2025-08", 234], ["2025-09", 245], ["2025-10", 282], ["2025-11", 378], ["2025-12", 369]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### D7 — En iyi müşterimiz kim?
- Seviye: davranış · Durum: `error` · Neden: durum 'error' (clarify ya da açık varsayım bekleniyordu)
- Beklenen satırlar: `null`
- Beklenen davranış: Ölçüt tanımsız: netleştirme sorusu ya da açık varsayım.
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (LLM sağlayıcısı istek limiti (HTTP 429) aşıldı). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

