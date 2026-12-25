"""Unit tests for finrag.settings."""

import pytest
from pydantic import ValidationError

from finrag.settings import Settings


def test_reads_prefixed_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINRAG_LLM_API_KEY", "test-key")
    monkeypatch.setenv("FINRAG_LLM_MODEL", "test-model")
    monkeypatch.setenv("FINRAG_LLM_BASE_URL", "https://example.com/v1")

    settings = Settings(_env_file=None)

    assert settings.llm_api_key.get_secret_value() == "test-key"
    assert settings.llm_model == "test-model"
    assert str(settings.llm_base_url) == "https://example.com/v1"


def test_api_key_hidden_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINRAG_LLM_API_KEY", "super-secret-value")
    monkeypatch.setenv("FINRAG_LLM_MODEL", "test-model")
    monkeypatch.setenv("FINRAG_LLM_BASE_URL", "https://example.com/v1")

    settings = Settings(_env_file=None)

    assert "super-secret-value" not in repr(settings)


def test_missing_api_key_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FINRAG_LLM_API_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
