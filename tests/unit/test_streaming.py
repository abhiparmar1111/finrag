"""Unit tests for streaming through the model, cache and rate-limit layers (no network)."""

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from openai.types.chat import ChatCompletionMessageParam
from pydantic import SecretStr

from finrag.generation.cache import CachedModel, DiskCache, cache_key
from finrag.generation.llm import OpenAICompatible, usage_tokens
from finrag.generation.rate_limit import RateLimiter, ThrottledModel

MESSAGES: list[ChatCompletionMessageParam] = [{"role": "user", "content": "Revenue in FY2016?"}]


def chunk(text: str | None = None, usage: Any = None, x_groq: Any = None) -> SimpleNamespace:
    choices = [SimpleNamespace(delta=SimpleNamespace(content=text))] if text is not None else []
    return SimpleNamespace(
        choices=choices, usage=usage, model_extra={"x_groq": x_groq} if x_groq else {}
    )


class FakeClient:
    """Stands in for OpenAI(): chat.completions.create returns the given chunks."""

    def __init__(self, chunks: list[SimpleNamespace]) -> None:
        self.kwargs: dict[str, Any] = {}
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self._chunks = chunks

    def _create(self, **kwargs: Any) -> Iterator[SimpleNamespace]:
        self.kwargs = kwargs
        return iter(self._chunks)


def model_with(chunks: list[SimpleNamespace]) -> tuple[OpenAICompatible, FakeClient]:
    model = OpenAICompatible("http://unused", SecretStr("k"), "m", max_retries=0)
    fake = FakeClient(chunks)
    model.__dict__["_client"] = fake  # swap the real client for the fake
    return model, fake


def test_usage_tokens_reads_openai_and_groq_shapes() -> None:
    assert usage_tokens(chunk(usage=SimpleNamespace(total_tokens=42))) == 42
    assert usage_tokens(chunk(x_groq={"usage": {"total_tokens": 7}})) == 7
    assert usage_tokens(chunk("text")) is None


def test_stream_yields_pieces_and_records_tokens() -> None:
    model, fake = model_with(
        [
            chunk("Revenue was "),
            chunk("$85,320M [1]."),
            chunk(x_groq={"usage": {"total_tokens": 99}}),
        ]
    )

    assert list(model.stream(MESSAGES)) == ["Revenue was ", "$85,320M [1]."]
    assert model.last_tokens == 99
    assert fake.kwargs["stream"] is True
    assert fake.kwargs["stream_options"] == {"include_usage": True}


def test_empty_stream_raises() -> None:
    model, _ = model_with([chunk(""), chunk(usage=SimpleNamespace(total_tokens=5))])
    with pytest.raises(RuntimeError, match="empty reply"):
        list(model.stream(MESSAGES))


class FakeStreamer:
    """A streaming ChatModel with set pieces; can fail after some pieces."""

    name = "fake"

    def __init__(self, pieces: list[str], fail_after: int | None = None) -> None:
        self.pieces = pieces
        self.fail_after = fail_after
        self.calls = 0
        self.last_tokens: int | None = None

    @property
    def params(self) -> dict[str, object]:
        return {}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        return "".join(self.pieces)

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        self.calls += 1
        for i, piece in enumerate(self.pieces):
            if self.fail_after is not None and i == self.fail_after:
                raise ConnectionError("dropped")
            yield piece
        self.last_tokens = 1234


def test_cache_stores_a_complete_stream_and_replays_it_whole(tmp_path: Path) -> None:
    inner = FakeStreamer(["a", "b", "c"])
    model = CachedModel(inner, DiskCache(tmp_path))

    assert list(model.stream(MESSAGES)) == ["a", "b", "c"]
    assert model.last_hit is False
    assert list(model.stream(MESSAGES)) == ["abc"]
    assert model.last_hit is True
    assert inner.calls == 1
    assert model.complete(MESSAGES) == "abc"  # same key as complete()


def test_cache_never_stores_a_failed_or_abandoned_stream(tmp_path: Path) -> None:
    cache = DiskCache(tmp_path)
    key = cache_key("fake", MESSAGES, {})

    failing = CachedModel(FakeStreamer(["a", "b", "c"], fail_after=2), cache)
    with pytest.raises(ConnectionError):
        list(failing.stream(MESSAGES))
    assert cache.get(key) is None

    abandoned = CachedModel(FakeStreamer(["a", "b", "c"]), cache)
    pieces = abandoned.stream(MESSAGES)
    assert next(pieces) == "a"
    pieces.close()  # the client went away
    assert cache.get(key) is None


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def test_throttled_stream_waits_first_and_records_tokens_even_on_failure() -> None:
    clock = FakeClock()
    limiter = RateLimiter(rpm=1, tpm=10_000, clock=clock, sleep=clock.sleep)
    ok = ThrottledModel(FakeStreamer(["x"]), limiter, first_estimate=1000)

    assert list(ok.stream(MESSAGES)) == ["x"]
    assert limiter.events[-1][1] == 1234
    assert ok.estimate == 1234

    broken = ThrottledModel(FakeStreamer(["x", "y"], fail_after=1), limiter, first_estimate=500)
    with pytest.raises(ConnectionError):
        list(broken.stream(MESSAGES))
    assert clock.slept  # rpm=1: the second call had to wait for the window
    assert limiter.events[-1][1] == 500  # no token count reported: the estimate is recorded


def test_wait_time_is_returned_and_passed_through(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = RateLimiter(rpm=1, tpm=10_000, clock=clock, sleep=clock.sleep)
    assert limiter.wait(100) == 0.0
    limiter.record(100)
    assert limiter.wait(100) == pytest.approx(60.01)  # the first call has to leave the window
    limiter.record(100)  # this call now fills the window, so the next one waits too

    throttled = ThrottledModel(FakeStreamer(["x"]), limiter)
    model = CachedModel(throttled, DiskCache(tmp_path))
    list(model.stream(MESSAGES))
    assert model.last_wait_s == throttled.last_wait_s > 0
    list(model.stream(MESSAGES))  # cache hit: no wait
    assert model.last_wait_s == 0.0
