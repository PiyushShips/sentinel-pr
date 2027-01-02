"""Both versions are compared fairly, and the rule is applied exactly (004 R13-R15)."""

import json

import pytest

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval import compare as comparing
from scripts.eval.compare import compare, decide, main, to_markdown
from scripts.eval.findings import in_order, load_runs, second_look
from scripts.eval.grade import Place, add_grade, current, read_grades, screen
from scripts.eval.run import RESULTS, EvalError
from scripts.eval.summary import summarize
from sentinelpr.cases import CASES
from tests.eval.made_up import finding, grade_by

FINAL = sorted(path.name for path in (CASES / "final").iterdir() if path.is_dir())
KIND = {case: load_answer(ANSWERS / case)["kind"] for case in FINAL}
BUG = [case for case in FINAL if KIND[case] == "bug"]
CLEAN = [case for case in FINAL if KIND[case] == "clean"]
SETTINGS = json.loads((RESULTS / "summary.json").read_text())["agent"]["settings"]
STEP = {"problem": None, "calls": [{"name": "read_file", "arguments": "SECRET STEP"}]}


def counts(count, of):
    return {"count": count, "of": of}


def totals(caught=36, alarms=6, precision=(70, 100), bugs=45, clean=15):
    return {
        "bugs_caught": counts(caught, bugs),
        "false_alarms": counts(alarms, clean),
        "precision": counts(*precision),
    }


@pytest.mark.parametrize(
    ("changes", "keep", "failed"),
    [
        ({}, True, []),
        ({"caught": 45, "alarms": 0, "precision": (50, 50)}, True, []),
        ({"caught": 35}, False, ["bugs_caught"]),
        ({"alarms": 7}, False, ["false_alarms"]),
        ({"precision": (69, 100)}, False, ["precision"]),
        ({"precision": (7, 10)}, True, []),
        ({"precision": (699, 1_000)}, False, ["precision"]),
        ({"precision": (0, 0)}, False, ["precision"]),
        ({"caught": 0, "alarms": 15}, False, ["bugs_caught", "false_alarms"]),
    ],
)
def test_the_rule_at_its_limits(changes, keep, failed):
    decision = decide(totals(**changes))
    assert decision["keep_tools"] is keep
    assert [check["measure"] for check in decision["checks"] if not check["passed"]] == failed


def test_the_rule_needs_all_three_runs():
    for changes in ({"bugs": 15}, {"clean": 5}):
        with pytest.raises(EvalError, match="The rule needs"):
            decide(totals(**changes))


def test_the_baseline_itself_would_not_pass():
    """Otherwise the rule could keep tools that change nothing."""
    saved = json.loads((RESULTS / "summary.json").read_text())["runs"]
    added = {
        key: counts(sum(run[key]["count"] for run in saved), sum(run[key]["of"] for run in saved))
        for key in ("bugs_caught", "false_alarms", "precision")
    }
    assert added == totals(caught=32, alarms=6, precision=(36, 45))
    assert decide(added)["keep_tools"] is False


@pytest.fixture
def make(tmp_path):
    """Save and grade 3 made-up runs with tools. ``caught`` and ``alarms`` are for each run."""

    def _make(caught=(12, 12, 12), alarms=(1, 2, 3), settings=SETTINGS, **changes):
        place = Place(tmp_path / "004-agent-tools")
        place.results.mkdir()
        for number in range(3):
            titles = dict.fromkeys(BUG[: caught[number]], "P")
            titles |= dict.fromkeys(CLEAN[: alarms[number]], "W")
            data = {
                "date": "2027-01-02T00:00:00+00:00",
                "git_commit": "c" * 40,
                "case_set_version": "1.0",
                "prompt_version": 2,
                "prompt_sha256": "d" * 64,
                "settings": settings,
                "tools": True,
                "finishes": None,
                "reviews": [
                    {
                        "case": case,
                        "status": "finished",
                        "error": None,
                        "findings": [finding(titles[case])] if case in titles else [],
                        "reading_limit": "steps" if case == FINAL[0] else None,
                        "cost_usd": 0.002,
                        "known_cost_usd": 0.002,
                        "seconds": 4.0 + number,
                        "tries": [STEP, STEP | {"problem": "slow", "calls": []}, {"problem": None}],
                    }
                    for case in FINAL
                ],
            } | changes
            path = place.results / f"20270102T00000{number}Z-00000{number}.json"
            path.write_text(json.dumps(data))
        runs, _ = load_runs(place.results, place.case_ids, 3)
        items = in_order(runs)
        grade_by(place, items)
        for item in second_look(items):
            grade = current(read_grades(place.grades))[item.id]
            add_grade(place.grades, grade | {"second_look": True})
        (place.results / "summary.json").write_text(json.dumps(summarize(place)))
        return place

    return _make


