# KuzeyMarketQA — Kuzey Market için Türkçe Doğal Dil → SQL Asistanı

SQL bilmeyen çalışanlar Kuzey Market'in e-ticaret veritabanına Türkçe soru sorar; sistem soruyu
SQLite SQL'ine çevirir, **salt okunur** bir bağlantıda çalıştırır ve sonucu veriden üretilmiş açık bir
Türkçe cümleyle söyler. İptal edilmemiş sipariş cirosu, UTC+3 ay sınırları, özyinelemeli kategori ağacı,
silinmiş müşteriler, pasif ürünler, iadeler, kirli şehir adları gibi iş kuralları cevaba yansır.

Tek LLM çağrısı / soru · sayılar satırdan gelir (model sayı yazmaz) · güvenlik prompt'a bırakılmaz.

---

## 1. Hızlı başlangıç

Gereken: Python 3.11+ (başka kurulum yok; SQLite stdlib'de).

```bash
python -m pip install -r requirements.txt      # tek bağımlılık: sqlglot
```

API anahtarı (ortam değişkeni — repoya **asla** yazılmaz):

```powershell
# PowerShell (kalıcı)
setx OPENROUTER_API_KEY "sk-or-..."
# PowerShell (yalnızca bu oturum)
$env:OPENROUTER_API_KEY = "sk-or-..."
```

```bash
# cmd
set OPENROUTER_API_KEY=sk-or-...
# bash / Git Bash
export OPENROUTER_API_KEY=sk-or-...
```

Tek soru:

```bash
python ask.py --db eval/data/ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
```

Toplu çalıştırma (`questions.json`: `[{"id": "Q1", "question": "..."}]`):

```bash
python ask.py --db eval/data/ecommerce_dev.db --batch questions.json --out results.json
```

Sohbet modu (bonus):

```bash
python ask.py --db eval/data/ecommerce_dev.db --chat
```

Web arayüzü (bonus, tek sayfa; aynı pipeline):

```bash
python web.py --db eval/data/ecommerce_dev.db              # http://127.0.0.1:8765
# eşdeğeri: PYTHONPATH=src python -m kuzeyqa.web --db eval/data/ecommerce_dev.db --port 8765
```

En kolayı (Windows): proje klasöründeki **`web.cmd`** dosyasına çift tıklayın — sunucuyu başlatır ve
tarayıcıyı `http://127.0.0.1:8765` adresinde açar. Pencere açık kaldığı sürece çalışır; kapatmak için
pencereyi kapatın. Port doluysa `web.cmd --port 8766` yazın.

Sayfanın üstündeki **"Bağlantı: API anahtarı kaynağı"** paneli, ortamda anahtar yoksa bile test edenin
sağlayıcıyı seçip (OpenRouter / EVREN / özel OpenAI-uyumlu uç + isteğe bağlı model ve uç adresi) anahtarı
yapıştırmasına izin verir. Anahtar yalnızca web sunucusunun **belleğinde** o oturum için tutulur; diske
yazılmaz, loglanmaz, sayfaya geri gönderilmez (`GET /api/status` anahtarı asla döndürmez). Yanlış anahtar
ilk soruda net bir mesajla görünür ("API anahtarı reddedildi (HTTP 401)").

Örnek veritabanı bu repoda `eval/data/ecommerce_dev.db` altındadır (sentetik veri).

## 2. API anahtarı, sağlayıcılar ve gizli test

Sistem **OpenAI-uyumlu** herhangi bir uçla çalışır; sağlayıcı ortam değişkenlerinden otomatik seçilir:

| Öncelik | Ortam değişkeni | Sağlayıcı | Varsayılan model |
|---|---|---|---|
| 1 | `OPENROUTER_API_KEY` | OpenRouter (`https://openrouter.ai/api/v1`) | `deepseek/deepseek-v4.1-flash` *(EVAL-02'de ölçüldü; aşağıya bakın)* |
| 2 | `EVREN_API_KEY` | EVREN gateway (geliştirme) | `deepseek-v4.1-flash` |
| 3 | `LLM_API_KEY` + `LLM_MODEL` + `LLM_BASE_URL` | herhangi bir OpenAI-uyumlu uç (Ollama, vLLM, LM Studio…) | `LLM_MODEL` |

İsteğe bağlı: `KUZEYQA_MODEL` (modeli ez), `KUZEYQA_BASE_URL` (uç adresi), `KUZEYQA_DB` (`--db` yoksa),
`KUZEYQA_MAX_ROWS` (200), `KUZEYQA_QUERY_TIMEOUT_S` (8), `KUZEYQA_MAX_REPAIRS` (2). Tam liste:
[`.env.example`](.env.example) (değerler boş; `.env` dosyası git-ignored'dır).

**Gizli testi nasıl çalıştıracağız (değerlendirici için):** anahtarı kendi kabuğunuzda `OPENROUTER_API_KEY`
olarak ayarlayın ve CLI'ı verdiğiniz yolla çağırın:

```bash
OPENROUTER_API_KEY=sk-or-... python ask.py --db /path/to/hidden.db --batch questions.json --out results.json
```

- **Veritabanı yolu kodda sabit değildir**; `--db` her sorguda kullanılır, şema/sütun adları çıkarıma
  dayanmaz (kategoriler, durum değerleri, iade nedenleri çalışma anında veritabanından okunur).
- **Anahtar yoksa/yanlışsa** çıktı insan-okur bir hata mesajıdır (`Hata: LLM sağlayıcısı yapılandırılmamış…`),
  çıkış kodu 2, traceback yok, anahtar loglanmaz.
- **`results.json`** her soru için zorunlu beş alanı içerir — `id`, `question`, `sql`, `rows`, `answer` —
  ek olarak ölçüm alanları: `status` (`ok` / `clarify` / `refuse` / `error`), `assumptions`, `latency_ms`,
  `cost_usd`, `model`, `attempts`, `prompt_tokens`, `completion_tokens`. Sorgu çalıştırılmadıysa
  `sql` ve `rows` `null`'dur (netleştirme, ret, hata).
- Batch **her sorudan sonra** `results.json`'u yeniden yazar; tek sorunun hatası (LLM 500, zaman aşımı,
  bozuk JSON) diğerlerini durdurmaz — o soru `status: "error"` olur, koşu devam eder.

### Teslim edilen model ve gerekçe

- **Varsayılan: `deepseek/deepseek-v4.1-flash` (OpenRouter).** EVAL-02'de OpenRouter üzerinde 12 soruluk
  zorlayıcı alt kümeyle ölçüldü: **12/12 doğru, medyan 1,6 sn, soru başı ≈ $0,0011**. Ücretsiz adaylardan
  `particle-ai/particle-1:free` cevap verdiği 7/7 soruyu doğru yanıtladı ama kredisiz anahtarda çağrıların
  5/12'si **HTTP 429** (upstream istek limiti) ile düştü; `recursive/flint-v1.1:free` 2/12 (JSON dışı
  yanıtlar), `z-ai/glm-5.3:free` / `google/gemma-4-31b-it:free` / `nvidia/nemotron-3-ultra-550b-a55b:free`
  ise 429/404 verdi. Bu yüzden ücretsiz model teslim varsayılanı yapılmadı; ayrıntı ve tablo:
  [`EVALUATION.md`](EVALUATION.md) §4. Başka bir model denemek için: `python eval/run_eval.py --model <id>`
  (ör. `particle-ai/particle-1:free`).
- Neden bu aile: Türkçe dilbilgisi + SQLite lehçesi + iş kuralı prompt'u (≈6–7K token) tek geçişte
  güvenilir biçimde üretiliyor; fiyatı soru başına ≈$0.001 (ölçüm raporda). 200K+ bağlam fazlasıyla yeter.
  Aynı model EVREN gateway'inde 41/41 ile tam seti de geçti.
- Neden yerel model değil: geliştirme makinesinde Ollama yok, GPU AMD; değerlendirici kurulumu gerektirir ve
  küçük yerel modellerin Türkçe text-to-SQL doğruluğu düşüktür. Yine de `LLM_BASE_URL` + `LLM_MODEL` ile
  herhangi bir yerel OpenAI-uyumlu uç (ör. Ollama `http://127.0.0.1:11434/v1`) kullanılabilir.
- **OpenCode ücretsiz `deepseek-v4.1-flash` neden olmadı:** OpenCode belgelerine göre ücretsiz katman
  modelleri yalnızca OpenCode içinden kullanılabilir; dış istemciler API anahtarıyla bile 403/429 alır
  (anonim denemede `429 FreeUsageLimitError` doğrulandı).

## 3. Mimari

```
ask.py            CLI girişi: --question | --batch --out | --chat
src/kuzeyqa/
  cli.py          argümanlar, results.json sözleşmesi, batch/chat, UTF-8
  config.py       sağlayıcı seçimi (env), limitler, fiyat tablosu
  llm.py          OpenAI-uyumlu /chat/completions istemcisi (stdlib urllib), JSON modu, retry/429/5xx
  prompt.py       sistem prompt'u: şema + 7 iş kuralı + SQL şablonları + tuzaklar + örnekler
  schema.py       DDL, ilgili tablo seçimi (şema budama), kategori ağacı/status/neden değerleri
  retrieval.py    benzer soru→SQL örnek getirimi (TF-IDF karakter n-gram, kosinüs)
  guard.py        TEK DB bağlantısı: mode=ro + query_only + authorizer + sqlglot + timeout + satır sınırı
  pipeline.py     soru → JSON plan → guard'lı çalıştırma → (≤2) hata-düzeltme → Türkçe cevap
  answer.py       deterministik cevap üretici (TR sayı/TL/tarih biçimi, varsayım ekleme, e-posta maskeleme)
  web.py          tek sayfalık web arayüzü (bonus) başlatıcı
eval/             soru setleri + otomatik değerlendirme koşucusu (run_eval.py)
tests/            125 pytest testi: güvenlik, boru hattı, CLI sözleşmesi, web
```

**Akış (soru başına 1 LLM çağrısı; hata olursa +1/+2 düzeltme çağrısı):**

1. **Geri getirme:** soruya benzer 0–2 örnek (soru→SQL çifti) seçilir; ilgili tablolar kestirilir.
2. **Plan çağrısı:** model tek bir JSON döndürür: `status` (`ok`/`clarify`/`refuse`), `sql`,
   `result_label` (sayı içermeyen kısa Türkçe ad), `assumptions`, `clarification_question`/`refusal_reason`.
3. **Güvenlik kapısı ve çalıştırma:** SQL statik + `sqlglot` kontrolünden geçer, salt okunur bağlantıda
   authorizer altında çalışır (aşağıda). Hata (sözdizimi, olmayan tablo/sütun, engellenen sütun, zaman aşımı)
   modele hata mesajı + ipucuyla geri verilir; **en fazla 2 düzeltme** (`KUZEYQA_MAX_REPAIRS`).
4. **Cevap:** LLM *yalnızca* etiketi, varsayımları ve (varsa) netleştirme/ret cümlesini verir; cevap
   cümlesini **kod** satırlardan kurar: `"2025 toplam cirosu: 7.658.155,47 TL. Varsayım: …"`,
   aylık listeler `"Ocak 2025: 430.492,71 TL; Şubat 2025: …"`. Böylece cevaptaki sayı daima çalıştırılan
   sorgunun satırıdır; model sayı uyduramaz.
5. **Ret (refuse):** yazma/silme/güncelleme/DDL istekleri ve e-posta (PII) istekleri tek çağrıda
   reddedilir; `sql` ve `rows` `null`. Model prompt'a uymayıp `DELETE` üretse bile guard reddeder
   (test: `test_model_that_disobeys_refusal_is_blocked_by_the_guard`).
6. **Netleştirme (clarify):** iş kurallarının tanımlamadığı ölçütler ("en iyi müşteri", "en çok satan",
   "iade oranı" tanımsız) için kısa bir soru sorulur, SQL çalıştırılmaz. Kuralların tanımladığı durumlarda
   sorulmaz; tanım uygulanır ve `assumptions` içinde **açıkça** yazılır (ör. "Sipariş sayısına tüm durumlar,
   iptal edilenler dahildir.").

### Güvenlik katmanı (prompt'a bırakılmaz)

`guard.py` veritabanına açılan **tek** yerdir ve dört bağımsız katman uygular:

| Katman | Ne yapar |
|---|---|
| Bağlantı | `file:…db?mode=ro` (dosya sisteminde de yazılamaz) + `PRAGMA query_only=ON` |
| SQLite authorizer | Yalnızca `SELECT`/`READ`/güvenli `FUNCTION`; tüm yazma, DDL, `PRAGMA`, `ATTACH`, transaction'lar reddedilir. **`customers.email` okunamaz** (`SELECT * FROM customers` ve `COUNT(*)` çalışır, `email` seçilemez). `load_extension` vb. yasak |
| Statik + sqlglot | Tek ifade; yalnız `SELECT`/`WITH … SELECT`; yazma anahtar kelimeleri, noktalı virgülle çoklu ifade, yorum hileleri elenir |
| Limitler | İlerleme işleyicisiyle sorgu zaman aşımı (8 sn) — sonsuz özyineleme kesilir ve bağlantı sonra kullanılabilir kalır; `fetchmany(max_rows+1)` ile 200 satır sınırı; tek `execute()` çağrısı |

Ek olarak e-posta deseni satırlarda ve cevapta maskelenir (`[gizli]`) — ikinci savunma hattı. Tüm bunların
testleri `tests/test_guard.py` (48 test) ve `tests/test_pipeline.py` içindedir.

### İş kuralları ve veri tuzakları (prompt'a sabitlenen kararlar)

| Kural / tuzak | Uygulama |
|---|---|
| Ciro | `SUM(oi.quantity*oi.unit_price - oi.discount_amount)`, `o.status <> 'cancelled'`, kargo hariç |
| Net ciro | Dönem cirosu − aynı dönem iadeleri (`return_date`); kategori net cirosu = o kategori cirosu − aynı satırların iadeleri |
| Tarih (UTC+3) | `datetime(o.order_ts, '+3 hours')` ile filtre ve ay gruplaması (`strftime('%Y-%m', datetime(...))`). Ham `order_ts` kullanılmaz (61 sipariş ay sınırını aşıyor) |
| Kategoriler | Sorulan kategori + tüm alt kategoriler `WITH RECURSIVE` CTE ile; kırılım/karşılaştırmada yaprak kategoriler (köklerin kendine ait ürünü yok) |
| Müşteri sayısı | `is_deleted = 0`; silinmiş müşterinin geçmiş siparişleri ciroya dahil |
| Ürün listesi | "Satıştaki" = `is_active = 1` (107); pasif ürünün satışı ciroya dahil |
| E-posta | Hiçbir cevapta yok; authorizer + maskeleme |
| Kirli şehir verisi | `tr_city(city)` SQL fonksiyonu (`İstanbul / Istanbul / istanbul / " İstanbul"` → `İstanbul`); metin eşleşmesinde `tr_norm` |
| İade oranı | Yaprak kategori için `100.0 * iade tutarı / ciro`, 1 ondalık (`%24,9`) |

## 4. Ölçüm ve sonuçlar

`eval/run_eval.py` örnek 7 soruyu ve projenin kendi eklediği 34 soruyu `ask.py --batch` ile çalıştırır,
satırları/beklenen davranışı karşılaştırır, gecikme–maliyet–token toplar ve raporu yazar:

```bash
python eval/run_eval.py                                   # tam koşu → eval/_out/report.md
python eval/run_eval.py --ids V1,V7,O1,Z2                 # alt küme
python eval/run_eval.py --model z-ai/glm-5.3:free         # başka modelle
```

Sonuçlar, hata sınıfları, model karşılaştırması ve sonraki adımlar: **[`EVALUATION.md`](EVALUATION.md)**.

## 5. Tasarım notu (ölçekleme)

200 tablolu, kişisel verili, Oracle ortamına taşıma: **[`DESIGN_NOTE.md`](DESIGN_NOTE.md)** (1 sayfa).

## 6. Testler ve kalite

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q                # 125 test: guard, pipeline (senaryolu sahte LLM), CLI (yerel stub HTTP), web, answer, config, retrieval
python -m ruff check . && python -m ruff format --check .
python -m mypy src
```

Testler LLM'e **çıkmaz**: birim testler senaryolu sahte yanıt kullanır, CLI testleri yerel bir HTTP stub'ına
konuşur; yalnız gerçek modelle koşan değerlendirme `eval/run_eval.py`'dir.

## 7. Bilinen eksikler ve sınırlar

- **Gecikme:** ölçülen geliştirme gateway'i `deepseek-v4.1-flash`'ta soru başına medyan ~12 sn (ortalama ~15 sn, en uzun ~94 sn; son koşu). Darboğaz modelin kendisi; azaltmak için: küçük/fast model varyantı
  (OpenRouter'da aynı modelde medyan 1,6 sn ölçüldü; yavaşlık EVREN gateway'ine özgü), düşük `max_tokens`,
  şema budama. Ücretsiz modellerde kredisiz anahtarın 429 limiti ayrı bir risk (EVALUATION.md §4).
- **Netleştirme çok adımlı diyalog değil:** `--batch`/`--question` tek soruluk; clarify cevabı verildikten
  sonra kullanıcı soruyu netleştirilmiş haliyle tekrar sorar (`--chat` aynı şekilde).
- **"İade oranı" tanımı** (adet mi, tutar mı, hangi dönem) soruda yazılı değilse netleştirme sorusu
  döner; test setindeki zor soruda tanım soruda verilmiştir.
- **Kategori zorunlu yaprak varsayımı:** "hangi kategori" sorusunda yaprak kategoriler karşılaştırılır;
  "ana kategori" istenirse kökler toplanır. Veri setinde köklerin doğrudan ürünü olmadığından bu doğal
  yorumdur; farklı bir şema düzeninde prompt güncellenmelidir.
- **Şehir kanonik listesi** yaygın 24 il adını kapsar; veride olmayan başka bir il küçük harfle girilirse
  başlık biçimine çevrilir (`samsun` → `Samsun`) ama `İstanbul` gibi noktalı harfler istisna listesine
  dayanır.
- **Çok büyük sonuç listeleri** ilk 200 satırla sınırlanır ve cevaba "İlk 200 kayıt gösteriliyor." eklenir.
- **Tek sağlayıcı varsayımı:** aynı anda birden çok sağlayıcı yok; biri seçilir. Fiyat tablosu yalnız
  bilinen modeller içindir, bilinmeyen modelde `cost_usd` sağlayıcının `usage.cost` alanından gelir
  (yoksa `null`).
- **Ölçüm maliyeti** tahminidir (token × liste fiyatı); EVREN gateway'in kendi `usage.cost` değeri varsa o
  kullanılır.

## 8. Teslim ve dosya düzeni

```
ask.py · requirements.txt · requirements-dev.txt · pyproject.toml
src/kuzeyqa/ · tests/ · eval/ · README.md · EVALUATION.md · DESIGN_NOTE.md · .env.example · .gitignore
```
