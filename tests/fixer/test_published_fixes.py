"""The published numbers of 005, and the decision, are the saved ones (005 R13, R15, R16)."""

import json
import re

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.grade import PLANTED, WRONG
from scripts.fix.run import RESULTS, results_of
from scripts.fix.score import decide, final_text, score_run, total
from sentinelpr.cases import CASES, ROOT

SCORE = json.loads((RESULTS / "score.json").read_text(encoding="utf-8"))
TABLES = (RESULTS / "score.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DECISION = (ROOT / "docs/decisions/002-fix-loop.md").read_text(encoding="utf-8")
SECTION = README.split("\n## With a loop that tests its own fixes\n")[1].split("\n## ")[0]
RUNS = SCORE["runs"]
ROWS = [(number, row) for number, run in enumerate(RUNS, 1) for row in run["fixes"]]


def cells(text, title):
    """Return the cells of the only row with this title."""
    (line,) = [line for line in text.splitlines() if line.startswith(f"| {title} |")]
    return [cell.strip() for cell in line.strip("|").split("|")][1:]


def test_the_score_follows_from_its_rows_and_the_saved_runs():
    """The hidden tests don't run again here. ``score.py final`` does that."""
    cases = sorted(path.name for path in (CASES / "final").iterdir() if path.is_dir())
    for run in RUNS:
        made = score_run(run["fixes"], cases)
        assert made == {name: run[name] for name in made}
        files = {run["file"]: json.loads((RESULTS / run["file"]).read_text(encoding="utf-8"))}
        saved = {fix["finding_id"]: fix for fix in results_of(files, run["file"])}
        assert set(saved) == {row["finding_id"] for row in run["fixes"]}
        for row in run["fixes"]:
            fix = saved[row["finding_id"]]
            assert (row["result"], row["tries"]) == (fix["result"], len(fix["attempts"]))
    assert total(RUNS) == SCORE["all_runs"]
    assert decide(SCORE["all_runs"]) == SCORE["decision"]
    assert final_text(SCORE) == TABLES


def test_the_readme_shows_the_saved_numbers():
    shown = re.findall(r"^\| ([^|]+) \| .+\|$", SECTION, re.MULTILINE)[1:]
    assert len(shown) == 5
    for title in shown:
        saved = cells(TABLES.split("## Each run")[1], title)
        assert cells(SECTION, title) == [saved[0], saved[3]]


def test_the_decision_is_the_one_the_rule_gives():
    lines = set(TABLES.splitlines())
    for line in DECISION.splitlines():
        if line.startswith("| ") and " of " in line:
            assert line in lines
    rule = DECISION.split("## The rule and the result")[1].split("\n## ")[0]
    for check in SCORE["decision"]["checks"]:
        assert cells(rule, check["measure"])[2] == "passed" and check["passed"]
    assert SCORE["decision"]["build_fix_command"] is True
    assert "**So `/fix` is built on this loop.**" in DECISION


def test_every_bug_without_a_verified_fix_is_named():
    assert [run["bugs_not_fixed"] for run in RUNS] == [["h8m1"], ["p7d6"], ["h8m1"]]
    not_verified = [(number, row["case"]) for number, row in ROWS if row["verified"] is False]
    assert not_verified == [(1, "h8m1"), (3, "h8m1")]
    for text in (SECTION, DECISION):
        assert "`h8m1`" in text and "`p7d6`" in text


def test_the_numbers_in_the_text():
    bugs = [row for _, row in ROWS if load_answer(ANSWERS / row["case"])["kind"] == "bug"]
    given = [row["suggestion_verified"] for row in bugs if row["suggestion_verified"] is not None]
    assert (sum(given), len(given), len(bugs)) == (20, 21, 46)
    tried = [row["verified"] for row in bugs if row["verified"] is not None]
    assert (sum(tried), len(tried)) == (43, 45)
    fixed = SCORE["all_runs"]["bugs_fixed"]["count"]
    assert fixed - SCORE["all_runs"]["fixed_at_the_first_try"]["count"] == 15
    assert sum(row["result"] == "declined" for _, row in ROWS) == 0
    assert [(n, row["case"], row["result"]) for n, row in ROWS if row["grade"] == WRONG] == [
        (3, "l5y6", "tested")
    ]
    lucky = [row["case"] for row in bugs if row["verified"] and row["grade"] != PLANTED]
    assert "h8m1" in lucky
    without = json.loads(json.dumps(SCORE["all_runs"]))
    without["bugs_fixed"]["count"] -= 1
    assert without["bugs_fixed"]["count"] == 41 and decide(without)["build_fix_command"]


def test_the_causes_of_failed_tries():
    problems = [
        attempt["problem"]
        for run in RUNS
        for fix in json.loads((RESULTS / run["file"]).read_text(encoding="utf-8"))["fixes"]
        for attempt in fix["attempts"]
        if attempt["failed"]
    ]
    assert (sum("FixtureLookupError" in text for text in problems), len(problems)) == (11, 22)
