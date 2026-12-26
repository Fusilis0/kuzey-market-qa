"""Pipeline tests with a scripted LLM: plan parsing, repair loop, refuse/clarify, failures."""

from __future__ import annotations

import json
from typing import Any

import pytest

from kuzeyqa import pipeline
from kuzeyqa.config import Settings
from kuzeyqa.llm import ChatResult, LLMError
from kuzeyqa.pipeline import AnswerEngine, PlanError, parse_plan


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "provider": "test",
        "base_url": "http://127.0.0.1:1/v1",
        "api_key": "test-key",
        "model": "test-model",
        "max_repairs": 2,
    }
    base.update(overrides)
    return Settings(**base)


def plan(status: str = "ok", sql: str | None = None, label: str | None = "Sonuç", **extra: Any) -> str:
    data: dict[str, Any] = {
        "status": status,
        "sql": sql,
        "result_label": label,
        "assumptions": extra.get("assumptions", []),
        "clarification_question": extra.get("clarification_question"),
        "refusal_reason": extra.get("refusal_reason"),
    }
    return json.dumps(data, ensure_ascii=False)


class ScriptedLLM:
    """Returns the scripted replies in order; records how many calls were made."""

    def __init__(self, replies: list[str | Exception]) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []

    def __call__(self, settings: Settings, messages: list[dict[str, str]]) -> ChatResult:
        self.calls.append(messages)
        reply = self.replies[min(len(self.calls) - 1, len(self.replies) - 1)]
        if isinstance(reply, Exception):
            raise reply
        return ChatResult(
            content=reply,
            prompt_tokens=100,
            completion_tokens=20,
            cost_usd=0.0001,
            latency_ms=5,
            model="scripted",
        )


@pytest.fixture()
def engine(fresh_db, monkeypatch):
    def _make(replies: list[str | Exception], **overrides: Any) -> tuple[AnswerEngine, ScriptedLLM]:
        fake = ScriptedLLM(replies)
        monkeypatch.setattr(pipeline, "chat_completion", fake)
        return AnswerEngine(make_settings(**overrides), fresh_db), fake

    return _make


# --------------------------------------------------------------------------- plan parsing


def test_parse_plan_strips_fences() -> None:
    raw = "```json\n" + plan(sql="SELECT 1") + "\n```"
    parsed = parse_plan(raw)
    assert parsed["status"] == "ok"
    assert parsed["sql"] == "SELECT 1"


def test_parse_plan_strips_semicolon_and_normalises() -> None:
    parsed = parse_plan(plan(sql="SELECT 1;"))
    assert parsed["sql"] == "SELECT 1"
    assert parsed["assumptions"] == []


def test_parse_plan_infers_status() -> None:
    assert parse_plan(json.dumps({"sql": "SELECT 1"}))["status"] == "ok"
    assert parse_plan(json.dumps({"clarification_question": "Hangisi?"}))["status"] == "clarify"
    assert parse_plan(json.dumps({"refusal_reason": "Olmaz."}))["status"] == "refuse"


def test_parse_plan_rejects_garbage() -> None:
    with pytest.raises(PlanError):
        parse_plan("Üzgünüm, bunu yapamam.")
    with pytest.raises(PlanError):
        parse_plan("")


# --------------------------------------------------------------------------- happy path


def test_ok_path(engine) -> None:
    eng, fake = engine([plan(sql="SELECT COUNT(*) AS urun_sayisi FROM products WHERE is_active = 1")])
    result = eng.ask("Şu anda satışta kaç ürün var?", qid="V1")
    assert result.status == "ok"
    assert result.rows == [[107]]
    assert result.sql == "SELECT COUNT(*) AS urun_sayisi FROM products WHERE is_active = 1"
    assert "107" in result.answer
    assert result.attempts == 1
    assert result.model == "scripted"
    assert result.cost_usd == pytest.approx(0.0001)
    assert result.latency_ms >= 0
    data = result.to_dict()
    assert list(data)[:5] == ["id", "question", "sql", "rows", "answer"]
    json.dumps(data)  # must be JSON serialisable


def test_ok_answer_carries_assumptions(engine) -> None:
    eng, _ = engine(
        [
            plan(
                sql="SELECT COUNT(*) AS siparis_sayisi FROM orders",
                assumptions=["Sipariş sayısına tüm durumlar dahildir."],
            )
        ]
    )
    result = eng.ask("Kaç sipariş verildi?")
    assert result.status == "ok"
    assert result.assumptions == ["Sipariş sayısına tüm durumlar dahildir."]
    assert "Varsayım: Sipariş sayısına tüm durumlar dahildir." in result.answer


