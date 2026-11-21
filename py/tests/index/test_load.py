import importlib.util
import json
import os
import re
import shutil
import uuid
import zlib
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from clipcite.cli import main
from clipcite.db.migrate import apply_migrations
from clipcite.index.bundle import Bundle, BundleError, read_bundle
from clipcite.index.load import load_video

MINI = Path(__file__).resolve().parents[1] / "fixtures" / "mini"
BUNDLES = ["clase-01", "clase-02"]
INDEX_TABLES = ["corpus", "video", "slide", "slide_interval", "moment"]
BundleEdit = Callable[[Path], object]


@pytest.fixture
def index_dsn() -> Iterator[str]:
    """A throwaway migrated database on the compose service, dropped after the test."""
    admin_dsn = os.environ["CLIPCITE_DSN"]
    name = f"test_load_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        dsn = make_conninfo(admin_dsn, dbname=name)
        apply_migrations(dsn)
        yield dsn
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def _copy(tmp_path: Path, name: str = "clase-01") -> Path:
    return Path(shutil.copytree(MINI / name, tmp_path / name))


def _edit(file_name: str, change: Callable[[Any], object]) -> BundleEdit:
    def apply(bundle: Path) -> None:
        path = bundle / file_name
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    return apply


def _write(file_name: str, content: str) -> BundleEdit:
    return lambda bundle: (bundle / file_name).write_text(content, encoding="utf-8")


def _counts(dsn: str) -> dict[str, int]:
    with psycopg.connect(dsn) as conn:
        counts = {}
        for table in INDEX_TABLES:
            query = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
            [(counts[table],)] = conn.execute(query).fetchall()
    return counts


def _stored(dsn: str, video_id: int) -> dict[str, list[tuple[Any, ...]]]:
    """The rows of one video, in the shape of `_expected`."""
    queries = {
        "video": "SELECT c.slug, c.visibility, v.slug, v.source_url, v.license, v.attribution,"
        " v.duration_s::float8, v.content_sha256 FROM video v JOIN corpus c ON c.id = v.corpus_id"
        " WHERE v.id = %(v)s",
        "slide": "SELECT idx, keyframe_key, ocr_text FROM slide WHERE video_id = %(v)s"
        " ORDER BY idx",
        "slide_interval": "SELECT s.idx, i.t_start_s::float8, i.t_end_s::float8"
        " FROM slide_interval i JOIN slide s ON s.id = i.slide_id WHERE s.video_id = %(v)s"
        " ORDER BY s.idx, i.t_start_s",
        "moment": "SELECT m.t_start_s::float8, m.t_end_s::float8, s.idx, m.text, m.context_header"
        " FROM moment m LEFT JOIN slide s ON s.id = m.slide_id AND s.video_id = m.video_id"
        " WHERE m.video_id = %(v)s ORDER BY m.t_start_s",
    }
    with psycopg.connect(dsn) as conn:
        return {
            table: conn.execute(query, {"v": video_id}).fetchall()
            for table, query in queries.items()
        }


def _expected(bundle: Bundle) -> dict[str, list[tuple[Any, ...]]]:
    video = bundle.video
    prefix = f"{video.corpus}/{video.slug}"
    return {
        "video": [
            (
                video.corpus,
                video.visibility,
                video.slug,
                video.source_url,
                video.license,
                video.attribution,
                video.duration_s,
                video.content_sha256,
            )
        ],
        "slide": [(s.idx, f"{prefix}/{s.keyframe}", s.ocr_text) for s in bundle.slides],
        "slide_interval": sorted(
            (s.idx, start, end) for s in bundle.slides for start, end in s.intervals
        ),
        "moment": sorted(
            (m.t_start_s, m.t_end_s, m.slide_idx, m.text, m.context_header) for m in bundle.moments
        ),
    }


def _keyframe_generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_keyframes", MINI / "make_keyframes.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _png_pixels(data: bytes) -> tuple[bytes, bytes]:
    """IHDR body and decompressed image data, so the comparison ignores the zlib build."""
    pos, header, image = 8, b"", b""
    while pos < len(data):
        length = int.from_bytes(data[pos : pos + 4])
        kind, body = data[pos + 4 : pos + 8], data[pos + 8 : pos + 8 + length]
        header = body if kind == b"IHDR" else header
        image += body if kind == b"IDAT" else b""
        pos += 12 + length
    return header, zlib.decompress(image)


