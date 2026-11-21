import importlib.util
import shlex
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "check_ci_pins.py"
CI_WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_ci_pins", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_ci_pins = _load_script()


def _workflow(uses: str, permissions: str = "permissions:\n  contents: read\n") -> str:
    return (
        "name: ci\n"
        "on: push\n"
        f"{permissions}"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-24.04\n"
        "    steps:\n"
        f"      - uses: {uses}\n"
        "      - run: echo ok\n"
    )


def _write(tmp_path: Path, content: str, name: str = "ci.yml") -> Path:
    (tmp_path / name).write_text(content, encoding="utf-8")
    return tmp_path


def test_actions_pinned_by_sha_with_read_only_permissions_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = _write(tmp_path, _workflow(f"actions/checkout@{SHA} # v7.0.1"))

    assert check_ci_pins.main([str(workflows)]) == 0
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize(
    "uses",
    [
        "actions/checkout@v7.0.1",
        "actions/checkout@main",
        "actions/checkout@3d3c42e",
        "actions/checkout",
        f"actions/checkout@{SHA.upper()}",
        "docker://alpine:3.22",
    ],
)
def test_action_without_full_sha_fails_and_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], uses: str
) -> None:
    workflows = _write(tmp_path, _workflow(uses))

    assert check_ci_pins.main([str(workflows)]) == 1
    assert uses in capsys.readouterr().err


def test_reusable_workflow_called_by_a_job_must_be_pinned(tmp_path: Path) -> None:
    content = (
        "on: push\n"
        "permissions: {}\n"
        "jobs:\n"
        "  call:\n"
        "    uses: octo/shared/.github/workflows/build.yml@v1\n"
    )
    workflows = _write(tmp_path, content, name="call.yaml")

    assert check_ci_pins.main([str(workflows)]) == 1


@pytest.mark.parametrize(
    "permissions",
    ["", "permissions: write-all\n", "permissions:\n  contents: write\n"],
    ids=["missing", "write-all", "contents-write"],
)
def test_workflow_without_read_only_permissions_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], permissions: str
) -> None:
    workflows = _write(tmp_path, _workflow(f"actions/checkout@{SHA}", permissions))

    assert check_ci_pins.main([str(workflows)]) == 1
    assert "permissions" in capsys.readouterr().err


def test_job_cannot_widen_the_workflow_permissions(tmp_path: Path) -> None:
    content = _workflow(f"actions/checkout@{SHA}", "permissions: read-all\n").replace(
        "    runs-on:", "    permissions:\n      pull-requests: write\n    runs-on:"
    )
    workflows = _write(tmp_path, content)

    assert check_ci_pins.main([str(workflows)]) == 1


def test_empty_workflow_file_fails_with_a_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    workflows = _write(tmp_path, "")

    assert check_ci_pins.main([str(workflows)]) == 1
    assert "not a workflow mapping" in capsys.readouterr().err


def test_jobs_key_without_value_has_nothing_to_check(tmp_path: Path) -> None:
    workflows = _write(tmp_path, "on: push\npermissions: {}\njobs:\n")

    assert check_ci_pins.main([str(workflows)]) == 0


def test_missing_argument_or_directory_without_workflows_is_a_usage_error(tmp_path: Path) -> None:
    assert check_ci_pins.main([]) == 2
    assert check_ci_pins.main([str(tmp_path)]) == 2


def test_runs_as_a_script_and_fails_on_an_unpinned_action(tmp_path: Path) -> None:
    workflows = _write(tmp_path, _workflow("actions/checkout@v7.0.1"))

    result = subprocess.run(  # noqa: S603 -- fixed argv, no external input
        [sys.executable, str(SCRIPT), str(workflows)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 1


def _ci_steps() -> list[dict[str, str]]:
    workflow = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    steps: list[dict[str, str]] = workflow["jobs"]["ci"]["steps"]
    return steps


def test_ci_runs_the_required_commands_in_order() -> None:
    commands = [
        command.strip()
        for step in _ci_steps()
        for line in step.get("run", "").splitlines()
        for command in line.split("&&")
    ]
    required = [
        "uv sync --locked",
        "pnpm install --frozen-lockfile",
        "pnpm check",
        "pnpm test",
        "docker compose up -d --wait db",
        "uv run pytest -m integration",
        "uv run pip-audit",
        "pnpm audit --audit-level=high",
        "docker compose up -d --wait",
        "uv run clipcite-eval run --suite smoke --target http://localhost:8787 --gate",
    ]

    remaining = iter(commands)
    assert all(command in remaining for command in required), commands


def _run_secret_scan(tree: Path) -> int:
    (step,) = [step for step in _ci_steps() if step.get("name") == "Secret scan"]
    argv = [arg.replace("$PWD", str(tree)) for arg in shlex.split(step["run"])]
    result = subprocess.run(argv, capture_output=True, check=False)  # noqa: S603 -- argv from ci.yml
    return result.returncode


@pytest.mark.integration
def test_secret_scan_step_fails_on_a_known_key_format_and_passes_a_clean_tree(
    tmp_path: Path,
) -> None:
    clean, leaked = tmp_path / "clean", tmp_path / "leaked"
    clean.mkdir()
    leaked.mkdir()
    # Assembled at run time so this file does not trip the repository's own scan.
    access_key_id = "AKIA" + "Q7XK2M4PZ3RT6WVB"
    (leaked / "settings.env").write_text(f"AWS_ACCESS_KEY_ID={access_key_id}\n", encoding="utf-8")

    assert _run_secret_scan(clean) == 0
    # gitleaks exits 1 on a finding; Docker's own failures use 125 and above.
    assert _run_secret_scan(leaked) == 1
