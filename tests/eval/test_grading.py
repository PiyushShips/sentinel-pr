"""Grading is blind and safe, and the score is worked out correctly (003 R2-R4, R7-R11)."""

import json
import re

import pytest

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval import grade as grading
from scripts.eval.findings import in_order, load_runs, second_look
from scripts.eval.grade import (
    OTHER,
    PLANTED,
    WRONG,
    Place,
    add_grade,
    current,
    grade_all,
    is_near,
    practice_place,
    read_grades,
    screen,
)
from scripts.eval.run import NOT_THE_AGENT, EvalError
from scripts.eval.summary import summarize, text_of, to_markdown
from sentinelpr.cases import CASES
from tests.eval.made_up import BUG, CLEAN, IDS, finding, grade_by, make_run, review

# Fails on the code of any case, so it "shows" a problem. The other one never does.
SHOWS = "def test_claim():\n    assert 1 == 2\n"
SHOWS_NOT = "def test_claim():\n    assert 1 == 1\n"


@pytest.fixture
def place(tmp_path):
    return Place(tmp_path / "results", CASES / "tuning", runs=1)


def add_proof(place, item_id, text=SHOWS):
    folder = place.results / "proofs"
    folder.mkdir(exist_ok=True)
    (folder / f"{item_id}.py").write_text(text)
    index = folder / "proofs.json"
    known = json.loads(index.read_text()) if index.exists() else {}
    entry = {"file": f"{item_id}.py", "tries": "It adds two numbers."}
    index.write_text(json.dumps(known | {item_id: entry}))


def items_of(place):
    runs, _ = load_runs(place.results, place.case_ids, place.runs)
    return in_order(runs)


def typed(*answers):
    """Return a stand-in for the keyboard."""
    left = list(answers)

    def ask(question):
        if not left:
            raise EOFError
        return left.pop(0)

    ask.left = left
    return ask


def second(place):
    for item in second_look(items_of(place)):
        add_grade(place.grades, current(read_grades(place.grades))[item.id] | {"second_look": True})


# --- the score -------------------------------------------------------------------------------


def test_the_score_is_worked_out_correctly(place):
    """8 tuning cases: 6 bugs and 2 clean. The numbers below were worked out by hand."""
    b1, b2, b3, b4, b5, b6 = BUG
    c1, c2 = CLEAN
    make_run(
        place,
        {
            b1: review(finding("P"), finding("P")),  # one bug, named twice
            b2: review(finding("P"), finding("W")),  # caught, with a wrong one
            b3: review(finding("W")),  # missed, with a wrong one
            b4: review(),  # missed
            b5: review(failed="The model refused to review this pull request"),  # missed
            b6: review(finding("O")),  # missed, but another real problem
            c1: review(finding("W"), finding("W")),  # one false alarm, not two
            c2: review(finding("O")),  # a real problem is no false alarm
        },
    )
    grade_by(place, items_of(place))
    for item in items_of(place):
        if item.finding["title"] == "O":
            add_proof(place, item.id)
    second(place)
    (run,) = summarize(place)["runs"]
    assert run["bugs_caught"] == {"count": 2, "of": 6}
    assert run["precision"] == {"count": 5, "of": 9}
    assert run["false_alarms"] == {"count": 1, "of": 2}
    assert run["findings"] == {PLANTED: 3, OTHER: 2, WRONG: 4}
    assert run["failed_reviews"] == {"count": 1, "of": 8, "on_clean_cases": 0}
    assert sum(value["of"] for value in run["by_level"].values()) == 6
    assert sum(value["count"] for value in run["by_level"].values()) == 2
    assert run["needs_another_file"]["yes"]["of"] == 3
    assert run["cost_usd"] == pytest.approx(0.008)
    assert run["seconds_per_review"] == {"average": 2.0, "lowest": 2.0, "highest": 2.0}


def test_no_findings_at_all_is_not_perfect(place):
    make_run(place, {})
    summary = summarize(place)
    assert summary["runs"][0]["precision"] == {"count": 0, "of": 0}
    assert summary["range"]["precision"] == {"lowest": None, "highest": None}
    assert "| Precision | none |" in to_markdown(summary)


def test_a_failed_review_of_a_clean_case_is_shown(place):
    make_run(place, {CLEAN[0]: review(failed="The answer is empty")})
    (run,) = summarize(place)["runs"]
    assert run["failed_reviews"] == {"count": 1, "of": 8, "on_clean_cases": 1}
    assert run["false_alarms"] == {"count": 0, "of": 2}
    assert f"| {CLEAN[0]} | clean | review failed |" in to_markdown(summarize(place))


