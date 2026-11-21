"""Fail when a workflow uses an action not pinned by commit SHA or grants write permissions.

Supply-chain control of docs/security-baseline.md, section 8. Runs from the repository root:
`uv run python scripts/check_ci_pins.py .github/workflows`.
"""

import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

# A tag or branch can be moved to other code after review; a full commit SHA cannot.
PINNED = re.compile(r"[^@\s]+@[0-9a-f]{40}")
READ_ONLY_LEVELS = frozenset({"read", "none"})


def _uses(node: object) -> Iterator[str]:
    """Every `uses:` value, for steps and for jobs that call a reusable workflow."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "uses":
                yield str(value)
            else:
                yield from _uses(value)
    elif isinstance(node, list):
        for item in node:
            yield from _uses(item)


def _is_read_only(permissions: object) -> bool:
    if isinstance(permissions, dict):
        return all(level in READ_ONLY_LEVELS for level in permissions.values())
    return permissions == "read-all"


def workflow_problems(workflow: dict[Any, Any]) -> list[str]:
    problems = [
        f"action not pinned to a 40-character commit SHA: {uses}"
        for uses in _uses(workflow)
        if not PINNED.fullmatch(uses)
    ]
    # Without a top-level block, the token gets the repository default, which may allow writes.
    if not _is_read_only(workflow.get("permissions")):
        problems.append("top-level permissions missing or not read-only")
    for name, job in (workflow.get("jobs") or {}).items():
        if "permissions" in job and not _is_read_only(job["permissions"]):
            problems.append(f"job {name}: permissions not read-only")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        sys.stderr.write("usage: check_ci_pins.py <workflows directory>\n")
        return 2
    directory = Path(argv[0])
    workflows = sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])
    if not workflows:
        sys.stderr.write(f"no workflow files under {directory}\n")
        return 2
    found = False
    for path in workflows:
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(workflow, dict):
            sys.stderr.write(f"{path}: not a workflow mapping\n")
            found = True
            continue
        for problem in workflow_problems(workflow):
            sys.stderr.write(f"{path}: {problem}\n")
            found = True
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
