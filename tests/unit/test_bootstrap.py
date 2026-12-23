import pytest

from finrag.evaluation.bootstrap import paired_bootstrap


def test_identical_setups_give_zero_interval() -> None:
    result = paired_bootstrap([1.0, 0.0, 1.0], [1.0, 0.0, 1.0])
    assert (result.diff, result.low, result.high, result.wins, result.losses) == (0, 0, 0, 0, 0)


def test_constant_difference_has_no_spread() -> None:
    result = paired_bootstrap([1.0] * 10, [0.0] * 10)
    assert result.low == result.high == result.diff == 1.0


def test_interval_contains_mean_and_is_reproducible() -> None:
    a, b = [1.0, 1.0, 0.0, 1.0, 0.0, 1.0], [0.0, 1.0, 0.0, 0.0, 1.0, 0.0]
    first, second = paired_bootstrap(a, b), paired_bootstrap(a, b)
    assert first.low <= first.diff <= first.high
    assert first == second
    assert (first.wins, first.losses) == (3, 1)


def test_unequal_lengths_rejected() -> None:
    with pytest.raises(ValueError):
        paired_bootstrap([1.0], [1.0, 0.0])
