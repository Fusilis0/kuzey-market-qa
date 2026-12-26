from __future__ import annotations

import pytest

from kuzeyqa.config import (
    EVREN_BASE_URL,
    OPENROUTER_BASE_URL,
    OPENROUTER_DEFAULT_MODEL,
    ConfigError,
    Settings,
    load_settings,
)

ENV_KEYS = (
    "OPENROUTER_API_KEY",
    "EVREN_API_KEY",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_BASE_URL",
    "KUZEYQA_MODEL",
    "KUZEYQA_BASE_URL",
    "KUZEYQA_PROVIDER",
    "KUZEYQA_DB",
    "KUZEYQA_MAX_ROWS",
    "KUZEYQA_MAX_REPAIRS",
    "KUZEYQA_LLM_ANSWER",
)


@pytest.fixture()
def clean_env(monkeypatch):
    for name in ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_no_credentials_raises_config_error(clean_env) -> None:
    with pytest.raises(ConfigError) as excinfo:
        load_settings()
    assert "OPENROUTER_API_KEY" in str(excinfo.value)


def test_openrouter_is_the_delivery_default(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "dummy")
    clean_env.setenv("EVREN_API_KEY", "dummy-too")
    settings = load_settings()
    assert settings.provider == "openrouter"
    assert settings.base_url == OPENROUTER_BASE_URL
    assert settings.model == OPENROUTER_DEFAULT_MODEL
    assert settings.api_key == "dummy"


def test_evren_used_when_openrouter_absent(clean_env) -> None:
    clean_env.setenv("EVREN_API_KEY", "dummy")
    settings = load_settings()
    assert settings.provider == "evren"
    assert settings.base_url == EVREN_BASE_URL
    assert settings.model == "deepseek-v4.1-flash"


def test_generic_openai_compatible_endpoint(clean_env) -> None:
    clean_env.setenv("LLM_API_KEY", "dummy")
    clean_env.setenv("LLM_MODEL", "my-local-model")
    clean_env.setenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1/")
    settings = load_settings()
    assert settings.provider == "custom"
    assert settings.base_url == "http://127.0.0.1:11434/v1"
    assert settings.model == "my-local-model"


def test_model_override_beats_defaults(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "dummy")
    clean_env.setenv("KUZEYQA_MODEL", "deepseek/deepseek-v4.1-flash")
    assert load_settings().model == "deepseek/deepseek-v4.1-flash"
    assert load_settings(model="explicit/model").model == "explicit/model"


def test_base_url_override(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "dummy")
    clean_env.setenv("KUZEYQA_BASE_URL", "https://proxy.example/v1")
    assert load_settings().base_url == "https://proxy.example/v1"


def test_limits_can_be_overridden(clean_env) -> None:
    clean_env.setenv("EVREN_API_KEY", "dummy")
    clean_env.setenv("KUZEYQA_MAX_ROWS", "7")
    clean_env.setenv("KUZEYQA_MAX_REPAIRS", "1")
    settings = load_settings()
    assert settings.max_rows == 7
    assert settings.max_repairs == 1


def test_api_key_is_not_in_repr() -> None:
    settings = Settings(provider="x", base_url="http://x", api_key="super-secret-value", model="m")
    assert "super-secret-value" not in repr(settings)


def test_price_table() -> None:
    settings = Settings(
        provider="openrouter", base_url="http://x", api_key="k", model="deepseek/deepseek-v4.1-flash"
    )
    assert settings.price() == (0.13, 0.59)
    free = Settings(provider="openrouter", base_url="http://x", api_key="k", model="z-ai/glm-5.3:free")
    assert free.price() == (0.0, 0.0)
    unknown = Settings(provider="x", base_url="http://x", api_key="k", model="mystery/model")
    assert unknown.price() is None


def test_provider_can_be_forced_while_another_key_is_exported(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "sk-or-dummy")
    clean_env.setenv("EVREN_API_KEY", "evren-dummy")
    # default priority still picks OpenRouter
    assert load_settings().provider == "openrouter"
    # forced provider wins and uses its own default model, not the other one
    forced = load_settings(provider="evren")
    assert forced.provider == "evren"
    assert forced.base_url == EVREN_BASE_URL
    assert forced.model == "deepseek-v4.1-flash"
    assert forced.api_key == "evren-dummy"


def test_provider_env_variable_forces_the_provider(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "sk-or-dummy")
    clean_env.setenv("EVREN_API_KEY", "evren-dummy")
    clean_env.setenv("KUZEYQA_PROVIDER", "evren")
    settings = load_settings()
    assert settings.provider == "evren" and settings.api_key == "evren-dummy"


def test_forced_provider_without_its_key_is_a_clear_error(clean_env) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "sk-or-dummy")
    with pytest.raises(ConfigError) as excinfo:
        load_settings(provider="evren")
    assert "EVREN_API_KEY" in str(excinfo.value)
    with pytest.raises(ConfigError):
        load_settings(provider="bogus")


def test_forced_custom_provider(clean_env) -> None:
    clean_env.setenv("EVREN_API_KEY", "evren-dummy")
    clean_env.setenv("LLM_API_KEY", "k")
    clean_env.setenv("LLM_MODEL", "qwen3:8b")
    clean_env.setenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    settings = load_settings(provider="custom")
    assert settings.provider == "custom" and settings.model == "qwen3:8b"
