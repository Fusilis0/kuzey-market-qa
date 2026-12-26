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
  (`cost_usd` = token × liste fiyatı; gateway kendi `usage.cost` değerini verirse o). Her koşu kendi
  dosyasına yazılır: `eval/results/<sağlayıcı>_<model>_<set>.{json,md,scored.json}` (soru başına gecikme,
  maliyet, token, deneme sayısı, durum, cevap, SQL, satırlar). Üç ölçüm seti vardır:
  - **41 soruluk tam set** (7 örnek + 34 ek) — doğruluk ve davranış ölçümü.
  - **25 soruluk karşılaştırma seti** (`eval/questions_compare.json`: 7 örnek + 18 ek) — farklı modelleri
    aynı sorularla kıyaslamak için; case'in istediği "farklı modeller denenmeli" gereksinimini karşılar.
  - **5 senaryoluk netleştirme seti** (`eval/clarify_questions.json`, `eval/run_clarify.py`) — çok turlu
    clarify akışının canlı testi (soru → clarify → kullanıcı yanıtı → orijinal sorunun cevabı).
- **Koşu komutları:**
  - `python eval/run_eval.py --provider evren` → tam 41 soru (EVREN, `deepseek-v4.1-flash`).
  - `python eval/run_eval.py --provider evren --model <model> --sample eval/data/sample_questions.json --extra eval/questions_compare.json` → 25 soruluk model karşılaştırması.
  - `python eval/run_clarify.py --provider evren` → netleştirme takip testi.
  - `--provider` zorunlu kılınır: ortamda OpenRouter anahtarı olsa bile ölçüm EVREN'de (veya istenen
    sağlayıcıda) koşar; `KUZEYQA_PROVIDER` ortam değişkeni de aynı işi yapar.
  Tam koşu 41 soru, ~10 dakika (aşağıdaki gecikme notu).

## 2. Sonuçlar — tam set (41 soru)

**Model:** `deepseek-v4.1-flash` · **Sağlayıcı:** EVREN gateway · **Tarih:** 2026-12-26 17:56 ·
**Dosya:** `eval/results/evren_deepseek_41q.md` / `.json` / `_scored.json`.

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| Kolay | 9 | 9 | 100% |
| Orta | 13 | 13 | 100% |
| Zor | 8 | 8 | 100% |
| Davranış | 11 | 11 | 100% |
| **Toplam** | **41** | **41** | **100%** |

- **Örnek set (V1–V7): 7/7.** V1=107, V2=213, V3=7.658.155,47 TL, V4=88, V5=3.038.018,39 TL, V6 12 ay
  birebir beklenen değerler, V7 ret (sql/rows null, "yalnızca okuma" cümlesi).
- **Cevap alınan soru: 41/41** — 30 `ok`, 8 `refuse`, 3 `clarify` (D7, D8, D9 — ölçütü tanımsız sorular), 0 `error`.
- **Düzeltme denemesi kullanan soru: 0** (hepsi tek çağrıda çözüldü).
- **Gecikme (soru başına):** ortalama 14,7 sn, medyan 10,2 sn, en uzun 64,1 sn (EVREN gateway'in yanıt süresi;
  uygulamanın kendi ek yükü < 50 ms). **Tahmini maliyet:** toplam $0,0435 → soru başına ≈ $0,0011
  (token × liste fiyatı; EVREN ücretsiz kullanıldığı için gerçek harcama 0). **Token:** soru başına
  ≈ 7.010 giriş, ≈ 254 çıkış (prompt şema + kurallar + örneklerden oluşuyor).
- Önceki koşu (2026-12-25, aynı model, prompt v2): 41/41, medyan 11,7 sn, $0,043 → `eval/results/dev_run.md`.

### 2a. Aynı 41 soru, teslim sağlayıcısı OpenRouter'da (`deepseek/deepseek-v4.1-flash`)

**Tarih:** 2026-12-26 21:41 · **Sağlayıcı:** OpenRouter (ücretli, gerçek harcama) ·
**Dosya:** `eval/results/openrouter_deepseek_41q.md` / `.json` / `_scored.json`.

| Seviye | Soru | Doğru | Doğruluk |
|---|---|---|---|
| Kolay | 9 | 9 | 100% |
| Orta | 13 | 13 | 100% |
| Zor | 8 | 8 | 100% |
| Davranış | 11 | 11 | 100% |
| **Toplam** | **41** | **41** | **100%** |

- **Cevap alınan: 41/41** (30 ok, 8 refuse, 3 clarify, 0 error); **doğru 41/41 (%100)**.
  **Düzeltme kullanan soru: 1** (Z5, 2 çağrı — modelin ilk SQL denemesi çalıştırılamadı, hata mesajı geri
  beslenince doğru sorguyu üretti; aynı değerler farklı sütun sırasıyla döndü; cevap doğru).
