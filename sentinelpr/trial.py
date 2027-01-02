"""One try: does the new test show the problem, and does the patch solve it (005 R3)?

Every run is in the box, on a copy. The project itself is only read.
"""

import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from sentinelpr.box import BoxRun, run_tests
from sentinelpr.patch import Patch, apply_to

# With these errors, a test fails because it is broken, and says nothing about the code.
BROKEN_TEST = {
    "ImportError",
    "ModuleNotFoundError",
    "SyntaxError",
    "IndentationError",
    "TabError",
    "NameError",
    "UnboundLocalError",
}
MAX_NAMES = 5
_NOT_COPIED = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", ".venv")

Check = Literal["new test without the patch", "new test with the patch", "existing tests"]


class TrialError(Exception):
    """No patch can be tried on this project."""


@dataclass(frozen=True)
class Trial:
    """The result of one try. ``failed`` is the first check that failed, or None if all passed."""

    failed: Check | None
    problem: str | None = None
    output: str = ""


def passing_tests(project: Path) -> frozenset[str]:
    """Return the tests that pass now, and so have to pass after every patch."""
    with copy_of(project) as copy:
        run = run_tests(copy)
    passed = frozenset(name for name, test in run.tests.items() if test.outcome == "passed")
    if run.problem or not passed:
        reason = run.problem or "No test passes"
        raise TrialError(f"The project's own tests can't be used. {reason}")
    return passed


def try_patch(project: Path, patch: Patch, passing: frozenset[str]) -> Trial:
    """Run the new test without and with the patch, and then all existing tests."""
    with copy_of(project) as copy:
        _add_test(copy, patch)
        before = run_tests(copy, patch.test_file)
        problem = _shows_the_problem(before)
        if problem:
            return Trial("new test without the patch", problem, _clean(before.output, copy))
    with copy_of(project) as copy:
        apply_to(copy, patch)
        _add_test(copy, patch)
        after = run_tests(copy, patch.test_file)
        problem = after.problem or _not_passed(frozenset(before.tests), after)
        if problem:
            return Trial("new test with the patch", problem, _clean(after.output, copy))
        # The new test is gone here, so it can't influence the others.
        (copy / patch.test_file).unlink()
        existing = run_tests(copy)
        problem = existing.problem or _not_passed(passing, existing)
        if problem:
            return Trial("existing tests", problem, _clean(existing.output, copy))
    return Trial(None)


@contextmanager
def copy_of(project: Path) -> Iterator[Path]:
    """Give a copy that is deleted afterwards. A link stays a link, and isn't followed."""
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary).resolve() / "project"
        shutil.copytree(project, copy, symlinks=True, ignore=_NOT_COPIED)
        yield copy


def _add_test(copy: Path, patch: Patch) -> None:
    # "x" refuses a file or link that is already there.
    with (copy / patch.test_file).open("x", encoding="utf-8", newline="\n") as file:
        file.write(patch.test)


def _shows_the_problem(run: BoxRun) -> str | None:
    """Say why this run doesn't show a problem in the code, or return None if it does."""
    if run.problem:
        return run.problem
    failed = {name: test for name, test in run.tests.items() if test.outcome == "failed"}
    for name, test in failed.items():
        if test.phase != "call" or test.error in BROKEN_TEST:
            return f"{name} doesn't work: {test.error} in its {test.phase} part"
    if not failed:
        return "The new test doesn't fail, so it doesn't show the problem"
    return None


def _not_passed(wanted: frozenset[str], run: BoxRun) -> str | None:
    """Name the tests that didn't pass. A test that is skipped or gone didn't pass either."""
    bad = []
    for name in sorted(wanted):
        test = run.tests.get(name)
        if test is None or test.outcome != "passed":
            bad.append(f"{name} ({'missing' if test is None else test.outcome})")
    if not bad:
        return None
    more = f" and {len(bad) - MAX_NAMES} more" if len(bad) > MAX_NAMES else ""
    return f"These tests don't pass: {', '.join(bad[:MAX_NAMES])}{more}"


def _clean(output: str, copy: Path) -> str:
    """Take out the temporary folder, which says nothing and is different each time."""
    return output.replace(f"{copy}/", "").replace(str(copy), "the project")
