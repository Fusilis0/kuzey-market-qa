# Değerlendirme Raporu (otomatik koşu)

- Tarih: 2026-12-26 04:59
- Model: `deepseek/deepseek-v4.1-flash`
- Veritabanı: `ecommerce_dev.db`
- Soru setleri: `sample_questions.json`, `questions_extra.json`
- Toplam süre: 30.2 sn

## Özet

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| kolay | 1 | 1 | 100.0% |
| orta | 4 | 4 | 100.0% |
| zor | 6 | 6 | 100.0% |
| davranış | 1 | 1 | 100.0% |
| **Toplam** | **12** | **12** | **100.0%** |

## Ölçümler

- Gecikme (soru başına): ortalama 2.5 sn, medyan 1.6 sn, en uzun 9.7 sn
- Tahmini toplam maliyet: $0.0135 (soru başına ortalama $0.0011)
- Token: 90856 giriş, 7362 çıkış (soru başına 7571 giriş)
- Düzeltme denemesi kullanılan soru: 1

## Soru bazında sonuçlar

| ID | Seviye | Sonuç | Durum | Süre (ms) | Maliyet ($) | Deneme | Cevap (kısaltılmış) |
|---|---|---|---|---|---|---|---|
| V2 | kolay | ✅ | ok | 1468 | 0.00101 | 1 | 2025 yılında iptal edilen sipariş sayısı: 213. |
| V3 | orta | ✅ | ok | 2063 | 0.00036 | 1 | 2025 toplam cirosu: 7.658.155,47 TL. |
| V5 | zor | ✅ | ok | 1061 | 0.00101 | 1 | Elektronik kategorisi 2025 cirosu: 3.038.018,39 TL. |
| V6 | zor | ✅ | ok | 1234 | 0.00111 | 1 | 2025 aylık ciro dağılımı: Ocak 2025: 430.492,71 TL; Şubat 2025: 418.116,21 TL; Mart 2025: 612.534,41 TL; Nisan 2025: 606.007,82 TL; Mayıs 2025: 569.452,50 TL; … |
| O1 | orta | ✅ | ok | 1625 | 0.00020 | 1 | 2025 net cirosu: 6.967.499,27 TL. Varsayım: İadeler iade tarihine (return_date) göre döneme dahil edildi. |
| O4 | orta | ✅ | ok | 1343 | 0.00032 | 1 | 2025 en yüksek ciro yapan ay — Ay: Kasım 2025, Ciro: 903.496,39 TL. |
| O6 | orta | ✅ | ok | 2077 | 0.00038 | 1 | 2025'te ciroya göre en çok satış yapılan şehir — Sehir: İstanbul, Ciro: 2.688.350,61 TL. Varsayımlar: Ciro, iptal edilmemiş siparişlerin satır toplamıdır (iade… |
| Z1 | zor | ✅ | ok | 1578 | 0.00105 | 1 | 2025 aylık sipariş sayısı dağılımı: Ocak 2025: 156; Şubat 2025: 148; Mart 2025: 199; Nisan 2025: 180; Mayıs 2025: 215; Haziran 2025: 217; Temmuz 2025: 227; Ağu… |
| Z2 | zor | ✅ | ok | 5093 | 0.00159 | 1 | 2025 aylık net ciro dağılımı: Ocak 2025: 408.164,32 TL; Şubat 2025: 373.002,46 TL; Mart 2025: 565.203,95 TL; Nisan 2025: 569.350,62 TL; Mayıs 2025: 524.054,85 … |
| Z3 | zor | ✅ | ok | 1640 | 0.00319 | 1 | Elektronik kategorisi 2025 net cirosu: 2.883.562,17 TL. Varsayımlar: Net ciro, Elektronik kategorisindeki (alt kategoriler dahil) satırların cirosundan yalnızc… |
| Z5 | zor | ✅ | ok | 9688 | 0.00239 | 2 | 2025 iade oranı en yüksek alt kategori — Kategori: Ayakkabı, Ciro: 767.746,51 TL, Iade tutari: 190.787,89 TL, Yuzde: %24,9. Varsayımlar: İade oranı, verilen ta… |
| D7 | davranış | ✅ | clarify | 1156 | 0.00087 | 1 | En iyi müşteriyi neye göre belirlememi istersiniz: en yüksek ciro (TL), en çok sipariş sayısı, yoksa en çok satın alınan ürün adedi mi? |

## Başarısız örnekler (0)

Tüm sorular geçti.
