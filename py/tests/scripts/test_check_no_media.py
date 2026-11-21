import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "check_no_media.py"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_no_media", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_no_media = _load_script()


@pytest.mark.parametrize(
    "path",
    [
        "data/clase.mp4",
        "clase.mkv",
        "a/b/clase.webm",
        "audio.wav",
        "audio.mp3",
        "audio.m4a",
        "subs/clase.srt",
        "subs/clase.vtt",
        "seed/public.sql.gz",
        "CLASE.MP4",
        "transcript.json",
        "data/clase-01/transcript.json",
        "py/tests/transcript.json",
    ],
)
def test_media_transcripts_and_dumps_are_blocked(path: str) -> None:
    assert check_no_media.blocked_files([path]) == [path]


@pytest.mark.parametrize(
    "path",
    [
        "py/tests/fixtures/mini/clase-01/transcript.json",
        "py/tests/fixtures/asr/transcript.json",
        "README.md",
        "py/clipcite/cli.py",
        "notes/mp4.md",
        "my-transcript.json",
        "dump.sql",
    ],
)
def test_code_docs_and_synthetic_fixtures_pass(path: str) -> None:
    assert check_no_media.blocked_files([path]) == []


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)  # noqa: S603, S607 -- fixed argv


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "--quiet")
    (tmp_path / "README.md").write_text("ok\n")
    _git(tmp_path, "add", "README.md")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_exits_zero_when_no_tracked_file_is_blocked(repo: Path) -> None:
    (repo / "untracked.mp4").write_bytes(b"\x00")

    assert check_no_media.main() == 0


def test_exits_non_zero_and_names_each_tracked_blocked_file(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    accented = "clase-sesión.mp4"
    (repo / accented).write_bytes(b"\x00")
    (repo / "data").mkdir()
    (repo / "data" / "transcript.json").write_text("{}")
    _git(repo, "add", accented, "data/transcript.json")

    assert check_no_media.main() == 1

    reported = capsys.readouterr().err
    assert accented in reported
    assert "data/transcript.json" in reported


def test_runs_as_a_script_from_the_repository_root(repo: Path) -> None:
    result = subprocess.run(  # noqa: S603 -- fixed argv, no external input
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0
