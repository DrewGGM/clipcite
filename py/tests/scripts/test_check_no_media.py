import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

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


@pytest.mark.parametrize(
    "path",
    [
        "data/notes.md",
        "data/private/clase-01/video.json",
        "data/public/tema-3-7/ocr.json",
        "evals/golden/private/golden.jsonl",
        "evals/golden/private/README.md",
        "Data/private/x.json",
        "DATA/notes.md",
        "evals/Golden/private/g.jsonl",
        "notas/Transcript.JSON",
    ],
)
def test_any_file_under_data_or_the_private_golden_set_is_blocked(path: str) -> None:
    assert check_no_media.blocked_files([path]) == [path]


@pytest.mark.parametrize(
    "path",
    ["docs/data.md", "py/tests/fixtures/data/x.json", "evals/golden/public-v1.jsonl", "database/x"],
)
def test_names_that_only_look_like_the_private_paths_pass(path: str) -> None:
    assert check_no_media.blocked_files([path]) == []


def test_a_tree_with_media_a_transcript_and_private_data_fails_naming_each(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = [
        "clase.mp4",
        "notas/transcript.json",
        "data/private/clase-01/video.json",
        "evals/golden/private/golden.jsonl",
    ]
    for name in files:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x")
    _git(repo, "add", *files)

    assert check_no_media.main() == 1

    reported = capsys.readouterr().err.splitlines()
    assert sorted(line.split(": ", 1)[1] for line in reported) == sorted(files)


def test_the_script_runs_as_a_pre_commit_hook_on_every_commit() -> None:
    config = yaml.safe_load((SCRIPT.parents[1] / ".pre-commit-config.yaml").read_text("utf-8"))
    assert config["default_install_hook_types"] == ["pre-commit", "pre-merge-commit"]
    hooks = [hook for repo in config["repos"] for hook in repo["hooks"]]
    [hook] = [hook for hook in hooks if "scripts/check_no_media.py" in hook["entry"]]
    assert hook["stages"] == ["pre-commit", "pre-merge-commit"]
    assert hook["always_run"] is True
    assert hook["pass_filenames"] is False
