"""Demo limits with a fake clock: per-client window, daily budget, and 'off' means off."""

from datetime import UTC, datetime

import pytest

from finrag.api import limits as limits_module
from finrag.api.limits import DemoLimits

NOON = datetime(2026, 12, 30, 12, 0, tzinfo=UTC).timestamp()


class Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_off_by_default() -> None:
    limits = DemoLimits()
    assert all(limits.check("a", is_answer=True) is None for _ in range(1000))


def test_per_client_window_slides() -> None:
    clock = Clock(NOON)
    limits = DemoLimits(per_client_per_minute=2, clock=clock)
    assert limits.check("a", is_answer=False) is None
    clock.now += 10
    assert limits.check("a", is_answer=True) is None
    refusal = limits.check("a", is_answer=True)
    assert refusal and refusal.retry_after_s == 50  # the first request leaves the window then
    assert limits.check("b", is_answer=True) is None  # other visitors are not affected
    clock.now += 50
    assert limits.check("a", is_answer=True) is None


def test_refused_requests_do_not_count() -> None:
    clock = Clock(NOON)
    limits = DemoLimits(per_client_per_minute=1, clock=clock)
    assert limits.check("a", is_answer=False) is None
    for _ in range(5):
        clock.now += 10
        assert limits.check("a", is_answer=False) is not None
    clock.now += 11  # 61 s after the only recorded request
    assert limits.check("a", is_answer=False) is None


def test_daily_budget_counts_answers_only_and_resets_at_midnight_utc() -> None:
    clock = Clock(NOON)
    limits = DemoLimits(answers_per_day=2, clock=clock)
    assert limits.check("a", is_answer=True) is None
    assert limits.check("b", is_answer=False) is None  # a search is not an answer
    assert limits.check("b", is_answer=True) is None
    refusal = limits.check("c", is_answer=True)
    assert refusal and refusal.retry_after_s == 12 * 3600
    assert "midnight UTC" in refusal.message
    clock.now += 12 * 3600
    assert limits.check("c", is_answer=True) is None


def test_idle_clients_are_forgotten(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits_module, "MAX_TRACKED_CLIENTS", 3)
    clock = Clock(NOON)
    limits = DemoLimits(per_client_per_minute=5, clock=clock)
    for name in "abcd":
        limits.check(name, is_answer=False)
    clock.now += 61
    limits.check("e", is_answer=False)
    assert set(limits._recent) == {"e"}
