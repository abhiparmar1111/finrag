"""Unit tests for the client-side rate limiter (fake clock, no real waiting)."""

import pytest
from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.rate_limit import RateLimiter, ThrottledModel


class FakeClock:
    """A clock that only moves when the code under test sleeps."""

    def __init__(self) -> None:
        self.now = 0.0
        self.slept: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def limiter(rpm: int, tpm: int, clock: FakeClock) -> RateLimiter:
    return RateLimiter(rpm, tpm, clock=clock.time, sleep=clock.sleep)


def test_calls_within_limits_do_not_wait() -> None:
    clock = FakeClock()
    rl = limiter(rpm=3, tpm=10_000, clock=clock)
    for _ in range(3):
        rl.wait(1000)
        rl.record(1000)

    assert clock.slept == []


def test_request_limit_waits_until_the_oldest_call_leaves_the_window() -> None:
    clock = FakeClock()
    rl = limiter(rpm=2, tpm=10_000, clock=clock)
    for _ in range(2):
        rl.wait(100)
        rl.record(100)

    rl.wait(100)

    assert clock.now == pytest.approx(60.01)


def test_token_limit_waits_even_with_requests_to_spare() -> None:
    clock = FakeClock()
    rl = limiter(rpm=10, tpm=8000, clock=clock)
    rl.wait(5000)
    rl.record(5000)

    rl.wait(5000)  # 5000 + 5000 > 8000

    assert clock.now == pytest.approx(60.01)


def test_a_call_larger_than_the_token_limit_is_rejected() -> None:
    with pytest.raises(ValueError):
        limiter(rpm=10, tpm=1000, clock=FakeClock()).wait(2000)


class Reporting:
    """Fake ChatModel that reports a token count like OpenAICompatible does."""

    name = "fake"

    def __init__(self, tokens: int) -> None:
        self.last_tokens: int | None = None
        self.tokens = tokens

    @property
    def params(self) -> dict[str, object]:
        return {}

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.last_tokens = self.tokens
        return "ok"


def test_throttled_model_records_real_tokens_and_raises_its_estimate() -> None:
    clock = FakeClock()
    rl = limiter(rpm=10, tpm=20_000, clock=clock)
    model = ThrottledModel(Reporting(tokens=6000), rl, first_estimate=4000)

    model.complete([{"role": "user", "content": "q"}])

    assert [t for _, t in rl.events] == [6000]
    assert model.estimate == 6000
    assert model.last_tokens == 6000
