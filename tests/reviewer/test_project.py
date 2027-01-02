"""The tools find the right lines, and nothing outside the project (004 R1-R6)."""

import ast
import hashlib
import json
import os

import pytest

from scripts.cases.check import ANSWERS
from sentinelpr import project as module
from sentinelpr.cases import APP, CASES, case_folders, load_case, load_project
from sentinelpr.diff import read_diff
from sentinelpr.project import Project, ProjectError

SECRET = "do-not-show-this"


def read(project, path, first=1, last=1_000, lines=300, characters=60_000):
    return project.read_file(path, first, last, lines, characters)


def search(project, text, lines=50, characters=60_000):
    return project.search_code(text, lines, characters)


@pytest.fixture
def folder(tmp_path):
    """A project with everything that must stay out of reach."""
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text(SECRET)
    top = tmp_path / "project"
    (top / "pkg").mkdir(parents=True)
    (top / "pkg/good.py").write_text("one\ntwo\nThree two\n")
    (top / ".env").write_text(SECRET)
    for hidden in (".git", "pkg/.cache"):
        (top / hidden).mkdir()
        (top / hidden / "config").write_text(SECRET)
    (top / "link.py").symlink_to(outside / "secret.py")
    (top / "linked").symlink_to(outside, target_is_directory=True)
    (top / "inside.py").symlink_to(top / ".env")
    (top / "picture.png").write_bytes(b"\x89PNG\xff" + SECRET.encode())
    (top / "zero.txt").write_bytes(b"\0" + SECRET.encode())
    (top / "two\nnames.py").write_text(SECRET)
    (top / "large.txt").write_text(SECRET + "x" * module.MAX_FILE_BYTES)
    os.mkfifo(top / "pipe")
    return top


def test_the_list_has_only_readable_files(folder):
    assert Project.load(folder).paths == ("pkg/good.py",)


@pytest.mark.parametrize(
    "path",
    [
        "../outside/secret.py",
        "pkg/../../outside/secret.py",
        "pkg/../.env",
        "{top}/.env",
        "{top}/pkg/good.py",
        "/etc/hosts",
        ".env",
        "./.env",
        ".git/config",
        "pkg/.cache/config",
        "link.py",
        "linked/secret.py",
        "inside.py",
        "picture.png",
        "zero.txt",
        "two\nnames.py",
        "large.txt",
        "pipe",
        "pkg",
        "",
        "\0",
    ],
)
def test_nothing_else_can_be_read(folder, path):
    result = read(Project.load(folder), path.format(top=folder))
    assert result.problem.startswith("There is no such file")
    assert result.lines == 0
    assert SECRET not in result.text


def test_a_search_finds_nothing_outside(folder):
    result = search(Project.load(folder), SECRET)
    assert (result.text, result.lines) == ("No line has this text.", 0)


def test_the_tools_use_a_copy_and_change_nothing(folder):
    def state():
        files = [path for path in folder.rglob("*") if path.is_file()]
        return {
            str(path): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
            for path in files
        }

    before = state()
    project = Project.load(folder)
    read(project, "pkg/good.py")
    search(project, "two")
    assert state() == before
    (folder / "pkg/good.py").unlink()
    assert read(project, "pkg/good.py").lines == 3


def test_a_part_of_a_file_has_its_real_line_numbers(folder):
    result = read(Project.load(folder), "pkg/good.py", 2, 3)
    assert result.text == "Lines 2-3 of 3.\n2 two\n3 Three two"
    assert (result.lines, result.shortened, result.problem) == (2, False, None)


def test_a_search_gives_the_file_and_line_and_ignores_case(folder):
    result = search(Project.load(folder), "TWO")
    assert result.text == (
        "2 of 2 lines with this text.\npkg/good.py:2: two\npkg/good.py:3: Three two"
    )


def test_a_search_text_is_not_a_pattern():
    project = Project({"a.py": "x = (1)\nx = 1\n"})
    assert search(project, "(1)").lines == 1
    assert search(project, ".*").lines == 0


@pytest.mark.parametrize(
    ("first", "last", "message"),
    [(0, 2, "at least 1"), (-5, -1, "at least 1"), (3, 2, "not after"), (4, 9, "only 3 lines")],
)
def test_a_bad_range_gives_a_message(folder, first, last, message):
    result = read(Project.load(folder), "pkg/good.py", first, last)
    assert message in result.problem
    assert result.lines == 0


