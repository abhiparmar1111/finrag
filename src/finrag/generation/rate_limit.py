"""Client-side rate limiting: wait before a call instead of hitting the provider's limits."""

import time
from collections import deque
from collections.abc import Callable, Iterator

from openai.types.chat import ChatCompletionMessageParam

from finrag.generation.llm import ChatModel


class RateLimiter:
    """Keep the last `window` seconds within a requests-per-minute and a tokens-per-minute limit."""

    def __init__(
        self,
        rpm: int,
        tpm: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        window: float = 60.0,
    ) -> None:
        if rpm < 1 or tpm < 1:
            raise ValueError(f"rpm and tpm must be positive, got {rpm} and {tpm}")
        self.rpm = rpm
        self.tpm = tpm
        self.clock = clock
        self.sleep = sleep
        self.window = window
        self.events: deque[tuple[float, int]] = deque()  # (time of call, tokens used)

    def _forget_old(self, now: float) -> None:
        while self.events and self.events[0][0] <= now - self.window:
            self.events.popleft()

    def wait(self, tokens: int) -> float:
        """Block until a call of about `tokens` tokens fits both limits; return seconds waited."""
        if tokens > self.tpm:
            raise ValueError(f"one call of {tokens} tokens exceeds the limit of {self.tpm}/min")
        start = self.clock()
        while True:
            now = self.clock()
            self._forget_old(now)
            used = sum(t for _, t in self.events)
            if len(self.events) < self.rpm and used + tokens <= self.tpm:
                return now - start
            # The earliest moment anything changes: the oldest call leaves the window.
            self.sleep(self.events[0][0] + self.window - now + 0.01)

    def record(self, tokens: int) -> None:
        """Note a finished call and the tokens it actually used."""
        self.events.append((self.clock(), tokens))


class ThrottledModel:
    """A ChatModel that waits for the RateLimiter before every call it passes on."""

    def __init__(self, inner: ChatModel, limiter: RateLimiter, first_estimate: int = 4000) -> None:
        self.inner = inner
        self.limiter = limiter
        self.name = inner.name
        self.estimate = first_estimate  # tokens per call; raised to the largest call seen
        self.last_wait_s = 0.0  # time the last call spent waiting for the limiter

    @property
    def params(self) -> dict[str, object]:
        return self.inner.params

    @property
    def last_tokens(self) -> int | None:
        """Tokens used by the last call, as reported by the wrapped model."""
        return getattr(self.inner, "last_tokens", None)

    def complete(self, messages: list[ChatCompletionMessageParam]) -> str:
        self.last_wait_s = self.limiter.wait(self.estimate)
        try:
            reply = self.inner.complete(messages)
        finally:
            used = getattr(self.inner, "last_tokens", None) or self.estimate
            self.limiter.record(used)
            self.estimate = max(self.estimate, used)
        return reply

    def stream(self, messages: list[ChatCompletionMessageParam]) -> Iterator[str]:
        """Wait before the call starts; record its tokens when it ends, however it ends."""
        inner_stream = getattr(self.inner, "stream", None)
        if inner_stream is None:
            raise TypeError(f"{type(self.inner).__name__} cannot stream")
        self.last_wait_s = self.limiter.wait(self.estimate)
        try:
            yield from inner_stream(messages)
        finally:
            used = getattr(self.inner, "last_tokens", None) or self.estimate
            self.limiter.record(used)
            self.estimate = max(self.estimate, used)
