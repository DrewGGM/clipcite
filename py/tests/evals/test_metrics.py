import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from clipcite.evals.metrics import (
    citation_time_correct,
    is_hit,
    mrr,
    ndcg_at_k,
    recall_at_k,
    slide_hit_at_k,
    tiou,
)

ranked = st.lists(st.lists(st.booleans(), max_size=12), min_size=1, max_size=20)


@pytest.mark.parametrize(("end", "hit"), [(2.9, False), (3.0, True), (3.1, True)])
def test_a_hit_needs_a_tiou_of_three_tenths(end: float, hit: bool) -> None:
    # (0, end) inside (0, 10): the tIoU is end / 10, so 0.29, 0.30 and 0.31.
    assert is_hit((0.0, end), [(0.0, 10.0)]) is hit


@pytest.mark.parametrize(
    ("span", "gold"),
    [((2.1, 5.1), (2.1, 12.1)), ((1.6, 4.6), (1.6, 11.6)), ((5.2, 8.2), (5.2, 15.2))],
)
def test_a_tiou_of_three_tenths_hits_despite_float_rounding(
    span: tuple[float, float], gold: tuple[float, float]
) -> None:
    assert tiou(span, gold) != 0.3
    assert is_hit(span, [gold])


@pytest.mark.parametrize(("short", "hit"), [(5e-11, True), (2e-9, False)])
def test_the_hit_limit_is_compared_at_nine_decimals(short: float, hit: bool) -> None:
    # (0, 3 - 10 * short) inside (0, 10): the tIoU misses 0.3 by `short`.
    assert is_hit((0.0, 3.0 - 10 * short), [(0.0, 10.0)]) is hit


@pytest.mark.parametrize(
    ("early", "late", "correct"),
    [(5e-11, 0, True), (2e-9, 0, False), (0, 5e-11, True), (0, 2e-9, False)],
)
def test_the_citation_limits_are_compared_at_nine_decimals(
    early: float, late: float, correct: bool
) -> None:
    # `early` seconds before the 10 s lead, or `late` seconds after the end of the span.
    start = 90.0 - early if early else 130.0 + late
    assert citation_time_correct(start, [(100.0, 130.0)]) is correct


@pytest.mark.parametrize(("end", "hit"), [(4.9, False), (5.0, True)])
def test_the_hit_threshold_can_be_raised(end: float, hit: bool) -> None:
    assert is_hit((0.0, end), [(0.0, 10.0)], threshold=0.5) is hit


def test_a_hit_on_any_gold_span_counts() -> None:
    assert is_hit((50.0, 60.0), [(0.0, 10.0), (50.0, 60.0)])
    assert not is_hit((20.0, 30.0), [(0.0, 10.0), (50.0, 60.0)])
    assert not is_hit((0.0, 10.0), [])


@pytest.mark.parametrize(("start", "correct"), [(89.9, False), (90.0, True), (90.1, True)])
def test_a_citation_may_start_up_to_ten_seconds_before_the_span(
    start: float, correct: bool
) -> None:
    # The gold span starts at 100 s: 10.1, 10.0 and 9.9 s before it.
    assert citation_time_correct(start, [(100.0, 130.0)]) is correct


@pytest.mark.parametrize(("start", "correct"), [(130.0, True), (130.1, False), (115.0, True)])
def test_a_citation_inside_the_span_up_to_its_end_is_correct(start: float, correct: bool) -> None:
    assert citation_time_correct(start, [(100.0, 130.0)]) is correct


def test_a_citation_exactly_ten_seconds_early_counts_despite_float_rounding() -> None:
    assert 130.8 - 10.0 != 120.8
    assert citation_time_correct(120.8, [(130.8, 150.8)])
    assert not citation_time_correct(120.79, [(130.8, 150.8)])


def test_the_citation_lead_can_change_and_any_span_counts() -> None:
    assert not citation_time_correct(95.0, [(100.0, 130.0)], lead_s=4.0)
    assert citation_time_correct(96.0, [(100.0, 130.0)], lead_s=4.0)
    assert citation_time_correct(205.0, [(0.0, 20.0), (200.0, 230.0)])
    assert not citation_time_correct(5.0, [])


@pytest.mark.parametrize("span", [(5.0, 5.0), (5.0, 4.0)])
def test_tiou_rejects_a_span_without_positive_length(span: tuple[float, float]) -> None:
    with pytest.raises(ValueError, match=r"^span \(5\.0, [45]\.0\) must have positive length$"):
        tiou(span, (0.0, 10.0))


def test_recall_at_k_is_the_share_of_questions_with_a_hit() -> None:
    assert recall_at_k([[False, True], [True], [False], []], 2) == 0.5


@given(ranked, st.integers(min_value=1, max_value=12))
def test_recall_at_k_never_decreases_with_k(hits: list[list[bool]], k: int) -> None:
    assert recall_at_k(hits, k) <= recall_at_k(hits, k + 1)


