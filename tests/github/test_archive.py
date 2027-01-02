"""A downloaded archive gives only normal text files of the project, all in memory (004 R16)."""

import builtins
import os
import tarfile

import pytest

from sentinelpr import project
from sentinelpr.project import Project, ProjectError
from tests.github.conftest import archive

SECRET = "the secret text"


def test_normal_files_are_loaded_without_the_top_folder():
    data = archive({"a.py": "one\r\ntwo\n", "pkg/b.py": "three\n", "empty.py": ""})
    loaded = Project.from_archive(data)
    assert loaded.paths == ("a.py", "empty.py", "pkg/b.py")
    assert loaded.text_of("a.py") == "one\ntwo\n"


@pytest.mark.parametrize(
    "name",
    [
        "../out.py",
        "pkg/../../out.py",
        "pkg/./out.py",
        "/etc/out.py",
        "pkg//out.py",
        ".env",
        ".git/config",
        "pkg/.hidden/out.py",
        "a\nb.py",
    ],
)
def test_outside_and_hidden_paths_are_left_out(name):
    loaded = Project.from_archive(archive({name: SECRET, "good.py": "fine\n"}))
    assert loaded.paths == ("good.py",)
    assert loaded.search_code(SECRET, 50, 1_000).lines == 0


@pytest.mark.parametrize("top", ["../", "/", ".git/", ""])
def test_a_strange_top_folder_gives_nothing(top):
    assert Project.from_archive(archive({"out.py": SECRET}, top=top)).paths == ()


@pytest.mark.parametrize(
    "kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.DIRTYPE]
)
def test_links_and_special_files_are_left_out(kind):
    links = [("link.py", kind, "/etc/passwd"), ("near.py", kind, "owner-demo-0000000/.env")]
    loaded = Project.from_archive(archive({"good.py": "fine\n", ".env": SECRET}, links=links))
    assert loaded.paths == ("good.py",)


def test_other_content_and_large_files_are_left_out():
    files = {
        "nul.py": b"a\0b",
        "latin.py": b"\xe9",
        "large.py": "x" * (project.MAX_FILE_BYTES + 1),
        "limit.py": "x" * project.MAX_FILE_BYTES,
    }
    assert Project.from_archive(archive(files)).paths == ("limit.py",)


@pytest.mark.parametrize(("name", "limit"), [("MAX_FILES", 2), ("MAX_TOTAL_BYTES", 8)])
def test_the_limits_are_the_same_as_for_a_folder(monkeypatch, name, limit):
    monkeypatch.setattr(project, name, limit)
    files = {"a.py": "one\n", "b.py": "two\n"}
    assert len(Project.from_archive(archive(files)).paths) == 2
    with pytest.raises(ProjectError, match="too large"):
        Project.from_archive(archive(files | {"c.py": "three\n"}))


def test_a_small_archive_cannot_unpack_without_end(monkeypatch):
    """The large file is left out anyway, but skipping it also means unpacking it."""
    monkeypatch.setattr(project, "MAX_UNPACKED_BYTES", 1_000_000)
    data = archive({"zeros.bin": bytes(5_000_000), "good.py": "fine\n"})
    assert len(data) < 10_000
    with pytest.raises(ProjectError, match="too large.*unpacked"):
        Project.from_archive(data)


@pytest.mark.parametrize(
    "data",
    [b"", b"not an archive", archive({"a.py": "one\n"})[:-20], archive({"a.py": "one\n"}, mode="w")],
)
def test_a_broken_archive_is_an_error(data):
    with pytest.raises(ProjectError, match="can't be read"):
        Project.from_archive(data)


def test_nothing_is_written_to_disk(monkeypatch):
    data = archive({"a.py": "one\n", "../b.py": "two\n"})

    def refuse(*args, **kwargs):
        raise AssertionError("A file was opened")

    for place, name in ((builtins, "open"), (os, "open"), (os, "mkdir"), (os, "symlink")):
        monkeypatch.setattr(place, name, refuse)
    assert Project.from_archive(data).paths == ("a.py",)
