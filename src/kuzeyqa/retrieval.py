"""Similar example retrieval (BONUS-01): pick the closest question -> SQL pairs for the prompt.

TF-IDF over character 4-grams of the Turkish-folded text, cosine similarity. Character n-grams
cope with Turkish suffixes ("ciro" / "cirosu" / "cirolar") without a stemmer.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter

from .guard import tr_norm

TOP_K = 2
MIN_SCORE = 0.18

EXAMPLES: list[tuple[str, str]] = [
    (
        "2025 yılında toplam ciro ne kadar?",
        "SELECT ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro "
        "FROM order_items oi JOIN orders o ON o.order_id = oi.order_id "
        "WHERE o.status <> 'cancelled' "
        "AND datetime(o.order_ts, '+3 hours') >= '2025-01-01 00:00:00' "
        "AND datetime(o.order_ts, '+3 hours') < '2026-01-01 00:00:00'",
    ),
    (
        "Kupon kullanılan kaç sipariş var?",
        "SELECT COUNT(*) AS siparis_sayisi FROM orders o WHERE o.coupon_code IS NOT NULL",
    ),
    (
        "En çok satılan ürün hangisi? (adet bazında)",
        "SELECT p.name AS urun_adi, SUM(oi.quantity) AS adet "
        "FROM order_items oi JOIN orders o ON o.order_id = oi.order_id "
        "JOIN products p ON p.product_id = oi.product_id "
        "WHERE o.status <> 'cancelled' "
        "GROUP BY p.product_id, p.name ORDER BY adet DESC, p.name ASC LIMIT 1",
    ),
    (
        "Hangi şehirde en çok müşteri var?",
        "SELECT tr_city(c.city) AS sehir, COUNT(*) AS musteri_sayisi FROM customers c "
        "WHERE c.is_deleted = 0 AND tr_city(c.city) IS NOT NULL "
        "GROUP BY tr_city(c.city) ORDER BY musteri_sayisi DESC, sehir ASC LIMIT 1",
    ),
    (
        "2025 yılında toplam kaç adet ürün satıldı?",
        "SELECT SUM(oi.quantity) AS adet FROM order_items oi JOIN orders o ON o.order_id = oi.order_id "
        "WHERE o.status <> 'cancelled' "
        "AND datetime(o.order_ts, '+3 hours') >= '2025-01-01 00:00:00' "
        "AND datetime(o.order_ts, '+3 hours') < '2026-01-01 00:00:00'",
    ),
    (
        "İade tutarı en yüksek 5 ürün hangisi?",
        "SELECT p.name AS urun_adi, ROUND(SUM(r.refund_amount), 2) AS iade_tutari "
        "FROM returns r JOIN order_items oi ON oi.order_item_id = r.order_item_id "
        "JOIN products p ON p.product_id = oi.product_id "
        "GROUP BY p.product_id, p.name ORDER BY iade_tutari DESC, p.name ASC LIMIT 5",
    ),
    (
        "2025 yılında kayıt olan kaç müşteri var?",
        "SELECT COUNT(*) AS musteri_sayisi FROM customers c WHERE c.is_deleted = 0 "
        "AND c.signup_date >= '2025-01-01' AND c.signup_date < '2026-01-01'",
    ),
    (
        "Kadın Giyim kategorisinde kaç ürün var?",
        "SELECT COUNT(*) AS urun_sayisi FROM products p JOIN categories c ON c.category_id = p.category_id "
        "WHERE tr_norm(c.name) = tr_norm('Kadın Giyim')",
    ),
]

_LABELS = [
    "2025 toplam cirosu",
    "Kupon kullanılan sipariş sayısı",
    "En çok satılan ürün (adet)",
    "En çok müşterisi olan şehir",
    "2025 toplam satılan ürün adedi",
    "İade tutarı en yüksek 5 ürün",
    "2025'te kayıt olan müşteri sayısı",
    "Kadın Giyim kategorisindeki ürün sayısı",
]
_ASSUMPTIONS = [
    [],
    [],
    [],
    ["Hesabını silmiş müşteriler sayıma dahil edilmedi.", "Şehir adları standartlaştırılarak birleştirildi."],
    ["Satış adedi iptal edilmemiş siparişlerdeki ürün adedidir."],
    [],
    ["Hesabını silmiş müşteriler sayıma dahil edilmedi."],
    ["Kategorideki tüm ürünler (pasif ürünler dahil) sayıldı."],
]


def _plan_json(sql: str, label: str, assumptions: list[str]) -> str:
    return json.dumps(
        {
            "status": "ok",
            "sql": sql,
            "result_label": label,
            "assumptions": assumptions,
            "clarification_question": None,
            "refusal_reason": None,
        },
        ensure_ascii=False,
    )


_GRAM_CACHE: dict[str, Counter[str]] = {}


def _grams(text: str) -> Counter[str]:
    folded = tr_norm(text) or ""
    cached = _GRAM_CACHE.get(folded)
    if cached is not None:
        return cached
    grams: Counter[str] = Counter()
    for word in re.findall(r"[a-z0-9]+", folded):
        padded = f"_{word}_"
        for size in (3, 4, 5):
            for i in range(0, max(0, len(padded) - size + 1)):
                grams[padded[i : i + size]] += 1
    _GRAM_CACHE[folded] = grams
    return grams


def _cosine(a: Counter[str], b: Counter[str], idf: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    if not common:
        return 0.0
    num = sum(a[g] * b[g] * idf.get(g, 1.0) ** 2 for g in common)
    den_a = math.sqrt(sum((a[g] * idf.get(g, 1.0)) ** 2 for g in a))
    den_b = math.sqrt(sum((b[g] * idf.get(g, 1.0)) ** 2 for g in b))
    if den_a == 0 or den_b == 0:
        return 0.0
    return num / (den_a * den_b)


_POOL_GRAMS = [_grams(question) for question, _ in EXAMPLES]
_DF: Counter[str] = Counter()
for _g in _POOL_GRAMS:
    for _key in _g:
        _DF[_key] += 1
_IDF = {key: math.log((1 + len(EXAMPLES)) / (1 + df)) + 1.0 for key, df in _DF.items()}


def retrieve_examples(question: str, k: int = TOP_K, min_score: float = MIN_SCORE) -> list[tuple[str, str]]:
    """Return up to ``k`` (question, plan JSON) pairs most similar to ``question``."""
    grams = _grams(question)
    scored = [(_cosine(grams, pool, _IDF), idx) for idx, pool in enumerate(_POOL_GRAMS)]
    scored.sort(key=lambda item: (-item[0], item[1]))
    picked: list[tuple[str, str]] = []
    for score, idx in scored[:k]:
        if score < min_score:
            continue
        question_text, sql = EXAMPLES[idx]
        picked.append((question_text, _plan_json(sql, _LABELS[idx], _ASSUMPTIONS[idx])))
    return picked
