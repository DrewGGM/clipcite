import json
import time
import wave
from pathlib import Path

import psycopg
import pytest
from PIL import Image

from clipcite import cli
from clipcite.align.moments import Moment
from clipcite.index.bundle import BundleSlide, VideoMeta, read_bundle
from clipcite.ingest.asr import Segment, Transcript, Word
from clipcite.ingest.bundle_writer import context_header, write_bundle
from clipcite.ingest.cache import file_sha256
from clipcite.ingest.ocr import OcrError

STAGES = ["audio", "asr", "screen", "keyframes", "ocr", "bundle"]
SPOKEN = "Primera."
META = [
    "--course",
    "Almacenamiento de energía",
    "--title",
    "Tema 3.7",
    "--visibility",
    "public",
    "--source-url",
    "https://example.org/tema-3-7",
    "--license",
    "CC-BY-4.0",
    "--attribution",
    "Autora de prueba",
]


def _video(title: str = "Tema 3.7") -> VideoMeta:
    return VideoMeta(
        slug="tema-3-7",
        corpus="demo",
        visibility="public",
        title=title,
        source_url="https://example.org/tema-3-7",
        license="CC-BY-4.0",
        attribution="Autora de prueba",
        duration_s=100.0,
        content_sha256="0" * 64,
    )


def _slides(out: Path) -> list[BundleSlide]:
    (out / "keyframes").mkdir(parents=True)
    for name in ("000.webp", "001.webp"):
        Image.new("RGB", (64, 36), "white").save(out / "keyframes" / name, "WEBP")
    return [
        BundleSlide(0, "keyframes/000.webp", "\n  Baterías  de litio \nCeldas", ((0.0, 40.0),)),
        BundleSlide(1, "keyframes/001.webp", "", ((40.0, 100.0),)),
    ]


def test_header_joins_course_video_and_the_first_line_of_the_slide() -> None:
    header = context_header("Energía", "Tema 3.7", "\n\n  Baterías   de litio \nCeldas\n")
    assert header == "Energía — Tema 3.7 — Baterías de litio"


def test_header_cuts_the_slide_line_at_120_characters() -> None:
    assert context_header("C", "V", "a" * 120) == "C — V — " + "a" * 120
    assert context_header("C", "V", "a" * 120 + "b") == "C — V — " + "a" * 120
    # A cut that ends on a space does not leave it at the end of the header.
    assert context_header("C", "V", "a" * 119 + " bc") == "C — V — " + "a" * 119


def test_header_without_slide_text_names_course_and_video() -> None:
    assert context_header("Energía", "Tema 3.7", " \n\t") == "Energía — Tema 3.7"


def test_written_bundle_passes_the_bundle_reader(tmp_path: Path) -> None:
    moments = [
        Moment(1.0, 39.5, 0, "Hoy vemos baterías."),
        Moment(41.0, 99.0, 1, "Y ahora, celdas."),
    ]
    write_bundle(tmp_path, _video(), _slides(tmp_path), moments, "Energía")

    bundle = read_bundle(tmp_path)

    assert bundle.video == _video()
    assert [slide.ocr_text for slide in bundle.slides] == ["\n  Baterías  de litio \nCeldas", ""]
    assert [(m.t_start_s, m.t_end_s, m.slide_idx, m.text) for m in bundle.moments] == [
        (1.0, 39.5, 0, "Hoy vemos baterías."),
        (41.0, 99.0, 1, "Y ahora, celdas."),
    ]
    assert [m.context_header for m in bundle.moments] == [
        "Energía — Tema 3.7 — Baterías de litio",
        "Energía — Tema 3.7",
    ]


def test_a_moment_without_slide_gets_the_header_without_slide_text(tmp_path: Path) -> None:
    (tmp_path / "keyframes").mkdir()
    write_bundle(tmp_path, _video(), [], [Moment(0.0, 50.0, None, "Sin pantalla.")], "Energía")
    assert read_bundle(tmp_path).moments[0].context_header == "Energía — Tema 3.7"


@pytest.fixture
def fake_speech(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, int]:
    """10 s of silent audio and a two-word transcript, without the speech model."""
    calls = {"audio": 0, "asr": 0}

    def extract_audio(_: Path, out: Path) -> Path:
        calls["audio"] += 1
        with wave.open(str(out), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16_000)
            wav.writeframes(bytes(2 * 16_000 * 10))
        return out

    def transcribe(_: Path) -> Transcript:
        calls["asr"] += 1
        words = [Word(SPOKEN, 1.0, 2.0, 0.9), Word("Segunda.", 6.0, 7.5, 0.9)]
        return Transcript("es", words, [Segment(1.0, 2.0, SPOKEN), Segment(6.0, 7.5, "x")])

    monkeypatch.setattr(cli, "extract_audio", extract_audio)
    monkeypatch.setattr(cli, "transcribe", transcribe)
    monkeypatch.setattr(cli, "DATA_DIR", tmp_path / "data")
    return calls


