"""Deterministic Turkish answer builder.

Every number in the answer comes from executed ``rows`` - the LLM supplies only the short
result label, the assumptions and (for clarify/refuse) the sentence. This makes fabricated
figures impossible and keeps the whole pipeline at one LLM call per question.
"""

from __future__ import annotations

import re
from typing import Any

from .guard import mask_email, tr_norm

MONTHS_TR = (
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
)
_MONTH_KEY = re.compile(r"^(\d{4})-(\d{2})$")
_MONEY_HINTS = (
    "ciro",
    "tutar",
    "fiyat",
    "gelir",
    "hasilat",
    "iade",
    "indirim",
    "kargo",
    "net",
    "brut",
    "ortalama",
    "refund",
    "amount",
    "discount",
    "fee",
    "revenue",
    "kazanc",
    "harcama",
    "bedel",
)
_COUNT_HINTS = (
    "adet",
    "adedi",
    "sayi",
    "sayisi",
    "count",
    "kisi",
    "siparis_sayisi",
    "musteri_sayisi",
    "urun_sayisi",
    "islem",
)
_PERCENT_HINTS = ("yuzde", "oran", "percent", "ratio", "pay")
_PLAIN_FUNCS = ("lower", "upper", "length", "coalesce", "count", "sum", "avg")

DEFAULT_REFUSAL = (
    "Bu sistem veritabanında yalnızca okuma yapabilir; verileri silemem, güncelleyemem, ekleyemem "
    "veya tablo yapısını değiştiremem."
)
DEFAULT_CLARIFY = "Soruyu netleştirmek için biraz daha ayrıntı verebilir misiniz?"


def column_unit(name: str) -> str:
    """Classify a column alias into money / percent / count / plain for formatting."""
    folded = tr_norm(name) or ""
    if any(k in folded for k in _PERCENT_HINTS):
        return "percent"
    if any(k in folded for k in _COUNT_HINTS):
        return "count"
    if any(k in folded for k in _MONEY_HINTS):
        return "money"
    return "plain"


def format_number(value: float | int, decimals: int = 2) -> str:
    """Turkish number format: 7658155.47 -> '7.658.155,47'."""
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}".replace(",", ".")
    rounded = round(float(value), decimals)
    text = f"{rounded:,.{decimals}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def pretty_month(value: str) -> str:
    """'2025-03' -> 'Mart 2025' (used only in the answer sentence, never in rows)."""
    match = _MONTH_KEY.match(value)
    if not match:
        return value
    year, month = match.group(1), int(match.group(2))
    if 1 <= month <= 12:
        return f"{MONTHS_TR[month - 1]} {year}"
    return value


def format_value(value: Any, unit: str = "plain") -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Evet" if value else "Hayır"
    if isinstance(value, str):
        return mask_email(pretty_month(value))
    if isinstance(value, int):
        text = format_number(value)
        if unit == "money":
            return f"{text} TL"
        if unit == "percent":
            return f"%{text}"
        return text
    if isinstance(value, float):
        if unit == "money":
            return f"{format_number(value, 2)} TL"
        if unit == "percent":
            return f"%{format_number(value, 1)}"
        return format_number(value, 2)
    return mask_email(str(value))


def pretty_column(name: str) -> str:
    text = (name or "").replace("_", " ").strip()
    if not text:
        return "Değer"
    return text[0].upper() + text[1:]


def _clean_label(label: str | None) -> str:
    text = (label or "").strip().rstrip(":. ").strip()
    return text or "Sonuç"


def _assumption_block(assumptions: list[str] | None) -> str:
    items = [a.strip().rstrip(".") for a in (assumptions or []) if a and a.strip()]
    if not items:
        return ""
    if len(items) == 1:
        return f" Varsayım: {items[0]}."
    return " Varsayımlar: " + "; ".join(items) + "."


def answer_for_rows(
    label: str | None,
    columns: list[str],
    rows: list[list[Any]],
    *,
    assumptions: list[str] | None = None,
    truncated: bool = False,
    max_rows: int = 200,
) -> str:
    title = _clean_label(label)
    if not rows:
        text = f"{title}: belirtilen kriterlere uyan kayıt bulunamadı."
        return mask_email(text + _assumption_block(assumptions))

    units = [column_unit(c) for c in columns]

    if len(rows) == 1 and len(columns) == 1:
        body = f"{title}: {format_value(rows[0][0], units[0])}."
    elif len(rows) == 1:
        parts = [
            f"{pretty_column(col)}: {format_value(val, unit)}"
            for col, val, unit in zip(columns, rows[0], units, strict=False)
        ]
        body = f"{title} — " + ", ".join(parts) + "."
    elif len(columns) == 2:
        pairs = [
            f"{format_value(row[0], units[0] if units[0] not in ('plain', 'count') else 'plain')}: "
            f"{format_value(row[1], units[1])}"
            for row in rows
        ]
        body = f"{title}: " + "; ".join(pairs) + "."
    else:
        lines = []
        for row in rows:
            cells = [format_value(val, unit) for val, unit in zip(row, units, strict=False)]
            lines.append("- " + " | ".join(cells))
        body = f"{title} ({len(rows)} kayıt):\n" + "\n".join(lines)

    if truncated:
        body += f" (İlk {max_rows} kayıt gösteriliyor.)"
    return mask_email(body + _assumption_block(assumptions))


def answer_for_refusal(reason: str | None) -> str:
    text = (reason or "").strip()
    return mask_email(text or DEFAULT_REFUSAL)


def answer_for_clarification(question: str | None) -> str:
    text = (question or "").strip() or DEFAULT_CLARIFY
    if not text.endswith("?"):
        text += "?"
    return mask_email(text)


def answer_for_error(error: str | None, kind: str = "sql") -> str:
    """kind: 'llm' = the model could not be reached or its reply was unreadable; 'sql' = a query failed."""
    detail = (error or "bilinmeyen hata").strip().rstrip(".")
    if kind == "llm":
        return mask_email(
            f"Soru yanıtlanamadı: dil modeline ulaşılamadı ya da yanıtı okunamadı ({detail}). "
            "Lütfen biraz sonra tekrar deneyin."
        )
    return mask_email(
        f"Soru SQL'e çevrildi ancak sorgu çalıştırılamadı ({detail}). Soruyu farklı bir ifadeyle "
        "sorabilirsiniz."
    )
