from __future__ import annotations

from kuzeyqa.answer import (
    answer_for_clarification,
    answer_for_error,
    answer_for_refusal,
    answer_for_rows,
    column_unit,
    format_number,
    format_value,
    pretty_month,
)


def test_format_number_turkish() -> None:
    assert format_number(7658155.47) == "7.658.155,47"
    assert format_number(430492.71) == "430.492,71"
    assert format_number(0.5) == "0,50"
    assert format_number(150) == "150"
    assert format_number(1234) == "1.234"
    assert format_number(-1234.5) == "-1.234,50"


def test_pretty_month() -> None:
    assert pretty_month("2025-01") == "Ocak 2025"
    assert pretty_month("2025-03") == "Mart 2025"
    assert pretty_month("2025-12") == "Aralık 2025"
    assert pretty_month("2025-13") == "2025-13"
    assert pretty_month("abc") == "abc"


def test_column_unit() -> None:
    assert column_unit("ciro") == "money"
    assert column_unit("net_ciro") == "money"
    assert column_unit("iade_tutari") == "money"
    assert column_unit("iade_adedi") == "count"
    assert column_unit("siparis_sayisi") == "count"
    assert column_unit("yuzde") == "percent"
    assert column_unit("ay") == "plain"


def test_format_value() -> None:
    assert format_value(7658155.47, "money") == "7.658.155,47 TL"
    assert format_value(150, "count") == "150"
    assert format_value(24.9, "percent") == "%24,9"
    assert format_value("2025-03", "plain") == "Mart 2025"
    assert format_value(None, "plain") == "—"


def test_scalar_money_answer() -> None:
    text = answer_for_rows("2025 toplam cirosu", ["ciro"], [[7658155.47]])
    assert text == "2025 toplam cirosu: 7.658.155,47 TL."


def test_scalar_count_answer() -> None:
    text = answer_for_rows("Mart 2025 sipariş sayısı", ["siparis_sayisi"], [[199]])
    assert text == "Mart 2025 sipariş sayısı: 199."


def test_monthly_list_answer() -> None:
    text = answer_for_rows(
        "Aylık ciro dağılımı", ["ay", "ciro"], [["2025-01", 430492.71], ["2025-02", 418116.21]]
    )
    assert text.startswith("Aylık ciro dağılımı: ")
    assert "Ocak 2025: 430.492,71 TL" in text
    assert "Şubat 2025: 418.116,21 TL" in text


def test_multi_column_single_row_answer() -> None:
    text = answer_for_rows("Özet", ["ciro", "net_ciro"], [[100.0, 90.5]])
    assert "Ciro: 100,00 TL" in text
    assert "Net ciro: 90,50 TL" in text


def test_multicolumn_multirow_answer() -> None:
    text = answer_for_rows("En çok satanlar", ["urun_adi", "adet"], [])  # empty -> not found
    assert "kayıt bulunamadı" in text
    text = answer_for_rows("Ürünler", ["urun_adi", "kategori", "ciro"], [["A", "X", 10.0], ["B", "Y", 5.5]])
    assert "(2 kayıt)" in text
    assert "A | X | 10,00 TL" in text


def test_assumptions_are_appended() -> None:
    single = answer_for_rows("X", ["adet"], [[1]], assumptions=["Sipariş sayısına tüm durumlar dahildir."])
    assert single.endswith(" Varsayım: Sipariş sayısına tüm durumlar dahildir.")
    many = answer_for_rows("X", ["adet"], [[1]], assumptions=["bir şey", "başka şey"])
    assert "Varsayımlar: bir şey; başka şey." in many


def test_truncation_note() -> None:
    text = answer_for_rows("Liste", ["ad"], [["a"], ["b"]], truncated=True, max_rows=2)
    assert text.endswith("(İlk 2 kayıt gösteriliyor.)")


def test_email_is_masked_in_answers() -> None:
    text = answer_for_rows("Kişi", ["x"], [["ali@example.com"]])
    assert "ali@example.com" not in text
    assert "[gizli]" in text
    assert "x@y.com" not in answer_for_clarification("x@y.com adresini mi istiyorsunuz?")


def test_refusal_and_clarify_helpers() -> None:
    assert "okuma" in answer_for_refusal("Bu sistem yalnızca okuma yapabilir.")
    assert "okuma" in answer_for_refusal(None).lower()
    assert answer_for_clarification("Hangi ölçüte göre?").endswith("?")
    assert answer_for_clarification("Hangi ölçüte göre").endswith("?")
    assert answer_for_clarification(None).endswith("?")
    assert "çalıştırılamadı" in answer_for_error("syntax error")
