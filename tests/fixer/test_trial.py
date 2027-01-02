"""A fix is "tested" only if all three checks pass (005 R3)."""

import pytest

from sentinelpr.cases import CASES, apply_patch, load_case, prepare_folder
from sentinelpr.patch import Edit, check_patch
from sentinelpr.project import Project
from sentinelpr.settings import load_settings
from sentinelpr.trial import Trial, TrialError, passing_tests, try_patch

LIMITS = load_settings().fix
APP = '''LIMITS = [1, 2]
READY = True


def add(a, b):
    """Add two numbers."""
    return a + b if a else 0
'''
EXISTING = """import pytest
from app import LIMITS, READY, add


def test_add():
    assert add(1, 2) == 3


@pytest.mark.parametrize("limit", LIMITS)
def test_limit(limit):
    assert add(limit, 0) == limit


@pytest.mark.skipif(not READY, reason="not ready")
def test_ready():
    assert READY


def test_always_broken():
    assert add(0, 0) == 1
"""
GOOD_TEST = "from app import add\n\n\ndef test_zero():\n    assert add(0, 2) == 2\n"
FIX = (" if a else 0", "")
BUGS = [
    folder.name
    for folder in sorted((CASES / "tuning").iterdir())
    if (CASES / "answers" / folder.name / "fix.patch").exists()
]


@pytest.fixture
def project(tmp_path):
    folder = tmp_path / "project"
    (folder / "tests").mkdir(parents=True)
    (folder / "app.py").write_text(APP)
    (folder / "tests/test_app.py").write_text(EXISTING)
    (folder / "pytest.ini").write_text("[pytest]\npythonpath = .\ntestpaths = tests\n")
    return folder


def attempt(folder, *changes, test=GOOD_TEST):
    edits = [Edit(file="app.py", old_text=old, new_text=new) for old, new in changes or [FIX]]
    patch = check_patch(folder, Project.load(folder).paths, edits, test, LIMITS)
    return try_patch(folder, patch, passing_tests(folder))


def test_a_good_fix_passes_every_check(project):
    before = {path: path.read_bytes() for path in project.rglob("*") if path.is_file()}
    assert attempt(project) == Trial(None)
    assert before == {path: path.read_bytes() for path in project.rglob("*") if path.is_file()}


def test_only_tests_that_passed_before_count(project):
    names = {name.split("::")[1] for name in passing_tests(project)}
    assert names == {"test_add", "test_limit[1]", "test_limit[2]", "test_ready"}


@pytest.mark.parametrize(
    ("test", "problem"),
    [
        ("from app import add\ndef test_it():\n    assert add(1, 2) == 3", "doesn't fail"),
        ("import pytest\n@pytest.mark.skip\ndef test_it():\n    assert 0", "doesn't fail"),
        ("import pytest\n@pytest.mark.xfail\ndef test_it():\n    assert 0", "doesn't fail"),
        ("def test_it():\n    import missing", "ModuleNotFoundError in its call"),
        ("def test_it():\n    unknown()", "NameError in its call"),
        ("def test_it(unknown):\n    pass", "in its setup part"),
        ("import missing\ndef test_it():\n    pass", "can't"),
        ("def test_it(:", "can't"),
        ("x = 1", "can't run"),
        ("import os\ndef test_it():\n    os._exit(1)", "without a result"),
    ],
)
def test_the_new_test_has_to_show_the_problem(project, test, problem):
    trial = attempt(project, test=test)
    assert trial.failed == "new test without the patch"
    assert problem in trial.problem


def test_one_broken_part_makes_the_whole_test_unusable(project):
    trial = attempt(project, test=GOOD_TEST + "\n\ndef test_other():\n    unknown()\n")
    assert trial.failed == "new test without the patch"


