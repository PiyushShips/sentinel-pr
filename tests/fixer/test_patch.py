"""What a patch may change is checked before anything runs (005 R2)."""

import subprocess

import pytest

from sentinelpr.patch import Edit, PatchError, apply_to, check_patch
from sentinelpr.project import Project
from sentinelpr.settings import load_settings

LIMITS = load_settings().fix
TEST = "def test_it():\n    assert True\n"
CODE = "def add(a, b):\n    return a - b\n\n\ndef twice(a):\n    return a + a\n"
OTHER = (
    "tests/test_app.py",
    "tests/helpers.py",
    "pkg/tests/data.py",
    "pkg/Test/data.py",
    "test_top.py",
    "pkg/app_test.py",
    "conftest.py",
    "pkg/conftest.py",
    "pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    "tox.ini",
)


@pytest.fixture
def folder(tmp_path):
    top = tmp_path / "project"
    for name in ("app.py", "b.py", "c.py", "d.py", ".env", ".github/workflows/x.yml", *OTHER):
        path = top / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(CODE)
    (tmp_path / "outside.py").write_text(CODE)
    (top / "link.py").symlink_to(tmp_path / "outside.py")
    return top


def edit(old="return a - b", new="return a + b", file="app.py"):
    return Edit(file=file, old_text=old, new_text=new)


def check(folder, *edits, test=TEST, **changes):
    limits = LIMITS.model_copy(update=changes)
    return check_patch(folder, Project.load(folder).paths, edits or [edit()], test, limits)


