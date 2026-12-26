# Değerlendirme Raporu (otomatik koşu)

- Tarih: 2026-12-26 04:50
- Model: `recursive/flint-v1.1:free`
- Veritabanı: `ecommerce_dev.db`
- Soru setleri: `sample_questions.json`, `questions_extra.json`
- Toplam süre: 1391.0 sn

## Özet

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| kolay | 1 | 1 | 100.0% |
| orta | 4 | 0 | 0.0% |
| zor | 6 | 0 | 0.0% |
| davranış | 1 | 1 | 100.0% |
| **Toplam** | **12** | **2** | **16.7%** |

## Ölçümler

- Gecikme (soru başına): ortalama 115.9 sn, medyan 127.2 sn, en uzun 159.7 sn
- Tahmini toplam maliyet: $0.0000 (soru başına ortalama $0.0000)
- Token: 134518 giriş, 31542 çıkış (soru başına 11209 giriş)
- Düzeltme denemesi kullanılan soru: 10

## Soru bazında sonuçlar

| ID | Seviye | Sonuç | Durum | Süre (ms) | Maliyet ($) | Deneme | Cevap (kısaltılmış) |
|---|---|---|---|---|---|---|---|
| V2 | kolay | ✅ | ok | 35234 | 0.00000 | 1 | 2025 yılında iptal edilen sipariş sayısı: 213. Varsayımlar: Yıl filtresi Türkiye saatine (UTC+3) göre uygulandı; Sayım iptal edilen siparişler üzerinden yapıld… |
| V3 | orta | ❌ | error | 159687 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| V5 | zor | ❌ | error | 129734 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| V6 | zor | ❌ | error | 151906 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| O1 | orta | ❌ | error | 133531 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| O4 | orta | ❌ | error | 127577 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| O6 | orta | ❌ | error | 126844 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| Z1 | zor | ❌ | error | 126780 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| Z2 | zor | ❌ | error | 136359 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| Z3 | zor | ❌ | error | 125828 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| Z5 | zor | ❌ | error | 119687 | 0.00000 | 2 | Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin. |
| D7 | davranış | ✅ | clarify | 17609 | 0.00000 | 1 | En iyi müşteriyi nasıl tanımlamak istersiniz: en çok ciro, en çok sipariş, en çok adet veya başka bir kriter? |

## Başarısız örnekler (10)

### V3 — 2025 yılının toplam cirosu ne kadar?
- Seviye: orta · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[7658155.47]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### V5 — Elektronik kategorisinin (alt kategoriler dahil) 2025 cirosu ne kadar?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[3038018.39]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### V6 — 2025 yılında aylara göre ciro nasıl dağıldı?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[["2025-01", 430492.71], ["2025-02", 418116.21], ["2025-03", 612534.41], ["2025-04", 606007.82], ["2025-05", 569452.5], ["2025-06", 558949.25], ["2025-07", 609242.36], ["2025-08", 721959.91], ["2025-09", 654490.92], ["2025-10", 723694.41], ["2025-11", 903496.39], ["2025-12", 849718.58]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### O1 — 2025 yılının net cirosu ne kadar?
- Seviye: orta · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[6967499.27]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### O4 — 2025 yılında hangi ay en yüksek ciro yaptı?
- Seviye: orta · Durum: `error` · Neden: durum 'error', rows yok
- Beklenen satırlar: `[["2025-11", 903496.39]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### O6 — 2025 yılında ciroya göre en çok satış yapılan şehir hangisi?
- Seviye: orta · Durum: `error` · Neden: durum 'error', rows yok
- Beklenen satırlar: `[["İstanbul", 2688350.61]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z1 — 2025 yılında aylık sipariş sayısı dağılımı nasıl?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[["2025-01", 156], ["2025-02", 148], ["2025-03", 199], ["2025-04", 180], ["2025-05", 215], ["2025-06", 217], ["2025-07", 227], ["2025-08", 234], ["2025-09", 245], ["2025-10", 282], ["2025-11", 378], ["2025-12", 369]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z2 — 2025 yılında aylık net ciro dağılımı nasıl?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[["2025-01", 408164.32], ["2025-02", 373002.46], ["2025-03", 565203.95], ["2025-04", 569350.62], ["2025-05", 524054.85], ["2025-06", 495072.69], ["2025-07", 532420.34], ["2025-08", 673381.78], ["2025-09", 618423.63], ["2025-10", 659750.25], ["2025-11", 784421.63], ["2025-12", 764252.75]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z3 — 2025'te Elektronik kategorisinin net cirosu ne kadar?
- Seviye: zor · Durum: `error` · Neden: durum 'error' (ok bekleniyordu)
- Beklenen satırlar: `[[2883562.17]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

### Z5 — 2025 yılında iade oranı (iade tutarı / ciro) en yüksek alt kategori hangisi?
- Seviye: zor · Durum: `error` · Neden: durum 'error', rows yok
- Beklenen satırlar: `[["Ayakkabı", 24.9]]`
- Beklenen davranış: None
- Gelen satırlar: `null`
- Cevap: Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı (model yanıtı okunamadı: yanıt JSON nesnesi içermiyor). Lütfen biraz sonra tekrar deneyin.
- SQL: `(yok)`

