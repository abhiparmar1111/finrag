"""Integration test: one real call to the configured LLM provider (skipped by default)."""

import pytest

from finrag.generation.llm import OpenAICompatible
from finrag.settings import get_settings


@pytest.mark.integration
def test_provider_answers_a_trivial_prompt() -> None:
    settings = get_settings()
    model = OpenAICompatible(
        base_url=str(settings.llm_base_url),
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        max_retries=1,
    )

    reply = model.complete([{"role": "user", "content": "Reply with exactly the word: OK"}])

    assert "OK" in reply.upper()
