"""The set-wide checks and freezing (000 R1-R4, R7, R8, R14)."""

import json
import shutil
from dataclasses import replace

import pytest

from scripts.cases.check import CaseResult, check_app, check_frozen, check_set
from scripts.cases.freeze import FreezeError, freeze
from sentinelpr.cases import APP, CASES

TYPES = ["wrong condition", "off by one", "broken caller", "changed shared data", "wrong error handling"]


@pytest.fixture
def cases(tmp_path):
    """A copy of all the cases, frozen as version 1.0."""
    for name in ("app", "tuning", "final", "answers"):
        ignore = shutil.ignore_patterns("__pycache__", ".pytest_cache")
        shutil.copytree(CASES / name, tmp_path / name, ignore=ignore)
    freeze("1.0", "First version", tmp_path)
    return tmp_path


def texts(problems):
    return [f"{problem.requirement}: {problem.text}" for problem in problems]


def test_a_frozen_set_passes(cases):
    assert check_frozen(cases) == ("1.0", [])


def test_a_set_that_was_never_frozen_fails(cases):
    (cases / "manifest.json").unlink()
    assert texts(check_frozen(cases)[1]) == ["R14: the set isn't frozen yet"]


@pytest.mark.parametrize(
    "name", ["app/splitapp/money.py", "final/c8v3/pr.json", "answers/c8v3/answer.json"]
)
def test_a_change_fails_until_it_is_frozen_again(cases, name):
    (cases / name).write_text((cases / name).read_text() + "\n")
    assert texts(check_frozen(cases)[1]) == [f"R14: changed after version 1.0: {name}"]
    with pytest.raises(FreezeError, match="higher than 1.0"):
        freeze("1.0", "Same version", cases)
    freeze("1.1", "A new line", cases)
    assert check_frozen(cases) == ("1.1", [])
    changelog = (cases / "changelog.md").read_text()
    assert "First version" in changelog and "A new line" in changelog


def test_added_and_removed_files_are_noticed(cases):
    (cases / "final/c8v3/notes.txt").write_text("new")
    (cases / "answers/c8v3/fix.patch").unlink()
    assert texts(check_frozen(cases)[1]) == [
        "R14: removed after version 1.0: answers/c8v3/fix.patch",
        "R14: added after version 1.0: final/c8v3/notes.txt",
    ]


def test_editing_the_manifest_by_hand_is_noticed(cases):
    manifest = json.loads((cases / "manifest.json").read_text())
    (cases / "manifest.json").write_text(json.dumps(manifest | {"version": "1.1"}))
    assert texts(check_frozen(cases)[1]) == ["R14: changelog.md has no matching entry for 1.1"]
    manifest["files"]["app/splitapp/money.py"] = "0"
    (cases / "manifest.json").write_text(json.dumps(manifest))
    assert "R14: changelog.md has no matching entry for 1.0" in texts(check_frozen(cases)[1])


def test_a_damaged_manifest_fails(cases):
    (cases / "manifest.json").write_text("[]")
    assert "can't read manifest.json" in texts(check_frozen(cases)[1])[0]


@pytest.mark.parametrize(
    ("version", "reason"), [("2", "x"), ("v2.0", "x"), ("0.9", "x"), ("1.1", " "), ("1.1", "x")]
)
def test_freezing_is_refused(cases, version, reason):
    """The last one is refused because nothing has changed."""
    before = (cases / "manifest.json").read_text(), (cases / "changelog.md").read_text()
    with pytest.raises(FreezeError):
        freeze(version, reason, cases)
    assert ((cases / "manifest.json").read_text(), (cases / "changelog.md").read_text()) == before


@pytest.fixture
def results():
    """28 results that follow every rule."""
    made = []
    for name, bugs, clean in (("tuning", 6, 2), ("final", 15, 5)):
        for number in range(bugs):
            needs_file = "splitapp/cli.py" if number < 7 else None
            made.append(
                CaseResult(
                    id=f"{name}{number}",
                    set=name,
                    kind="bug",
                    type=TYPES[number % 5],
                    level="hard" if needs_file else "medium",
                    needs_file=needs_file,
                    function=f"splitapp/x.py:{name}{number}",
                )
            )
        made += [CaseResult(f"{name}-clean{number}", name, "clean") for number in range(clean)]
    return made


def test_a_good_set_passes(results, tmp_path):
    assert check_set(results, tmp_path) == []


@pytest.mark.parametrize(
    ("positions", "changes", "expected"),
    [
        ([0], {"kind": "clean"}, "R4: tuning has"),
        ([8], {"id": "tuning0"}, "R4: tuning0 is used 2 times"),
        ([8], {"function": "splitapp/x.py:tuning0"}, "R4: both sets have a bug in"),
        ([8, 9, 10], {"type": "off by one"}, "R7: final has 5 of the type off by one"),
        (range(8, 23), {"type": "off by one"}, "R7: final has only 1 types"),
        ([15, 16, 17, 18], {"level": "easy"}, "R7: final has 4 easy bugs"),
        ([0, 1], {"level": "easy"}, "R7: tuning has 2 easy bugs"),
        ([8], {"level": "medium"}, "R7: final has only 6 hard bugs"),
        ([8], {"needs_file": None}, "R8: final has only 6 that need another file"),
    ],
)
def test_a_set_that_breaks_a_rule_fails(results, tmp_path, positions, changes, expected):
    for position in positions:
        results[position] = replace(results[position], **changes)
    assert any(text.startswith(expected) for text in texts(check_set(results, tmp_path)))


def test_an_answer_without_a_case_fails(results, tmp_path):
    (tmp_path / "old").mkdir()
    assert texts(check_set(results, tmp_path)) == ["R4: the answer old has no case"]


def test_the_app_checks_find_problems(tmp_path):
    app = shutil.copytree(APP, tmp_path / "app")
    assert check_app(app, runs=1) == []
    money = app / "splitapp" / "money.py"
    money.write_text("import package_that_is_missing\n" + money.read_text() + "\n" * 200)
    found = texts(check_app(app, runs=1))
    assert any(text.startswith("R1: the app has 1") for text in found)
    assert "R2: money.py imports package_that_is_missing" in found
    assert any(text.startswith("R1: run 1 of the app") for text in found)