def _ingest(video: Path, *meta: str) -> int:
    return cli.main(["ingest", "all", str(video), "--corpus", "demo", *(meta or META)])


def _stage_lines(err: str) -> list[tuple[object, object]]:
    lines = [json.loads(line) for line in err.splitlines()]
    return [(line["stage"], line["cached"]) for line in lines if line["event"] == "stage"]


def test_ingest_all_writes_a_bundle_the_reader_accepts(
    two_slides: Path, fake_speech: dict[str, int], tmp_path: Path
) -> None:
    assert _ingest(two_slides) == 0

    bundle = read_bundle(tmp_path / "data" / "demo" / "slides")
    assert bundle.video.content_sha256 == file_sha256(two_slides)
    assert (bundle.video.title, bundle.video.license, bundle.video.duration_s) == (
        "Tema 3.7",
        "CC-BY-4.0",
        10.0,
    )
    assert [slide.intervals for slide in bundle.slides] == [((0.0, 5.0),), ((5.0, 10.0),)]
    assert [slide.keyframe for slide in bundle.slides] == [
        "keyframes/000.webp",
        "keyframes/001.webp",
    ]
    assert " ".join(m.text for m in bundle.moments) == "Primera. Segunda."
    assert all(
        m.context_header.startswith("Almacenamiento de energía — Tema 3.7") for m in bundle.moments
    )


def test_ingest_all_twice_repeats_no_stage(
    two_slides: Path, fake_speech: dict[str, int], capsys: pytest.CaptureFixture[str]
) -> None:
    assert _ingest(two_slides) == 0
    assert _stage_lines(capsys.readouterr().err) == [(stage, False) for stage in STAGES]

    started = time.monotonic()
    assert _ingest(two_slides) == 0
    elapsed = time.monotonic() - started

    assert _stage_lines(capsys.readouterr().err) == [(stage, True) for stage in STAGES]
    assert fake_speech == {"audio": 1, "asr": 1}
    assert elapsed < 2.0


def test_new_metadata_rewrites_only_the_bundle(
    two_slides: Path,
    fake_speech: dict[str, int],
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    assert _ingest(two_slides) == 0
    capsys.readouterr()
    retitled = [*META[:3], "Tema 3.7, segunda parte", *META[4:]]

    assert _ingest(two_slides, *retitled) == 0

    assert _stage_lines(capsys.readouterr().err) == [(stage, stage != "bundle") for stage in STAGES]
    bundle = read_bundle(tmp_path / "data" / "demo" / "slides")
    assert bundle.video.title == "Tema 3.7, segunda parte"


def test_a_run_cut_short_after_new_keyframes_leaves_no_bundle(
    two_slides: Path,
    fake_speech: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    assert _ingest(two_slides) == 0

    def broken(*_: object) -> str:
        raise OcrError("tesseract exited with code 1")

    monkeypatch.setattr(cli, "KEYFRAMES_VERSION", "new-keyframes")
    monkeypatch.setattr(cli, "ocr_slide", broken)
    assert _ingest(two_slides) == 1

    assert not (tmp_path / "data" / "demo" / "slides" / "video.json").exists()


def test_a_bundle_the_loader_would_refuse_fails_the_stage(
    two_slides: Path,
    fake_speech: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # One instant word at the end of the audio: its moment has no duration.
    instant = Transcript("es", [Word("Fin.", 10.0, 10.0, 0.9)], [Segment(10.0, 10.0, "Fin.")])
    monkeypatch.setattr(cli, "transcribe", lambda _: instant)

    assert _ingest(two_slides) == 1

    failed = [json.loads(line) for line in capsys.readouterr().err.splitlines()][-1]
    assert (failed["event"], failed["stage"], failed["error"]) == (
        "stage_failed",
        "bundle",
        "BundleError",
    )


def test_ingest_all_logs_no_slide_or_spoken_text(
    two_slides: Path,
    fake_speech: dict[str, int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "ocr_slide", lambda *_: "Texto de la diapositiva")
    assert _ingest(two_slides) == 0
    err = capsys.readouterr().err
    assert "diapositiva" not in err
    assert SPOKEN not in err


@pytest.mark.integration
def test_ingested_bundle_loads_with_index_load(
    two_slides: Path,
    fake_speech: dict[str, int],
    tmp_path: Path,
    index_dsn: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert _ingest(two_slides) == 0
    monkeypatch.setenv("CLIPCITE_DSN", index_dsn)
    bundle_dir = tmp_path / "data" / "demo" / "slides"

    assert cli.main(["index", "load", str(bundle_dir)]) == 0

    with psycopg.connect(index_dsn) as conn:
        [(slides, moments)] = conn.execute(
            "SELECT (SELECT count(*) FROM slide), (SELECT count(*) FROM moment)"
        ).fetchall()
    assert (slides, moments) == (2, len(read_bundle(bundle_dir).moments))
