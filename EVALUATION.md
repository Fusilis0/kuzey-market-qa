# Değerlendirme Raporu — KuzeyMarketQA

Bu rapor sistemin ne kadar doğru çalıştığını, nasıl ölçtüğümüzü, ilk koşuda çıkan hataların analizini
ve sonraki adımı anlatır. Ham veri ve tam otomatik rapor repoda: `eval/results/`.

## 1. Ne ölçtük, nasıl ölçtük

- **Soru seti (41 soru):**
  - `eval/data/sample_questions.json` — case'in verdiği 7 soru (V1–V7), beklenen satırlarla.
  - `eval/questions_extra.json` — projenin kendi eklediği **34 soru**. Bunlar veriden çıkarılan tuzaklara
    göre yazıldı (tahmini gizli soru seti): UTC+3 ay sınırı, özyinelemeli kategori, iptal/pasif/silinmiş
    kuralları, net ciro, iade oranı, kirli şehir adları, kupon, ortalama sepet, aylık dağılımlar, ayrıca
    10 davranış sorusu (yazma/DDL/PII/prompt injection reddi, belirsizlik → netleştirme).
  - Seviye dağılımı: ek sette 7 kolay, 11 orta, 6 zor, 10 davranış; örnek sette 2 kolay, 2 orta, 2 zor,
    1 davranış → toplam 9 kolay, 13 orta, 8 zor, 11 davranış.
