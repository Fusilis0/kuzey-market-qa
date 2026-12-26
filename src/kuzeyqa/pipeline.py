"""Question -> JSON plan -> guarded SQL -> (repair on error) -> Turkish answer."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from .answer import (
    answer_for_clarification,
    answer_for_error,
    answer_for_refusal,
    answer_for_rows,
)
from .config import Settings
from .guard import PII_MESSAGE, REFUSAL_MESSAGE, Database, clean_sql
from .llm import LLMError, chat_completion
from .prompt import build_plan_messages, normalize_clarifications
from .retrieval import retrieve_examples

_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*|\s*```$")


class PlanError(ValueError):
    """The model reply was not a usable JSON plan."""


@dataclass
class QAResult:
    id: str
    question: str
    sql: str | None
    rows: list[list[Any]] | None
    answer: str
    status: str = "ok"  # ok | clarify | refuse | error
    assumptions: list[str] = field(default_factory=list)
    latency_ms: int = 0
    cost_usd: float | None = None
    model: str | None = None
    attempts: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """The five mandatory fields first, then the measured extras."""
        data = asdict(self)
        data.pop("error", None)
        ordered = {
            "id": data["id"],
            "question": data["question"],
            "sql": data["sql"],
            "rows": data["rows"],
            "answer": data["answer"],
            "status": data["status"],
            "assumptions": data["assumptions"],
            "latency_ms": data["latency_ms"],
            "cost_usd": data["cost_usd"],
            "model": data["model"],
            "attempts": data["attempts"],
            "prompt_tokens": data["prompt_tokens"],
            "completion_tokens": data["completion_tokens"],
        }
        return ordered


def parse_plan(content: str) -> dict[str, Any]:
    """Parse the model reply into a normalised plan dictionary."""
    text = (content or "").strip()
    text = _FENCE_RE.sub("", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise PlanError("yanıt JSON nesnesi içermiyor")
    try:
        data = json.loads(text[start : end + 1])
    except ValueError as exc:
        raise PlanError(f"JSON çözümlenemedi: {str(exc)[:120]}") from None
    if not isinstance(data, dict):
        raise PlanError("JSON bir nesne değil")

    sql = data.get("sql")
    if isinstance(sql, str):
        sql = clean_sql(sql) or None
    else:
        sql = None

    status = str(data.get("status") or "").strip().lower()
    clarification = data.get("clarification_question")
    refusal = data.get("refusal_reason")
    if status not in {"ok", "clarify", "refuse"}:
        if sql:
            status = "ok"
        elif clarification:
            status = "clarify"
        elif refusal:
            status = "refuse"
        else:
            status = "error"

    assumptions_raw = data.get("assumptions") or []
    assumptions: list[str] = []
    if isinstance(assumptions_raw, str):
        assumptions = [assumptions_raw] if assumptions_raw.strip() else []
    elif isinstance(assumptions_raw, list):
        assumptions = [str(a).strip() for a in assumptions_raw if str(a).strip()]

    label = data.get("result_label")
    label = str(label).strip() if label else None

    return {
        "status": status,
        "sql": sql,
        "result_label": label,
        "assumptions": assumptions,
        "clarification_question": str(clarification).strip() if clarification else None,
        "refusal_reason": str(refusal).strip() if refusal else None,
    }


def _repair_prompt(error: str, error_kind: str | None) -> str:
    hint = ""
    if error_kind == "timeout":
        hint = (
            " İpucu: sorgu zaman aşımına uğradı; gereksiz JOIN veya kartezyen çarpım olmadan daha sade yaz, "
            "önce dar bir tarih/anahtar filtresi uygula."
        )
    elif error_kind == "blocked":
        hint = " İpucu: güvenlik katmanı bir sütun/fonksiyon erişimini engelledi; email sütununu okumadan, izinli fonksiyonlarla yaz."
    elif error_kind == "parse":
        hint = " İpucu: SQLite lehçesine uygun sözdizimi kullan (tek SELECT veya WITH ... SELECT)."
    return (
        f"Ürettiğin SQL çalıştırılamadı. Hata: {error}{hint}\n"
        "Aynı JSON biçiminde düzeltilmiş yanıtı ver. Yalnızca JSON döndür. Kurallar: tek bir SELECT veya "
        "WITH ... SELECT; yalnızca salt okuma; email sütununu okuma; sadece şemadaki tablo ve sütunlar; "
        "noktalı virgül ve yorum yok."
    )


class AnswerEngine:
    """Owns the read-only database wrapper and runs the three-step pipeline per question."""

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db

    # -- public API --------------------------------------------------------------------
    def ask(
        self,
        question: str,
        qid: str = "Q",
        clarification: dict[str, str] | list[dict[str, str]] | None = None,
    ) -> QAResult:
        """Answer one question.

        ``clarification`` carries the previous clarification exchange ({"question": <what the
        assistant asked>, "answer": <what the user replied>}, or a list of them). The original
        ``question`` is combined with those answers into one prompt so the model answers the
        original question instead of asking again.
        """
        started = time.monotonic()
        usage: dict[str, Any] = {"prompt": 0, "completion": 0, "cost": None, "model": None, "calls": 0}

        def finish(result: QAResult) -> QAResult:
            result.latency_ms = int((time.monotonic() - started) * 1000)
            result.prompt_tokens = usage["prompt"]
            result.completion_tokens = usage["completion"]
            result.cost_usd = usage["cost"]
            result.model = usage["model"]
            result.attempts = usage["calls"]
            return result

        try:
            return finish(self._ask(question, qid, usage, clarification))
        except LLMError as exc:
            return finish(
                QAResult(
                    id=qid,
                    question=question,
                    sql=None,
                    rows=None,
                    answer=answer_for_error(str(exc), kind="llm"),
                    status="error",
                    error=str(exc),
                    attempts=usage["calls"],
                )
            )
        except Exception as exc:  # noqa: BLE001 - a batch must never die on one question
            message = f"{type(exc).__name__}: {str(exc)[:200]}"
            return finish(
                QAResult(
                    id=qid,
                    question=question,
                    sql=None,
                    rows=None,
                    answer=answer_for_error("beklenmeyen bir hata oluştu"),
                    status="error",
                    error=message,
                )
            )

    # -- internals ---------------------------------------------------------------------
    def _call(self, messages: list[dict[str, str]], usage: dict[str, Any]) -> str:
        reply = chat_completion(self.settings, messages)
        usage["calls"] += 1
        usage["prompt"] += reply.prompt_tokens
        usage["completion"] += reply.completion_tokens
        usage["model"] = reply.model or self.settings.model
        if reply.cost_usd is not None:
            usage["cost"] = round((usage["cost"] or 0.0) + reply.cost_usd, 6)
        return reply.content

    def _plan(self, messages: list[dict[str, str]], usage: dict[str, Any]) -> tuple[dict[str, Any], str]:
        """One plan call; if the reply is not valid JSON, ask once more with a short correction."""
        raw = self._call(messages, usage)
        try:
            return parse_plan(raw), raw
        except PlanError:
            messages = messages + [
                {"role": "assistant", "content": raw[:2000]},
                {
                    "role": "user",
                    "content": "Yanıtın geçerli bir JSON nesnesi değildi. Yalnızca istenen şemada tek bir JSON nesnesi döndür.",
                },
            ]
            raw = self._call(messages, usage)
            return parse_plan(raw), raw

    def _ask(
        self,
        question: str,
        qid: str,
        usage: dict[str, Any],
        clarification: dict[str, str] | list[dict[str, str]] | None = None,
    ) -> QAResult:
        retr_query = question
        for pair in normalize_clarifications(clarification):
            retr_query = f"{retr_query} {pair['answer']}"
        examples = retrieve_examples(retr_query)
        messages = build_plan_messages(
            question, self.db, extra_examples=examples or None, clarification=clarification
        )

        try:
            plan, raw = self._plan(messages, usage)
        except PlanError as exc:
            return QAResult(
                id=qid,
                question=question,
                sql=None,
                rows=None,
                answer=answer_for_error(f"model yanıtı okunamadı: {exc}", kind="llm"),
                status="error",
                error=str(exc),
            )

        assumptions: list[str] = plan["assumptions"]

        def non_sql() -> QAResult | None:
            if plan["status"] == "refuse":
                return QAResult(
                    id=qid,
                    question=question,
                    sql=None,
                    rows=None,
                    answer=answer_for_refusal(plan["refusal_reason"]),
                    status="refuse",
                    assumptions=[],
                )
            if plan["status"] == "clarify":
                return QAResult(
                    id=qid,
                    question=question,
                    sql=None,
                    rows=None,
                    answer=answer_for_clarification(plan["clarification_question"]),
                    status="clarify",
                    assumptions=[],
                )
            return None

        early = non_sql()
        if early is not None:
            return early
        if not plan["sql"]:
            return QAResult(
                id=qid,
                question=question,
                sql=None,
                rows=None,
                answer=answer_for_clarification(plan["clarification_question"]),
                status="clarify",
                assumptions=[],
            )

        sql = plan["sql"]
        last_error: str | None = None
        last_kind: str | None = None
        max_attempts = 1 + max(0, self.settings.max_repairs)

        for attempt in range(1, max_attempts + 1):
            result = self.db.execute(sql)
            if result.ok:
                answer = answer_for_rows(
                    plan["result_label"],
                    result.columns,
                    result.rows,
                    assumptions=assumptions,
                    truncated=result.truncated,
                    max_rows=self.settings.max_rows,
                )
                return QAResult(
                    id=qid,
                    question=question,
                    sql=result.sql,
                    rows=result.rows,
                    answer=answer,
                    status="ok",
                    assumptions=assumptions,
                )

            last_error, last_kind = result.error or "bilinmeyen SQL hatası", result.error_kind
            # PII / write blocks that survive every repair become a clear refusal.
            if attempt >= max_attempts:
                if last_kind == "blocked" and PII_MESSAGE in last_error:
                    return QAResult(
                        id=qid,
                        question=question,
                        sql=None,
                        rows=None,
                        answer=PII_MESSAGE,
                        status="refuse",
                        assumptions=[],
                    )
                if last_kind in {"blocked", "write"}:
                    return QAResult(
                        id=qid,
                        question=question,
                        sql=None,
                        rows=None,
                        answer=REFUSAL_MESSAGE,
                        status="refuse",
                        assumptions=[],
                    )
                break

            messages = messages + [
                {"role": "assistant", "content": raw[:4000]},
                {"role": "user", "content": _repair_prompt(last_error, last_kind)},
            ]
            try:
                plan, raw = self._plan(messages, usage)
            except PlanError as exc:
                last_error = f"düzeltme yanıtı okunamadı: {exc}"
                break
            assumptions = plan["assumptions"] or assumptions
            early = non_sql()
            if early is not None:
                return early
            if not plan["sql"]:
                break
            sql = plan["sql"]

        return QAResult(
            id=qid,
            question=question,
            sql=sql or None,
            rows=None,
            answer=answer_for_error(last_error),
            status="error",
            assumptions=assumptions,
            error=last_error,
        )


def make_engine(db_path: str, settings: Settings) -> tuple[AnswerEngine, Database]:
    db = Database(db_path, settings)
    return AnswerEngine(settings, db), db
