from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from clipcite.cli import main
from clipcite.corpus.manifest import ALLOWED_LICENSES, ENTRY_FIELDS, Problem, check_manifest

REPO = Path(__file__).resolve().parents[3]


def _today() -> date:
    return datetime.now(UTC).date()


def _entry(**changes: object) -> dict[str, object]:
    entry: dict[str, object] = {
        "slug": "tema-3-7",
        "course": "Curso de Almacenamiento de Energía",
        "title": "Tema 3.7. Sistemas eléctricos",
        "source_url": "https://zenodo.org/records/14186154/files/Tema3_7_Sistemas_Electricos.mp4",
        "license": "CC-BY-4.0",
        "attribution": "Alejandro Datas (Universidad Politécnica de Madrid)",
        "license_evidence": "https://zenodo.org/api/records/14186154: metadata.license.id",
        "checked_on": _today().isoformat(),
        "duration_s": 546.79,
    }
    entry.update(changes)
    return entry


def _manifest(tmp_path: Path, *entries: dict[str, object]) -> Path:
    path = tmp_path / "manifest.yaml"
    path.write_text(yaml.safe_dump({"videos": list(entries)}, allow_unicode=True), "utf-8")
    return path


def _write(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "manifest.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_a_complete_entry_passes(tmp_path: Path) -> None:
    assert check_manifest(_manifest(tmp_path, _entry())) == []


@pytest.mark.parametrize("field", ENTRY_FIELDS)
def test_a_missing_field_is_named(tmp_path: Path, field: str) -> None:
    entry = _entry()
    del entry[field]
    video = "videos[0]" if field == "slug" else "tema-3-7"
    assert check_manifest(_manifest(tmp_path, entry)) == [Problem(video, field, "missing")]


@pytest.mark.parametrize(
    "license_id",
    ["CC-BY-NC-4.0", "CC-BY-SA-4.0", "CC-BY-ND-4.0", "cc-by-4.0", " CC-BY-4.0", ["CC-BY-4.0"]],
)
def test_a_license_outside_the_list_is_rejected(tmp_path: Path, license_id: object) -> None:
    [problem] = check_manifest(_manifest(tmp_path, _entry(license=license_id)))
    assert (problem.video, problem.field) == ("tema-3-7", "license")


def test_every_allowed_license_passes(tmp_path: Path) -> None:
    entries = [_entry(slug=f"v-{n}", license=lic) for n, lic in enumerate(sorted(ALLOWED_LICENSES))]
    assert check_manifest(_manifest(tmp_path, *entries)) == []


def test_a_check_older_than_180_days_is_stale(tmp_path: Path) -> None:
    today = _today()
    fresh = _entry(slug="fresh", checked_on=(today - timedelta(days=180)).isoformat())
    stale = _entry(slug="stale", checked_on=(today - timedelta(days=181)).isoformat())
    assert check_manifest(_manifest(tmp_path, fresh, stale)) == [
        Problem("stale", "checked_on", "older than 180 days")
    ]


def test_a_check_in_the_future_is_rejected(tmp_path: Path) -> None:
    entry = _entry(checked_on=(_today() + timedelta(days=1)).isoformat())
    assert check_manifest(_manifest(tmp_path, entry)) == [
        Problem("tema-3-7", "checked_on", "in the future")
    ]


def test_an_unquoted_yaml_date_is_read_as_the_same_date(tmp_path: Path) -> None:
    content = yaml.safe_dump({"videos": [_entry(checked_on="X")]}, allow_unicode=True)
    path = _write(tmp_path, content.replace("checked_on: X", f"checked_on: {_today()}"))
    assert check_manifest(path) == []


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"source_url": "javascript:alert(1)"}, "source_url"),
        ({"source_url": "https:///etc/passwd"}, "source_url"),
        ({"source_url": "https://zenodo.org@evil.example/x"}, "source_url"),
        ({"source_url": "https://x.org/a\u202eb"}, "source_url"),
        ({"source_url": "https://x.org/a b"}, "source_url"),
        ({"source_url": "https://[zenodo.org/x"}, "source_url"),
        ({"source_url": "https://evil.example\\zenodo.org/x"}, "source_url"),
        ({"source_url": "https://%00/x"}, "source_url"),
        ({"source_url": "https://zenodo.org:99999999/x"}, "source_url"),
        ({"source_url": "https://x.org/a\x07b"}, "source_url"),
        ({"checked_on": "ayer"}, "checked_on"),
        ({"checked_on": "2026-02-30"}, "checked_on"),
        ({"checked_on": "2026-12-20T10:00:00"}, "checked_on"),
        ({"duration_s": 0}, "duration_s"),
        ({"duration_s": True}, "duration_s"),
        ({"duration_s": float("inf")}, "duration_s"),
        ({"attribution": "  "}, "attribution"),
        ({"attribution": "\u200b"}, "attribution"),
        ({"attribution": "\u3164\u2800\u0301\ue000"}, "attribution"),
        ({"title": 37}, "title"),
        ({"extra": "x"}, "extra"),
    ],
)
def test_a_malformed_value_is_named(tmp_path: Path, changes: dict[str, object], field: str) -> None:
    [problem] = check_manifest(_manifest(tmp_path, _entry(**changes)))
    assert (problem.video, problem.field) == ("tema-3-7", field)


