"""Unit tests for the LLM response cache."""

from pathlib import Path

import pytest
from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.cache import CachedModel, DiskCache, cache_key

MESSAGES: list[ChatCompletionMessageParam] = [{"role": "user", "content": "hi"}]


class CountingModel:
    """Fake ChatModel that counts its calls and can be told to fail."""

    name = "fake-model"

    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    @property
    def params(self) -> dict[str, object]:
        return {"temperature": 0.0}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.calls += 1
        if self.fail:
            raise RuntimeError("provider down")
        return "reply"


def test_key_ignores_dict_order_but_not_content() -> None:
    a = cache_key("m", MESSAGES, {"temperature": 0.0, "max_tokens": 5})
    b = cache_key("m", MESSAGES, {"max_tokens": 5, "temperature": 0.0})

    assert a == b
    assert a != cache_key("other", MESSAGES, {"temperature": 0.0, "max_tokens": 5})
    assert a != cache_key("m", MESSAGES, {"temperature": 0.7, "max_tokens": 5})


def test_second_identical_call_is_served_from_disk(tmp_path: Path) -> None:
    inner = CountingModel()
    model = CachedModel(inner, DiskCache(tmp_path))

    assert model.complete(MESSAGES) == "reply"
    assert model.last_hit is False
    assert model.complete(MESSAGES) == "reply"
    assert model.last_hit is True
    assert inner.calls == 1


def test_cache_survives_a_new_instance(tmp_path: Path) -> None:
    CachedModel(CountingModel(), DiskCache(tmp_path)).complete(MESSAGES)
    inner = CountingModel()

    CachedModel(inner, DiskCache(tmp_path)).complete(MESSAGES)

    assert inner.calls == 0


def test_failures_are_not_cached(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError):
        CachedModel(CountingModel(fail=True), DiskCache(tmp_path)).complete(MESSAGES)

    assert not list(tmp_path.rglob("*.json*"))
