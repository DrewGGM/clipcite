import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from clipcite.evals.cli import main
from clipcite.evals.golden import (
    GoldenError,
    GoldenItem,
    check_items,
    check_splits,
    freeze_splits,
    load_golden,
)

REPO = Path(__file__).resolve().parents[3]
DURATIONS = {("public", "tema-a"): 600.0, ("public", "tema-b"): 900.0}


def question(**overrides: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": "pub-0001",
        "corpus": "public",
        "split": "dev",
        "type": "factual",
        "paraphrase_level": "parafrasis",
        "question": "¿Para qué sirve el bombeo hidráulico?",
        "video": "tema-a",
        "gold_spans": [[120.0, 150.5]],
        "gold_slide_idx": 3,
        "reference_answer": "Para guardar energía subiendo agua a un embalse.",
        "labeled_on": "2026-12-20",
        "notes": "",
    }
    row.update(overrides)
    return row


def write(path: Path, *rows: dict[str, Any] | str) -> Path:
    lines = [row if isinstance(row, str) else json.dumps(row, ensure_ascii=False) for row in rows]
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def problems_of(path: Path) -> list[str]:
    with pytest.raises(GoldenError) as raised:
        load_golden(path)
    return raised.value.problems


def test_a_valid_line_loads_with_typed_fields(tmp_path: Path) -> None:
    items = load_golden(write(tmp_path / "g.jsonl", question()))
    assert items == [
        GoldenItem(
            id="pub-0001",
            corpus="public",
            split="dev",
            type="factual",
            paraphrase_level="parafrasis",
            question="¿Para qué sirve el bombeo hidráulico?",
            video="tema-a",
            gold_spans=((120.0, 150.5),),
            gold_slide_idx=3,
            reference_answer="Para guardar energía subiendo agua a un embalse.",
            labeled_on=date(2026, 12, 20),
            notes="",
        )
    ]


def test_an_unanswerable_question_has_no_span_and_no_slide(tmp_path: Path) -> None:
    row = question(type="sin_respuesta", gold_spans=[], gold_slide_idx=None)
    assert load_golden(write(tmp_path / "g.jsonl", row))[0].gold_spans == ()


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"type": "sin_respuesta", "gold_slide_idx": None}, "gold_spans"),
        ({"type": "sin_respuesta", "gold_spans": [], "gold_slide_idx": 2}, "gold_slide_idx"),
        ({"type": "opinion"}, "type"),
        ({"gold_spans": []}, "gold_spans"),
        ({"gold_spans": [[150.0, 120.0]]}, "gold_spans"),
        ({"gold_spans": [[-1.0, 20.0]]}, "gold_spans"),
        ({"gold_spans": [[100.0, 109.9]]}, "gold_spans"),
        ({"gold_spans": [[100.0]]}, "gold_spans"),
        ({"gold_spans": [["100", 120.0]]}, "gold_spans"),
        ({"gold_spans": [[100.0, float("inf")]]}, "gold_spans"),
        ({"gold_slide_idx": -1}, "gold_slide_idx"),
        ({"gold_slide_idx": True}, "gold_slide_idx"),
        ({"gold_slide_idx": 2.0}, "gold_slide_idx"),
        ({"split": "train"}, "split"),
        ({"paraphrase_level": "mixta"}, "paraphrase_level"),
        ({"question": "  "}, "question"),
        ({"question": "x" * 501}, "question"),
        ({"id": ""}, "id"),
        ({"id": " pub-0001"}, "id"),
        ({"gold_spans": [[10**400, 10**400 + 20]]}, "gold_spans"),
        ({"corpus": "Public"}, "corpus"),
        ({"video": "../tema"}, "video"),
        ({"reference_answer": None}, "reference_answer"),
        ({"notes": 3}, "notes"),
        ({"labeled_on": "2026-02-30"}, "labeled_on"),
        ({"labeled_on": "20/12/2026"}, "labeled_on"),
        ({"labeled_on": (date.today() + timedelta(days=2)).isoformat()}, "labeled_on"),
        ({"extra": 1}, "extra"),
    ],
)
def test_a_bad_field_is_named_with_its_line(
    tmp_path: Path, overrides: dict[str, Any], field: str
) -> None:
    path = write(tmp_path / "g.jsonl", question(id="pub-0000"), question(**overrides))
    problems = problems_of(path)
    assert len(problems) == 1
    assert problems[0].startswith("line 2")
    assert field in problems[0]


def test_a_missing_field_is_named(tmp_path: Path) -> None:
    row = question()
    del row["gold_slide_idx"]
    assert "gold_slide_idx" in problems_of(write(tmp_path / "g.jsonl", row))[0]


@pytest.mark.parametrize("line", ["{not json", "[1, 2]", "", '{"id": 1, "id": 2}'])
def test_a_line_that_is_not_one_json_object_is_a_problem(tmp_path: Path, line: str) -> None:
    problems = problems_of(write(tmp_path / "g.jsonl", question(), line))
    assert problems[0].startswith("line 2")


