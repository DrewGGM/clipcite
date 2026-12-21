"""Paired bootstrap confidence interval for the difference between two variants.

docs/evaluation-plan.md, section 3.2: a difference between two variants is reported with a 95 %
interval from 1,000 paired resamples with a fixed seed, so the table can mark which differences
are not significant. The interval of one variant alone is the one against `b = [0.0] * len(a)`.
"""

import random
import statistics
from collections.abc import Sequence

RESAMPLES = 1000
SEED = 7


def paired_bootstrap_ci(
    a: Sequence[float], b: Sequence[float], n: int = RESAMPLES, seed: int = SEED
) -> tuple[float, float, float]:
    """Mean of `a[i] - b[i]` and its 95 % percentile interval.

    `a` and `b` are per-question scores of two variants on the same questions, in the same
    order; each resample draws questions with replacement and keeps each pair together.
    """
    if not a or len(a) != len(b):
        raise ValueError("the two variants need scores for the same, non-empty question list")
    if n < 2:
        raise ValueError(f"the interval needs at least 2 resamples, not {n}")
    differences = [x - y for x, y in zip(a, b, strict=True)]
    draw = random.Random(seed)  # noqa: S311 -- a reproducible resample, not a secret
    means = [statistics.fmean(draw.choices(differences, k=len(differences))) for _ in range(n)]
    # Cut points every 2.5 %: the first is the 2.5th percentile and the last the 97.5th.
    cuts = statistics.quantiles(means, n=40, method="inclusive")
    return statistics.fmean(differences), cuts[0], cuts[-1]
