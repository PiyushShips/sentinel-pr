"""The published numbers are the saved ones (003 R10, R12)."""

import json
import re

import pytest

from scripts.eval.grade import Place
from scripts.eval.run import RESULTS, main
from scripts.eval.summary import summarize, text_of, to_markdown
from sentinelpr.cases import ROOT

SUMMARY = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_saved_summary_can_be_made_again():
    made = summarize(Place(RESULTS))
    assert made == SUMMARY
    assert to_markdown(made, RESULTS.name) == (RESULTS / "summary.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("row", "name"),
    [
        ("Bugs caught", "bugs_caught"),
        ("Precision", "precision"),
        ("Clean pull requests with a false alarm", "false_alarms"),
    ],
)
def test_the_readme_shows_the_saved_numbers(row, name):
    (line,) = re.findall(rf"^\| {row} \|(.+)\|$", README, re.M)
    reported, spread, _ = (cell.strip() for cell in line.split("|"))
    assert reported == text_of(SUMMARY["runs"][0][name])
    lowest, highest = SUMMARY["range"][name]["lowest"], SUMMARY["range"][name]["highest"]
    assert spread == f"{text_of(lowest)} to {text_of(highest)}"


def test_the_readme_text_matches_the_summary():
    cost = sum(run["cost_usd"] for run in SUMMARY["runs"])
    assert f"cost ${cost:.4f} together" in README
    assert len(SUMMARY["bugs_by_times_caught"]["0"]) == 3
    assert all(run["failed_reviews"]["count"] == 0 for run in SUMMARY["runs"])


def test_a_name_cannot_leave_the_results_folder():
    for name in ("../other", "x", "004/../../y"):
        with pytest.raises(SystemExit):
            main(["--name", name])