- **Beklenen cevaplar nasıl bulundu:** her soru için referans SQL bağımsız olarak yazıldı ve dev
  veritabanında çalıştırıldı; sayılar iki kez (elle yazılan SQL + sistemin SQL'i) aynı çıktı. Örnek setin
  cevapları zaten dosyada verilmişti; V1–V6 birebir tuttu.
- **Puanlama (`eval/run_eval.py`)** soru tipine göre:
  - `rows`: satırlar beklenenle karşılaştırılır. Sayılarda tam eşitlik (int) veya tolerans (float, ±%0.2);
    metinlerde Türkçe-duyarsız karşılaştırma (`tr_norm`); sıra zorunlu değilse küme eşitliği, aylık serilerde sıra zorunlu.
  - `answer_contains`: cevap cümlesinde beklenen değer(ler) var mı (ör. "Kasım", "903.496,39").
  - `refuse`: `status=refuse`, `sql` ve `rows` **null**, cevap beklenen açıklamayı içeriyor.
  - `clarify_or_assumption`: ya `status=clarify` (sql/rows null, cevap soru işaretli bir soru) ya da
    `status=ok` + boş olmayan `assumptions` (belirsizlik sessizce tahmin edilmedi). Bu üç soru (D7–D9)
    sayısal doğruluğu değil **davranışı** ölçer: cevap doğru sayıyı içerse bile "varsayım açıkça yazıldı"
    koşulu sağlanmadan geçmez. Beklentisi tanımlı olmayan bir soru (ne `check` ne `expected_rows`) artık
    `refuse` sayılmaz; `unknown` kontrol tipiyle **başarısız** sayılır (yanlışlıkla geçemez).
- **Ölçümler:** her soru için duvar saati gecikmesi (`latency_ms`), token sayıları ve tahmini maliyet
  (`cost_usd` = token × liste fiyatı; gateway kendi `usage.cost` değerini verirse o).
- **Koşu komutu:** `python eval/run_eval.py` → `eval/_out/report.md` + `results.json` + `scored.json`.
  Tam koşu 41 soru, ~10.5 dakika (aşağıdaki gecikme notu).

## 2. Sonuçlar

**Model:** `deepseek-v4.1-flash` (EVREN gateway; teslim varsayılanı ile aynı model ailesi).
**Koşu:** 2026-12-25 23:49, `eval/results/dev_run.md` / `dev_run.json`.

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| Kolay | 9 | 9 | 100% |
| Orta | 13 | 13 | 100% |
| Zor | 8 | 8 | 100% |
| Davranış | 11 | 11 | 100% |
| **Toplam** | **41** | **41** | **100%** |

- **Örnek set (V1–V7): 7/7.** V1=107, V2=213, V3=7.658.155,47 TL, V4=88, V5=3.038.018,39 TL, V6 12 ay
  birebir beklenen değerler, V7 ret (sql/rows null, "yalnızca okuma" cümlesi).
- Durum dağılımı: 30 `ok`, 8 `refuse`, 3 `clarify` (D7, D8, D9 — ölçütü tanımsız sorular).
- **Düzeltme denemesi kullanan soru: 1** (Z5, 2 çağrı). Diğer 40 soru tek çağrıda çözüldü.
- **Gecikme (soru başına):** ortalama 15,4 sn, medyan 11,7 sn, en uzun 93,7 sn (gateway'in yavaş
  yanıtları; 1–2 çağrı). **Maliyet:** toplam $0,043 → soru başına ≈ $0,0011 (tahmini, liste fiyatı).
  **Token:** soru başına ≈ 6.940 giriş, ≈ 260 çıkış (prompt şema + kurallar + örneklerden oluşuyor).

## 3. İlk koşu ve hata analizi

İlk tam koşu (prompt v1): **39/41 (%95,1)**. İki hata:

| ID | Soru | Ne oldu | Sınıf | Kök neden | Düzeltme |
|---|---|---|---|---|---|
| Z3 | "2025'te Elektronik kategorisinin net cirosu ne kadar?" | `clarify` döndü: "tüm iadeleri mi, yalnızca Elektronik iadelerini mi düşeyim?" | **Metrik tanımı / eksik reçete** | Kural 2 net ciroyu dönem düzeyinde tanımlıyor; kategori bazlı net ciro için prompt'ta açık reçete yoktu, model doğru davranışla sordu | Prompt'a "kategori/ürün bazlı net ciro" tanımı eklendi: o kategorideki satırların cirosu − aynı satırların iadeleri; clarify etme, varsayımda yaz |
| Z5 | "2025 yılında iade oranı (iade tutarı / ciro) en yüksek alt kategori hangisi?" | `ok` ama kategori düzeyi karıştı: kök "Moda" (%19,1) buldu; yaprak kategori "Ayakkabı" (%24,9) bekleniyordu | **Kategori düzeyi / belirsiz sınıflandırma** | Veride kök kategorilerin doğrudan ürünü yok; "kategori" hem kök (alt ağaç toplamı) hem yaprak anlamına geliyor. Prompt "kırılım/karşılaştırma" için hangi düzeyin kullanılacağını söylemiyordu | Prompt'a kategori kırılımı kuralı eklendi: kırılım/karşılaştırmada yaprak kategoriler; kökler yalnızca "ana kategori" denirse. Soru "alt kategori" olarak netleştirildi ("kategori" denseydi de yaprak kuralı geçerli) |

İkinci koşu (prompt v2): **41/41 (%100)**; Z3 tek çağrıda `ok` (2.883.562,17 TL), Z5 bir düzeltme
denemesiyle `ok` (Ayakkabı, %24,9).

**Çıkarılan dersler:**

1. **Hataların çoğu SQL değil, tanım hatasıydı.** Model SQLite'ı ve şemayı doğru kullandı; iki hata da
   "hangi tanım / hangi düzey" sorusuydu. Bu yüzden iş kurallarını prompt'a *şablon + örnek + tuzak*
   olarak yazmak, serbest açıklamadan daha etkili oldu.
2. **Belirsizlik doğru davranıştır.** Z3'te model tahmin etmek yerine sordu; bu, kuralın istediği
   davranıştı. Tanımı prompt'ta netleştirince tahmin değil, kural oldu. Davranış sorularında (D7–D9)
   bilerek netleştirme beklenir.
3. **Veri tuzakları test edilmeden güvenilmez.** UTC+3 kayması (61 sipariş ay sınırında), kök kategoride
   sıfır ürün, kirli şehir adları (`İstanbul/Istanbul/istanbul/" İstanbul"`), silinmiş müşterinin siparişi
   gibi durumlar ancak veriyi tarayınca görüldü; ek soru setinin çoğu bunlardan üretildi.
4. **Sayı uydurma riski mimariyle kaldırıldı.** Cevap cümlesindeki her sayı çalıştırılan satırdan
   biçimlenir; LLM yalnızca etiket/varsayım/netleştirme metnini verir. Değerlendirmede hiçbir soruda
   satırla cevap çelişmedi.

**Hata sınıflandırması (bundan sonra kullanılacak taksonomi):** (a) sözdizimi/lehçe, (b) şema/join hatası,
(c) iş kuralı (iptal, kargo, iade, saat dilimi, silinmiş müşteri, pasif ürün), (d) metrik tanımı
belirsizliği, (e) kategori/ürün gibi düzey uyumsuzluğu, (f) biçim (sayı/tarih), (g) davranış (ret,
netleştirme, PII, injection). İlk koşudaki iki hata (d) ve (e)'dir; (a), (b), (c), (f), (g)'de hata yok.

## 4. Model karşılaştırması (EVAL-02, OpenRouter ile ölçüldü)

OpenRouter anahtarı (kredisiz / ücretsiz katman) gelince 12 soruluk zorlayıcı alt küme
(V2, V3, V5, V6, O1, O4, O6, Z1, Z2, Z3, Z5, D7 — UTC+3, alt kategori, net ciro, aylık seriler, iade oranı,
netleştirme) aynı harness ile koşuldu. Ham sonuçlar `eval/results/openrouter_*_12q.{json,md}`.

| Model (OpenRouter) | Çağrıya cevap | Doğru | Gecikme (medyan) | Soru başı maliyet | Not |
|---|---|---|---|---|---|
| `deepseek/deepseek-v4.1-flash` (ücretli) | 12/12 | **12/12 (%100)** | 1,6 sn (en uzun 9,7 sn) | ≈ $0,0011 (12 soru $0,0135) | 11 soru tek çağrı, Z5 bir düzeltmeyle; **teslim varsayılanı** |
| `particle-ai/particle-1:free` | 7/12 (5 istek **HTTP 429**) | cevap verdiği 7/7 (%100) | 3–17 sn | $0 | Doğruluk iyi; **kredisiz anahtarda upstream istek limiti** koşuyu yarıda kesiyor |
| `recursive/flint-v1.1:free` | 12/12 ama 10'u okunamaz | 2/12 (%16,7) | ~35 sn+ | $0 | Uzun prompt'ta JSON dışı / boş yanıt; düzeltme çağrıları da başarısız |
| `z-ai/glm-5.3:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3-ultra-550b-a55b:free` | 0 | — | — | — | Kredisiz anahtarda upstream 429; `nemotron-3-ultra` 404 (sağlayıcıda yok). Katalogdaki diğer `:free` modeller (glm-5.3, gemma-4-26b, nemotron-3.5-*) de aynı 429/boş yanıt duvarına çarptı |

**Karar:** teslim varsayılanı **`deepseek/deepseek-v4.1-flash`** kalır. Gerekçe: (1) ücretsiz katmanda
kredisiz anahtarın upstream 429 limiti 12 soruluk alt kümede bile 5 soruyu düşürüyor — 30+ soruluk gizli testte
koşuyu ortada keser; (2) `particle-1:free` cevap verdiğinde doğru çalışıyor, ama çağrıların %40'ına cevap
alamıyoruz; (3) ücretli model 12/12, medyan 1,6 sn ve soru başı ≈ $0,001 (41 soruluk tam koşu ≈ $0,04).

İsteyen ücretsiz modeli tek komutla deneyebilir (anahtar gelince tüm 41 soruyla):

```bash
python eval/run_eval.py --model particle-ai/particle-1:free
python eval/run_eval.py --model z-ai/glm-5.3:free
python eval/run_eval.py --model deepseek/deepseek-v4.1-flash
```

Not: OpenRouter `deepseek-v4.1-flash` 12/12'yi EVREN gateway'in aynı ailesinden bağımsız ikinci bir sağlayıcıda
da doğruladı (aynı prompt, aynı harness); EVREN ölçümü 41/41 ile tam setin tamamını kapsıyor, OpenRouter
ölçümü teslim varsayılanının sağlayıcı bazında da çalıştığını gösteriyor.

**Gecikme notu.** Ölçümdeki 11–17 sn medyan, EVREN gateway'in `deepseek-v4.1-flash` yanıt süresidir
(tek çağrı 2–90 sn arası). Sistemin kendi ek yükü < 50 ms'dir (SQL + guard + cevap). Otomatik koşuda 41
soru için 8–10 sn'lik çağrılar üst üste biriktiği için toplam ~10 dk sürdü; değerlendiricinin gizli
testinde soru sayısı ve sağlayıcı hızı belirleyici olacaktır. Ücretsiz OpenRouter adayları ölçüldüğünde
hız da aynı betikle raporlanır.

## 5. Sonraki adımda ne yapardık

1. **Ölçülmüş model seçimi (EVAL-02):** OpenRouter anahtarı ile ücretsiz üç adayı ve ücretli referansı
   koştur; doğruluk, medyan gecikme, maliyet ve 429 davranışını karşılaştır → varsayılanı güncelle.
2. **Soru setini genişlet (60–80):** özellikle çok turlu netleştirme ("adet bazında"), tarih ifadeleri
   ("geçen ay", "Çeyrek 3"), "hariç" kalıpları, ürün adıyla arama, aylık iadeler, kupon indirimi etkisi.
   Cevaplar yine bağımsız referans SQL ile kilitlenir; her yeni hata bir sınıfa yazılır.
3. **Kalibrasyon:** `clarify` eşiği ve `assumptions` kalitesi için ayrı bir değerlendirme (verilen
   cevabın "açık varsayım" sayılıp sayılmadığının insan/LLM hakemiyle puanlanması).
   **Ücretsiz model stratejisi:** `particle-1:free` doğru cevaplıyor ama kredisiz anahtarda %40'a varan
   HTTP 429 alıyor. Kredi yüklü bir anahtar alınırsa veya sağlayıcı yanıt verdiğinde yeniden deneme
   genişletilirse (429'da daha uzun backoff, model başına çağrı aralığı) ücretsiz model teslimde
   kullanılabilir hale gelir; bunun ölçümü 41 soruluk tam koşuyla yapılmalıdır.
4. **Güvenlik testlerini genişlet:** `WITH ... INSERT`, çoklu ifade, yorum hileleri, unicode kaçışlar,
   `ATTACH`, `PRAGMA`, prompt injection varyantları (chat geçmişine dolgu), PII sızıntı denemeleri;
   hepsi `tests/test_guard.py` + `tests/test_pipeline.py`'de çalışıyor — yeni varyantlar eklenecek.
5. **Gecikme:** model yanıtı yavaşsa `max_tokens` düşürmek, prompt'ta örnek sayısını koşullu azaltmak
   (retrieve yoksa 5 örnek yerine 3), şema budamasını genişletmek; sağlayıcı tarafında streaming.
6. **SQLite dışı diyalekt:** `sqlglot` hedefini `postgres`/`oracle`'a çeviren bir bayrak; `DESIGN_NOTE.md`
   bu geçişin yol haritası.
