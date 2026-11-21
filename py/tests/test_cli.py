import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest

from clipcite.cli import main


def test_version_prints_the_installed_package_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    assert capsys.readouterr().out == f"{version('clipcite')}\n"


def test_console_script_runs_the_version_command() -> None:
    executable = shutil.which("clipcite", path=str(Path(sys.executable).parent))
    assert executable is not None

    result = subprocess.run(  # noqa: S603 -- fixed argv, no external input
        [executable, "version"], capture_output=True, text=True, check=True
    )

    assert result.stdout.strip() == version("clipcite")


def test_missing_command_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main([])
    assert exit_info.value.code == 2