def test_every_problem_is_listed_not_only_the_first(tmp_path: Path) -> None:
    path = write(tmp_path / "g.jsonl", question(type="x"), question(split="y"), question())
    assert [p.split(":")[0] for p in problems_of(path)] == [
        "line 1 (pub-0001)",
        "line 2 (pub-0001)",
    ]


def items(*rows: dict[str, Any], tmp_path: Path) -> list[GoldenItem]:
    return load_golden(write(tmp_path / "g.jsonl", *rows))


def test_cross_checks_pass_on_a_consistent_set(tmp_path: Path) -> None:
    rows = [question(), question(id="pub-0002", video="tema-b", split="test")]
    assert check_items(items(*rows, tmp_path=tmp_path), DURATIONS) == []


@pytest.mark.parametrize("end", [600.1, 650.0])
def test_a_span_past_the_end_of_the_video_is_rejected(tmp_path: Path, end: float) -> None:
    found = check_items(items(question(gold_spans=[[580.0, end]]), tmp_path=tmp_path), DURATIONS)
    assert len(found) == 1
    assert "pub-0001" in found[0]
    assert "600" in found[0]


def test_a_span_ending_at_the_end_of_the_video_is_valid(tmp_path: Path) -> None:
    assert (
        check_items(items(question(gold_spans=[[580.0, 600.0]]), tmp_path=tmp_path), DURATIONS)
        == []
    )


def test_an_unknown_video_is_rejected(tmp_path: Path) -> None:
    found = check_items(items(question(video="tema-z"), tmp_path=tmp_path), DURATIONS)
    assert len(found) == 1
    assert "tema-z" in found[0]


def test_a_repeated_id_is_rejected(tmp_path: Path) -> None:
    found = check_items(items(question(), question(), tmp_path=tmp_path), DURATIONS)
    assert found == ["pub-0001: id repeated on lines 1 and 2"]


def test_questions_of_one_class_in_two_splits_are_rejected(tmp_path: Path) -> None:
    rows = [question(), question(id="pub-0002", split="test")]
    found = check_items(items(*rows, tmp_path=tmp_path), DURATIONS)
    assert len(found) == 1
    assert "public/tema-a" in found[0]
    assert "dev" in found[0]
    assert "test" in found[0]


