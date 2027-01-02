"""Check what the model wants to change, before any of it is used (005 R2).

A patch is a list of replacements. Each names the exact old text, so nothing has to be guessed.
"""

import difflib
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict

from sentinelpr.settings import Fix

TEST_NAME = "test_sentinelpr_fix"
_TEST_FOLDERS = {"test", "tests"}
_TEST_SETTINGS = {
    "conftest.py",
    "pytest.ini",
    "pytest.toml",
    "pyproject.toml",
    "setup.cfg",
    "tox.ini",
}


class PatchError(Exception):
    """The patch or the test isn't allowed. The text says why, and the model may read it."""


class Edit(BaseModel):
    """Replace a text that is in the file exactly once."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    file: str
    old_text: str
    new_text: str


@dataclass(frozen=True)
class Patch:
    """A patch that passed every check. ``files`` holds the whole new content of each file."""

    files: Mapping[str, bytes]
    diff: str
    changed_lines: int
    test_file: str
    test: str


def check_patch(
    folder: Path, paths: Sequence[str], edits: Sequence[Edit], test: str, limits: Fix
) -> Patch:
    """Return the patch, or raise PatchError. ``paths`` are the files that the agent could read."""
    by_file: dict[str, list[Edit]] = {}
    for edit in edits:
        _check_text(edit.old_text, "The old text")
        _check_text(edit.new_text, "The new text")
        by_file.setdefault(edit.file, []).append(edit)
    if not by_file:
        raise PatchError("The patch changes nothing")
    if len(by_file) > limits.max_changed_files:
        raise PatchError(
            f"The patch changes {len(by_file)} files. The limit is {limits.max_changed_files}"
        )
    for path in by_file:
        _check_file(path, paths)

    files, diffs = {}, []
    changed = 0
    for path, wanted in by_file.items():
        old, line_end = _read(folder / path, path)
        new = _replace(old, wanted, path)
        rows = list(_diff(path, old, new))
        changed += sum(row[0] in "+-" for row in rows[2:])
        diffs += rows
        files[path] = new.replace("\n", line_end).encode("utf-8")
    if changed > limits.max_changed_lines:
        raise PatchError(
            f"The patch adds and removes {changed} lines. The limit is {limits.max_changed_lines}"
        )
    return Patch(files, "".join(diffs), changed, new_test_file(folder), _check_test(test, limits))


def apply_to(copy: Path, patch: Patch) -> None:
    """Write the changed files. Use this only on a copy of the same project."""
    for path, content in patch.files.items():
        (copy / path).write_bytes(content)


def _check_file(path: str, paths: Sequence[str]) -> None:
    # The list has only normal files inside the project, so ``..``, links and absolute paths fail.
    if path not in paths:
        raise PatchError(f"{path!r} isn't in the list of files. A patch can't add files")
    *folders, name = PurePosixPath(path.casefold()).parts
    if (
        _TEST_FOLDERS & set(folders)
        or name in _TEST_SETTINGS
        or (name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")))
    ):
        raise PatchError(f"{path!r} belongs to the tests, which a patch can't change")
    if any(part.startswith(".") for part in (*folders, name)):
        raise PatchError(f"{path!r} is hidden, and a patch can't change it")


def _check_text(text: str, name: str) -> None:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise PatchError(f"{name} has characters that can't be saved") from None
    if "\0" in text or "\r" in text:
        raise PatchError(f"{name} has control characters")


def _read(place: Path, path: str) -> tuple[str, str]:
    """Return the text with ``\\n`` only, as the agent saw it, and the line end of the file."""
    text = place.read_bytes().decode("utf-8")
    windows = text.count("\r\n")
    if windows not in (0, text.count("\n")) or text.count("\r") != windows:
        raise PatchError(f"{path!r} mixes different line ends, so it can't be changed safely")
    return text.replace("\r\n", "\n"), "\r\n" if windows else "\n"


def _replace(text: str, edits: Sequence[Edit], path: str) -> str:
    """Make all replacements at once, so that one can't change what another looks for."""
    places = []
    for edit in edits:
        if not edit.old_text.strip():
            raise PatchError(f"An old text for {path!r} is empty")
        start = text.find(edit.old_text)
        if start < 0:
            raise PatchError(f"An old text isn't in {path!r}. Copy it exactly, without numbers")
        if text.find(edit.old_text, start + 1) >= 0:
            raise PatchError(f"An old text is in {path!r} more than once. Add lines around it")
        places.append((start, start + len(edit.old_text), edit.new_text))
    places.sort()
    if any(first[1] > second[0] for first, second in zip(places, places[1:], strict=False)):
        raise PatchError(f"Two old texts for {path!r} overlap")
    new = text
    for start, end, wanted in reversed(places):
        new = new[:start] + wanted + new[end:]
    if new == text:
        raise PatchError(f"The patch leaves {path!r} as it was")
    return new


def _diff(path: str, old: str, new: str) -> list[str]:
    """Return a normal diff, which git can apply."""
    rows = []
    for row in difflib.unified_diff(_lines(old), _lines(new), f"a/{path}", f"b/{path}"):
        rows.append(row if row.endswith("\n") else f"{row}\n\\ No newline at end of file\n")
    return rows


def _lines(text: str) -> list[str]:
    """Split at line breaks only. ``splitlines`` also splits at other characters."""
    parts = text.split("\n")
    return [f"{part}\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _check_test(test: str, limits: Fix) -> str:
    _check_text(test, "The new test")
    if not test.strip():
        raise PatchError("There is no new test")
    lines = len(_lines(test))
    if lines > limits.max_test_lines:
        raise PatchError(f"The new test has {lines} lines. The limit is {limits.max_test_lines}")
    return test if test.endswith("\n") else f"{test}\n"


def new_test_file(folder: Path) -> str:
    """Choose a new file for the test, next to the other tests if they have a normal folder."""
    tests = folder / "tests"
    parent = "tests/" if tests.is_dir() and not tests.is_symlink() else ""
    number = 1
    while True:
        name = f"{parent}{TEST_NAME}{'' if number == 1 else f'_{number}'}.py"
        if not os.path.lexists(folder / name):
            return name
        number += 1
