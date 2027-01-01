"""Comments are safe, land on the right lines and aren't repeated (002 R1, R2, R4, R10)."""

import re

import pytest

from sentinelpr.comments import (
    FINDING_MARKER,
    MAX_LENGTH,
    PostedComment,
    comment_text,
    new_findings,
    safe_text,
    to_github,
)
from sentinelpr.findings import Finding

ACCOUNT = "github-actions[bot]"
GAP = "\u200b"


def finding(**changes):
    values = {
        "file": "x.py",
        "first_line": 10,
        "last_line": 12,
        "severity": "high",
        "title": "Wrong total",
        "reason": "It adds `amount` twice.",
        "suggested_code": None,
    }
    return Finding(**values | changes)


def posted(**changes):
    values = {
        "author": ACCOUNT,
        "body": comment_text(finding()),
        "file": "x.py",
        "first_line": 10,
        "last_line": 12,
    }
    return PostedComment(**values | changes)


def test_a_range_gets_both_lines():
    comment = to_github(finding())
    assert comment.pop("body") == (
        f"{FINDING_MARKER}\n**High:** Wrong total\n\nIt adds `amount` twice."
    )
    assert comment == {
        "path": "x.py",
        "start_line": 10,
        "start_side": "RIGHT",
        "line": 12,
        "side": "RIGHT",
    }


def test_one_line_has_no_start():
    comment = to_github(finding(first_line=12))
    assert (comment["line"], comment["side"]) == (12, "RIGHT")
    assert "start_line" not in comment and "start_side" not in comment


@pytest.mark.parametrize(
    ("code", "fence"),
    [
        ("    total = 1\n\n    return total", "```"),
        ("\tx = 1", "```"),
        ('"""\n```python\nx\n```\n"""', "````"),
        ("`````", "``````"),
        ("a `b` c", "```"),
    ],
)
def test_a_suggestion_stays_in_its_block(code, fence):
    text = comment_text(finding(suggested_code=code))
    assert text.endswith(f"\n\nSuggested, not tested:\n\n{fence}suggestion\n{code}\n{fence}")
    assert not re.search(rf"^`{{{len(fence)},}}", code, re.MULTILINE)


@pytest.mark.parametrize("code", ["x = '\u202e'", "x\u200b = 1", "a\x00", "a\rb"])
def test_a_suggestion_with_hidden_characters_is_left_out(code):
    text = comment_text(finding(suggested_code=code))
    assert "```" not in text
    assert "can't be seen" in text


@pytest.mark.parametrize(
    ("text", "safe"),
    [
        ("Ask @octocat or @org/team", f"Ask @{GAP}octocat or @{GAP}org/team"),
        ("See #12 and a/b#3", f"See \\#{GAP}12 and a/b\\#{GAP}3"),
        ("See GH-12", f"See GH-{GAP}12"),
        ("![x](https://e.com/a.png)", f"\\!\\[x\\](https:{GAP}//e.com/a.png)"),
        ("[click](www.e.com)", f"\\[click\\](www{GAP}.e.com)"),
        ("<!-- hidden --> <img src=x>", "\\<\\!-- hidden --\\> \\<img src=x\\>"),
        ("&lt;b&gt;", "&amp;lt;b&amp;gt;"),
        ("**bold** _x_ ~~y~~ $z$", "\\*\\*bold\\*\\* \\_x\\_ \\~\\~y\\~\\~ \\$z\\$"),
        ("a\n\n# Title\n| a | b |\n|---|", "a \\# Title \\| a \\| b \\| \\|---\\|"),
        ("- item", "\\- item"),
        ("1. item", "1\\. item"),
        ("back\\slash", "back\\\\slash"),
        ("a\u202eb\x1b[0m", "a b \\[0m"),
    ],
)
def test_active_text_is_made_harmless(text, safe):
    assert safe_text(text) == safe


def test_code_in_backticks_stays_readable():
    text = "Call `f(x, *args)` with `@name`, not `<b>`"
    assert safe_text(text) == text


@pytest.mark.parametrize("text", ["```\ncode\n```", "`open @octocat", "``a`` @octocat", "`a``b` @x1"])
def test_other_backticks_are_plain_text(text):
    safe = safe_text(text)
    assert re.sub(r"\\`", "", safe).count("`") == 0
    assert not re.search(r"@\w", safe)


@pytest.mark.parametrize("unit", ["a", "*", "`x` ", "@octocat ", "`"])
def test_long_text_is_cut_and_still_safe(unit):
    text = comment_text(finding(title=unit * 5_000, reason=unit * 50_000))
    assert len(text) <= MAX_LENGTH
    assert text.endswith("…")
    outside = re.sub(r"(?<![\\`])`[^`]+`", "", text)
    assert not re.search(r"(?<!\\)`", outside)
    assert not re.search(r"@\w", outside)


def test_a_long_suggestion_is_left_out_and_never_cut():
    text = comment_text(finding(suggested_code="x = 1\n" * 4_000))
    assert "suggestion\n" not in text
    assert text.endswith("too long to show here.")
    fits = comment_text(finding(reason="a" * 50_000, suggested_code="x = 1"))
    assert fits.endswith("x = 1\n```")
    assert len(fits) <= MAX_LENGTH


@pytest.mark.parametrize(
    "lines",
    [(10, 12), (None, 12), (None, 10), (8, 10), (12, 20), (11, 11), (1, 99)]
    + [(5, 7), (None, 7), (15, 15), (15, 20), (None, 15)],
)
def test_the_same_or_nearby_lines_in_other_words_are_a_repeat(lines):
    old = posted(first_line=lines[0], last_line=lines[1])
    assert new_findings([finding(title="Other words", reason="Different.")], [old], ACCOUNT) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"first_line": 5, "last_line": 6},
        {"first_line": 16, "last_line": 16},
        {"first_line": None, "last_line": 6},
        {"file": "y.py"},
        {"first_line": None, "last_line": None},
        {"author": "somebody"},
        {"author": "github-actions"},
        {"body": "A comment without the marker"},
        {"body": f"> {FINDING_MARKER}\nquoted"},
    ],
)
def test_these_old_comments_do_not_hide_a_finding(changes):
    assert new_findings([finding()], [posted(**changes)], ACCOUNT) == [finding()]


def test_moved_lines_are_compared_where_they_are_now():
    moved = posted(first_line=30, last_line=32)
    new = finding(title="New problem")
    same = finding(first_line=31, last_line=31)
    assert new_findings([new, same], [moved], ACCOUNT) == [new]


def test_the_repeat_on_the_first_demo_pull_request_is_caught():
    """The same problem was reported on line 113, and after an update on line 115."""
    old = posted(first_line=None, last_line=113)
    assert new_findings([finding(first_line=115, last_line=115)], [old], ACCOUNT) == []


def test_two_problems_on_one_line_are_both_new():
    both = [finding(title="One"), finding(title="Two")]
    assert new_findings(both, [], ACCOUNT) == both