def test_several_runs_are_compared(place):
    place = Place(place.results, place.cases, runs=3)
    b1, b2, *_ = BUG
    make_run(place, {b1: review(finding("P")), b2: review(finding("P"))}, number=1)
    make_run(place, {b1: review(finding("P")), b2: review(finding("W"))}, number=2)
    make_run(place, {b1: review(finding("P"))}, number=3)
    grade_by(place, items_of(place))
    second(place)
    summary = summarize(place)
    assert summary["reported_run"] == "20270101T000001Z-000001.json"
    assert [run["bugs_caught"]["count"] for run in summary["runs"]] == [2, 1, 1]
    assert summary["range"]["bugs_caught"]["lowest"] == {"count": 1, "of": 6}
    assert summary["range"]["bugs_caught"]["highest"] == {"count": 2, "of": 6}
    times = summary["bugs_by_times_caught"]
    assert (times["3"], times["2"], times["1"]) == ([b1], [], [b2])
    assert len(times["0"]) == 4


def test_the_summary_is_the_same_every_time(place):
    make_run(place, {BUG[0]: review(finding("P"))})
    grade_by(place, items_of(place))
    second(place)
    assert json.dumps(summarize(place)) == json.dumps(summarize(place))
    assert to_markdown(summarize(place)) == to_markdown(summarize(place))


def test_a_rate_has_its_count():
    assert text_of({"count": 9, "of": 12}) == "9 of 12 (75%)"


# --- runs ------------------------------------------------------------------------------------


def test_a_run_in_two_files_is_joined(place):
    stopped = {case: review() for case in IDS[:3]}
    stopped[IDS[2]] = review(failed=NOT_THE_AGENT[0])
    make_run(place, stopped, only=True)
    with pytest.raises(EvalError, match="isn't complete"):
        summarize(place)
    rest = {case: review(finding("P")) if case == IDS[2] else review() for case in IDS[2:]}
    make_run(place, rest, number=2, only=True, finishes="20270101T000001Z-000001.json")
    grade_by(place, items_of(place))
    second(place)
    (run,) = summarize(place)["runs"]
    assert run["failed_reviews"]["count"] == 0
    assert run["cost_usd"] == pytest.approx(0.009)  # the failed attempt was paid for too


@pytest.mark.parametrize("key", ["git_commit", "prompt_sha256", "settings", "case_set_version"])
def test_runs_of_different_agents_are_refused(place, key):
    make_run(place, {}, number=1)
    make_run(place, {}, number=2, **{key: "other"})
    with pytest.raises(EvalError, match=f"another {key}"):
        summarize(Place(place.results, place.cases, runs=2))


def test_a_missing_run_is_refused(place):
    make_run(place, {})
    with pytest.raises(EvalError, match="1 runs, not 3"):
        summarize(Place(place.results, place.cases, runs=3))


def test_a_file_that_is_not_used_is_named(place):
    make_run(place, {}, number=1)
    make_run(place, {}, number=2, only=True, finishes="gone.json")
    summary = summarize(place)
    assert list(summary["unused_files"]) == ["20270101T000002Z-000002.json"]
    assert "Not used: `20270101T000002Z-000002.json`" in to_markdown(summary)


# --- missing grades and proofs ---------------------------------------------------------------


def test_missing_grades_are_refused(place):
    make_run(place, {BUG[0]: review(finding("P"), finding("W"))})
    grade_by(place, items_of(place)[:1])
    with pytest.raises(EvalError, match="1 findings have no grade"):
        summarize(place)
    grade_by(place, items_of(place)[1:])
    with pytest.raises(EvalError, match="second look"):
        summarize(place)


@pytest.mark.parametrize("text", [None, SHOWS_NOT])
def test_a_real_problem_needs_a_test_that_shows_it(place, text):
    make_run(place, {CLEAN[0]: review(finding("O"))})
    (item,) = items_of(place)
    grade_by(place, [item])
    if text:
        add_proof(place, item.id, text)
    with pytest.raises(EvalError, match="no test shows it"):
        summarize(place)


def test_a_broken_proof_is_not_a_proof(place):
    make_run(place, {CLEAN[0]: review(finding("O"))})
    (item,) = items_of(place)
    grade_by(place, [item])
    add_proof(place, item.id, "def test_claim():\n    unknown_name\n")
    with pytest.raises(EvalError, match="doesn't work"):
        summarize(place)


# --- the grading screen ----------------------------------------------------------------------


def test_the_screen_is_blind(place, capsys):
    made = finding("P") | {"severity": "SEVERITY-X", "suggested_code": "SUGGESTED-X"}
    make_run(place, {BUG[0]: review(made)})
    grade_all(place, typed("q"))
    shown = capsys.readouterr().out
    for hidden in ("SEVERITY-X", "SUGGESTED-X", "20270101T", "000001", "cost", "$", "prompt"):
        assert hidden not in shown
    assert "Reason of P" in shown and "THE PLANTED BUG" in shown


def test_the_order_is_fixed_and_mixed(place):
    place = Place(place.results, place.cases, runs=3)
    for number in (1, 2, 3):
        found = {case: review(finding(f"run {number}"), finding(f"run {number}")) for case in IDS}
        make_run(place, found, number=number)
    items = items_of(place)
    assert items == items_of(place)
    assert len({item.id for item in items}) == 48
    cases = [item.case for item in items]
    assert [case for n, case in enumerate(cases) if case not in cases[:n]] != sorted(IDS)
    assert all(cases[n : n + 6] == [cases[n]] * 6 for n in range(0, 48, 6))
    order = [item.finding["title"] for item in items]
    assert any(order[n : n + 6] != sorted(order[n : n + 6]) for n in range(0, 48, 6))


