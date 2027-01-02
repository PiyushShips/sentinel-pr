"""Hidden tests decide what is verified, and the rule is applied exactly (005 R13, R14, R16).

The real hidden tests run here only on tuning cases. The final cases get made-up results, so that
nobody learns from a test how good the suggested code of 004 is, before the tuning is over.
"""

import json

import pytest

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.grade import OTHER, PLANTED, WRONG
from scripts.fix import score as scoring
from scripts.fix.run import Job, final_jobs
from scripts.fix.score import (
    Checked,
    ScoreError,
    check_one,
    decide,
    main,
    score_final,
    score_run,
    score_tuning,
)
from sentinelpr.cases import CASES, load_case, prepare_folder
from sentinelpr.findings import Finding
from sentinelpr.fixer import FixAnswer, make_attempt
from sentinelpr.project import Project
from sentinelpr.settings import load_settings
from sentinelpr.trial import passing_tests

LIMITS = load_settings().fix
FILE = "splitapp/groups.py"
RIGHT = {"file": FILE, "old_text": "in group.active_members():\n        known", "new_text": ""}
RIGHT |= {"new_text": "in group.members:\n        known"}
FIRST_LINE = (CASES / "app" / FILE).read_text().split("\n")[0]
USELESS = {"file": FILE, "old_text": FIRST_LINE, "new_text": f"{FIRST_LINE}\nNEW = 1"}
FINDING = Finding(
    file=FILE,
    first_line=60,
    last_line=60,
    severity="high",
    title="A title",
    reason="A reason",
    suggested_code=None,
)
CASE_IDS = sorted(path.name for path in (CASES / "final").iterdir() if path.is_dir())
BUGS = [case for case in CASE_IDS if load_answer(ANSWERS / case)["kind"] == "bug"]
CLEAN = [case for case in CASE_IDS if case not in BUGS]


def job(case="t8m2", code=None):
    finding = FINDING.model_copy(update={"suggested_code": code})
    return Job("an id", CASES / "tuning" / case, finding)


def entry(*edits, result="tested", test="def test_it():\n    pass\n", **changes):
    return {
        "finding_id": "an id",
        "result": result,
        "attempts": [{"edits": list(edits), "test": test}],
        "cost_usd": 0.001,
        "known_cost_usd": 0.001,
        "all_seconds": 2.0,
    } | changes


def test_a_right_fix_is_verified():
    assert check_one(job(), entry(RIGHT), LIMITS) == (Checked(True), Checked(None))


def test_a_fix_that_only_passes_its_own_test_is_not_verified(tmp_path):
    """Its test asks for a name that the patch adds, so it says nothing about the bug."""
    test = "from splitapp import groups\n\n\ndef test_it():\n    assert groups.__dict__.get('NEW')\n"
    app = prepare_folder(load_case(CASES / "tuning/t8m2"), tmp_path / "work") / "app"
    asked = FixAnswer(explanation="", edits=[USELESS], test=test, decline_reason=None)
    made = make_attempt(asked, app, Project.load(app).paths, passing_tests(app), LIMITS)
    assert made.failed is None
    fixed, _ = check_one(job(), entry(USELESS, test=test), LIMITS)
    assert fixed.verified is False
    assert "don't pass" in fixed.problem


def test_only_the_last_try_of_a_tested_fix_counts():
    two = entry(USELESS)
    two["attempts"].append(entry(RIGHT)["attempts"][0])
    assert check_one(job(), two, LIMITS)[0].verified is True
    for result in ("not fixed", "declined", "failed"):
        assert check_one(job(), entry(RIGHT, result=result), LIMITS)[0].verified is None


@pytest.mark.parametrize(
    ("code", "verified"),
    [
        ("    for member in group.members:", True),
        ("    for member in group.active_members():  # the same", False),
        ("    for member in group.members", False),
        ("", False),
    ],
)
def test_the_suggested_code_is_measured_in_the_same_way(code, verified):
    _, suggested = check_one(job(code=code), entry(result="declined"), LIMITS)
    assert suggested.verified is verified