def test_a_made_up_comparison_gives_known_numbers(make):
    result = compare(Place(RESULTS), make())
    old, new = result["before"]["all_runs"], result["after"]["all_runs"]
    assert (old["bugs_caught"], new["bugs_caught"]) == (counts(32, 45), counts(36, 45))
    assert (old["false_alarms"], new["false_alarms"]) == (counts(6, 15), counts(6, 15))
    assert (old["precision"], new["precision"]) == (counts(36, 45), counts(36, 42))
    assert old["needs_another_file"]["yes"] == counts(15, 24)
    assert result["decision"]["keep_tools"] is True
    each = result["after"]["per_review"]
    assert (each["average_cost_usd"], each["total_cost_usd"]) == (0.002, 0.12)
    assert each["seconds"] == {"average": 5.0, "lowest": 4.0, "highest": 6.0}
    assert each["steps"] == {"average": 2.0, "lowest": 2, "highest": 2}
    assert each["tool_calls"] == {"average": 1.0, "lowest": 1, "highest": 1}
    assert each["reached_a_reading_limit"] == counts(3, 60)
    before = result["before"]["per_review"]
    assert (before["total_cost_usd"], before["tool_calls"]["highest"]) == (0.03602, 0)
    assert [row["case"] for row in result["cases"]] == FINAL
    assert sum(row["after"]["caught"] for row in result["cases"]) == 36
    assert sum(row["before"]["caught"] for row in result["cases"]) == 32
    text = to_markdown(result)
    assert "**The rule says: keep the tools.**" in text
    assert "| Bugs caught, all runs | 32 of 45 (71%) | 36 of 45 (80%) |" in text


def test_a_result_just_below_the_rule_is_not_kept(make):
    result = compare(Place(RESULTS), make(caught=(12, 12, 11)))
    assert result["decision"]["keep_tools"] is False
    text = to_markdown(result)
    assert "do not keep the tools" in text
    assert "35 of 45 (78%) | **not passed** |" in text


def test_comparing_twice_gives_the_same_files(make, monkeypatch):
    place = make()
    monkeypatch.setattr(comparing, "add_name", lambda parser: parser.set_defaults(name=place.results))
    names = ("comparison.json", "comparison.md")
    made = []
    for _ in range(2):
        assert main([]) == 0
        made.append([(place.results / name).read_bytes() for name in names])
    assert made[0] == made[1]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"tools": False}, "may have tools"),
        ({"case_set_version": "1.1"}, "another case_set_version"),
        ({"settings": SETTINGS | {"model": {"name": "other", "effort": "low"}}}, "another model"),
        ({"settings": SETTINGS | {"limits": {"max_findings": 99}}}, "another limits"),
    ],
)
def test_an_unfair_comparison_is_refused(make, changes, message):
    place = make(**changes)
    with pytest.raises(EvalError, match=message):
        compare(Place(RESULTS), place)


def test_an_old_or_missing_summary_is_refused(make):
    place = make()
    (place.results / "summary.json").write_text("{}")
    with pytest.raises(EvalError, match="summary of 004-agent-tools again"):
        compare(Place(RESULTS), place)
    (place.results / "summary.json").unlink()
    with pytest.raises(EvalError, match="again"):
        compare(Place(RESULTS), place)


def test_the_baseline_cannot_be_compared_with_itself(capsys):
    assert main([]) == 1
    assert "--name" in capsys.readouterr().err


def test_the_grading_screen_shows_no_steps(make):
    place = make()
    runs, _ = load_runs(place.results, place.case_ids, 3)
    for item in in_order(runs)[:3]:
        text = screen(place, item, load_answer(ANSWERS / item.case), "Finding")
        assert "SECRET STEP" not in text and "read_file" not in text
