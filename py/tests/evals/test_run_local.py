"""clipcite-eval run-local against throwaway databases with the mini fixture."""

import json
import shutil
from pathlib import Path
from typing import Any

import psycopg
import pytest

from clipcite.evals.cli import main
from clipcite.evals.local import (
    SHADOW_TITLE,
    LocalDataError,
    LocalQuestion,
    local_dsn,
    run_local,
)
from clipcite.evals.report import local_section_bounds, replace_local_section
from clipcite.index.load import load_video

MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
SMOKE = Path(__file__).resolve().parents[3] / "evals" / "golden" / "smoke.jsonl"
BEGIN = "<!-- clipcite-eval run-local: begin -->"
END = "<!-- clipcite-eval run-local: end -->"


def _workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dsn: str) -> Path:
    """mini loaded into `dsn`, its bundles with a transcript under data/, and a suite `pilot`."""
    for name in ("clase-01", "clase-02"):
        bundle = Path(shutil.copytree(MINI / name, tmp_path / "data" / "mini" / name))
        moments = json.loads((bundle / "moments.json").read_text(encoding="utf-8"))
        words = []
        for moment in moments:
            tokens = moment["text"].split()
            step = (moment["t_end_s"] - moment["t_start_s"]) / len(tokens)
            for n, token in enumerate(tokens):
                start = moment["t_start_s"] + n * step
                words.append({"w": token, "s": start, "e": start + step, "p": 1.0})
        (bundle / "transcript.json").write_text(json.dumps({"words": words}), encoding="utf-8")
        load_video(dsn, MINI / name)
    golden = tmp_path / "evals" / "golden" / "pilot.jsonl"
    golden.parent.mkdir(parents=True)
    shutil.copy(SMOKE, golden)
    (tmp_path / "evals" / "suites.yaml").write_text(
        "suites:\n  pilot:\n    file: golden/pilot.jsonl\n    corpus: mini\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLIPCITE_DSN", dsn)
    return tmp_path


def _run_local(report: Path | None = None) -> int:
    args = ["run-local", "--suite", "pilot", "--pipeline", "lexical-fixed60,lexical-moments"]
    return main(args if report is None else [*args, "--report", str(report)])


