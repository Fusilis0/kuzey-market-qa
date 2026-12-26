"""Configuration: provider selection from the environment, limits and pricing.

No secret ever lives in this file. Keys are read from environment variables (or a git-ignored
``.env`` file in the current directory or the project root).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# USD per 1M tokens (input, output). Used only for the estimated cost metric.
PRICING: dict[str, tuple[float, float]] = {
    "deepseek/deepseek-v4.1-flash": (0.13, 0.59),
    "deepseek/deepseek-v4.1-flash-1214": (0.013, 0.21),
    "deepseek-v4.1-flash": (0.13, 0.59),
    "z-ai/glm-5.3:free": (0.0, 0.0),
    "google/gemma-4-31b-it:free": (0.0, 0.0),
    "nvidia/nemotron-3-ultra-550b-a55b:free": (0.0, 0.0),
}

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
EVREN_BASE_URL = "https://evren-llmapi.ssyz.org.tr/v1"

# Delivery default on OpenRouter. The free candidates below were never measured against the
# evaluation set (no OpenRouter key at build time; SETUP-02 is a human task), so the default is
# the model family that WAS measured (95%+ on the 41-question set, see EVALUATION.md).
# EVAL-02: run `python eval/run_eval.py --model <candidate>` for each free candidate; if one
# matches, change this constant to it and update README.
OPENROUTER_FREE_CANDIDATES: tuple[str, ...] = (
    "particle-ai/particle-1:free",  # EVAL-02: 7/7 correct when it answers, but 5/12 calls hit HTTP 429 without credit
    "z-ai/glm-5.3:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
)
OPENROUTER_DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
OPENROUTER_PAID_FALLBACK_MODEL = "deepseek/deepseek-v4.1-flash"
EVREN_DEFAULT_MODEL = "deepseek-v4.1-flash"

# Models offered in the web UI dropdown (chat models only; OCR / embedding / TTS are left out).
OPENROUTER_MODELS: tuple[tuple[str, str], ...] = (
    ("deepseek/deepseek-v4.1-flash", "deepseek/deepseek-v4.1-flash — teslim varsayılanı (ölçüldü)"),
    ("particle-ai/particle-1:free", "particle-ai/particle-1:free — ücretsiz (kredisiz anahtarda 429 riski)"),
    ("z-ai/glm-5.3:free", "z-ai/glm-5.3:free — ücretsiz"),
    ("google/gemma-4-31b-it:free", "google/gemma-4-31b-it:free — ücretsiz"),
)
EVREN_MODELS: tuple[tuple[str, str], ...] = (
    ("deepseek-v4.1-flash", "deepseek-v4.1-flash — en doğru (41/41), teslim varsayılanı"),
    ("qwen3.8-flash-next", "qwen3.8-flash-next — hızlı alternatif (25 soruda 24/25)"),
    ("gemma-4-26b-moe", "gemma-4-26b-moe — küçük/hızlı (25 soruda 22/25)"),
    ("auto", "auto — gateway yönlendirir (qwen3-vl-30b'ye düştü, 22/25)"),
)


class ConfigError(RuntimeError):
    """Raised when the environment cannot produce a usable configuration."""


@dataclass(frozen=True)
class Settings:
    provider: str
    base_url: str
    api_key: str = field(repr=False)
    model: str
    db_path: str | None = None

    # Guard / executor limits
    max_rows: int = 200
    query_timeout_s: float = 8.0
    max_repairs: int = 2
    request_timeout_s: float = 120.0
    temperature: float = 0.0
    max_tokens: int = 1500

    # Optional second LLM pass that phrases the answer (numbers are verified).
    llm_answer: bool = False

    def price(self, model: str | None = None) -> tuple[float, float] | None:
        key = model or self.model
        if key in PRICING:
            return PRICING[key]
        # "provider/model" written by the user for a known bare id
        bare = key.split("/")[-1]
        return PRICING.get(bare)


def _load_dotenv() -> None:
    """Load ``KEY=VALUE`` lines from a local ``.env`` without overriding real env vars.

    ``KUZEYQA_NO_DOTENV=1`` disables this (used by the test suite so a developer's local ``.env``
    never leaks into tests).
    """
    if os.environ.get("KUZEYQA_NO_DOTENV") == "1":
        return
    here = Path(__file__).resolve()
    candidates = [Path.cwd() / ".env", here.parents[2] / ".env"]
    for path in candidates:
        try:
            if not path.is_file():
                continue
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                if line.startswith("export "):
                    line = line[len("export ") :]
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and value and key not in os.environ:
                    os.environ[key] = value
        except OSError:
            continue


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _provider_settings(provider: str) -> tuple[str, str, str] | None:
    """(base_url, api_key, default_model) for one provider, or None when its key is missing."""
    if provider == "openrouter":
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            return None
        return os.environ.get("KUZEYQA_BASE_URL") or OPENROUTER_BASE_URL, key, OPENROUTER_DEFAULT_MODEL
    if provider == "evren":
        key = os.environ.get("EVREN_API_KEY")
        if not key:
            return None
        return os.environ.get("KUZEYQA_BASE_URL") or EVREN_BASE_URL, key, EVREN_DEFAULT_MODEL
    if provider == "custom":
        key, model, url = (
            os.environ.get("LLM_API_KEY"),
            os.environ.get("LLM_MODEL"),
            os.environ.get("LLM_BASE_URL"),
        )
        if not (key and model and url):
            return None
        return url, key, model
    return None


def load_settings(
    db_path: str | None = None, model: str | None = None, provider: str | None = None
) -> Settings:
    """Resolve the provider from the environment.

    Priority: OpenRouter -> EVREN gateway -> explicit ``LLM_API_KEY``/``LLM_MODEL``/``LLM_BASE_URL``.
    ``KUZEYQA_PROVIDER`` (or the ``provider`` argument: openrouter|evren|custom) forces one provider
    even when another provider's key is also exported; ``KUZEYQA_MODEL`` overrides the model, but a
    forced provider uses its own default model when ``KUZEYQA_MODEL`` is not set.
    """
    _load_dotenv()

    forced = (provider or os.environ.get("KUZEYQA_PROVIDER") or "").strip().lower() or None
    provider = ""
    base_url = ""
    api_key = ""
    default_model = ""

    if forced:
        if forced not in {"openrouter", "evren", "custom"}:
            raise ConfigError(
                f"Bilinmeyen sağlayıcı: '{forced}'. KUZEYQA_PROVIDER değeri openrouter, evren ya da custom olmalı."
            )
        resolved = _provider_settings(forced)
        if resolved is None:
            hint = {
                "openrouter": "OPENROUTER_API_KEY",
                "evren": "EVREN_API_KEY",
                "custom": "LLM_API_KEY + LLM_MODEL + LLM_BASE_URL",
            }[forced]
            raise ConfigError(f"'{forced}' sağlayıcısı istendi ama gerekli ortam değişkeni yok: {hint}.")
        provider = forced
        base_url, api_key, default_model = resolved
    else:
        for candidate in ("openrouter", "evren", "custom"):
            resolved = _provider_settings(candidate)
            if resolved is not None:
                provider = candidate
                base_url, api_key, default_model = resolved
                break
        else:
            raise ConfigError(
                "LLM sağlayıcısı yapılandırılmamış. Ortam değişkeni olarak OPENROUTER_API_KEY "
                "(teslim varsayılanı) ya da LLM_API_KEY + LLM_MODEL + LLM_BASE_URL ayarlayın. "
                "Ayrıntılar README.md > 'API anahtarı' bölümünde."
            )

    chosen_model = model or os.environ.get("KUZEYQA_MODEL") or default_model

    return Settings(
        provider=provider,
        base_url=base_url.rstrip("/"),
        api_key=api_key,
        model=chosen_model,
        db_path=db_path or os.environ.get("KUZEYQA_DB"),
        max_rows=_int_env("KUZEYQA_MAX_ROWS", 200),
        query_timeout_s=_float_env("KUZEYQA_QUERY_TIMEOUT_S", 8.0),
        max_repairs=_int_env("KUZEYQA_MAX_REPAIRS", 2),
        request_timeout_s=_float_env("KUZEYQA_REQUEST_TIMEOUT_S", 120.0),
        temperature=_float_env("KUZEYQA_TEMPERATURE", 0.0),
        max_tokens=_int_env("KUZEYQA_MAX_TOKENS", 1500),
        llm_answer=_flag("KUZEYQA_LLM_ANSWER", False),
    )
