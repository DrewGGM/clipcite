import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from clipcite.evals.alignment import _paired_errors, boundary_f1, word_time_drift
from clipcite.evals.cli import main


@dataclass(frozen=True)
class _Word:
    w: str
    s: float
    e: float


@pytest.mark.parametrize(
    ("pred", "gold", "expected"),
    [
        ([10.0, 20.0, 30.0], [10.5, 21.9, 40.0], (2 / 3, 2 / 3, 2 / 3)),
        # The tolerance is inclusive.
        ([12.0], [10.0], (1.0, 1.0, 1.0)),
        ([12.1], [10.0], (0.0, 0.0, 0.0)),
        # One to one: a second prediction near the same boundary is a false positive.
        ([10.0, 10.5], [10.0], (0.5, 1.0, 2 / 3)),
        # Pairing each gold boundary with its nearest prediction would find one match only.
        ([10.0, 12.0], [11.9, 13.9], (1.0, 1.0, 1.0)),
        # Order of the input does not matter.
        ([30.0, 10.0], [10.0, 30.0], (1.0, 1.0, 1.0)),
        ([], [], (1.0, 1.0, 1.0)),
        ([], [10.0], (1.0, 0.0, 0.0)),
        ([10.0], [], (0.0, 1.0, 0.0)),
    ],
)
def test_boundary_f1_matches_one_to_one_within_the_tolerance(
    pred: list[float], gold: list[float], expected: tuple[float, float, float]
) -> None:
    assert boundary_f1(pred, gold) == pytest.approx(expected)


def test_boundary_f1_takes_the_tolerance_as_an_argument() -> None:
    assert boundary_f1([13.0], [10.0], tol_s=3.0) == pytest.approx((1.0, 1.0, 1.0))
    with pytest.raises(ValueError, match="tolerance"):
        boundary_f1([1.0], [1.0], tol_s=-1.0)


_times = st.lists(st.floats(min_value=0.0, max_value=7200.0), max_size=30)


@given(_times, _times)
def test_boundary_f1_is_symmetric_and_bounded(pred: list[float], gold: list[float]) -> None:
    precision, recall, f1 = boundary_f1(pred, gold)
    swapped = boundary_f1(gold, pred)
    assert (precision, recall) == pytest.approx((swapped[1], swapped[0]))
    assert 0.0 <= f1 <= 1.0
    assert boundary_f1(pred, pred)[2] == 1.0


def test_word_time_drift_pairs_each_gold_word_with_a_word_of_the_same_text() -> None:
    pred = [_Word("Hola,", 1.0, 1.4), _Word("energía", 5.2, 5.8), _Word("Energía.", 60.0, 60.5)]
    # Case and punctuation are ignored; the second "energía" is the one nearest to 59.0.
    median, p95 = word_time_drift(pred, [("hola", 1.25), ("energía", 5.0), ("energía", 59.0)])
    assert median == pytest.approx(0.25)
    assert p95 == pytest.approx(0.25 + (1.0 - 0.25) * 0.9)


def test_two_labels_never_share_a_transcript_word() -> None:
    pred = [_Word("pérdidas", 10.0, 10.5), _Word("pérdidas", 40.0, 40.5)]
    # Both labels are nearest to 10.0; one to one, the later one takes the word at 40.0.
    median, p95 = word_time_drift(pred, [("pérdidas", 9.8), ("pérdidas", 10.3)])
    assert (median, p95) == pytest.approx((14.95, 28.225))


def test_paired_errors_skips_the_transcript_words_no_label_needs() -> None:
    # The nearest of three candidates is the middle one.
    assert _paired_errors([5.0], [1.0, 5.5, 9.0]) == pytest.approx([0.5])


_points = st.lists(st.floats(min_value=0.0, max_value=100.0), min_size=1, max_size=4)


@given(_points, _points)
def test_paired_errors_is_the_least_total_error_pairing(
    labels: list[float], extra: list[float]
) -> None:
    starts = sorted(labels[:1] + extra)
    labels = sorted(labels[: len(starts)])
    best = min(
        sum(abs(a - b) for a, b in zip(labels, chosen, strict=True))
        for chosen in itertools.permutations(starts, len(labels))
    )
    assert sum(_paired_errors(labels, starts)) == pytest.approx(best)


def test_word_time_drift_percentile_is_the_inclusive_95th() -> None:
    pred = [_Word(f"w{n}", float(n), float(n) + 0.5) for n in range(20)]
    gold = [(f"w{n}", 2.0 * n) for n in range(20)]
    median, p95 = word_time_drift(pred, gold)
    assert median == pytest.approx(9.5)
    assert p95 == pytest.approx(18.05)


def test_word_time_drift_of_one_word_is_its_error() -> None:
    assert word_time_drift([_Word("sol", 3.0, 3.2)], [("sol", 2.5)]) == pytest.approx((0.5, 0.5))