def test_recall_at_k_rejects_k_below_one() -> None:
    with pytest.raises(ValueError, match="k"):
        recall_at_k([[True]], 0)


def test_mrr_is_the_mean_inverse_rank_of_the_first_hit() -> None:
    assert mrr([[True], [False, True], [False, False, False, True], [False], []]) == pytest.approx(
        (1 + 1 / 2 + 1 / 4) / 5
    )


@given(st.integers(min_value=0, max_value=11))
def test_a_ranking_with_the_hit_first_scores_one(misses: int) -> None:
    ranking = [True] + [False] * misses
    assert mrr([ranking]) == 1.0
    assert ndcg_at_k([ranking]) == 1.0


@given(ranked)
def test_mrr_and_ndcg_stay_within_the_unit_interval(hits: list[list[bool]]) -> None:
    assert 0.0 <= mrr(hits) <= 1.0
    assert 0.0 <= ndcg_at_k(hits) <= 1.0 + 1e-12


def test_ndcg_discounts_a_hit_by_the_log_of_its_rank() -> None:
    # One hit at rank 3: DCG = 1 / log2(4); the ideal puts it first, so IDCG = 1.
    assert ndcg_at_k([[False, False, True]]) == pytest.approx(1 / math.log2(4))
    # Hits at ranks 1 and 3 against the ideal at ranks 1 and 2.
    expected = (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert ndcg_at_k([[True, False, True]]) == pytest.approx(expected)


def test_ndcg_of_a_list_without_hits_is_zero() -> None:
    assert ndcg_at_k([[False, False], []]) == 0.0


def test_ndcg_scores_the_first_k_against_the_ideal_of_the_whole_list() -> None:
    assert ndcg_at_k([[False, False, True]], k=2) == 0.0
    assert ndcg_at_k([[True, False, True]], k=1) == 1.0
    # Hits at ranks 2 and 3 with k = 2: DCG = 1 / log2(3); the ideal has both in the first two.
    expected = (1 / math.log2(3)) / (1 + 1 / math.log2(3))
    assert ndcg_at_k([[False, True, True]], k=2) == pytest.approx(expected)
    assert ndcg_at_k([[False, True], [True]], k=10) == pytest.approx((1 / math.log2(3) + 1) / 2)


def test_ndcg_looks_at_ten_results_by_default() -> None:
    assert ndcg_at_k([[False] * 10 + [True]]) == 0.0
    assert ndcg_at_k([[False] * 9 + [True]]) == pytest.approx(1 / math.log2(11))


@pytest.mark.parametrize("metric", [mrr, ndcg_at_k])
def test_ranking_metrics_reject_an_empty_question_list(metric: object) -> None:
    assert callable(metric)
    with pytest.raises(ValueError, match="question"):
        metric([])


def test_recall_at_k_rejects_an_empty_question_list() -> None:
    with pytest.raises(ValueError, match="^the metric needs at least one question$"):
        recall_at_k([], 1)


def test_ndcg_rejects_k_below_one() -> None:
    with pytest.raises(ValueError, match="k"):
        ndcg_at_k([[True]], k=0)


def test_slide_hit_counts_the_gold_slide_among_the_first_k() -> None:
    predicted: list[list[int | None]] = [[4, 2, 7], [None, 3], [1, 1, 5]]
    assert slide_hit_at_k(predicted, [2, 3, 6], k=1) == 0.0
    assert slide_hit_at_k(predicted, [2, 3, 6], k=2) == pytest.approx(2 / 3)
    assert slide_hit_at_k(predicted, [2, 3, 5], k=3) == 1.0


def test_slide_hit_leaves_out_questions_without_a_gold_slide() -> None:
    assert slide_hit_at_k([[None], [2]], [None, 2], k=1) == 1.0
    with pytest.raises(
        ValueError, match="^slide hit needs at least one question with a gold slide$"
    ):
        slide_hit_at_k([[None]], [None], k=1)


def test_slide_hit_needs_one_prediction_list_per_question_and_k_of_one() -> None:
    with pytest.raises(ValueError, match="zip"):
        slide_hit_at_k([[1]], [1, 2], k=1)
    with pytest.raises(ValueError, match="zip"):
        slide_hit_at_k([[1], [2]], [1], k=1)
    with pytest.raises(ValueError, match="k"):
        slide_hit_at_k([[1]], [1], k=0)


@given(
    st.tuples(st.floats(0, 1000), st.floats(0.01, 100)),
    st.tuples(st.floats(0, 1000), st.floats(0.01, 100)),
)
def test_tiou_is_symmetric_and_within_the_unit_interval(
    a: tuple[float, float], b: tuple[float, float]
) -> None:
    span_a, span_b = (a[0], a[0] + a[1]), (b[0], b[0] + b[1])
    assert tiou(span_a, span_b) == tiou(span_b, span_a)
    assert 0.0 <= tiou(span_a, span_b) <= 1.0
