"""The checker accepts good cases and rejects broken ones (000 R5-R11, R13, R15)."""

import json
import shutil
from difflib import unified_diff
from pathlib import Path

import pytest

from scripts.cases.check import ANSWERS, check_case, main
from sentinelpr.cases import APP, CASES, case_folders, load_case, prepare_folder

ID = "w3k7"


class Example:
    """A copy of a good case that a test can break."""

    def __init__(self, folder: Path):
        self.app = shutil.copytree(APP, folder / "app")
        self.case = shutil.copytree(CASES / "tuning" / ID, folder / "tuning" / ID)
        self.answers = folder / "answers"
        self.answer = shutil.copytree(ANSWERS / ID, self.answers / ID)

    def edit(self, path: Path, **changes):
        path.write_text(json.dumps(json.loads(path.read_text()) | changes))

    def problems(self) -> list[tuple[str, str]]:
        result = check_case(self.case, self.answers, self.app)
        return [(problem.requirement, problem.text) for problem in result.problems]

    def assert_rejected(self, requirement: str, text: str):
        """It is rejected for this reason, and for no other requirement."""
        problems = self.problems()
        assert {found for found, _ in problems} == {requirement}, problems
        assert any(text in found for _, found in problems), problems


@pytest.fixture
def example(tmp_path):
    return Example(tmp_path)


def test_every_case_passes_and_the_report_is_saved(tmp_path):
    report = tmp_path / "report.json"
    assert main(["--report", str(report)]) == 0
    data = json.loads(report.read_text())
    assert data["passed"] == data["total"] == len(case_folders())
    assert data["git_commit"]


def test_the_unchanged_example_passes(example):
    assert example.problems() == []


def test_rejects_a_hidden_test_that_passes_with_the_bug(example):
    (example.answer / "test_hidden.py").write_text("def test_nothing():\n    assert True\n")
    example.assert_rejected("R10", "passes with the bug")


def test_rejects_a_hidden_test_with_an_import_error(example):
    (example.answer / "test_hidden.py").write_text("import splitapp.missing\n")
    example.assert_rejected("R10", "can't be imported")


def test_rejects_an_import_error_inside_the_hidden_test(example):
    (example.answer / "test_hidden.py").write_text("def test_x():\n    import splitapp.missing\n")
    example.assert_rejected("R10", "expected only AssertionError")


def test_rejects_a_setup_error_in_the_hidden_test(example):
    (example.answer / "test_hidden.py").write_text("def test_x(missing_fixture): pass\n")
    example.assert_rejected("R10", "setup")


def test_rejects_a_fix_that_does_not_work(example, tmp_path):
    write_fix(example, tmp_path, '"%B %Y"', "'%B %Y'")
    example.assert_rejected("R10", "fails after the fix")


def test_rejects_a_fix_that_breaks_existing_tests(example, tmp_path):
    write_fix(example, tmp_path, "spending_report(group, start, next_month)", '"Total: ₹20.00"')
    problems = example.problems()
    assert any("breaks existing tests" in text for _, text in problems)


def test_rejects_a_bug_that_the_existing_tests_catch(example):
    shutil.copyfile(example.answer / "test_hidden.py", example.app / "tests" / "test_months.py")
    (example.answer / "test_hidden.py").write_text(
        (example.answer / "test_hidden.py").read_text() + "\n# not the same text\n"
    )
    example.assert_rejected("R11", "existing tests don't pass")


def test_rejects_a_bug_line_outside_the_diff(example):
    example.edit(example.answer / "answer.json", lines=[1, 1])
    example.assert_rejected("R6", "aren't all added")


def test_rejects_the_wrong_function(example):
    example.edit(example.answer / "answer.json", function="member_report")
    example.assert_rejected("R6", "aren't inside")


def test_rejects_a_patch_that_does_not_apply(example):
    (example.app / "splitapp" / "reports.py").write_text("# rewritten\n")
    example.assert_rejected("R5", "doesn't apply")


def test_rejects_a_change_that_is_too_small(example):
    patch = "--- a/pytest.ini\n+++ b/pytest.ini\n@@ -3 +3,2 @@\n pythonpath = .\n+addopts = -q\n"
    (example.case / "change.patch").write_text(patch)
    assert ("R5", "changes 1 lines, not 10-150") in example.problems()


@pytest.mark.parametrize("title", ["Month report (bug)", "Add a planted change", "clean_case one"])
def test_rejects_a_hint_in_the_title(example, title):
    example.edit(example.case / "pr.json", title=title)
    example.assert_rejected("R9", "pr.json contains the hint")


def test_rejects_a_hint_in_the_code_or_a_file_name(example):
    (example.app / "tests" / "test_bug.py").write_text("# TODO\n")
    example.assert_rejected("R9", "test_bug.py contains the hint")


def test_rejects_an_answer_in_the_agent_folder(example):
    shutil.copyfile(example.answer / "answer.json", example.app / "notes.txt")
    problems = example.problems()
    assert ("R13", "app/notes.txt contains answer.json") in problems
    assert ("R13", "app/notes.txt contains the explanation") in problems


@pytest.mark.parametrize(
    ("changes", "requirement"),
    [
        ({"type": "typo"}, "R7"),
        ({"level": "tricky"}, "R7"),
        ({"needs_file": "splitapp/expenses.py"}, "R7"),
        ({"needs_file": "splitapp/none.py", "level": "hard"}, "R8"),
        ({"expected_failure": "ImportError"}, "R10"),
        ({"extra": 1}, "R6"),
        ({"lines": [5]}, "R6"),
    ],
)
def test_rejects_a_bad_answer_key(example, changes, requirement):
    example.edit(example.answer / "answer.json", **changes)
    example.assert_rejected(requirement, "")


def write_fix(example: Example, tmp_path: Path, old: str, new: str) -> None:
    """Replace the fix with one that only swaps ``old`` for ``new`` in reports.py."""
    prepared = prepare_folder(load_case(example.case), tmp_path / "prepared", example.app)
    before = (prepared / "app/splitapp/reports.py").read_text()
    after = before.replace(old, new)
    assert after != before
    name = "splitapp/reports.py"
    lines = unified_diff(
        before.splitlines(True), after.splitlines(True), f"a/{name}", f"b/{name}"
    )
    (example.answer / "fix.patch").write_text("".join(lines))