@pytest.mark.parametrize(
    ("gold", "message"),
    [([], "no gold words"), ([("luna", 1.0)], "luna"), ([("sol", 1.0), ("sol", 4.0)], "fewer")],
)
def test_word_time_drift_refuses_what_it_cannot_measure(
    gold: list[tuple[str, float]], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        word_time_drift([_Word("sol", 3.0, 3.2)], gold)


def _bundle(data: Path, corpus: str, video: str, starts: list[float], words: list[Any]) -> None:
    folder = data / corpus / video
    folder.mkdir(parents=True)
    slides = [{"idx": n, "intervals": [[start, start + 1.0]]} for n, start in enumerate(starts)]
    (folder / "slides.json").write_text(json.dumps(slides), encoding="utf-8")
    (folder / "transcript.json").write_text(json.dumps({"words": words}), encoding="utf-8")


def _gold(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _label(video: str, split: str, boundaries: list[float]) -> dict[str, Any]:
    return {"corpus": "c1", "video": video, "split": split, "boundaries_s": boundaries}


def test_alignment_command_reports_boundaries_and_word_drift(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    words = [
        {"w": "sol", "s": 4.0, "e": 4.3, "p": 1.0},
        {"w": "luna", "s": 9.0, "e": 9.4, "p": 1.0},
    ]
    # The first interval starts the video and is no boundary.
    _bundle(tmp_path / "data", "c1", "v1", [0.0, 20.0, 40.0], words)
    _bundle(tmp_path / "data", "c1", "v2", [0.0, 15.0], [])
    _bundle(tmp_path / "data", "c1", "v3", [0.0, 30.0], [])
    _gold(tmp_path / "b" / "v1.json", _label("v1", "test", [21.0, 50.0]))
    _gold(tmp_path / "b" / "v2.json", _label("v2", "test", [15.0]))
    _gold(tmp_path / "b" / "v3.json", _label("v3", "dev", [10.0]))
    times = {
        "corpus": "c1",
        "video": "v1",
        "words": [{"w": "sol", "t": 3.8}, {"w": "luna", "t": 9.4}],
    }
    _gold(tmp_path / "w.json", times)
    code = main(
        [
            "alignment",
            "--boundaries",
            str(tmp_path / "b"),
            "--word-times",
            str(tmp_path / "w.json"),
            "--data",
            str(tmp_path / "data"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "boundaries c1/v1 (test): precision 0.500, recall 0.500, f1 0.500" in out
    assert "boundaries c1/v2 (test): precision 1.000, recall 1.000, f1 1.000" in out
    assert "boundaries c1/v3 (dev): precision 0.000, recall 0.000, f1 0.000" in out
    # Pooled over the test lectures: 2 matches, 3 predicted, 3 labelled; v3 adds 1 and 1.
    assert "boundaries test: precision 0.667, recall 0.667, f1 0.667" in out
    assert "boundaries all: precision 0.500, recall 0.500, f1 0.500" in out
    assert "word times c1/v1: 2 words, median 0.300 s, p95 0.390 s" in out


@pytest.mark.parametrize(
    ("gold", "message"),
    [
        ({**_label("v9", "test", [1.0])}, "<video>.json"),
        ({"corpus": "c1", "video": "v1", "split": "test"}, "boundaries_s"),
        ({**_label("v1", "test", []), "boundaries_s": ["x"]}, "boundaries_s"),
        ({**_label("v1", "test", [1.0]), "split": "train"}, "split"),
        ({**_label("v1", "test", [1.0]), "video": "../v1"}, "must match"),
        ([1.0], "JSON object"),
        ({**_label("v1", "dev", [1.0])}, "no boundary label of the test split"),
        ("not json", "cannot read"),
    ],
)
def test_alignment_command_rejects_unusable_labels(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], gold: object, message: str
) -> None:
    _bundle(tmp_path / "data", "c1", "v1", [0.0, 20.0], [])
    path = tmp_path / "b" / "v1.json"
    if gold == "not json":
        path.parent.mkdir(parents=True)
        path.write_text("{", encoding="utf-8")
    else:
        _gold(path, gold)
    _gold(tmp_path / "w.json", {"corpus": "c1", "video": "v1", "words": []})
    args = ["alignment", "--boundaries", str(tmp_path / "b"), "--word-times"]
    code = main([*args, str(tmp_path / "w.json"), "--data", str(tmp_path / "data")])
    assert code == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"w.json": {"corpus": "c1", "video": "v1", "words": [{"w": "sol"}]}}, "words must be"),
        ({"w.json": {"corpus": "c1", "video": "v1", "words": []}}, "no gold words"),
        ({"slides": [{"idx": 0}]}, "malformed intervals"),
        (
            {"transcript": {"words": [{"w": "sol", "s": "4", "e": 5.0, "p": 1.0}]}},
            "malformed words",
        ),
        ({"transcript": {"words": [{"w": "sol"}]}}, "malformed words"),
        ({"no labels": True}, "no boundary labels"),
    ],
)
def test_alignment_command_rejects_unusable_data(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], files: dict[str, Any], message: str
) -> None:
    words = [{"w": "sol", "s": 4.0, "e": 4.3, "p": 1.0}]
    _bundle(tmp_path / "data", "c1", "v1", [0.0, 20.0], words)
    folder = tmp_path / "data" / "c1" / "v1"
    if "slides" in files:
        (folder / "slides.json").write_text(json.dumps(files["slides"]), encoding="utf-8")
    if "transcript" in files:
        (folder / "transcript.json").write_text(json.dumps(files["transcript"]), encoding="utf-8")
    (tmp_path / "b").mkdir()
    if "no labels" not in files:
        _gold(tmp_path / "b" / "v1.json", _label("v1", "test", [20.0]))
    word_times = files.get(
        "w.json", {"corpus": "c1", "video": "v1", "words": [{"w": "sol", "t": 4}]}
    )
    _gold(tmp_path / "w.json", word_times)
    args = ["alignment", "--boundaries", str(tmp_path / "b"), "--word-times"]
    code = main([*args, str(tmp_path / "w.json"), "--data", str(tmp_path / "data")])
    assert code == 2
    assert message in capsys.readouterr().err