- **Gecikme:** ortalama 1,6 sn, medyan 1,2 sn, en uzun 9,8 sn; **toplam koşu 66,7 sn**.
  **Maliyet (gerçek):** toplam **$0,0317**, soru başına ortalama **$0,0008** (gateway'in `usage.cost` değeri).
  **Token:** soru başına ≈ 7.015 giriş, ≈ 332 çıkış.
- EVREN koşusuyla karşılaştırma: aynı 41 soru, aynı durum dağılımı (30/8/3/0); 40 soruda satırlar birebir aynı,
  Z5'te aynı üç değer farklı sütun sırasıyla (Ayakkabı, ciro, iade, %24,9) — sonuç aynı. Cevapların
  ifadesi modelin etiket/varsayım cümlelerine göre değişiyor, sayılar ve satırlar değişmiyor.
- EVREN'e göre ~8 kat hızlı (medyan 1,2 sn; EVREN 10,2 sn) ve ~%27 daha az maliyetli (EVREN tahmini
  $0,0435 listeye karşı $0,0317 gerçek harcama); ikisinde de doğruluk aynı. Teslim sağlayıcısı
  OpenRouter'ın aynı 41/41'i verdiği doğrulandı.
- OpenRouter'da yapılan diğer koşular (aynı defter, `eval/results/`): 12 soruluk zaman/ücretsiz model
  taraması (`openrouter_deepseek_12q`, `openrouter_free_particle_12q`, `openrouter_free_flint_12q`) — §4.

## 2b. Sonuçlar — 25 soruluk model karşılaştırması (EVREN gateway, aynı 25 soru)

Aynı 25 soru (7 örnek + 18 ek) EVREN'deki dört modelle koşuldu. "Cevap alınan" = `ok`/`clarify`/`refuse`
dönen soru sayısı; `error` = model geçerli JSON/SQL üretemedi ya da çağrı başarısız oldu. Ham dosyalar:
`eval/results/compare25/`.

| Model (EVREN) | Cevap alınan | Doğru | Doğruluk | Medyan gecikme | Düzeltme kullanan soru | Hata alan sorular |
|---|---|---|---|---|---|---|
| `deepseek-v4.1-flash` | **25/25** | **25/25** | **100%** | 10,6 sn | 0 | — |
| `qwen3.8-flash-next` | 24/25 | 24/25 | 96% | 12,4 sn (en uzun 234 sn) | 1 | Z5 (JSON dışı yanıt) |
| `gemma-4-26b-moe` | 22/25 | 22/25 | 88% | **5,2 sn** | 3 | Z2, Z3, Z5 (JSON dışı yanıt) |
| `auto` (gateway → `qwen3-vl-30b`) | 22/25 | 22/25 | 88% | 5,1 sn | 3 | O2, Z2, Z5 |