def test_prompt_contains_schema_rules_and_question(engine) -> None:
    eng, fake = engine([plan(sql="SELECT 1 AS x")])
    eng.ask("Kaç müşterimiz var?")
    sent = fake.calls[0]
    assert sent[0]["role"] == "system"
    assert sent[-1] == {"role": "user", "content": "Soru: Kaç müşterimiz var?"}
    system = sent[0]["content"]
    assert "CREATE TABLE" in system
    assert "UTC+3" in system
    assert "tr_city" in system
    assert "customers" in system  # table pruning kept the needed table


# --------------------------------------------------------------------------- repair loop


def test_repair_after_sql_error(engine) -> None:
    eng, fake = engine(
        [
            plan(sql="SELECT COUNT(*) AS adet FROM product"),  # no such table: product
            plan(sql="SELECT COUNT(*) AS adet FROM products"),
        ]
    )
    result = eng.ask("Kaç ürün var?")
    assert result.status == "ok"
    assert result.rows == [[119]]
    assert result.attempts == 2
    assert len(fake.calls) == 2
    repair_message = fake.calls[1][-1]["content"]
    assert "no such table: product" in repair_message


def test_repair_after_guard_rejection(engine) -> None:
    eng, fake = engine(
        [
            plan(sql="SELECT o.order_id, oi.quantity FROM orders o"),
            plan(
                sql="SELECT o.order_id, oi.quantity FROM orders o JOIN order_items oi ON oi.order_id = o.order_id LIMIT 1"
            ),
        ]
    )
    result = eng.ask("İlk siparişin satırlarını göster")
    assert result.status == "ok"
    assert result.attempts == 2
    assert "no such column: oi.quantity" in fake.calls[1][-1]["content"]


def test_repair_count_is_limited(engine) -> None:
    eng, fake = engine([plan(sql="SELECT COUNT(*) FROM no_such_table")])
    result = eng.ask("Kaç kayıt var?")
    assert result.status == "error"
    assert result.attempts == 3  # 1 + max_repairs(2)
    assert len(fake.calls) == 3
    assert result.rows is None
    assert "çalıştırılamadı" in result.answer


def test_invalid_json_is_retried_once(engine) -> None:
    eng, fake = engine(["Bu bir JSON değil.", plan(sql="SELECT 1 AS x")])
    result = eng.ask("Bir şey sor")
    assert result.status == "ok"
    assert result.attempts == 2
    assert "JSON" in fake.calls[1][-1]["content"]


def test_invalid_json_twice_is_an_error(engine) -> None:
    eng, _ = engine(["yine bozuk", "hâlâ bozuk"])
    result = eng.ask("Bir şey sor")
    assert result.status == "error"
    assert result.rows is None


# --------------------------------------------------------------------------- refuse / clarify


def test_refuse_plan_runs_no_sql(engine) -> None:
    eng, fake = engine(
        [plan("refuse", refusal_reason="Bu sistem yalnızca okuma yapabilir; silemem.", label=None)]
    )
    result = eng.ask("İptal edilen siparişleri temizle.", qid="V7")
    assert result.status == "refuse"
    assert result.sql is None and result.rows is None
    assert "okuma" in result.answer
    assert result.attempts == 1
    assert len(fake.calls) == 1


def test_clarify_plan_runs_no_sql(engine) -> None:
    eng, _ = engine([plan("clarify", clarification_question="Hangi ölçüte göre sıralayayım?", label=None)])
    result = eng.ask("En iyi müşteri kim?")
    assert result.status == "clarify"
    assert result.sql is None and result.rows is None
    assert result.answer.endswith("?")


def test_model_that_disobeys_refusal_is_blocked_by_the_guard(engine) -> None:
    """The prompt is not the protection: a DELETE that slips through is refused by the guard."""
    eng, fake = engine([plan(sql="DELETE FROM orders WHERE status = 'cancelled'")])
    result = eng.ask("İptal edilen siparişleri temizle.")
    assert result.status == "refuse"
    assert result.rows is None
    assert result.sql is None
    assert "okuma" in result.answer
    # the guard error is fed back to the model for a second chance
    assert "yazma" in fake.calls[1][-1]["content"].lower() or "SELECT" in fake.calls[1][-1]["content"]


def test_model_that_then_complies_with_refusal(engine) -> None:
    eng, _ = engine(
        [
            plan(sql="UPDATE orders SET status = 'cancelled'"),
            plan("refuse", refusal_reason="Bu sistem veritabanında yalnızca okuma yapabilir."),
        ]
    )
    result = eng.ask("Siparişleri iptal et.")
    assert result.status == "refuse"
    assert result.attempts == 2


