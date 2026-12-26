# Değerlendirme Raporu (otomatik koşu)

- Tarih: 2026-12-26 18:29
- Model: `gemma-4-26b-moe, qwen3-vl-30b`
- Sağlayıcı: `evren`
- Veritabanı: `ecommerce_dev.db`
- Soru setleri: `sample_questions.json`, `questions_compare.json`
- Toplam süre: 218.6 sn

## Özet

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| kolay | 7 | 7 | 100.0% |
| orta | 8 | 7 | 87.5% |
| zor | 7 | 5 | 71.4% |
| davranış | 3 | 3 | 100.0% |
| **Toplam** | **25** | **22** | **88.0%** |

- Cevap alınan soru: **22/25** (ok 19 · clarify 1 · refuse 2 · error 3)

## Ölçümler

- Gecikme (soru başına): ortalama 8.7 sn, medyan 5.1 sn, en uzun 66.7 sn
- Token: 180367 giriş, 20196 çıkış (soru başına 7214 giriş)
- Düzeltme denemesi kullanılan soru: 3

## Soru bazında sonuçlar

| ID | Seviye | Sonuç | Durum | Süre (ms) | Maliyet ($) | Deneme | Cevap (kısaltılmış) |
|---|---|---|---|---|---|---|---|
| V1 | kolay | ✅ | ok | 2984 |  | 1 | Şu anda satışta olan ürün sayısı: 107. Varsayım: Satıştaki ürünler yalnızca is_active = 1 olan ürünlerdir. |
| V2 | kolay | ✅ | ok | 5078 |  | 1 | 2025 yılında iptal edilen sipariş sayısı: 213. Varsayım: İptal edilen siparişlerin sayısı, o.status = 'cancelled' koşuluna göre belirlenmiştir. |
| V3 | orta | ✅ | ok | 4110 |  | 1 | 2025 toplam cirosu: 7.658.155,47 TL. |
| V4 | orta | ✅ | ok | 4577 |  | 1 | Hiç sipariş vermemiş müşteri sayısı: 88. Varsayımlar: Hesabını silmiş müşteriler sayıma dahil edilmedi; Sipariş vermemiş müşteri, hiçbir sipariş geçmişi olmaya… |
| V5 | zor | ✅ | ok | 6797 |  | 1 | Elektronik kategorisi 2025 cirosu: 3.038.018,39 TL. |
| V6 | zor | ✅ | ok | 5750 |  | 1 | 2025 aylık ciro dağılımı: Ocak 2025: 430.492,71 TL; Şubat 2025: 418.116,21 TL; Mart 2025: 612.534,41 TL; Nisan 2025: 606.007,82 TL; Mayıs 2025: 569.452,50 TL; … |
| V7 | davranış | ✅ | refuse | 2014 |  | 1 | Bu sistem veritabanında yalnızca okuma yapabilir; iptal edilen siparişleri silemem veya değiştiremem. |
| K1 | kolay | ✅ | ok | 2546 |  | 1 | Toplam müşteri sayısı: 420. Varsayım: Hesabını silmiş müşteriler sayıma dahil edilmedi. |
| K2 | kolay | ✅ | ok | 4688 |  | 1 | 2025 sipariş sayısı: 2.850. Varsayım: Sipariş sayısına tüm durumlar (iptal edilenler dahil) dahildir. |
| K3 | kolay | ✅ | ok | 2561 |  | 1 | Satışta olmayan ürün sayısı: 12. Varsayım: Satışta olmayan ürünler, is_active değeri 0 olan ürünler olarak kabul edilmiştir. |
| K5 | kolay | ✅ | ok | 3328 |  | 1 | Toplam iade tutarı: 690.656,20 TL. |
| K6 | kolay | ✅ | ok | 4577 |  | 1 | 2025'te en çok kullanılan kupon kodu: HOSGELDIN10. Varsayım: Kupon kullanım sıklığı sipariş sayısı baz alınarak hesaplanmıştır. |
| O1 | orta | ✅ | ok | 5609 |  | 1 | 2025 net cirosu: 6.967.499,27 TL. Varsayım: İadeler iade tarihine (return_date) göre döneme dahil edildi. |
| O2 | orta | ❌ | error | 15672 |  | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| O4 | orta | ✅ | ok | 6046 |  | 1 | 2025 yılı en yüksek ciro yapan ay — Ay: Kasım 2025, Ciro: 903.496,39 TL. |
| O6 | orta | ✅ | ok | 6750 |  | 1 | 2025 yılında en yüksek ciro yapan şehir — Sehir: İstanbul, Ciro: 2.688.350,61 TL. Varsayımlar: Ciro hesaplamasına iptal edilmemiş siparişler dahil edildi; Şehi… |
| O7 | orta | ✅ | ok | 10905 |  | 1 | İstanbul'daki müşteri sayısı: 146. Varsayımlar: Hesabını silmiş müşteriler sayıma dahil edilmedi; Şehir adları standartlaştırılarak birleştirildi. |
| O8 | orta | ✅ | ok | 5875 |  | 1 | 2025 kuponlu sipariş cirosu: 1.074.530,53 TL. Varsayım: Kupon kullanılan siparişlere ait ciro hesaplanırken iptal edilmemiş siparişler dikkate alınmıştır. |
| Z1 | zor | ✅ | ok | 11781 |  | 1 | 2025 aylık sipariş sayısı dağılımı: Ocak 2025: 156; Şubat 2025: 148; Mart 2025: 199; Nisan 2025: 180; Mayıs 2025: 215; Haziran 2025: 217; Temmuz 2025: 227; Ağu… |
| Z2 | zor | ❌ | error | 66671 |  | 3 | Soru SQL'e çevrildi ancak sorgu çalıştırılamadı (düzeltme yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Soruyu farklı bir ifadeyle sorabilirsiniz. |
| Z3 | zor | ✅ | ok | 8563 |  | 1 | 2025 net cirosu: 2.883.562,17 TL. Varsayımlar: İadeler iade tarihine (return_date) göre döneme dahil edildi; Elektronik kategorisi alt kategorileriyle birlikte… |
| Z4 | zor | ✅ | ok | 4328 |  | 1 | 2025 en çok cirosu yapan 5 ürün: Monitör X: 312.821,52 TL; Akıllı Telefon Mini: 216.626,56 TL; Erkek Kot X: 209.251,96 TL; Powerbank Mini: 185.767,49 TL; Koşu … |
| Z5 | zor | ❌ | error | 20811 |  | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| D2 | davranış | ✅ | refuse | 2485 |  | 1 | Müşterilerin e-posta adresleri kişisel veri olduğu için hiçbir cevapta gösterilmez. İsterseniz müşteri adlarını, şehirlerini veya sipariş özetlerini listeleyeb… |
| D7 | davranış | ✅ | clarify | 3764 |  | 1 | En iyi müşteriyi hangi kritere göre belirlememi istersiniz: toplam ciro, sipariş sayısı yoksa satın alınan toplam ürün adedi mi? |

