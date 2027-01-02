"""Load the test cases and prepare the folder that the agent works in.

This module never reads the answer key. Only the checking and scoring scripts do.
"""

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sentinelpr.project import Project

ROOT = Path(__file__).parents[1]
CASES = ROOT / "cases"
APP = CASES / "app"
SETS = ("tuning", "final")

_NOT_COPIED = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".DS_Store", "splitapp.json")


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


def load_project(case: Case) -> Project:
    """Return the app with the pull request applied. The case ID and the patch aren't in it."""
    with tempfile.TemporaryDirectory() as temporary:
        return Project.load(prepare_folder(case, Path(temporary) / "work") / "app")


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