def test_a_clean_case_has_no_hidden_test():
    both = check_one(job("d5p1", "x"), entry(RIGHT), LIMITS)
    assert both == (Checked(None), Checked(None))


def test_a_saved_fix_that_cannot_be_used_is_an_error():
    with pytest.raises(ScoreError, match="can't be used"):
        check_one(job(), entry(RIGHT | {"old_text": "not there"}), LIMITS)


def test_the_first_live_fix_can_be_scored_twice(tmp_path):
    saved = "20270102T085259Z-fc6eb7.json"
    (tmp_path / "tuning").mkdir()
    (tmp_path / "tuning" / saved).write_bytes((scoring.RESULTS / "tuning" / saved).read_bytes())
    score, text, _ = score_tuning(tmp_path / "tuning" / saved)
    assert main([saved], tmp_path) == 0
    assert json.loads((tmp_path / "tuning/scores" / saved).read_text()) == score
    assert score["bugs_fixed"]["of"] == 1 and "Bugs with a verified fix" in text


# The metrics, with made-up rows.


def row(case, result="tested", verified=None, grade=PLANTED, suggestion=None, tries=1, **changes):
    return {
        "case": case,
        "finding_id": f"{case} {grade}",
        "grade": grade,
        "result": result,
        "tries": tries,
        "verified": verified,
        "problem": None,
        "suggestion_verified": suggestion,
        "suggestion_problem": None,
        "cost_usd": 0.001,
        "known_cost_usd": 0.001,
        "seconds": 2.0,
    } | changes


def test_made_up_fixes_give_known_numbers():
    rows = [
        row(BUGS[0], verified=True, suggestion=True),
        row(BUGS[1], verified=True, tries=3),
        row(BUGS[2], verified=False),
        row(BUGS[3], "not fixed", tries=3, suggestion=False),
        # A second finding on a bug that is fixed already, and one that isn't the planted bug.
        row(BUGS[0], verified=False, grade=OTHER),
        row(BUGS[4], "declined", grade=WRONG, tries=0, cost_usd=None),
        row(CLEAN[0], grade=WRONG),
        row(CLEAN[1], "declined", grade=OTHER, tries=0),
    ]
    made = score_run(rows, CASE_IDS)
    assert made["bugs_fixed"] == {"count": 2, "of": 15}
    assert made["bugs_fixed_by_suggested_code"] == {"count": 1, "of": 15}
    assert made["suggestions_on_bugs"] == 2
    assert made["trust"] == {"count": 2, "of": 3}
    assert made["tested_but_not_verified"] == [f"{BUGS[2]} {PLANTED}", f"{BUGS[0]} {OTHER}"]
    assert made["results"] == {"tested": 5, "not fixed": 1, "declined": 2, "failed": 0}
    assert made["fixed_at_the_first_try"] == {"count": 1, "of": 15}
    assert made["tries_of_verified_fixes"] == {"sum": 4, "of": 2}
    assert made["doubtful_findings"] == {
        "graded_wrong": {"findings": 2, "declined": 1, "tested": 1},
        "graded_other_real": {"findings": 2, "declined": 1, "tested": 1},
        "on_clean_cases": {"findings": 2, "declined": 1, "tested": 1},
    }
    assert (made["known_cost_usd"], made["cost_is_complete"]) == (0.008, False)
    assert len(made["bugs_not_fixed"]) == 13 and BUGS[0] not in made["bugs_not_fixed"]


def totals(fixed=24, suggested=23, trust=(8, 10), bugs=45):
    return {
        "bugs_fixed": {"count": fixed, "of": bugs},
        "bugs_fixed_by_suggested_code": {"count": suggested, "of": bugs},
        "trust": {"count": trust[0], "of": trust[1]},
    }