**Yorum.** Küçük/hızlı modeller kolay ve orta sorularda neredeyse kusursuz (kolay 7/7, orta 8/8 ya da 7/8)
ve 2–3 kat hızlı; bütün hataları **zor** sorularda ve hep aynı biçimde: uzun, çok kurallı prompt'ta
(recursive CTE'li net ciro / iade oranı / aylık net ciro) model geçerli JSON üretemiyor ya da düzeltme
turunda kaybediyor → `error`. `deepseek-v4.1-flash` zor sorularda da tek çağrıda doğru üretiyor; gizli test
"kolay, orta ve zor" içerdiği ve zor sorular ayırt edici olduğu için **teslim varsayılanı deepseek** kalır.
Hız isteyen bir kullanım için `qwen3.8-flash-next` iyi bir alternatif olur (25 soruda 24/25). `auto` adı
altında gateway bu prompt'u `qwen3-vl-30b` (bir görüntü modeli) ile yönlendirdi; bu yüzden `auto` ile
ölçüm önerilmez (seçim deterministik değil).

## 2c. Sonuçlar — netleştirme (clarify) takip akışı (canlı, EVREN deepseek, 5/5)

`eval/run_clarify.py`: her senaryoda önce belirsiz soru sorulur (beklenen: `clarify`, sql/rows null), sonra
kullanıcının yanıtı **orijinal soru + netleştirme sorusu + yanıt tek istemde birleştirilerek** gönderilir
(beklenen: `ok` ve doğru değer). Sonuç `eval/results/clarify_evren.json`:

| ID | Soru → kullanıcı yanıtı | 1. tur | Takip | Beklenen → gelen |
|---|---|---|---|---|
| CF1 | "2025'te en çok satış hangi kategoride oldu?" → "ürün adedi bazında" | clarify | ok | Kitap (2.944 adet) ✓ |
| CF2 | "En iyi müşterimiz kim?" → "toplam ciroya göre, 2025" | clarify | ok | Esra Koç (176.029,12 TL) ✓ |
| CF3 | "En çok satan ürün hangisi?" → "satılan adede göre, tüm yıl" | clarify | ok | Tarih Kitabı Mini (1.461 adet) ✓ |
| CF4 | "İade oranı en yüksek kategori?" → "iade tutarı / ciro, 2025, alt kategoriler" | clarify | ok | Ayakkabı (%24,9) ✓ |
| CF5 | "En iyi müşterimiz kim?" → "en çok sipariş veren, sadece teslim edilmiş" | clarify | ok | Fatma Koç (46 sipariş) ✓ |

Not: CF5'in ilk denemesinde yanıt "tüm siparişler" olarak yorumlandı ve iki müşteri 49'ar siparişle başa baş
kaldı (Buse Doğan, Fatma Koç); test beklentisi yanlıştı, modelin cevabı kurala uygundu. Senaryo "yalnızca
teslim edilmiş" diye netleştirildi (tek anlamlı sonuç). CF4'te model ilk sıradaki kategoriyi doğru verdi;
tabloyu (10 kategori) döndürdü — fazladan bilgi, hata değil. Bu, "clarify yanıtı birleştirilince model
tekrar sormuyor, ilk soruyu yanıtlıyor" davranışını canlı modelde doğrular.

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

Not: OpenRouter `deepseek-v4.1-flash` önce 12 soruluk alt kümede 12/12, sonra tam 41 soruluk sette de
**41/41** verdi (§2a); EVREN ölçümü de 41/41. İki sağlayıcı aynı sonucu üretiyor.

**Gecikme notu.** Ölçümdeki 10–12 sn medyan, EVREN gateway'in `deepseek-v4.1-flash` yanıt süresidir
(tek çağrı 2–64 sn arası; `qwen3.8-flash-next`'te en uzun tek çağrı 234 sn). Sistemin kendi ek yükü
< 50 ms'dir (SQL + guard + cevap). Otomatik koşuda 41 soru için yanıtlar üst üste biriktiği için toplam
~10 dk sürdü; değerlendiricinin gizli testinde soru sayısı ve sağlayıcı hızı belirleyici olacaktır.
OpenRouter ölçümünde aynı modelin medyanı 1,6 sn idi (sağlayıcı hızı modele değil gateway'e bağlı).

## 5. Sonraki adımda ne yapardık

1. **Teslim öncesi son koşu — tamamlandı (§2a):** aynı 41 soru OpenRouter'daki
   `deepseek/deepseek-v4.1-flash` ile de koşuldu: 41/41, medyan 1,2 sn, gerçek maliyet $0,0317. İki
   sağlayıcı aynı sonucu veriyor. Ücretsiz OpenRouter adayları ancak kredi yüklü anahtar ya da
   genişletilmiş 429 backoff ile 41 soruda denenmeli.
2. **Soru setini genişlet (60–80):** özellikle çok turlu netleştirme ("adet bazında"), tarih ifadeleri
   ("geçen ay", "Çeyrek 3"), "hariç" kalıpları, ürün adıyla arama, aylık iadeler, kupon indirimi etkisi.
   Cevaplar yine bağımsız referans SQL ile kilitlenir; her yeni hata bir sınıfa yazılır.
3. **Kalibrasyon:** `clarify` eşiği ve `assumptions` kalitesi için ayrı bir değerlendirme (verilen
   cevabın "açık varsayım" sayılıp sayılmadığının insan/LLM hakemiyle puanlanması).
   **Hızlı model stratejisi:** `qwen3.8-flash-next` 25 soruda 24/25 ve 2,5 kat hızlı; zor sorularda
   JSON üretemediği için varsayılan yapılmadı. Daha küçük bir prompt (örnek sayısı azaltma, kısa
   talimat) ile zor sorulardaki JSON hatası giderilebilirse hızlı model teslimde kullanılabilir.
4. **Güvenlik testlerini genişlet:** `WITH ... INSERT`, çoklu ifade, yorum hileleri, unicode kaçışlar,
   `ATTACH`, `PRAGMA`, prompt injection varyantları (chat geçmişine dolgu), PII sızıntı denemeleri;
   hepsi `tests/test_guard.py` + `tests/test_pipeline.py`'de çalışıyor — yeni varyantlar eklenecek.
5. **Gecikme:** model yanıtı yavaşsa `max_tokens` düşürmek, prompt'ta örnek sayısını koşullu azaltmak
   (retrieve yoksa 5 örnek yerine 3), şema budamasını genişletmek; sağlayıcı tarafında streaming.
6. **SQLite dışı diyalekt:** `sqlglot` hedefini `postgres`/`oracle`'a çeviren bir bayrak; `DESIGN_NOTE.md`
   bu geçişin yol haritası.
