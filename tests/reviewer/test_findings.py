"""Only findings that pass every check are kept (001 R1, R2, R3, R5, R6)."""

import json

import pytest

from sentinelpr.diff import read_diff
from sentinelpr.findings import AnswerError, check_answer

ADDED = "".join(f"+line {number}\n" for number in range(5, 25))
DIFF = read_diff(
    "--- a/x.py\n+++ b/x.py\n"
    "@@ -1,3 +1,4 @@\n one\n+two\n three\n+four\n-gone\n"
    f"@@ -9,0 +5,20 @@\n{ADDED}"
    "--- a/y.py\n+++ b/y.py\n@@ -1 +1 @@\n-old\n+new\n"
)


def finding(**changes):
    return {
        "file": "x.py",
        "first_line": 2,
        "last_line": 2,
        "severity": "medium",
        "title": "Wrong total",
        "reason": "It adds the amount twice.",
        "suggested_code": "fixed",
    } | changes


def check(*items, max_findings=10):
    return check_answer(json.dumps({"findings": items}), DIFF, max_findings)


def test_good_findings_are_complete():
    answer = check(finding(), finding(file="y.py", first_line=1, last_line=1, suggested_code=None))
    assert [item.model_dump() for item in answer.findings] == [
        finding(),
        finding(file="y.py", first_line=1, last_line=1, suggested_code=None),
    ]
    assert (answer.dropped, answer.repeated, answer.over_limit) == ((), 0, 0)


def test_no_findings():
    assert check().findings == ()


def test_unchanged_lines_are_allowed_only_inside_a_range():
    assert len(check(finding(first_line=2, last_line=4)).findings) == 1


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"file": "z.py"}, "isn't a file in the diff"),
        ({"first_line": 90, "last_line": 90}, "added lines"),
        ({"first_line": 1, "last_line": 1}, "added lines"),
        ({"first_line": 2, "last_line": 3}, "added lines"),
        ({"first_line": 4, "last_line": 5}, "one block"),
        ({"first_line": 4, "last_line": 2}, "before"),
        ({"first_line": 0, "last_line": 2}, "added lines"),
        ({"file": "y.py"}, "added lines"),
        ({"first_line": "2"}, "first_line"),
        ({"first_line": True}, "first_line"),
        ({"severity": "critical"}, "severity"),
        ({"reason": "  "}, "reason"),
        ({"title": ""}, "title"),
        ({"title": "\ud800"}, "title"),
        ({"suggested_code": 5}, "suggested_code"),
        ({"confidence": 1}, "confidence"),
    ],
)
def test_a_bad_finding_is_dropped_and_the_good_one_is_kept(changes, problem):
    answer = check(finding(**changes), finding(title="Good"))
    assert [item.title for item in answer.findings] == ["Good"]
    assert len(answer.dropped) == 1
    assert problem in answer.dropped[0].problem
    assert answer.dropped[0].finding == finding(**changes)


@pytest.mark.parametrize("field", list(finding()))
def test_a_missing_field_is_dropped(field):
    item = finding()
    del item[field]
    answer = check(item, "text", None)
    assert answer.findings == ()
    assert len(answer.dropped) == 3
    assert field in answer.dropped[0].problem


@pytest.mark.parametrize(
    "text", ["", "No problems.", '{"findings": [', "[]", "null", "{}", '{"findings": null}']
)
def test_an_answer_that_cannot_be_read_is_an_error(text):
    with pytest.raises(AnswerError):
        check_answer(text, DIFF, 10)


def test_the_most_serious_findings_are_kept_and_repeats_count_once():
    items = [
        finding(first_line=line, last_line=line, title=f"Problem {line}", severity=severity)
        for line, severity in zip(range(5, 19), ["low", "high", "medium"] * 5, strict=False)
    ]
    repeat = items[1] | {"title": "  PROBLEM   6 ", "severity": "low"}
    answer = check(*items, repeat)
    severities = [item.severity for item in answer.findings]
    assert severities == ["high"] * 5 + ["medium"] * 4 + ["low"]
    assert [item.first_line for item in answer.findings[:3]] == [6, 9, 12]
    assert (answer.repeated, answer.over_limit) == (1, 4)


@pytest.mark.parametrize("code", ["two", "two\n", "two\r\n", "", "  \n"])
def test_a_suggestion_that_changes_nothing_is_removed(code):
    answer = check(finding(suggested_code=code))
    assert len(answer.findings) == 1
    assert answer.findings[0].suggested_code is None


def test_a_suggestion_is_compared_with_the_whole_range():
    same = check(finding(first_line=2, last_line=4, suggested_code="two\nthree\nfour"))
    assert same.findings[0].suggested_code is None
    other = check(finding(first_line=2, last_line=4, suggested_code="  two\nthree\n"))
    assert other.findings[0].suggested_code == "  two\nthree"
