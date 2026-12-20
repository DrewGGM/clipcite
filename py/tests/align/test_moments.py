from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from clipcite.align.moments import Moment, build_moments, fixed_windows
from clipcite.ingest.asr import Segment, Word


@st.composite
def speech(draw: st.DrawFn) -> tuple[list[Word], list[Segment], float]:
    """Words sorted as `normalize` leaves them, with gaps, sentence ends and segment ends; some
    are instant, some overlap or sit inside the one before. Returns the video duration."""
    words: list[Word] = []
    segments: list[Segment] = []
    t = draw(st.floats(min_value=0, max_value=5))
    segment_start = t
    for _ in range(draw(st.integers(min_value=0, max_value=300))):
        t = max(0.0, t + draw(st.sampled_from([-1.0, -0.1, 0.0, 0.1, 0.3, 2.0, 20.0])))
        length = draw(st.sampled_from([0.0, 0.05, 0.4, 1.5]))
        sentence_end = draw(st.booleans()) and draw(st.booleans())
        words.append(Word("fin." if sentence_end else "palabra", t, t + length, 0.9))
        t += length
        if draw(st.integers(min_value=0, max_value=9)) == 0:
            segments.append(Segment(segment_start, t, "frase"))
            segment_start = t
    words.sort(key=lambda word: (word.s, word.e))
    end = max((word.e for word in words), default=t)
    return words, segments, end + draw(st.floats(min_value=0.1, max_value=30))


@st.composite
def slides(draw: st.DrawFn, duration_s: float) -> list[tuple[float, float]]:
    cuts = sorted(set(draw(st.lists(st.floats(min_value=0.0, max_value=duration_s), max_size=12))))
    edges = [0.0, *[c for c in cuts if 0 < c < duration_s], duration_s]
    return list(pairwise(edges))


def _check_partition(moments: list[Moment], words: list[Word]) -> None:
    # A single moment may have no duration when no word has any left after clipping.
    assert all(m.t_start_s <= m.t_end_s for m in moments)
    assert len(moments) == 1 or all(m.t_start_s < m.t_end_s for m in moments)
    assert all(a.t_end_s <= b.t_start_s for a, b in pairwise(moments))
    assert " ".join(m.text for m in moments).split() == [w.w for w in words]


@given(data=st.data(), spoken=speech())
def test_moments_partition_the_words_and_respect_slides(
    data: st.DataObject, spoken: tuple[list[Word], list[Segment], float]
) -> None:
    words, segments, duration_s = spoken
    intervals = data.draw(slides(duration_s))
    moments = build_moments(words, segments, intervals)

    _check_partition(moments, words)
    assert all(m.t_end_s - m.t_start_s <= 90.0 for m in moments)
    for m in moments:
        assert m.slide_idx is not None
        start, end = intervals[m.slide_idx]
        crosses = m.t_start_s < start or m.t_end_s > end
        # Only a moment merged for being short may cross, and it keeps its best-covered slide.
        if crosses:
            coverage = [min(m.t_end_s, e) - max(m.t_start_s, s) for s, e in intervals]
            assert coverage[m.slide_idx] == max(coverage)


@given(spoken=speech())
def test_without_slides_moments_are_cut_by_duration_only(
    spoken: tuple[list[Word], list[Segment], float],
) -> None:
    words, segments, _ = spoken
    moments = build_moments(words, segments, [])
    _check_partition(moments, words)
    assert all(m.slide_idx is None for m in moments)
    assert all(m.t_end_s - m.t_start_s <= 90.0 for m in moments)


def _sentence(start: float, end: float, n: int, last: str = "punto.") -> list[Word]:
    step = (end - start) / n
    return [
        Word(last if k == n - 1 else "dato", start + k * step, start + (k + 1) * step, 0.9)
        for k in range(n)
    ]


def test_long_slide_is_cut_at_the_sentence_ends_nearest_sixty_seconds() -> None:
    words = _sentence(0.0, 58.0, 40) + _sentence(58.5, 121.0, 40) + _sentence(121.5, 199.0, 50)
    segments = [Segment(0.0, 58.0, "a"), Segment(58.5, 121.0, "b"), Segment(121.5, 199.0, "c")]

    moments = build_moments(words, segments, [(0.0, 200.0)])

    assert [(m.t_start_s, m.t_end_s) for m in moments] == [
        (0.0, 58.0),
        (58.5, 121.0),
        (121.5, 199.0),
    ]
    assert {m.slide_idx for m in moments} == {0}


def test_silence_makes_no_empty_moment() -> None:
    words = _sentence(0.0, 30.0, 20) + _sentence(400.0, 430.0, 20)
    moments = build_moments(words, [], [(0.0, 200.0), (200.0, 600.0)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx) for m in moments] == [
        (0.0, 30.0, 0),
        (400.0, 430.0, 1),
    ]


def test_short_moment_merges_into_its_neighbour_on_the_same_slide() -> None:
    words = _sentence(0.0, 58.0, 40) + _sentence(58.0, 66.0, 6)
    moments = build_moments(words, [], [(0.0, 70.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 66.0)]


def test_short_moment_alone_on_its_slide_keeps_the_better_covered_slide() -> None:
    words = _sentence(0.0, 40.0, 30) + _sentence(40.0, 45.0, 4)
    moments = build_moments(words, [], [(0.0, 40.0), (40.0, 46.0)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx) for m in moments] == [(0.0, 45.0, 0)]


def test_no_words_no_moments() -> None:
    assert build_moments([], [], [(0.0, 10.0)]) == []
    assert fixed_windows([]) == []


def test_fixed_windows_cut_every_window_and_skip_silent_ones() -> None:
    words = _sentence(0.0, 50.0, 10) + _sentence(130.0, 170.0, 10)
    moments = fixed_windows(words, window_s=60.0)
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 50.0), (130.0, 170.0)]
    assert all(m.slide_idx is None for m in moments)