def test_a_good_patch_gives_the_new_file_and_a_diff(folder, tmp_path):
    before = {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    patch = check(folder, edit(), edit("return a + a", "return 2 * a"), edit(file="b.py"))
    assert set(patch.files) == {"app.py", "b.py"}
    new = CODE.replace("a - b", "a + b").replace("a + a", "2 * a")
    assert patch.files["app.py"].decode() == new
    assert patch.changed_lines == 6
    assert patch.test_file == "tests/test_sentinelpr_fix.py"
    assert before == {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    (tmp_path / "x.patch").write_text(patch.diff)
    subprocess.run(["git", "apply", str(tmp_path / "x.patch")], cwd=folder, check=True)
    assert (folder / "app.py").read_text() == new


@pytest.mark.parametrize(
    "path",
    [
        *OTHER,
        ".env",
        ".github/workflows/x.yml",
        "link.py",
        "new.py",
        "../outside.py",
        "pkg/../app.py",
        "./app.py",
        "APP.py",
        "",
    ],
)
def test_other_files_cannot_be_changed(folder, path):
    with pytest.raises(PatchError, match="isn't in the list|belongs to the tests|is hidden"):
        check(folder, edit(file=path))
    with pytest.raises(PatchError, match="isn't in the list"):
        check(folder, edit(file=str(folder / (path or "app.py"))))


def test_a_hidden_file_is_refused_even_if_it_is_listed(folder):
    with pytest.raises(PatchError, match="is hidden"):
        check_patch(folder, [".env"], [edit(file=".env")], TEST, LIMITS)


@pytest.mark.parametrize(
    ("edits", "problem"),
    [
        ([edit("return b")], "isn't in 'app.py'"),
        ([edit("2     return a - b")], "isn't in 'app.py'"),
        ([edit("return a")], "more than once"),
        ([edit("")], "is empty"),
        ([edit(" \n")], "is empty"),
        ([edit(new="return a - b")], "leaves 'app.py' as it was"),
        ([edit(), edit()], "overlap"),
        ([edit("def add(a, b):\n    return"), edit("return a - b")], "overlap"),
        ([edit(new="\0")], "control characters"),
        ([edit(new="a\rb")], "control characters"),
        ([edit(new="\ud800")], "can't be saved"),
    ],
)
def test_an_unclear_replacement_is_refused(folder, edits, problem):
    with pytest.raises(PatchError, match=problem):
        check(folder, *edits)


def test_an_old_text_that_overlaps_itself_is_not_clear(folder):
    (folder / "app.py").write_text("x = 'aaa'\n")
    with pytest.raises(PatchError, match="more than once"):
        check(folder, edit("aa", "b"))


def test_a_patch_without_changes_is_refused(folder):
    with pytest.raises(PatchError, match="changes nothing"):
        check_patch(folder, ["app.py"], [], TEST, LIMITS)


def test_replacements_do_not_see_each_other(folder):
    patch = check(folder, edit("a - b", "a + a"), edit("a + a", "a - b"))
    assert patch.files["app.py"].decode() == CODE.replace("a - b", "?").replace(
        "a + a", "a - b"
    ).replace("?", "a + a")


def test_the_number_of_files_is_limited(folder):
    three = [edit(file=name) for name in ("app.py", "b.py", "c.py")]
    assert len(check(folder, *three).files) == 3
    with pytest.raises(PatchError, match="changes 4 files. The limit is 3"):
        check(folder, *three, edit(file="d.py"))


def test_the_number_of_lines_is_limited(folder):
    """One line goes, so 49 can come."""
    lines = "return 1\n" + "    x = 1\n" * 47
    assert check(folder, edit(new=lines + "    x = 1")).changed_lines == 50
    with pytest.raises(PatchError, match="adds and removes 51 lines"):
        check(folder, edit(new=lines + "    x = 1\n    x = 1"))


def test_lines_of_all_files_count_together(folder):
    with pytest.raises(PatchError, match="adds and removes 4 lines"):
        check(folder, edit(), edit(file="b.py"), max_changed_lines=3)


@pytest.mark.parametrize("line", ["--- a", "+++ b", "++", "--"])
def test_lines_that_look_like_a_diff_are_counted(folder, line):
    assert check(folder, edit(new=f"return 1\n{line}")).changed_lines == 3


def test_the_size_of_the_test_is_limited(folder):
    assert check(folder, test="x = 1\n" * 80).test == "x = 1\n" * 80
    with pytest.raises(PatchError, match="has 81 lines"):
        check(folder, test="x = 1\n" * 81)
    for empty in ("", " \n"):
        with pytest.raises(PatchError, match="no new test"):
            check(folder, test=empty)
    with pytest.raises(PatchError, match="control characters"):
        check(folder, test="x\0")


def test_the_new_test_never_replaces_a_file(folder, tmp_path):
    (folder / "tests/test_sentinelpr_fix.py").symlink_to(tmp_path / "missing")
    assert check(folder).test_file == "tests/test_sentinelpr_fix_2.py"


def test_the_new_test_does_not_go_through_a_link(tmp_path):
    (tmp_path / "project").mkdir()
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "project/app.py").write_text(CODE)
    (tmp_path / "project/tests").symlink_to(tmp_path / "elsewhere")
    assert check(tmp_path / "project").test_file == "test_sentinelpr_fix.py"


def test_the_line_ends_of_a_file_stay(folder):
    (folder / "app.py").write_bytes(CODE.replace("\n", "\r\n").encode())
    patch = check(folder, edit("def add(a, b):\n    return a - b", "def add(a, b):\n    return 1"))
    apply_to(folder, patch)
    new = CODE.replace("a - b", "1").replace("\n", "\r\n").encode()
    assert (folder / "app.py").read_bytes() == new
    (folder / "app.py").write_bytes(CODE.encode() + b"x = 1\r\n")
    with pytest.raises(PatchError, match="mixes different line ends"):
        check(folder)


def test_a_file_without_a_last_line_break_gives_a_good_diff(folder, tmp_path):
    (folder / "app.py").write_text("x = 1")
    (tmp_path / "x.patch").write_text(check(folder, edit("x = 1", "x = 2")).diff)
    subprocess.run(["git", "apply", str(tmp_path / "x.patch")], cwd=folder, check=True)
    assert (folder / "app.py").read_text() == "x = 2"
