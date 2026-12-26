"""Web UI smoke tests: page is served, /api/ask returns the pipeline JSON."""

from __future__ import annotations

import http.server
import json
import threading
import urllib.request
from typing import Any

import pytest

from kuzeyqa import pipeline
from kuzeyqa.config import Settings
from kuzeyqa.llm import ChatResult
from kuzeyqa.pipeline import AnswerEngine
from kuzeyqa.web import make_handler


def _reply() -> ChatResult:
    content = json.dumps(
        {
            "status": "ok",
            "sql": "SELECT COUNT(*) AS urun_sayisi FROM products WHERE is_active = 1",
            "result_label": "Satıştaki ürün sayısı",
            "assumptions": [],
            "clarification_question": None,
            "refusal_reason": None,
        },
        ensure_ascii=False,
    )
    return ChatResult(
        content=content, prompt_tokens=10, completion_tokens=5, cost_usd=0.0, latency_ms=1, model="stub"
    )


@pytest.fixture()
def web_server(fresh_db, monkeypatch):
    monkeypatch.setattr(pipeline, "chat_completion", lambda settings, messages: _reply())
    settings = Settings(provider="test", base_url="http://x/v1", api_key="k", model="stub")
    engine = AnswerEngine(settings, fresh_db)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(engine, settings))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_index_page_is_served(web_server: str) -> None:
    with urllib.request.urlopen(web_server + "/", timeout=10) as resp:
        body = resp.read().decode("utf-8")
    assert resp.status == 200
    assert "Kuzey Market" in body
    assert "/api/ask" in body
    assert "#1c4286" in body  # accent colour (Sanzo Wada 126, Deep Lyons Blue)


def test_api_ask_returns_answer(web_server: str) -> None:
    req = urllib.request.Request(
        web_server + "/api/ask",
        data=json.dumps({"question": "Şu anda satışta kaç ürün var?"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
    assert data["status"] == "ok"
    assert data["rows"] == [[107]]
    assert "107" in data["answer"]


def test_api_rejects_empty_question(web_server: str) -> None:
    req = urllib.request.Request(
        web_server + "/api/ask",
        data=json.dumps({"question": "  "}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(req, timeout=10)
    assert excinfo.value.code == 400


def test_unknown_path_is_404(web_server: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(web_server + "/nope", timeout=10)
    assert excinfo.value.code == 404