@given(spoken=speech(), window_s=st.sampled_from([30.0, 60.0]))
def test_fixed_windows_partition_the_words(
    spoken: tuple[list[Word], list[Segment], float], window_s: float
) -> None:
    words, _, _ = spoken
    moments = fixed_windows(words, window_s)
    _check_partition(moments, words)
    # Words start inside one window and last at most 1.5 s in the generator.
    assert all(m.t_end_s - m.t_start_s <= window_s + 1.5 for m in moments)


@given(data=st.data(), spoken=speech())
def test_without_merging_no_moment_crosses_a_slide_boundary(
    data: st.DataObject, spoken: tuple[list[Word], list[Segment], float]
) -> None:
    words, segments, duration_s = spoken
    intervals = data.draw(slides(duration_s))
    for m in build_moments(words, segments, intervals, min_s=0.0):
        assert m.slide_idx is not None
        start, end = intervals[m.slide_idx]
        # Durations are checked by _check_partition; a lone instant moment has none.
        assert start <= m.t_start_s <= m.t_end_s <= end


def test_words_that_overlap_across_a_cut_make_moments_that_do_not() -> None:
    # The model may end a word after the next one starts; a moment ends where the next begins.
    words = _sentence(0.0, 60.5, 40) + _sentence(60.2, 100.0, 30)
    moments = build_moments(words, [], [(0.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 60.2), (60.2, 100.0)]


def test_short_moment_prefers_its_slide_over_a_shorter_neighbour_on_another() -> None:
    # 60-68 s is short; the next slide's 95-100 s is shorter and both merges fit in 90 s.
    words = _sentence(0.0, 60.0, 40) + _sentence(60.0, 68.0, 6) + _sentence(95.0, 100.0, 4)
    moments = build_moments(words, [], [(0.0, 95.0), (95.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx) for m in moments] == [
        (0.0, 68.0, 0),
        (95.0, 100.0, 1),
    ]


def test_segment_ends_close_phrases_without_punctuation() -> None:
    words = _sentence(0.0, 58.0, 40, last="dato") + _sentence(58.5, 121.0, 40, last="dato")
    segments = [Segment(0.0, 58.0, "a"), Segment(58.5, 121.0, "b")]
    moments = build_moments(words, segments, [(0.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 58.0), (58.5, 121.0)]


def test_the_phrase_end_nearest_sixty_seconds_wins_over_earlier_and_later_ones() -> None:
    words = (
        _sentence(0.0, 30.0, 20)
        + _sentence(30.0, 58.0, 20)
        + _sentence(58.5, 85.0, 20)
        + _sentence(85.0, 121.0, 20)
        + _sentence(121.5, 199.0, 50)
    )
    moments = build_moments(words, [], [(0.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [
        (0.0, 58.0),
        (58.5, 121.0),
        (121.5, 199.0),
    ]


def test_the_nearest_phrase_end_may_come_after_sixty_seconds() -> None:
    words = _sentence(0.0, 45.0, 30) + _sentence(45.0, 63.0, 12) + _sentence(63.0, 100.0, 30)
    moments = build_moments(words, [], [(0.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 63.0), (63.0, 100.0)]


def test_without_phrase_ends_a_moment_ends_at_the_last_word_that_fits() -> None:
    words = [Word("dato", float(k), k + 1.0, 0.9) for k in range(120)]
    moments = build_moments(words, [], [(0.0, 200.0)])
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 90.0), (90.0, 120.0)]


def test_a_word_nested_across_a_slide_boundary_makes_no_backwards_moment() -> None:
    words = [Word("A", 9.5, 10.9, 0.9), Word("B", 9.6, 9.8, 0.9)]
    moments = build_moments(words, [], [(0.0, 10.0), (10.0, 20.0)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx, m.text) for m in moments] == [
        (10.0, 10.9, 1, "A B")
    ]


def test_an_instant_word_joins_the_moment_before_it() -> None:
    # normalize leaves a word that overruns the video as an instant at its end.
    words = [Word("a.", 400.0, 460.0, 0.9), Word("b", 546.8, 546.8, 0.9)]
    moments = build_moments(words, [], [(0.0, 542.0), (542.0, 546.8)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx, m.text) for m in moments] == [
        (400.0, 460.0, 0, "a. b")
    ]
    assert [m.text for m in fixed_windows(words)] == ["a. b"]


def test_a_word_longer_than_max_s_is_cut_to_it() -> None:
    moments = build_moments([Word("a", 0.0, 2.0, 0.9)], [], [(0.0, 100.0)], max_s=1.0)
    assert [(m.t_start_s, m.t_end_s) for m in moments] == [(0.0, 1.0)]


def test_an_instant_first_word_joins_the_moment_after_it() -> None:
    words = [Word("a.", 5.0, 5.0, 0.9), Word("b.", 70.0, 80.0, 0.9)]
    moments = build_moments(words, [], [(0.0, 10.0), (10.0, 100.0)])
    assert [(m.t_start_s, m.t_end_s, m.slide_idx, m.text) for m in moments] == [
        (70.0, 80.0, 1, "a. b.")
    ]


def test_a_word_outside_every_slide_makes_no_backwards_moment() -> None:
    # The screen may end before the audio once T-012 joins both clocks.
    moments = build_moments([Word("a", 50.0, 51.0, 0.9)], [], [(0.0, 10.0)])
    assert [(m.t_start_s, m.t_end_s, m.text) for m in moments] == [(50.0, 50.0, "a")]
