import random
import statistics

import pytest
from hypothesis import given
from hypothesis import strategies as st

from clipcite.evals.bootstrap import paired_bootstrap_ci

scores = st.lists(st.floats(0, 1), min_size=1, max_size=30)


def test_the_estimate_is_the_mean_paired_difference() -> None:
    estimate, low, high = paired_bootstrap_ci([1.0, 1.0, 0.0, 1.0], [0.0, 1.0, 0.0, 0.0])
    assert estimate == pytest.approx(0.5)
    assert low <= estimate <= high


def test_identical_variants_have_a_zero_width_interval() -> None:
    assert paired_bootstrap_ci([0.2, 0.9, 0.4], [0.2, 0.9, 0.4]) == (0.0, 0.0, 0.0)


def test_a_constant_difference_gives_that_difference_at_both_ends() -> None:
    estimate, low, high = paired_bootstrap_ci([0.5, 0.7, 0.9], [0.4, 0.6, 0.8])
    assert estimate == pytest.approx(0.1)
    assert low == pytest.approx(0.1)
    assert high == pytest.approx(0.1)


def test_the_same_seed_gives_the_same_interval_and_another_seed_may_not() -> None:
    a = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0]
    b = [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 1.0]
    assert paired_bootstrap_ci(a, b) == paired_bootstrap_ci(a, b, seed=7)
    intervals = {paired_bootstrap_ci(a, b, seed=s)[1:] for s in range(5)}
    assert len(intervals) > 1


def test_resampling_keeps_the_pairs_together() -> None:
    # Each pair differs by exactly 1, so any resample of pairs gives 1; resampling a and b
    # independently would not.
    a = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    b = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    assert paired_bootstrap_ci(a, b, n=200) == pytest.approx((1.0, 1.0, 1.0))


def test_the_interval_is_the_central_95_percent_of_the_resampled_differences() -> None:
    # Half the pairs differ by 1, half by 0: the interval must widen around 0.5 and stay
    # inside [0, 1].
    a = [1.0] * 10 + [0.0] * 10
    b = [0.0] * 20
    estimate, low, high = paired_bootstrap_ci(a, b, n=1000)
    assert estimate == pytest.approx(0.5)
    assert 0.2 < low < 0.5 < high < 0.8


def test_the_interval_ends_are_the_2_5_and_97_5_percentiles_of_the_resampled_means() -> None:
    a = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.5, 0.25]
    b = [0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.75]
    differences = [x - y for x, y in zip(a, b, strict=True)]
    draw = random.Random(7)  # noqa: S311 -- the documented resample, not a secret
    means = sorted(
        statistics.fmean(draw.choices(differences, k=len(differences))) for _ in range(1000)
    )

    def percentile(p: float) -> float:
        # Linear interpolation between closest ranks over the 1,000 sorted means.
        position = p * (len(means) - 1)
        low = int(position)
        return means[low] + (means[low + 1] - means[low]) * (position - low)

    _, low, high = paired_bootstrap_ci(a, b)
    assert low == pytest.approx(percentile(0.025))
    assert high == pytest.approx(percentile(0.975))


@given(scores, st.integers(min_value=0, max_value=50))
def test_the_interval_lies_between_the_smallest_and_largest_difference(
    a: list[float], seed: int
) -> None:
    b = [x / 2 for x in a]
    differences = [x - y for x, y in zip(a, b, strict=True)]
    _, low, high = paired_bootstrap_ci(a, b, n=100, seed=seed)
    assert min(differences) - 1e-12 <= low <= high <= max(differences) + 1e-12


@pytest.mark.parametrize(
    ("a", "b", "n"),
    [([], [], 1000), ([1.0], [1.0, 0.0], 1000), ([1.0], [0.0], 0)],
)
def test_bad_inputs_are_rejected(a: list[float], b: list[float], n: int) -> None:
    with pytest.raises(ValueError):
        paired_bootstrap_ci(a, b, n=n)
