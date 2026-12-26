"""Web UI tests: page, /api/ask, and the key-source/connection panel (key kept in memory only)."""

from __future__ import annotations

import http.server
import json
import threading
import urllib.error
import urllib.request
from typing import Any

import pytest

from kuzeyqa import pipeline
from kuzeyqa.config import Settings
from kuzeyqa.llm import ChatResult
from kuzeyqa.pipeline import AnswerEngine
from kuzeyqa.web import Runtime, make_handler

SECRET = "sk-or-v1-test-key-value-1234567890"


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


def _start(fresh_db, monkeypatch, initial: Settings | None) -> tuple[str, Runtime]:
    monkeypatch.setattr(pipeline, "chat_completion", lambda settings, messages: _reply())
    if initial is None:
        initial = Settings(provider="none", base_url="", api_key="", model="")
    engine = AnswerEngine(initial, fresh_db)
    runtime = Runtime(initial)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(engine, runtime))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return f"http://127.0.0.1:{server.server_address[1]}", runtime


def _post(url: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=10) as resp:
        data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
    return data


@pytest.fixture()
def web_server(fresh_db, monkeypatch):
    """Server started WITH a configured (fake) key, like the CLI with an env key."""
    initial = Settings(
        provider="openrouter", base_url="https://openrouter.ai/api/v1", api_key=SECRET, model="m"
    )
    base, _runtime = _start(fresh_db, monkeypatch, initial)
    return base


@pytest.fixture()
def web_no_key(fresh_db, monkeypatch):
    """Server started WITHOUT any key: the page must lead the tester to the connection panel."""
    base, runtime = _start(fresh_db, monkeypatch, None)
    return base, runtime


def test_index_page_is_served(web_server: str) -> None:
    with urllib.request.urlopen(web_server + "/", timeout=10) as resp:
        body = resp.read().decode("utf-8")
    assert resp.status == 200
    assert "Kuzey Market" in body
    assert "/api/ask" in body
    assert "/api/config" in body
    assert "#1c4286" in body  # accent colour (Sanzo Wada 126, Deep Lyons Blue)
    assert "API anahtarı" in body


def test_api_ask_returns_answer(web_server: str) -> None:
    status, data = _post(web_server + "/api/ask", {"question": "Şu anda satışta kaç ürün var?"})
    assert status == 200
    assert data["status"] == "ok"
    assert data["rows"] == [[107]]
    assert "107" in data["answer"]


def test_api_rejects_empty_question(web_server: str) -> None:
    status, data = _post(web_server + "/api/ask", {"question": "  "})
    assert status == 400
    assert "error" in data


def test_unknown_path_is_404(web_server: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(web_server + "/nope", timeout=10)
    assert excinfo.value.code == 404


# --------------------------------------------------------------------------- connection panel


def test_status_without_key(web_no_key) -> None:
    base, _ = web_no_key
    status = _get_json(base + "/api/status")
    assert status["configured"] is False
    assert status["provider"] == "none"
    assert set(status["options"]) == {"openrouter", "evren", "custom"}
    assert "providers" in status and "openrouter" in status["providers"]


def test_ask_without_key_is_refused_with_hint(web_no_key) -> None:
    base, _ = web_no_key
    status, data = _post(base + "/api/ask", {"question": "Kaç ürün var?"})
    assert status == 400
    assert "API anahtarı" in data["error"]


def test_config_openrouter_enables_ask(web_no_key) -> None:
    base, _ = web_no_key
    status, data = _post(
        base + "/api/config",
        {"provider": "openrouter", "api_key": SECRET, "model": "", "base_url": ""},
    )
    assert status == 200 and data["ok"] is True
    st = _get_json(base + "/api/status")
    assert st["configured"] is True
    assert st["provider"] == "openrouter"
    assert st["model"] == "deepseek/deepseek-v4.1-flash"
    assert "source" in st and "web formu" in st["source"]
    assert SECRET not in json.dumps(st)  # the key is never echoed back
    status, data = _post(base + "/api/ask", {"question": "Şu anda satışta kaç ürün var?"})
    assert status == 200 and data["rows"] == [[107]]


def test_config_custom_endpoint(web_no_key) -> None:
    base, _ = web_no_key
    status, _ = _post(
        base + "/api/config",
        {"provider": "custom", "api_key": "k", "model": "qwen3:8b", "base_url": "http://127.0.0.1:11434/v1"},
    )
    assert status == 200
    st = _get_json(base + "/api/status")
    assert st["provider"] == "custom" and st["model"] == "qwen3:8b"


def test_config_custom_requires_model(web_no_key) -> None:
    base, _ = web_no_key
    status, data = _post(
        base + "/api/config",
        {"provider": "custom", "api_key": "k", "model": "", "base_url": "http://127.0.0.1:11434/v1"},
    )
    assert status == 400
    assert "model" in data["error"].lower()


def test_config_validation(web_no_key) -> None:
    base, _ = web_no_key
    assert _post(base + "/api/config", {"provider": "openrouter", "api_key": ""})[0] == 400
    assert _post(base + "/api/config", {"provider": "nope", "api_key": "k"})[0] == 400
    assert (
        _post(base + "/api/config", {"provider": "openrouter", "api_key": "k", "base_url": "ftp://x"})[0]
        == 400
    )
    assert (
        _post(
            base + "/api/config", {"provider": "openrouter", "api_key": "k", "base_url": "https://u:p@x/v1"}
        )[0]
        == 400
    )
    assert _post(base + "/api/config", {"provider": "openrouter", "api_key": "a b"})[0] == 400
    st = _get_json(base + "/api/status")
    assert st["configured"] is False  # nothing invalid was stored


def test_config_clear(web_no_key) -> None:
    base, _ = web_no_key
    _post(base + "/api/config", {"provider": "openrouter", "api_key": SECRET})
    assert _get_json(base + "/api/status")["configured"] is True
    status, _ = _post(base + "/api/config", {"clear": True})
    assert status == 200
    st = _get_json(base + "/api/status")
    assert st["configured"] is False and st["provider"] == "none"


def test_key_is_not_written_to_disk(web_no_key, tmp_path) -> None:
    base, _ = web_no_key
    _post(base + "/api/config", {"provider": "openrouter", "api_key": SECRET})
    for path in (tmp_path,):
        for file in path.rglob("*"):
            if file.is_file():
                assert SECRET not in file.read_text(errors="ignore")


def test_status_with_env_key_reports_source(web_server: str) -> None:
    st = _get_json(web_server + "/api/status")
    assert st["configured"] is True
    assert st["source"] == "ortam değişkeni"
    assert SECRET not in json.dumps(st)
