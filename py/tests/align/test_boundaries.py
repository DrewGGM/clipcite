from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from clipcite.align.boundaries import detect_boundaries, intervals_from_boundaries

QUIET, CUT = 2, 30


def test_cut_held_three_seconds_is_a_boundary() -> None:
    distances = [QUIET] * 10 + [CUT] + [QUIET] * 2
    assert detect_boundaries(distances, fps=1.0) == [11.0]


def test_one_second_jump_and_back_is_not_a_boundary() -> None:
    distances = [QUIET] * 10 + [CUT, CUT] + [QUIET] * 10
    assert detect_boundaries(distances, fps=1.0) == []


def test_two_spike_burst_drops_the_boundary_even_if_the_screen_moves_on() -> None:
    # Distances alone cannot tell A -> B -> A from A -> B -> C with B shown 1 s: the cost the
    # docstring declares, measured by the boundary F1 of T-015.
    distances = [QUIET] * 5 + [CUT, CUT] + [QUIET] * 5
    assert detect_boundaries(distances, fps=1.0) == []


def test_cut_held_less_than_min_hold_at_the_end_is_not_a_boundary() -> None:
    distances = [QUIET] * 10 + [CUT]
    assert detect_boundaries(distances, fps=1.0) == []


def test_animation_steps_make_one_boundary_after_the_last_step() -> None:
    distances = [QUIET] * 5 + [CUT, CUT, CUT] + [QUIET] * 5
    assert detect_boundaries(distances, fps=1.0) == [8.0]


def test_spikes_further_apart_than_min_hold_are_separate_slides() -> None:
    distances = [QUIET] * 3 + [CUT] + [QUIET] * 3 + [CUT] + [QUIET] * 3
    assert detect_boundaries(distances, fps=1.0) == [4.0, 8.0]


def test_threshold_must_be_exceeded() -> None:
    assert detect_boundaries([QUIET, 12, QUIET, QUIET], fps=1.0, threshold=12) == []
    assert detect_boundaries([QUIET, 13, QUIET, QUIET], fps=1.0, threshold=12) == [2.0]


def test_times_follow_the_sampling_rate() -> None:
    distances = [QUIET] * 4 + [CUT] + [QUIET] * 8
    assert detect_boundaries(distances, fps=2.0) == [2.5]


def test_intervals_without_boundaries_cover_the_video() -> None:
    assert intervals_from_boundaries([], 30.0) == [(0.0, 30.0)]


def test_boundaries_on_the_edges_or_repeated_make_no_empty_interval() -> None:
    assert intervals_from_boundaries([0.0, 10.0, 10.0, 30.0, 31.0], 30.0) == [
        (0.0, 10.0),
        (10.0, 30.0),
    ]


@given(
    distances=st.lists(st.integers(min_value=0, max_value=64), max_size=200),
    fps=st.sampled_from([0.5, 1.0, 2.0]),
    threshold=st.integers(min_value=0, max_value=40),
    min_hold_s=st.floats(min_value=0.5, max_value=10.0),
    extra_s=st.floats(min_value=0.0, max_value=5.0),
)
def test_boundaries_and_intervals_partition_the_video(
    distances: list[int], fps: float, threshold: int, min_hold_s: float, extra_s: float
) -> None:
    # At least the sampled span, and never 0, so the video has an interval to cover.
    duration_s = len(distances) / fps + extra_s + 0.5
    boundaries = detect_boundaries(distances, fps, threshold, min_hold_s)

    assert all(a < b for a, b in pairwise(boundaries))
    assert all(0 <= b <= duration_s for b in boundaries)

    intervals = intervals_from_boundaries(boundaries, duration_s)
    assert intervals[0][0] == 0.0
    assert intervals[-1][1] == duration_s
    assert all(start < end for start, end in intervals)
    assert all(a[1] == b[0] for a, b in pairwise(intervals))
    assert [start for start, _ in intervals[1:]] == [b for b in boundaries if 0 < b < duration_s]