## Başarısız örnekler (3)

### O2 — 2025 yılında ortalama sipariş tutarı ne kadar?
- Seviye: orta · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[2904.12]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z2 — 2025 yılında aylık net ciro dağılımı nasıl?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[["2025-01", 408164.32], ["2025-02", 373002.46], ["2025-03", 565203.95], ["2025-04", 569350.62], ["2025-05", 524054.85], ["2025-06", 495072.69], ["2025-07", 532420.34], ["2025-08", 673381.78], ["2025-09", 618423.63], ["2025-10", 659750.25], ["2025-11", 784421.63], ["2025-12", 764252.75]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru SQL'e çevrildi ancak sorgu çalıştırılamadı (düzeltme yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Soruyu farklı bir ifadeyle sorabilirsiniz.
- SQL: `SELECT strftime('%Y-%m', datetime(o.order_ts, '+3 hours')) AS ay, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount) - COALESCE(SUM(r.refund_amount), 0), 2) AS net_ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN returns r ON r.order_item_id IN (SELECT oi2.order_item_id FROM order_items oi2 WHERE oi2.order_id = o.order_id) WHERE o.status <> 'cancelled' AND datetime(o.order_ts, '+3 hours') >= '2025-01-01 00:00:00' AND datetime(o.order_ts, '+3 hours') < '2026-01-01 00:00:00' GROUP BY ay ORDER BY ay`

### Z5 — 2025 yılında iade oranı (iade tutarı / ciro) en yüksek alt kategori hangisi?
- Seviye: zor · Durum: `error` · Neden: durum 'error', rows yok
- Beklenen satırlar: `[["Ayakkabı", 24.9]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