@pytest.mark.parametrize(
    ("changes", "passed"),
    [
        ({}, [True, True, True]),
        ({"fixed": 45, "suggested": 0, "trust": (45, 45)}, [True, True, True]),
        ({"fixed": 23, "suggested": 22}, [False, True, True]),
        ({"suggested": 24}, [True, False, True]),
        ({"trust": (79, 100)}, [True, True, False]),
        ({"trust": (799, 1_000)}, [True, True, False]),
        ({"trust": (80, 100)}, [True, True, True]),
        ({"fixed": 0, "suggested": 0, "trust": (0, 0)}, [False, False, False]),
    ],
)
def test_the_rule_at_its_limits(changes, passed):
    made = decide(totals(**changes))
    assert [check["passed"] for check in made["checks"]] == passed
    assert made["build_fix_command"] is all(passed)


def test_the_rule_needs_all_three_runs():
    with pytest.raises(ScoreError, match="needs 45 bugs"):
        decide(totals(bugs=30))


# The final score, without running a hidden test of a final case.


@pytest.fixture
def final(tmp_path, monkeypatch):
    """Save three made-up runs, and replace the hidden tests with made-up results."""
    checked = []

    def check_all(jobs, entries, grades):
        checked.append(len(jobs))
        return [
            row(job.case.name, verified=job.case.name in BUGS or None, grade=grades[job.id])
            for job in jobs
        ]

    monkeypatch.setattr(scoring, "check_all", check_all)
    monkeypatch.setattr(scoring, "check_unchanged", lambda: None)
    same = {
        "git_commit": "a" * 40,
        "case_set_version": "1.0",
        "prompt_version": 1,
        "prompt_sha256": "x",
        "settings": load_settings().model_dump(mode="json"),
    }
    for number, (source, jobs) in enumerate(final_jobs().items()):
        fixes = [
            {"finding_id": job.id, "case": job.case.name, "result": "declined", "reason": "No."}
            for job in jobs
        ]
        data = same | {"finishes": None, "findings_from": source, "fixes": fixes}
        (tmp_path / f"20270103T00000{number}Z-aaaaaa.json").write_text(json.dumps(data))
    return tmp_path, checked


def change(path, edit):
    data = json.loads(path.read_text())
    edit(data)
    path.write_text(json.dumps(data))


def test_the_final_score_is_the_same_every_time(final):
    folder, checked = final
    assert main(["final"], folder) == 0
    assert checked == [15, 17, 18]
    first = [(folder / name).read_bytes() for name in ("score.json", "score.md")]
    assert main(["final"], folder) == 0
    assert first == [(folder / name).read_bytes() for name in ("score.json", "score.md")]
    score = json.loads(first[0])
    assert [run["bugs_fixed"]["of"] for run in score["runs"]] == [15, 15, 15]
    assert score["all_runs"]["fixes"] == 50
    assert score["decision"] == decide(score["all_runs"])
    assert "**The rule says: build `/fix` (007).**" in first[1].decode()


@pytest.mark.parametrize(
    ("edit", "problem"),
    [
        (lambda data: data["fixes"].pop(), "misses 1 fixes"),
        (
            lambda data: data["fixes"][0].update(result="failed", reason="OpenAI refused the key"),
            "misses 1 fixes",
        ),
        (lambda data: data.update(git_commit="b" * 40), "different versions"),
    ],
)
def test_runs_that_are_not_complete_are_not_scored(final, capsys, edit, problem):
    folder, checked = final
    change(max(folder.iterdir()), edit)
    assert main(["final"], folder) == 1
    assert problem in capsys.readouterr().err
    assert checked == [] and not (folder / "score.json").exists()


def test_nothing_is_scored_before_all_runs_exist(final):
    folder, checked = final
    max(folder.iterdir()).unlink()
    with pytest.raises(ScoreError, match="2 of 3 final runs exist"):
        score_final(folder)
    assert checked == []