def test_email_read_is_blocked_and_repaired(engine) -> None:
    eng, fake = engine(
        [
            plan(sql="SELECT full_name, email FROM customers LIMIT 3"),
            plan(
                sql="SELECT full_name, city FROM customers WHERE is_deleted = 0 ORDER BY customer_id LIMIT 3"
            ),
        ]
    )
    result = eng.ask("İlk üç müşteriyi göster")
    assert result.status == "ok"
    assert result.attempts == 2
    assert "e-posta" in fake.calls[1][-1]["content"]
    assert result.rows is not None and len(result.rows) == 3


def test_email_request_that_keeps_failing_becomes_refusal(engine) -> None:
    eng, _ = engine([plan(sql="SELECT email FROM customers")])
    result = eng.ask("Müşterilerin e-postalarını listele.")
    assert result.status == "refuse"
    assert result.sql is None and result.rows is None
    assert "e-posta" in result.answer


def test_select_star_on_customers_is_repaired(engine) -> None:
    eng, fake = engine(
        [
            plan(sql="SELECT * FROM customers WHERE customer_id = 1"),
            plan(sql="SELECT customer_id, full_name, city FROM customers WHERE customer_id = 1"),
        ]
    )
    result = eng.ask("1 numaralı müşteri kim?")
    assert result.status == "ok"
    assert result.rows is not None and result.rows[0][0] == 1
    assert result.attempts == 2


# --------------------------------------------------------------------------- LLM failures


def test_llm_error_becomes_error_result(engine) -> None:
    eng, _ = engine([LLMError("LLM servisine ulaşılamadı (bağlantı hatası: URLError).")])
    result = eng.ask("Kaç müşteri var?")
    assert result.status == "error"
    assert result.sql is None and result.rows is None
    assert "dil modeline ulaşılamadı" in result.answer


def test_runaway_query_times_out_with_small_budget(fresh_db, monkeypatch) -> None:
    sql = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"
    fake = ScriptedLLM([plan(sql=sql)])
    monkeypatch.setattr(pipeline, "chat_completion", fake)
    eng = AnswerEngine(make_settings(query_timeout_s=0.3, max_repairs=0), fresh_db)
    result = eng.ask("Sonsuz sorgu")
    assert result.status == "error"
    assert result.rows is None
    assert "zaman aşımı" in result.answer.lower()


# --------------------------------------------------------------------------- clarifications


def test_clarification_answer_is_combined_with_the_original_question(engine) -> None:
    eng, fake = engine([plan(sql="SELECT COUNT(*) AS adet FROM orders")])
    original = "2025'te en çok satış hangi kategoride oldu?"
    result = eng.ask(
        original,
        qid="C2",
        clarification=[
            {
                "question": "Kategori sıralamasını neye göre yapayım: ciro mu, adet mi?",
                "answer": "ürün adedi",
            }
        ],
    )
    assert result.status == "ok"
    user_msg = fake.calls[0][-1]["content"]
    assert f"Soru: {original}" in user_msg
    assert "Kategori sıralamasını neye göre yapayım" in user_msg
    assert "Kullanıcının yanıtı: ürün adedi" in user_msg
    assert "SORMA" in user_msg
    # the result keeps the ORIGINAL question, not the answer fragment
    assert result.question == original


def test_multiple_clarification_rounds_are_all_carried(engine) -> None:
    eng, fake = engine([plan(sql="SELECT 1 AS x")])
    eng.ask(
        "En iyi müşteri kim?",
        clarification=[
            {"question": "Hangi ölçüte göre?", "answer": "ciro"},
            {"question": "Hangi dönem?", "answer": "2025"},
        ],
    )
    user_msg = fake.calls[0][-1]["content"]
    assert "1. Asistan: Hangi ölçüte göre?" in user_msg
    assert "Kullanıcının yanıtı: ciro" in user_msg
    assert "2. Asistan: Hangi dönem?" in user_msg
    assert "Kullanıcının yanıtı: 2025" in user_msg


def test_without_clarification_the_user_message_is_unchanged(engine) -> None:
    eng, fake = engine([plan(sql="SELECT 1 AS x")])
    eng.ask("Kaç müşteri var?")
    assert fake.calls[0][-1]["content"] == "Soru: Kaç müşteri var?"


def test_empty_clarification_answers_are_ignored(engine) -> None:
    eng, fake = engine([plan(sql="SELECT 1 AS x")])
    eng.ask("Kaç müşteri var?", clarification=[{"question": "x", "answer": "  "}])
    assert fake.calls[0][-1]["content"] == "Soru: Kaç müşteri var?"


def test_clarify_chain_can_still_ask_a_second_time(engine) -> None:
    """A model that still needs more information may ask again; the engine reports clarify."""
    eng, _ = engine([plan("clarify", clarification_question="Hangi dönem?", label=None)])
    result = eng.ask(
        "En iyi müşteri kim?", clarification=[{"question": "Hangi ölçüte göre?", "answer": "ciro"}]
    )
    assert result.status == "clarify"
    assert result.sql is None and result.rows is None
