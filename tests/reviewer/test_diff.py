"""Reading a diff and showing it with line numbers (001 R2)."""

import re
import socket

import pytest

from sentinelpr.cases import CASES, load_case, prepare_folder
from sentinelpr.diff import DiffError, read_diff, show_with_numbers

TUNING = sorted((CASES / "tuning").iterdir())
SMALL = """diff --git a/x.py b/x.py
--- a/x.py
+++ b/x.py
@@ -1,3 +1,3 @@
 one
-two
+TWO
 three
@@ -20 +20,2 @@ def later():
 twenty
+more
--- a/y.py
+++ b/y.py
@@ -0,0 +1 @@
+first
"""


def test_the_network_is_blocked():
    with pytest.raises(RuntimeError, match="blocked"):
        socket.create_connection(("127.0.0.1", 9))


@pytest.mark.parametrize("folder", TUNING, ids=lambda folder: folder.name)
def test_every_number_matches_the_file_after_the_change(folder, tmp_path):
    case = load_case(folder)
    app = prepare_folder(case, tmp_path / "agent") / "app"
    diff = read_diff(case.patch.read_text(encoding="utf-8"))
    shown = 0
    for row in show_with_numbers(diff).split("\n"):
        if row.startswith("file: "):
            lines = (app / row.removeprefix("file: ")).read_text(encoding="utf-8").split("\n")
        elif match := re.match(r" *(\d+) [+ ](?: (.*))?$", row):
            assert (match[2] or "") == lines[int(match[1]) - 1]
            shown += 1
    assert shown == sum(line.number is not None for block in diff.blocks for line in block.lines)
    assert shown > 0


def test_show_with_numbers():
    assert show_with_numbers(read_diff(SMALL)).split("\n") == [
        "file: x.py",
        "     1   one",
        "       - two",
        "     2 + TWO",
        "     3   three",
        "   ...",
        "    20   twenty",
        "    21 + more",
        "",
        "file: y.py",
        "     1 + first",
    ]


def test_counts():
    diff = read_diff(SMALL)
    assert diff.added == {"x.py": {2, 21}, "y.py": {1}}
    assert (diff.removed_count, diff.changed_count) == (1, 4)


def test_a_deleted_file_keeps_its_name_and_has_no_added_lines():
    diff = read_diff("--- a/old.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-one\n-two\n")
    assert diff.files == {"old.py"}
    assert diff.added == {}
    assert diff.removed_count == 2


def test_lines_that_look_like_headers_or_line_ends():
    diff = read_diff("--- a/x\n+++ b/x\n@@ -1 +1,3 @@\n--- a\n+++ b\n+a\x0cb\n+c\u2028d\r\n")
    assert [(line.kind, line.text) for line in diff.blocks[0].lines] == [
        ("-", "-- a"),
        ("+", "++ b"),
        ("+", "a\x0cb"),
        ("+", "c\u2028d"),
    ]


def test_unusual_file_names():
    diff = read_diff('--- a/x\n+++ "b/caf\\303\\251 1.py"\n@@ -0,0 +1 @@\n+x\n')
    assert diff.files == {"café 1.py"}


@pytest.mark.parametrize("body", ["@@ -1 +1,3 @@\n-a\n+b\n+c", "@@ -1,2 +1,2 @@\n-a\n+b\n", "@@ -1 +1 @@\n+a\n+b\n", "@@ -1 +1 @@\n?\n"])
def test_damaged_diffs_are_refused(body):
    with pytest.raises(DiffError):
        read_diff("--- a/x\n+++ b/x\n" + body)


def test_spaces_at_the_end_of_a_line_are_shown():
    diff = read_diff("--- a/x\n+++ b/x\n@@ -1 +1,2 @@\n-a\n+a  \n+\n")
    assert show_with_numbers(diff).split("\n")[1:] == ["       - a", "     1 + a  ", "     2 +"]


def test_an_empty_diff_has_no_blocks():
    assert read_diff("").blocks == ()