def test_grading_can_stop_and_go_on(place):
    make_run(place, {BUG[0]: review(finding("P"), finding("W")), CLEAN[0]: review(finding("W"))})
    assert grade_all(place, typed("3", "first", "q")) == 1
    (first,) = read_grades(place.grades)
    assert grade_all(place, typed("3", "second", "3", "third", "q")) == 1
    assert read_grades(place.grades)[0] == first
    assert len(read_grades(place.grades)) == 3
    ask = typed(*["3", "again"] * 3)
    assert grade_all(place, ask) == 0
    assert ask.left == []
    assert [grade["second_look"] for grade in read_grades(place.grades)] == [False] * 3 + [True] * 3


def test_wrong_keys_and_empty_reasons_are_asked_again(place):
    make_run(place, {CLEAN[0]: review(finding("W"))})
    grade_all(place, typed("x", "", "1", "2", "3", "  ", " it is  fine ", "q"))
    (grade,) = read_grades(place.grades)
    assert (grade["grade"], grade["reason"]) == (WRONG, "it is fine")


def test_a_real_problem_can_be_chosen_with_a_proof(place, capsys):
    make_run(place, {CLEAN[0]: review(finding("O"))})
    (item,) = items_of(place)
    add_proof(place, item.id)
    grade_all(place, typed("2", "the test shows it", "q"))
    assert read_grades(place.grades)[0]["grade"] == OTHER
    assert "The problem HAPPENED" in capsys.readouterr().out


def test_a_test_that_shows_nothing_is_reported(place, capsys):
    make_run(place, {CLEAN[0]: review(finding("O"))})
    (item,) = items_of(place)
    add_proof(place, item.id, SHOWS_NOT)
    grade_all(place, typed("2", "q"))
    assert read_grades(place.grades) == []
    assert "did NOT happen" in capsys.readouterr().out


def test_a_claim_that_cannot_be_tried_is_not_shown(place, capsys):
    make_run(place, {CLEAN[0]: review(finding("O"))})
    (item,) = items_of(place)
    (place.results / "proofs").mkdir()
    index = {item.id: {"file": None, "tries": "Nobody can cut the power."}}
    (place.results / "proofs" / "proofs.json").write_text(json.dumps(index))
    grade_all(place, typed("2", "q"))
    assert read_grades(place.grades) == []
    shown = capsys.readouterr().out
    assert "NO TEST OF THIS CLAIM\n  Nobody can cut the power." in shown
    assert "This needs a test" in shown
    grade_by(place, [item])
    with pytest.raises(EvalError, match="no test shows it"):
        summarize(place)


def test_a_skipped_finding_comes_back(place):
    make_run(place, {BUG[0]: review(finding("P"), finding("W"))})
    assert grade_all(place, typed("s", "3", "why")) == 1
    assert len(read_grades(place.grades)) == 1


def test_a_changed_grade_keeps_the_old_one(place):
    make_run(place, {BUG[0]: review(finding("P"))})
    (item,) = items_of(place)
    grade_all(place, typed("3", "not clear", "q"))
    assert grade_all(place, typed("1", "I read it again"), change=item.id) == 0
    old, new = read_grades(place.grades)
    assert (old["grade"], old["changed"]) == (WRONG, False)
    assert (new["grade"], new["changed"], new["reason"]) == (PLANTED, True, "I read it again")
    assert current([old, new])[item.id] == new
    with pytest.raises(EvalError, match="no grade for"):
        grade_all(place, typed(), change="unknown")


def test_near_means_three_lines():
    answer = load_answer(ANSWERS / BUG[0])
    first, last = answer["lines"]

    def at(start, end, file=answer["file"]):
        return is_near({"file": file, "first_line": start, "last_line": end}, answer)

    assert at(first, last) and at(last + 3, last + 9) and at(first - 9, first - 3)
    assert not at(last + 4, last + 9) and not at(first - 9, first - 4)
    assert not at(first, last, "splitapp/other.py")
    assert not is_near({"file": "x", "first_line": 1, "last_line": 1}, {"kind": "clean"})


def test_practice_uses_the_real_tuning_results(tmp_path, capsys):
    place = practice_place(tmp_path / "practice")
    items = items_of(place)
    assert len(items) == 8
    for item in items:
        text = screen(place, item, load_answer(ANSWERS / item.case), "Finding")
        marked = re.findall(r"^> +(\d+) ", text, re.M)
        lines = range(item.finding["first_line"], item.finding["last_line"] + 1)
        assert [int(number) for number in marked] == list(lines)
    assert grading.main(["--practice"], typed("2", "a", "1", "b")) == 0
    shown = capsys.readouterr().out
    assert "2 of 2" in shown and "December 9999" in shown
    assert shown.count("The problem HAPPENED") == 1
