import json
from itertools import pairwise
from pathlib import Path

import pytest

from clipcite.ingest.asr import Transcript, Word, normalize

FIXTURE = Path(__file__).parents[1] / "fixtures" / "asr" / "raw_segments.json"


@pytest.fixture(scope="module")
def recorded() -> tuple[Transcript, float]:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return normalize(raw["segments"], raw["duration_s"], "es"), raw["duration_s"]


def test_words_are_in_order(recorded: tuple[Transcript, float]) -> None:
    transcript, _ = recorded
    assert all(a.s <= b.s for a, b in pairwise(transcript.words))
    assert [w.w for w in transcript.words[4:7]] == ["Una", "pila", "apila"]


def test_no_negative_times_and_every_word_ends_after_it_starts(
    recorded: tuple[Transcript, float],
) -> None:
    transcript, _ = recorded
    assert all(0 <= w.s <= w.e for w in transcript.words)
    assert transcript.words[0] == Word("Hoy", 0.0, 0.4, 0.98)


def test_no_time_past_the_end_of_the_video(recorded: tuple[Transcript, float]) -> None:
    transcript, duration_s = recorded
    assert max(w.e for w in transcript.words) == duration_s
    assert all(segment.e <= duration_s for segment in transcript.segments)


def test_empty_words_and_segments_are_dropped(recorded: tuple[Transcript, float]) -> None:
    transcript, _ = recorded
    assert len(transcript.words) == 12
    assert [segment.text for segment in transcript.segments] == [
        "Hoy vemos la pila.",
        "Una pila apila elementos.",
        "Fin de la clase.",
    ]


def test_probabilities_stay_in_unit_interval(recorded: tuple[Transcript, float]) -> None:
    transcript, _ = recorded
    assert all(0 <= w.p <= 1 for w in transcript.words)
    assert transcript.words[2].p == 1.0


def test_word_that_ends_before_it_starts_gets_zero_length(
    recorded: tuple[Transcript, float],
) -> None:
    transcript, _ = recorded
    last_of_segment = next(w for w in transcript.words if w.w == "elementos.")
    assert last_of_segment.s == last_of_segment.e == 6.3