@pytest.mark.integration
def test_run_local_scores_both_lexical_variants_on_the_local_index(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    index_dsn: str,
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    capsys.readouterr()
    assert _run_local() == 0
    out = capsys.readouterr().out
    # The smoke questions share terms with one moment each, and that moment is the gold span.
    assert "pilot / lexical-moments / 3 answerable: recall@1 1.000, recall@5 1.000" in out
    assert (
        "pilot / lexical-fixed60 / 3 answerable: "
        "recall@1 0.333, recall@5 0.667, recall@10 0.667, mrr 0.500" in out
    )
    with psycopg.connect(index_dsn) as conn:
        [(videos, moments, slides)] = conn.execute(
            "SELECT count(DISTINCT v.id), count(m.id), count(m.slide_id) FROM corpus c"
            " JOIN video v ON v.corpus_id = c.id JOIN moment m ON m.video_id = v.id"
            " WHERE c.slug = 'mini-fixed60'"
        ).fetchall()
        windows = conn.execute(
            "SELECT m.video_id, m.t_start_s::float8 FROM moment m"
            " JOIN video v ON v.id = m.video_id JOIN corpus c ON c.id = v.corpus_id"
            " WHERE c.slug = 'mini-fixed60'"
        ).fetchall()
    assert (videos, slides) == (2, 0)
    # One window per minute that has speech, so no two start in the same minute of a video.
    assert len({(video, int(start // 60)) for video, start in windows}) == moments
    # A second run reloads the windows in place.
    assert _run_local() == 0
    with psycopg.connect(index_dsn) as conn:
        [(again,)] = conn.execute(
            "SELECT count(m.id) FROM moment m JOIN video v ON v.id = m.video_id"
            " JOIN corpus c ON c.id = v.corpus_id WHERE c.slug = 'mini-fixed60'"
        ).fetchall()
    assert again == moments


@pytest.mark.integration
def test_run_local_report_replaces_only_its_own_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, index_dsn: str
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    report = tmp_path / "piloto.md"
    report.write_text(f"# Piloto\n\nVeredicto a mano.\n\n{BEGIN}\nviejo\n{END}\n\nFin.\n", "utf-8")
    assert _run_local(report) == 0
    text = report.read_text(encoding="utf-8")
    assert text.startswith("# Piloto\n\nVeredicto a mano.\n\n" + BEGIN)
    assert text.endswith(END + "\n\nFin.\n")
    assert "viejo" not in text
    assert "| lexical-moments | 3 |" in text
    assert "Recall@5 de `lexical-moments` − `lexical-fixed60`" in text


@pytest.mark.integration
def test_run_local_refuses_a_report_without_its_section(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    index_dsn: str,
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    report = tmp_path / "piloto.md"
    report.write_text("# Piloto sin marcas\n", encoding="utf-8")
    assert _run_local(report) == 2
    assert report.read_text(encoding="utf-8") == "# Piloto sin marcas\n"
    assert "piloto.md" in capsys.readouterr().err
    # Refused before the run: the shadow corpus was never built.
    assert _corpus_rows(index_dsn, "mini-fixed60") == []


def _corpus_rows(dsn: str, corpus: str) -> list[tuple[Any, ...]]:
    """Every row of the corpus's videos and moments, in a fixed order."""
    with psycopg.connect(dsn) as conn:
        return conn.execute(
            "SELECT c.visibility, c.title, v.id, v.slug, v.content_sha256, m.id, m.text,"
            " m.slide_id, m.embedding_model FROM corpus c JOIN video v ON v.corpus_id = c.id"
            " JOIN moment m ON m.video_id = v.id WHERE c.slug = %s ORDER BY m.id",
            (corpus,),
        ).fetchall()


@pytest.mark.integration
def test_run_local_leaves_the_real_corpus_as_it_was_and_follows_its_videos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, index_dsn: str
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    # A bundle on disk that claims another visibility does not decide the shadow's.
    video = tmp_path / "data" / "mini" / "clase-01" / "video.json"
    meta = json.loads(video.read_text(encoding="utf-8"))
    video.write_text(json.dumps({**meta, "visibility": "private"}), encoding="utf-8")
    before = _corpus_rows(index_dsn, "mini")
    assert _run_local() == 0
    assert _corpus_rows(index_dsn, "mini") == before
    shadow = _corpus_rows(index_dsn, "mini-fixed60")
    assert {row[3] for row in shadow} == {"clase-01", "clase-02"}
    # The shadow takes the visibility of the corpus row, and is marked as a shadow.
    assert {row[:2] for row in shadow} == {("public", SHADOW_TITLE)}
    with psycopg.connect(index_dsn) as conn:
        conn.execute(
            "DELETE FROM moment WHERE video_id = (SELECT v.id FROM video v JOIN corpus c"
            " ON c.id = v.corpus_id WHERE c.slug = 'mini' AND v.slug = 'clase-02')"
        )
        conn.execute(
            "DELETE FROM slide_interval WHERE slide_id IN (SELECT s.id FROM slide s JOIN video v"
            " ON v.id = s.video_id WHERE v.slug = 'clase-02')"
        )
        conn.execute(
            "DELETE FROM slide WHERE video_id IN (SELECT id FROM video WHERE slug = 'clase-02')"
        )
        conn.execute(
            "DELETE FROM video WHERE slug = 'clase-02'"
            " AND corpus_id = (SELECT id FROM corpus WHERE slug = 'mini')"
        )
    assert _run_local() == 0
    assert {row[3] for row in _corpus_rows(index_dsn, "mini-fixed60")} == {"clase-01"}


@pytest.mark.integration
def test_run_local_refuses_a_bundle_that_is_not_the_indexed_video(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    index_dsn: str,
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    video = tmp_path / "data" / "mini" / "clase-01" / "video.json"
    meta = json.loads(video.read_text(encoding="utf-8"))
    video.write_text(json.dumps({**meta, "content_sha256": "0" * 64}), encoding="utf-8")
    assert _run_local() == 2
    assert "another video than the index" in capsys.readouterr().err
    assert _corpus_rows(index_dsn, "mini-fixed60") == []


@pytest.mark.integration
def test_run_local_refuses_to_rewrite_a_corpus_that_is_no_shadow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    index_dsn: str,
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    with psycopg.connect(index_dsn) as conn:
        conn.execute(
            "INSERT INTO corpus (slug, visibility, title) VALUES ('mini-fixed60', 'public', 'Otro')"
        )
    assert _run_local() == 2
    assert "is not a shadow of mini" in capsys.readouterr().err


@pytest.mark.integration
def test_run_local_refuses_a_shadow_title_on_a_corpus_with_slides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    index_dsn: str,
) -> None:
    _workdir(tmp_path, monkeypatch, index_dsn)
    with psycopg.connect(index_dsn) as conn:
        [(corpus_id,)] = conn.execute(
            "INSERT INTO corpus (slug, visibility, title) VALUES ('mini-fixed60', 'public', %s)"
            " RETURNING id",
            (SHADOW_TITLE,),
        ).fetchall()
        [(video_id,)] = conn.execute(
            "INSERT INTO video (corpus_id, slug, duration_s, content_sha256)"
            " VALUES (%s, 'otro', 60, 'x') RETURNING id",
            (corpus_id,),
        ).fetchall()
        conn.execute(
            "INSERT INTO slide (video_id, idx, keyframe_key, ocr_text) VALUES (%s, 0, 'k', '')",
            (video_id,),
        )
    assert _run_local() == 2
    assert "is not a shadow of mini" in capsys.readouterr().err


def test_run_local_runs_only_the_lexical_variants(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["run-local", "--suite", "pilot", "--pipeline", "lexical-moments,hybrid"]
    with pytest.raises(SystemExit):
        main(args)
    assert "hybrid" in capsys.readouterr().err


def test_run_local_needs_the_dsn_and_answerable_questions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLIPCITE_DSN", raising=False)
    with pytest.raises(LocalDataError, match="CLIPCITE_DSN"):
        local_dsn()
    with pytest.raises(LocalDataError, match="no answerable question"):
        run_local("postgresql://unused", "mini", [], ["lexical-moments"], Path("data"))


@pytest.mark.integration
def test_run_local_refuses_a_corpus_without_videos(index_dsn: str) -> None:
    with pytest.raises(LocalDataError, match="no video"):
        run_local(index_dsn, "nadie", [_question()], ["lexical-fixed60"], Path("data"))


def _question() -> LocalQuestion:
    return LocalQuestion("clave", "clase-01", [(0.0, 30.0)])


def test_the_report_section_is_written_whole_or_in_place_only_once(tmp_path: Path) -> None:
    report = tmp_path / "nuevo" / "informe.md"
    replace_local_section(report, f"{BEGIN}\nuno\n{END}")
    assert report.read_text(encoding="utf-8") == f"{BEGIN}\nuno\n{END}\n"
    twice = tmp_path / "dos.md"
    twice.write_text(f"{BEGIN}\n{END}\n{BEGIN}\n{END}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="needs one"):
        local_section_bounds(twice)
    reversed_markers = tmp_path / "al-reves.md"
    reversed_markers.write_text(f"{END}\n{BEGIN}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="needs one"):
        local_section_bounds(reversed_markers)
