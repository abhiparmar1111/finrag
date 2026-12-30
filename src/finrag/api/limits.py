"""Limits for the public demo: a per-client rate and a daily answer budget.

Both live in memory, which fits the deployment: one instance (`--max-instances 1`), so one
counter. A restart resets them; the hard ceilings are still the instance cap and the LLM
provider's own daily quota. Locally both limits are off (0) and none of this runs.
"""

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

WINDOW_S = 60.0
MAX_TRACKED_CLIENTS = 10_000


@dataclass(frozen=True)
class Refusal:
    message: str
    retry_after_s: float


@dataclass
class DemoLimits:
    """`per_client_per_minute` covers every costly route; `answers_per_day` only answers.

    0 turns a limit off. `clock` returns Unix seconds; tests pass a fake one.
    """

    per_client_per_minute: int = 0
    answers_per_day: int = 0
    clock: Callable[[], float] = time.time
    _recent: dict[str, deque[float]] = field(default_factory=dict, init=False, repr=False)
    _day: str = field(default="", init=False, repr=False)
    _answers: int = field(default=0, init=False, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def check(self, client: str, is_answer: bool) -> Refusal | None:
        """Record the request and return None, or refuse it without recording it."""
        now = self.clock()
        with self._lock:  # sync routes run in a thread pool, so requests can overlap
            refusal = self._check_client(client, now) or (
                self._check_day(now) if is_answer else None
            )
            if refusal is None:
                self._recent.setdefault(client, deque()).append(now)
                if is_answer:
                    self._answers += 1
            return refusal

    def _check_client(self, client: str, now: float) -> Refusal | None:
        if not self.per_client_per_minute:
            return None
        if len(self._recent) > MAX_TRACKED_CLIENTS:
            self._forget_idle(now)
        times = self._recent.get(client)
        if times is None:
            return None
        while times and times[0] <= now - WINDOW_S:
            times.popleft()
        if len(times) < self.per_client_per_minute:
            return None
        return Refusal(
            f"This demo allows {self.per_client_per_minute} requests a minute per visitor.",
            retry_after_s=times[0] + WINDOW_S - now,
        )

    def _check_day(self, now: float) -> Refusal | None:
        if not self.answers_per_day:
            return None
        moment = datetime.fromtimestamp(now, UTC)
        today = moment.date().isoformat()
        if today != self._day:
            self._day, self._answers = today, 0
        if self._answers < self.answers_per_day:
            return None
        midnight = datetime.combine(moment.date() + timedelta(days=1), datetime.min.time(), UTC)
        return Refusal(
            f"The demo's {self.answers_per_day} answers for today are used up; "
            "it resets at midnight UTC. The README shows how to run it yourself.",
            retry_after_s=(midnight - moment).total_seconds(),
        )

    def _forget_idle(self, now: float) -> None:
        idle = [c for c, t in self._recent.items() if not t or t[-1] <= now - WINDOW_S]
        for client in idle:
            del self._recent[client]
