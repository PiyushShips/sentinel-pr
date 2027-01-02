"""The published numbers of 004, and the decision, are the saved ones (004 R14, R15)."""

import json
import re

import pytest

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.compare import compare, decide, to_markdown
from scripts.eval.findings import load_runs
from scripts.eval.grade import OTHER, PLANTED, WRONG, Place, current, read_grades
from scripts.eval.run import RESULTS
from scripts.eval.summary import summarize
from scripts.eval.summary import to_markdown as summary_to_markdown
from sentinelpr.cases import ROOT
from sentinelpr.settings import load_settings

PLACE = Place(RESULTS.parent / "004-agent-tools")
SAVED = json.loads((PLACE.results / "comparison.json").read_text(encoding="utf-8"))
TABLES = (PLACE.results / "comparison.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DECISION = (ROOT / "docs/decisions/001-agent-tools.md").read_text(encoding="utf-8")
SHOWN = (
    "Bugs caught, reported run",
    "Precision, reported run",
    "Clean cases with a false alarm, reported run",
    "Bugs caught, all runs",
    "Precision, all runs",
    "Clean cases with a false alarm, all runs",
    "Cost of a review",
    "Seconds for a review",
    "Steps in a review",
)


def rows(text, heading):
    """Return the rows of every table under a heading, without the head of each table."""
    part = text.split(f"\n## {heading}\n")[1].split("\n## ")[0]
    lines = part.splitlines()
    return [
        line
        for line, following in zip(lines, [*lines[1:], ""], strict=True)
        if line.startswith("| ")
        and not line.startswith("| ---")
        and not following.startswith(("|--", "| ---"))
    ]


def test_the_saved_files_can_be_made_again():
    summary = summarize(PLACE)
    assert summary == json.loads((PLACE.results / "summary.json").read_text(encoding="utf-8"))
    assert summary_to_markdown(summary, PLACE.results.name) == (
        PLACE.results / "summary.md"
    ).read_text(encoding="utf-8")
    made = compare(Place(RESULTS), PLACE)
    assert made == SAVED
    assert to_markdown(made) == TABLES


@pytest.mark.parametrize(
    ("text", "heading"),
    [(README, "With tools to read the code"), (DECISION, "Both versions")],
)
def test_both_versions_are_shown_with_the_saved_numbers(text, heading):
    shown = rows(text, heading)
    assert set(shown) <= set(TABLES.splitlines())
    assert {line.split(" | ")[0].removeprefix("| ") for line in shown} >= set(SHOWN)


def test_the_decision_is_the_one_the_rule_gives():
    assert rows(DECISION, "The rule and the result") == [
        line for line in TABLES.splitlines() if re.search(r"\| (\*\*not )?passed", line)
    ]
    assert SAVED["decision"]["keep_tools"] is True
    assert "**So the tools stay.**" in DECISION
    assert load_settings().tools.enabled is SAVED["decision"]["keep_tools"]


def test_the_bug_that_got_worse_is_named():
    worse = [
        (row["case"], row["before"]["caught"], row["after"]["caught"])
        for row in SAVED["cases"]
        if row["after"]["caught"] < row["before"]["caught"]
    ]
    assert worse == [("h8m1", 2, 0)]


def test_the_readme_shows_the_saved_review_on_github():
    (path,) = (PLACE.results / "github").glob("*.json")
    saved = json.loads(path.read_text(encoding="utf-8"))
    (entry,) = saved["reviews"]
    calls = sum(len(item["calls"]) for item in entry["tries"])
    seconds, cost = entry["seconds"], entry["cost_usd"]
    assert saved["tools"] and entry["status"] == "finished"
    assert f"with {calls} tool calls, in {seconds:.1f} seconds and for ${cost:.4f}" in README
    assert str(path.relative_to(ROOT)) in README


def test_the_result_with_stricter_grades():
    runs, _ = load_runs(PLACE.results, PLACE.case_ids, PLACE.runs)
    grades = current(read_grades(PLACE.grades))
    clean = {case for case in PLACE.case_ids if load_answer(ANSWERS / case)["kind"] == "clean"}

    def row(stricter):
        caught = alarms = wrong = total = 0
        for run in runs:
            for case, items in run.items.items():
                given = [
                    WRONG if stricter(case, grades[item.id]) else grades[item.id]["grade"]
                    for item in items
                ]
                caught += PLANTED in given
                alarms += case in clean and WRONG in given
                wrong += given.count(WRONG)
                total += len(given)
        good = {"count": total - wrong, "of": total}
        result = decide(
            {
                "bugs_caught": {"count": caught, "of": 45},
                "false_alarms": {"count": alarms, "of": 15},
                "precision": good,
            }
        )
        rule = "keep" if result["keep_tools"] else "do not keep"
        return f"{caught} of 45 | {alarms} of 15 | {total - wrong} of {total} | {rule} |"

    shown = rows(DECISION, "How much this depends on the grades")
    assert [line.removeprefix("| ").split(" | ", 1)[1] for line in shown] == [
        row(lambda case, grade: False),
        row(lambda case, grade: case in clean),
        row(lambda case, grade: grade["grade"] == OTHER),
        row(lambda case, grade: grade["grade"] == PLANTED and not grade["within_3_lines"]),
    ]