def test_a_huge_integer_duration_is_checked_without_overflow(tmp_path: Path) -> None:
    assert check_manifest(_manifest(tmp_path, _entry(duration_s=10**400))) == []


def test_an_entry_without_a_valid_slug_is_named_by_position(tmp_path: Path) -> None:
    [problem] = check_manifest(_manifest(tmp_path, _entry(), _entry(slug="tema-")))
    assert (problem.video, problem.field) == ("videos[1]", "slug")


def test_an_entry_that_is_not_a_mapping_is_named_by_position(tmp_path: Path) -> None:
    path = _write(tmp_path, "videos:\n  - just text\n")
    assert check_manifest(path) == [Problem("videos[0]", "-", "expected a mapping")]


def test_a_duplicate_slug_is_rejected(tmp_path: Path) -> None:
    assert check_manifest(_manifest(tmp_path, _entry(), _entry())) == [
        Problem("tema-3-7", "slug", "duplicate")
    ]


def test_a_repeated_key_is_rejected_instead_of_keeping_the_last_value(tmp_path: Path) -> None:
    content = yaml.safe_dump({"videos": [_entry()]}, allow_unicode=True)
    path = _write(
        tmp_path,
        content.replace("license: CC-BY-4.0", "license: CC-BY-NC-4.0\n  license: CC-BY-4.0"),
    )
    [problem] = check_manifest(path)
    assert (problem.video, problem.field) == ("manifest", "license")


@pytest.mark.parametrize(
    "content", ["videos: []\n", "- a\n", "videos: [\n", "videos: " + "[" * 5000]
)
def test_a_manifest_without_entries_or_not_yaml_fails(tmp_path: Path, content: str) -> None:
    [problem] = check_manifest(_write(tmp_path, content))
    assert problem.video == "manifest"


def test_a_manifest_that_cannot_be_read_fails(tmp_path: Path) -> None:
    (tmp_path / "latin1.yaml").write_bytes("videos: [{title: Energ\xeda}]".encode("latin-1"))
    for path in (tmp_path / "missing.yaml", tmp_path / "latin1.yaml", tmp_path):
        [problem] = check_manifest(path)
        assert problem.video == "manifest"


def test_cli_exits_non_zero_and_names_the_video_and_field(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    entry = _entry(license="CC-BY-NC-4.0")
    del entry["license_evidence"]
    assert main(["corpus", "check", str(_manifest(tmp_path, entry))]) == 1
    err = capsys.readouterr().err
    assert "tema-3-7: license_evidence: missing" in err
    assert "tema-3-7: license:" in err


def test_cli_passes_a_valid_manifest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _manifest(tmp_path, _entry())
    assert main(["corpus", "check", str(path)]) == 0
    assert capsys.readouterr().out == f"{path}: every entry passes the license gate\n"


def test_the_public_manifest_passes_with_three_lectures_of_one_course() -> None:
    path = REPO / "corpora" / "public" / "manifest.yaml"
    assert check_manifest(path) == []
    videos = yaml.safe_load(path.read_text(encoding="utf-8"))["videos"]
    assert len(videos) >= 3
    assert len({video["course"] for video in videos}) == 1