def test_freezing_writes_one_split_per_class_and_checking_passes(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    frozen = items(
        question(), question(id="pub-0002", video="tema-b", split="test"), tmp_path=tmp_path
    )
    freeze_splits(frozen, lock)
    assert json.loads(lock.read_text(encoding="utf-8"))["splits"] == {
        "public/tema-a": "dev",
        "public/tema-b": "test",
    }
    check_splits(frozen, lock)


def test_a_split_that_differs_from_the_lock_is_rejected(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    freeze_splits(items(question(), tmp_path=tmp_path), lock)
    with pytest.raises(GoldenError) as raised:
        check_splits(items(question(split="test"), tmp_path=tmp_path), lock)
    assert raised.value.problems == [
        "pub-0001: split test, but SPLITS.lock has public/tema-a in dev"
    ]


def test_a_class_missing_from_the_lock_of_its_corpus_is_rejected(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    freeze_splits(items(question(), tmp_path=tmp_path), lock)
    with pytest.raises(GoldenError, match="not in SPLITS.lock"):
        check_splits(items(question(video="tema-b"), tmp_path=tmp_path), lock)


def test_the_lock_leaves_other_corpora_alone(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    freeze_splits(items(question(), tmp_path=tmp_path), lock)
    check_splits(items(question(corpus="mini", video="clase-01"), tmp_path=tmp_path), lock)


def test_a_hand_edited_lock_is_rejected(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    frozen = items(question(), tmp_path=tmp_path)
    freeze_splits(frozen, lock)
    lock.write_text(lock.read_text(encoding="utf-8").replace('"dev"', '"test"'), encoding="utf-8")
    with pytest.raises(GoldenError, match="fingerprint"):
        check_splits(items(question(split="test"), tmp_path=tmp_path), lock)


def test_freezing_again_adds_classes_but_never_moves_one(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    freeze_splits(items(question(), tmp_path=tmp_path), lock)
    freeze_splits(
        items(question(id="pub-0002", video="tema-b", split="test"), tmp_path=tmp_path), lock
    )
    assert set(json.loads(lock.read_text(encoding="utf-8"))["splits"]) == {
        "public/tema-a",
        "public/tema-b",
    }
    before = lock.read_text(encoding="utf-8")
    with pytest.raises(GoldenError, match="public/tema-a"):
        freeze_splits(items(question(split="test"), tmp_path=tmp_path), lock)
    assert lock.read_text(encoding="utf-8") == before


def test_freezing_refuses_a_class_in_two_splits(tmp_path: Path) -> None:
    lock = tmp_path / "SPLITS.lock"
    with pytest.raises(GoldenError):
        freeze_splits(
            items(question(), question(id="pub-0002", split="test"), tmp_path=tmp_path), lock
        )
    assert not lock.exists()


MANIFEST = """videos:
  - slug: tema-a
    duration_s: 600.0
  - slug: tema-b
    duration_s: 900.0
"""


@pytest.fixture
def workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working directory with the corpus manifest where `validate` looks for durations."""
    (tmp_path / "corpora" / "public").mkdir(parents=True)
    (tmp_path / "corpora" / "public" / "manifest.yaml").write_text(MANIFEST, encoding="utf-8")
    (tmp_path / "golden").mkdir()
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_validate_accepts_a_valid_file(workdir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = write(workdir / "golden" / "g.jsonl", question(), question(id="pub-0002"))
    assert main(["validate", str(path), "--min-count", "2"]) == 0
    assert "2 valid questions" in capsys.readouterr().out


def test_validate_lists_every_problem_and_exits_one(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(
        workdir / "golden" / "g.jsonl",
        question(gold_spans=[[590.0, 610.0]]),
        question(id="pub-0002", type="sin_respuesta"),
    )
    assert main(["validate", str(path)]) == 1
    err = capsys.readouterr().err
    assert "line 2 (pub-0002): gold_spans" in err
    # The schema problem does not hide the cross-check on the valid line.
    assert "pub-0001" in err
    assert "600" in err


def test_validate_enforces_the_minimum_count(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(workdir / "golden" / "g.jsonl", question())
    assert main(["validate", str(path), "--min-count", "2"]) == 1
    assert "1 valid questions, fewer than 2" in capsys.readouterr().err


def test_validate_checks_the_lock_next_to_the_file(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(workdir / "golden" / "g.jsonl", question())
    assert main(["freeze-splits", str(path)]) == 0
    assert (workdir / "golden" / "SPLITS.lock").exists()
    write(path, question(split="test"))
    assert main(["validate", str(path)]) == 1
    assert "SPLITS.lock has public/tema-a in dev" in capsys.readouterr().err


def test_freeze_splits_refuses_an_invalid_file(workdir: Path) -> None:
    path = write(workdir / "golden" / "g.jsonl", question(type="x"))
    assert main(["freeze-splits", str(path)]) == 1
    assert not (workdir / "golden" / "SPLITS.lock").exists()


def test_validate_reads_durations_from_bundles_when_asked(workdir: Path) -> None:
    bundles = workdir / "bundles"
    (bundles / "clase-01").mkdir(parents=True)
    (bundles / "clase-01" / "video.json").write_text('{"duration_s": 96.0}', encoding="utf-8")
    row = question(corpus="mini", video="clase-01", gold_spans=[[30.0, 58.0]])
    path = write(workdir / "golden" / "g.jsonl", row)
    assert main(["validate", str(path), "--bundles", str(bundles)]) == 0
    write(path, question(corpus="mini", video="clase-01", gold_spans=[[80.0, 97.0]]))
    assert main(["validate", str(path), "--bundles", str(bundles)]) == 1


@pytest.mark.parametrize("body", ["[1]", "{broken"])
def test_a_bad_video_json_is_a_problem_not_a_crash(
    workdir: Path, capsys: pytest.CaptureFixture[str], body: str
) -> None:
    (workdir / "bundles" / "clase-01").mkdir(parents=True)
    (workdir / "bundles" / "clase-01" / "video.json").write_text(body, encoding="utf-8")
    path = write(workdir / "golden" / "g.jsonl", question(corpus="mini", video="clase-01"))
    assert main(["validate", str(path), "--bundles", str(workdir / "bundles")]) == 1
    assert "clase-01" in capsys.readouterr().err


def test_bundles_serve_a_single_corpus(workdir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = write(workdir / "golden" / "g.jsonl", question(), question(id="m-1", corpus="mini"))
    assert main(["validate", str(path), "--bundles", str(workdir)]) == 1
    assert "one corpus" in capsys.readouterr().err


def test_a_corpus_without_manifest_is_a_problem_not_a_crash(
    workdir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = write(workdir / "golden" / "g.jsonl", question(corpus="otro"))
    assert main(["validate", str(path)]) == 1
    assert "otro" in capsys.readouterr().err


def test_an_unreadable_file_is_a_usage_error(workdir: Path) -> None:
    assert main(["validate", str(workdir / "golden" / "missing.jsonl")]) == 2


def test_the_smoke_set_is_valid_against_the_mini_fixture(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(REPO)
    bundles = "py/tests/fixtures/mini"
    assert main(["validate", "evals/golden/smoke.jsonl", "--bundles", bundles]) == 0