@pytest.mark.parametrize("text", ["", "  ", "two\nThree", "two\r"])
def test_a_bad_search_gives_a_message(folder, text):
    assert "one line" in search(Project.load(folder), text).problem


def test_an_empty_file_is_not_an_error():
    assert read(Project({"a.py": ""}), "a.py").text == "The file is empty."


def test_line_numbers_follow_line_breaks_only():
    project = Project({"a.py": "one\x0cstill one\r\ntwo\u2028still two\n\nfour"})
    assert read(project, "a.py", 2, 4).text == "Lines 2-4 of 4.\n2 two\u2028still two\n3 \n4 four"


def test_a_long_read_is_shortened_and_says_how_to_go_on():
    project = Project({"a.py": "".join(f"row {number}\n" for number in range(1, 401))})
    result = read(project, "a.py")
    assert (result.lines, result.shortened) == (300, True)
    assert result.text.startswith("Lines 1-300 of 400. Shortened. Ask again from line 301")
    assert read(project, "a.py", 301, 400).shortened is False


def test_a_long_search_is_shortened():
    project = Project({"a.py": "same\n" * 51})
    result = search(project, "same")
    assert (result.lines, result.shortened) == (50, True)
    assert result.text.startswith("50 of 51 lines with this text. Shortened.")
    assert search(Project({"a.py": "same\n" * 50}), "same").shortened is False


def test_results_end_at_a_whole_line_when_the_room_is_used():
    project = Project({"a.py": "12345678\n" * 3})
    for result in (read(project, "a.py", characters=22), search(project, "1", characters=36)):
        assert (result.lines, result.shortened) == (2, True)
        assert result.text.endswith("12345678")
    for result in (read(project, "a.py", characters=5), search(project, "1", characters=5)):
        assert (result.lines, result.shortened) == (0, True)
        assert "no room" in result.problem


def test_a_very_long_line_is_cut_in_a_search():
    result = search(Project({"a.py": "x" * 5_000}), "x")
    assert result.text.endswith("x [line cut]")
    assert len(result.text) < 400


@pytest.mark.parametrize(("name", "limit"), [("MAX_FILES", 2), ("MAX_TOTAL_BYTES", 5)])
def test_a_project_that_is_too_large_is_refused(tmp_path, monkeypatch, name, limit):
    monkeypatch.setattr(module, name, limit)
    for number in range(2):
        (tmp_path / f"{number}.py").write_text("ab")
    assert len(Project.load(tmp_path).paths) == 2
    (tmp_path / "3.py").write_text("ab")
    with pytest.raises(ProjectError, match="too large"):
        Project.load(tmp_path)


def test_a_case_shows_its_changes():
    case = load_case(CASES / "tuning" / "w3k7")
    project = load_project(case)
    diff = read_diff(case.patch.read_text())
    assert search(project, "def month_report").lines == 1
    assert "def month_report" not in (APP / "splitapp/reports.py").read_text()
    added = min(diff.added["splitapp/reports.py"])
    shown = read(project, "splitapp/reports.py", added, added).text.split("\n")[1]
    block = diff.block_with("splitapp/reports.py", added, added)
    assert shown == f"{added} {block.text_of(added, added)}"


@pytest.mark.parametrize("folder", case_folders(), ids=lambda path: path.name)
def test_no_case_shows_an_answer_or_its_id(folder):
    """Compare everything that can be reached with the answer key."""
    case = load_case(folder)
    project = load_project(case)
    app = {path.relative_to(APP).as_posix() for path in APP.rglob("*") if path.is_file()}
    assert set(project.paths) <= app | set(read_diff(case.patch.read_text()).files)
    assert "splitapp/cli.py" in project.paths

    forbidden = {case.id, "test_hidden", "answer.json", "fix.patch"}
    answer = json.loads((ANSWERS / case.id / "answer.json").read_text())
    if answer["kind"] == "bug":
        forbidden.add(answer["explanation"][:60])
        tree = ast.parse((ANSWERS / case.id / "test_hidden.py").read_text())
        tests = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
        forbidden |= {name for name in tests if name.startswith("test_")}
        assert len(forbidden) >= 6
    for text in forbidden:
        assert search(project, text).lines == 0
        assert not any(text in path for path in project.paths)
