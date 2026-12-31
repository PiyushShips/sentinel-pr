"""Load the test cases and prepare the folder that the agent works in.

This module never reads the answer key. Only the checking and scoring scripts do.
"""

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parents[1]
CASES = ROOT / "cases"
APP = CASES / "app"
SETS = ("tuning", "final")

_NOT_COPIED = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".DS_Store", "splitapp.json")
_HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class CaseError(Exception):
    """A case can't be loaded or applied."""


@dataclass(frozen=True)
class Case:
    """A pull request against the sample app, as the agent may see it."""

    id: str
    title: str
    description: str
    folder: Path

    @property
    def patch(self) -> Path:
        return self.folder / "change.patch"


@dataclass(frozen=True)
class Diff:
    """Which lines a patch changes. Added lines use the numbers after the patch."""

    added: dict[str, set[int]]
    removed_count: int

    @property
    def changed_count(self) -> int:
        return sum(len(lines) for lines in self.added.values()) + self.removed_count


def load_case(folder: Path) -> Case:
    """Read one case from its folder."""
    try:
        data = json.loads((folder / "pr.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CaseError(f"{folder.name}: can't read pr.json: {error}") from error
    if not isinstance(data, dict) or set(data) != {"id", "title", "description"}:
        raise CaseError(f"{folder.name}: pr.json must have only an id, title and description")
    if not all(isinstance(value, str) and value.strip() for value in data.values()):
        raise CaseError(f"{folder.name}: the id, title and description can't be empty")
    if data["id"] != folder.name:
        raise CaseError(f"{folder.name}: the id in pr.json is {data['id']!r}")
    if not (folder / "change.patch").is_file():
        raise CaseError(f"{folder.name}: change.patch is missing")
    return Case(**data, folder=folder)


def case_folders(cases: Path = CASES) -> list[Path]:
    """Return the folder of every case, tuning cases first."""
    return [
        folder
        for name in SETS
        if (cases / name).is_dir()
        for folder in sorted((cases / name).iterdir())
        if folder.is_dir()
    ]


def prepare_folder(case: Case, destination: Path, app: Path = APP) -> Path:
    """Fill ``destination`` with everything the agent may see, and nothing else.

    It gets ``app/`` with the pull request applied, ``change.patch`` and ``pr.json``.
    """
    shutil.copytree(app, destination / "app", ignore=_NOT_COPIED)
    apply_patch(destination / "app", case.patch)
    shutil.copyfile(case.patch, destination / "change.patch")
    shutil.copyfile(case.folder / "pr.json", destination / "pr.json")
    return destination


def apply_patch(folder: Path, patch: Path) -> None:
    """Apply a patch to a folder, completely or not at all."""
    # Without this, git could find a repository above the folder and skip files silently.
    env = os.environ | {"GIT_CEILING_DIRECTORIES": str(folder.resolve().parent)}
    result = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", str(patch.resolve())],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise CaseError(f"{patch.name} doesn't apply: {result.stderr.strip()}")


def read_diff(text: str) -> Diff:
    """Find the lines that a unified diff adds and removes."""
    added: dict[str, set[int]] = {}
    removed = 0
    file = ""
    line = old_left = new_left = 0
    for row in text.splitlines():
        if old_left or new_left:
            if row.startswith("+"):
                added.setdefault(file, set()).add(line)
                line += 1
                new_left -= 1
            elif row.startswith("-"):
                removed += 1
                old_left -= 1
            elif not row.startswith("\\"):
                line += 1
                old_left -= 1
                new_left -= 1
        elif row.startswith("+++ "):
            file = row.removeprefix("+++ ").removeprefix("b/").split("\t")[0]
        elif match := _HUNK.match(row):
            old_left = int(match[1] or 1)
            line = int(match[2])
            new_left = int(match[3] or 1)
    return Diff(added, removed)