@pytest.mark.parametrize("name", BUNDLES)
def test_fixture_bundle_is_a_valid_public_mini_bundle_without_media(name: str) -> None:
    bundle = read_bundle(MINI / name)

    assert (bundle.video.corpus, bundle.video.visibility) == ("mini", "public")
    files = {p.relative_to(MINI / name).as_posix() for p in (MINI / name).rglob("*") if p.is_file()}
    assert files == {"video.json", "slides.json", "moments.json"} | {
        s.keyframe for s in bundle.slides
    }


@pytest.mark.parametrize("name", BUNDLES)
def test_fixture_keyframes_are_the_ones_the_generator_draws(name: str) -> None:
    generator = _keyframe_generator()
    for slide in read_bundle(MINI / name).slides:
        drawn = generator.keyframe_png(slide.idx, slide.ocr_text)
        assert _png_pixels((MINI / name / slide.keyframe).read_bytes()) == _png_pixels(drawn)


def _move_moment(index: int, **fields: object) -> BundleEdit:
    return _edit("moments.json", lambda moments: moments[index].update(fields))


REJECTED: dict[str, tuple[BundleEdit, str]] = {
    "overlapping-moments": (_move_moment(2, t_start_s=20.0), "moments.json[2]: overlaps"),
    "moment-past-the-end": (_move_moment(4, t_end_s=96.5), "moments.json[4]: [80.0, 96.5]"),
    "moment-before-zero": (_move_moment(0, t_start_s=-0.1), "moments.json[0]: [-0.1, 14.2]"),
    "empty-moment": (_move_moment(0, t_end_s=0.0), "moments.json[0]: [0.0, 0.0]"),
    "unknown-slide": (_move_moment(1, slide_idx=7), "moments.json[1].slide_idx"),
    "boolean-time": (_move_moment(0, t_start_s=True), "moments.json[0].t_start_s"),
    "text-not-a-string": (_move_moment(3, text=5), "moments.json[3].text"),
    "interval-past-the-end": (
        _edit("slides.json", lambda slides: slides[1].update(intervals=[[30.5, 120.0]])),
        "slides.json[1].intervals[0]",
    ),
    "duplicate-slide-idx": (
        _edit("slides.json", lambda slides: slides[1].update(idx=0)),
        "slides.json[1].idx: duplicate",
    ),
    "keyframe-outside-the-bundle": (
        _edit("slides.json", lambda slides: slides[0].update(keyframe="../video.json")),
        "slides.json[0].keyframe",
    ),
    "keyframe-not-an-image": (
        _edit("slides.json", lambda slides: slides[0].update(keyframe="keyframes/00.svg")),
        "slides.json[0].keyframe",
    ),
    "keyframe-missing": (
        _edit("slides.json", lambda slides: slides[0].update(keyframe="keyframes/09.png")),
        "slides.json[0].keyframe: no such file",
    ),
    "slides-not-a-list": (_write("slides.json", "{}"), "slides.json: expected a list"),
    "missing-field": (
        _edit("video.json", lambda video: video.pop("license")),
        "missing ['license']",
    ),
    "unknown-field": (
        _edit("video.json", lambda video: video.update(lang="es")),
        "unexpected ['lang']",
    ),
    "unknown-visibility": (
        _edit("video.json", lambda video: video.update(visibility="internal")),
        "video.json.visibility",
    ),
    "corpus-slug-with-a-path": (
        _edit("video.json", lambda video: video.update(corpus="mini/../x")),
        "video.json.corpus",
    ),
    "short-content-hash": (
        _edit("video.json", lambda video: video.update(content_sha256="abc")),
        "video.json.content_sha256",
    ),
    "duration-not-finite": (
        _edit("video.json", lambda video: video.update(duration_s=float("nan"))),
        "video.json.duration_s",
    ),
    "invalid-json": (_write("moments.json", "[{"), "moments.json: not valid JSON"),
    "missing-file": (lambda bundle: (bundle / "moments.json").unlink(), "moments.json: missing"),
}


