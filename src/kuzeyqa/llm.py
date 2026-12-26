"""Minimal OpenAI-compatible chat client (stdlib only).

One code path serves OpenRouter, the EVREN gateway and any other compatible endpoint
(Ollama, vLLM, LM Studio, ...). The API key never appears in an exception message or a log.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .config import Settings


class LLMError(RuntimeError):
    """The LLM call failed; the message is safe to show to the user."""


@dataclass
class ChatResult:
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float | None = None
    latency_ms: int = 0
    model: str = ""


def estimate_cost(settings: Settings, model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    price = settings.price(model)
    if price is None:
        return None
    return round((prompt_tokens * price[0] + completion_tokens * price[1]) / 1_000_000, 6)


_SECRET_RE = re.compile(
    r"(Bearer\s+)[A-Za-z0-9._~+/=-]+|\b(?:sk|oc_sk|or)-[A-Za-z0-9_-]{6,}|[A-Za-z0-9_-]{24,}\.[A-Za-z0-9_-]{6,}"
)


def redact(text: str) -> str:
    """Never let a provider error body echo a credential back to the user."""
    return _SECRET_RE.sub("[gizli]", text)


def _extract_error(body: str) -> str:
    try:
        data: Any = json.loads(body)
        err = data.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])[:300]
        if isinstance(err, str):
            return err[:300]
    except (ValueError, AttributeError):
        pass
    return body[:300] or "(boş yanıt)"


def _post(settings: Settings, payload: dict[str, Any], timeout: float) -> tuple[int, str, dict[str, str]]:
    url = f"{settings.base_url.rstrip('/')}/chat/completions"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.api_key}",
        "User-Agent": "kuzeyqa/0.1",
    }
    if settings.provider == "openrouter":
        headers["X-Title"] = "KuzeyMarketQA"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed http(s) URL
            body = resp.read().decode("utf-8", errors="replace")
            return int(resp.status), body, dict(resp.headers.items())
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - the body is best-effort context only
            pass
        return int(exc.code), body, dict(exc.headers.items()) if exc.headers else {}


def chat_completion(
    settings: Settings,
    messages: list[dict[str, str]],
    *,
    json_mode: bool = True,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_retries: int = 2,
) -> ChatResult:
    """POST /chat/completions with JSON mode, retries on transient failures and a cost estimate."""
    payload: dict[str, Any] = {
        "model": settings.model,
        "messages": messages,
        "temperature": settings.temperature if temperature is None else temperature,
        "max_tokens": max_tokens or settings.max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    started = time.monotonic()
    last_error = "bilinmeyen hata"
    attempt = 0
    while attempt <= max_retries:
        attempt += 1
        try:
            status, body, headers = _post(settings, payload, settings.request_timeout_s)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            last_error = f"bağlantı hatası: {type(exc).__name__}"
            if attempt <= max_retries:
                time.sleep(1.5 * attempt)
                continue
            raise LLMError(f"LLM servisine ulaşılamadı ({last_error}).") from None

        if status == 200:
            try:
                data = json.loads(body)
                choice = data["choices"][0]["message"]
                content = choice.get("content") or ""
                if isinstance(content, list):  # some providers return content parts
                    content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
                usage = data.get("usage") or {}
                prompt_tokens = int(usage.get("prompt_tokens") or 0)
                completion_tokens = int(usage.get("completion_tokens") or 0)
                cost = usage.get("cost")
                if cost is None:
                    cost = estimate_cost(settings, settings.model, prompt_tokens, completion_tokens)
                return ChatResult(
                    content=str(content),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=float(cost) if cost is not None else None,
                    latency_ms=int((time.monotonic() - started) * 1000),
                    model=str(data.get("model") or settings.model),
                )
            except (ValueError, KeyError, IndexError, TypeError):
                raise LLMError("LLM yanıtı beklenen JSON biçiminde değil.") from None

        message = _extract_error(body)

        if status == 400 and "response_format" in payload and "response_format" in message.lower():
            # Provider does not support JSON mode: retry once without it.
            payload.pop("response_format", None)
            attempt -= 1
            continue
        if status in (401, 403):
            raise LLMError(
                f"LLM API anahtarı reddedildi (HTTP {status}). Anahtarı ve sağlayıcı ayarını kontrol edin."
            )
        if status == 404:
            raise LLMError(
                f"Model bulunamadı (HTTP 404): {settings.model}. KUZEYQA_MODEL değerini kontrol edin."
            )
        if status == 402:
            raise LLMError("LLM hesabında yeterli kredi yok (HTTP 402).")
        if status == 429 or status >= 500:
            last_error = f"HTTP {status}: {message}"
            if attempt <= max_retries:
                wait = 2.0 * attempt
                retry_after = headers.get("Retry-After") or headers.get("retry-after")
                if retry_after:
                    try:
                        wait = max(0.5, min(float(retry_after), 20.0))
                    except ValueError:
                        pass
                time.sleep(wait)
                continue
            if status == 429:
                raise LLMError("LLM sağlayıcısı istek limiti (HTTP 429) aşıldı.")
            raise LLMError(f"LLM sağlayıcısı geçici olarak yanıt veremedi ({last_error}).")
        raise LLMError(f"LLM isteği reddedildi (HTTP {status}): {message}")

    raise LLMError(f"LLM isteği başarısız: {last_error}")
