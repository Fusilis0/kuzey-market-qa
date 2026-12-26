from __future__ import annotations

from kuzeyqa.retrieval import EXAMPLES, retrieve_examples
from kuzeyqa.schema import ALL_TABLES, select_tables


def test_select_tables_customer_only() -> None:
    assert select_tables("Kaç müşterimiz var?") == {"customers"}


def test_select_tables_product_question() -> None:
    tables = select_tables("Şu anda satışta kaç ürün var?")
    assert "products" in tables
    assert "categories" in tables
    assert "returns" not in tables


def test_select_tables_returns_question_pulls_join_chain() -> None:
    tables = select_tables("En çok iade edilen kategori hangisi?")
    assert {"returns", "order_items", "orders", "products", "categories"} <= tables


def test_select_tables_revenue_question() -> None:
    tables = select_tables("2025 yılının toplam cirosu ne kadar?")
    assert {"order_items", "orders", "products", "categories"} <= tables


def test_select_tables_unknown_falls_back_to_all() -> None:
    assert select_tables("Merhaba, nasılsın?") == set(ALL_TABLES)


def test_select_tables_never_returns_empty() -> None:
    for question in ("x", "***", "2025"):
        assert select_tables(question)


def test_retrieval_finds_revenue_example() -> None:
    picked = retrieve_examples("2025 yılında toplam ciro ne kadar?")
    assert picked
    assert "ciro" in picked[0][0].lower()
    assert "SUM(oi.quantity" in picked[0][1]


def test_retrieval_finds_city_example() -> None:
    picked = retrieve_examples("Hangi şehirde en çok müşterimiz var?")
    assert picked
    assert "şehir" in picked[0][0].lower()
    assert "tr_city" in picked[0][1]


def test_retrieval_is_silent_on_irrelevant_input() -> None:
    assert retrieve_examples("Merhaba, bugün hava nasıl?") == []


def test_retrieval_respects_k() -> None:
    assert len(retrieve_examples("2025 yılında toplam ciro ne kadar?", k=1)) <= 1
    assert len(EXAMPLES) >= 5