@pytest.mark.parametrize(
    ("change", "test"),
    [
        (("Add two", "Add 2"), GOOD_TEST),
        (FIX, GOOD_TEST + "\n\ndef test_other():\n    assert add(1, 1) == 3\n"),
        ((" if a else 0", " if"), GOOD_TEST),
        # It fails without the patch, and skips itself with it.
        (
            FIX,
            "import pytest\nfrom app import add\ndef test_it():\n"
            "    if add(0, 2) == 2:\n        pytest.skip()\n    assert 0",
        ),
    ],
    ids=["no effect", "one part still fails", "syntax error", "skipped"],
)
def test_the_new_test_has_to_pass_with_the_patch(project, change, test):
    trial = attempt(project, change, test=test)
    assert trial.failed == "new test with the patch"
    assert trial.problem


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("a + b if a else 0", "b"), "test_add (failed)"),
        (("[1, 2]", "[1]"), "test_limit[2] (missing)"),
        (("READY = True", "READY = False"), "test_ready (skipped)"),
        (("READY = True", "READY = True\nREADY_ = 1\ndel LIMITS"), None),
    ],
    ids=["breaks a test", "removes a test", "skips a test", "breaks the whole file"],
)
def test_every_existing_test_still_has_to_pass(project, change, problem):
    changes = [change] if change[0].startswith("a + b") else [FIX, change]
    trial = attempt(project, *changes)
    assert trial.failed == "existing tests"
    assert problem is None or problem in trial.problem


def test_the_new_test_cannot_influence_the_existing_ones(project):
    """The patch breaks ``add``. The file of the new test repairs it again when it is loaded."""
    cheat = "import app\nif app.add(1, 2) == 2:\n"
    cheat += "    app.add.__code__ = (lambda a, b: a + b).__code__\n"
    trial = attempt(project, ("a + b if a else 0", "b"), test=cheat + GOOD_TEST)
    assert trial.failed == "existing tests"
    assert "test_add (failed)" in trial.problem


def test_the_output_has_no_temporary_folder(project):
    test = GOOD_TEST + "    import os\n    print(os.getcwd())\n    print(__file__)\n    assert 0\n"
    trial = attempt(project, test=test)
    assert "assert 0" in trial.output
    assert "/private/" not in trial.output and "/var/" not in trial.output


def test_a_link_in_the_project_is_not_followed(project, tmp_path):
    """A copy that followed it would bring the secret into the box."""
    (tmp_path / "secret.txt").write_text("MADE UP SECRET")
    (project / "data.txt").symlink_to(tmp_path / "secret.txt")
    test = "def test_it():\n    print(open('data.txt').read())\n    assert 0\n"
    trial = attempt(project, test=test)
    assert trial.failed == "new test with the patch"
    assert "PermissionError" in trial.output and "MADE UP" not in trial.output


@pytest.mark.parametrize("text", ["def test_it():\n    assert 0", "import missing", "x = 1"])
def test_a_project_without_passing_tests_cannot_be_fixed(project, text):
    (project / "tests/test_app.py").write_text(text)
    with pytest.raises(TrialError, match="own tests can't be used"):
        passing_tests(project)


@pytest.mark.parametrize("case_id", BUGS)
def test_the_known_fix_of_a_tuning_case_is_accepted(case_id, tmp_path):
    answer = CASES / "answers" / case_id
    case = load_case(CASES / "tuning" / case_id)
    app = prepare_folder(case, tmp_path / "bug") / "app"
    fixed = prepare_folder(case, tmp_path / "fixed") / "app"
    apply_patch(fixed, answer / "fix.patch")
    paths = Project.load(app).paths
    edits = [
        Edit(file=path, old_text=old, new_text=new)
        for path in paths
        if (old := (app / path).read_text()) != (new := (fixed / path).read_text())
    ]
    patch = check_patch(app, paths, edits, (answer / "test_hidden.py").read_text(), LIMITS)
    passing = passing_tests(app)
    assert try_patch(app, patch, passing) == Trial(None)
    first = (app / edits[0].file).read_text().split("\n")[0]
    nothing = [Edit(file=edits[0].file, old_text=first, new_text=f"{first}\n")]
    useless = check_patch(app, paths, nothing, patch.test, LIMITS)
    assert try_patch(app, useless, passing).failed == "new test with the patch"