@pytest.mark.parametrize(("edit", "message"), REJECTED.values(), ids=REJECTED.keys())
def test_read_bundle_rejects_a_malformed_bundle(
    tmp_path: Path, edit: BundleEdit, message: str
) -> None:
    bundle = _copy(tmp_path)
    edit(bundle)

    with pytest.raises(BundleError, match=re.escape(message)):
        read_bundle(bundle)


@pytest.mark.integration
@pytest.mark.parametrize("name", BUNDLES)
def test_loaded_rows_match_the_bundle(index_dsn: str, name: str) -> None:
    video_id = load_video(index_dsn, MINI / name)

    assert _stored(index_dsn, video_id) == _expected(read_bundle(MINI / name))


@pytest.mark.integration
def test_loading_the_same_bundle_twice_keeps_the_counts(index_dsn: str) -> None:
    first_id = load_video(index_dsn, MINI / "clase-01")
    load_video(index_dsn, MINI / "clase-02")
    counts = _counts(index_dsn)

    assert load_video(index_dsn, MINI / "clase-01") == first_id
    assert _counts(index_dsn) == counts
    assert counts == {"corpus": 1, "video": 2, "slide": 6, "slide_interval": 7, "moment": 10}


@pytest.mark.integration
@pytest.mark.parametrize("case", ["overlapping-moments", "moment-past-the-end"])
def test_rejected_bundle_writes_nothing(index_dsn: str, tmp_path: Path, case: str) -> None:
    bundle = _copy(tmp_path)
    edit, message = REJECTED[case]
    edit(bundle)

    with pytest.raises(BundleError, match=re.escape(message)):
        load_video(index_dsn, bundle)

    assert set(_counts(index_dsn).values()) == {0}


@pytest.mark.integration
def test_reload_that_fails_in_the_database_keeps_the_previous_load(
    index_dsn: str, tmp_path: Path
) -> None:
    video_id = load_video(index_dsn, MINI / "clase-01")
    before = _stored(index_dsn, video_id), _counts(index_dsn)
    bundle = _copy(tmp_path)
    # PostgreSQL text cannot hold NUL, so the last insert of the reload fails after the deletes.
    _move_moment(4, text="repaso\u0000")(bundle)

    with pytest.raises(psycopg.DataError):
        load_video(index_dsn, bundle)

    assert (_stored(index_dsn, video_id), _counts(index_dsn)) == before


@pytest.mark.integration
def test_bundle_that_contradicts_the_corpus_visibility_is_rejected(
    index_dsn: str, tmp_path: Path
) -> None:
    load_video(index_dsn, MINI / "clase-01")
    counts = _counts(index_dsn)
    bundle = _copy(tmp_path, "clase-02")
    _edit("video.json", lambda video: video.update(visibility="private"))(bundle)

    with pytest.raises(BundleError, match="corpus mini is public"):
        load_video(index_dsn, bundle)

    assert _counts(index_dsn) == counts


@pytest.mark.integration
def test_index_load_command_prints_the_video_id(
    index_dsn: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CLIPCITE_DSN", index_dsn)

    assert main(["index", "load", str(MINI / "clase-01")]) == 0

    with psycopg.connect(index_dsn) as conn:
        [(video_id,)] = conn.execute("SELECT id FROM video").fetchall()
    assert capsys.readouterr().out == f"loaded video {video_id} from {MINI / 'clase-01'}\n"


def test_index_load_command_reports_a_rejected_bundle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The bundle is checked before connecting, so no database is needed to reject it.
    monkeypatch.setenv("CLIPCITE_DSN", "postgresql://unused@127.0.0.1:1/unused")
    bundle = _copy(tmp_path)
    REJECTED["overlapping-moments"][0](bundle)

    assert main(["index", "load", str(bundle)]) == 1
    assert "moments.json[2]: overlaps moments.json[1]" in capsys.readouterr().err


def test_index_load_without_dsn_is_a_usage_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("CLIPCITE_DSN", raising=False)

    assert main(["index", "load", str(MINI / "clase-01")]) == 2
    assert "CLIPCITE_DSN" in capsys.readouterr().err
