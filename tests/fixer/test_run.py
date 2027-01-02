"""The command for the tuning findings and for the final runs (005 R1, R8, R10-R12)."""

import json
import re
from pathlib import Path

import pytest

from scripts.cases.check import check_frozen
from scripts.fix import run as command
from scripts.fix.run import TUNING_REVIEWS, final_jobs, main, tuning_jobs
from sentinelpr import fixer
from sentinelpr.cases import CASES
from tests.fixer.test_fixer import DECLINE, REFUSED, answer
from tests.reviewer.conftest import KEY
from tests.reviewer.test_agent import call, step
from tests.reviewer.test_reviewer import error

ANSWERS = CASES / "answers"


def test_without_spend_nothing_is_sent(fake, tmp_path, capsys):
    assert main(["all"], fake.client, tmp_path) == 0
    assert "7 findings to fix" in capsys.readouterr().out
    assert fake.requests == [] and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("name", "problem"),
    [("c8v3", "is a final case"), ("zzzz", "no tuning case"), ("d5p1", "nothing to fix")],
)
def test_other_cases_are_refused(fake, tmp_path, capsys, name, problem):
    assert main([name, "--spend"], fake.client, tmp_path) == 1
    assert problem in capsys.readouterr().err
    assert fake.requests == [] and list(tmp_path.iterdir()) == []


def test_each_finding_is_the_one_that_004_saved():
    jobs = tuning_jobs("all")
    saved = json.loads(TUNING_REVIEWS.read_text())["reviews"]
    expected = [(entry["case"], found) for entry in saved for found in entry["findings"]]
    assert [(job.case.name, job.finding.model_dump()) for job in jobs] == expected
    assert len({job.id for job in jobs}) == 7


def test_one_fix_is_shown_and_saved(fake, tmp_path, capsys):
    """The patch is useless, but it is tried in the real project of the case."""
    line = (CASES / "app/splitapp/money.py").read_text().split("\n")[0]
    edit = {"file": "splitapp/money.py", "old_text": line, "new_text": f"{line}\n"}
    test = "def test_it():\n    print('\\x1b[2J')\n    assert 0\n"
    fake.replies = [step(call("search_code", text="find_by_name")), answer(edit, test=test), DECLINE]
    assert main(["t8m2", "--spend"], fake.client, tmp_path) == 0
    shown = capsys.readouterr().out
    assert "search_code(find_by_name) gave" in shown
    assert "Try 1 failed: new test with the patch" in shown
    assert "RESULT: DECLINED. It can't happen." in shown
    assert "0 tested, 0 not fixed, 1 declined, 0 failed. Cost: $" in shown
    assert "\x1b" not in shown
    (path,) = tmp_path.iterdir()
    saved = json.loads(path.read_text())
    assert saved["findings_from"] == TUNING_REVIEWS.name
    (entry,) = saved["fixes"]
    assert (entry["case"], entry["result"], len(entry["attempts"])) == ("t8m2", "declined", 1)
    assert saved["case_set_version"] == "1.0"
    assert KEY not in path.read_text()


def test_it_goes_on_after_a_failed_fix(fake, tmp_path, capsys):
    fake.replies = [error(400), *[DECLINE] * 6]
    assert main(["all", "--spend"], fake.client, tmp_path) == 1
    assert "6 declined, 1 failed" in capsys.readouterr().out


def test_it_stops_if_the_account_fails(fake, tmp_path, capsys):
    fake.replies = [DECLINE, error(401)]
    assert main(["all", "--spend"], fake.client, tmp_path) == 1
    assert len(fake.requests) == 2
    assert "Stopped early" in capsys.readouterr().err


@pytest.fixture
def opened(monkeypatch):
    """Return every file that our code opens through a path."""
    paths = []
    for name in ("open", "read_text", "read_bytes"):
        real = getattr(Path, name)

        def watched(path, *args, _real=real, **options):
            paths.append(path)
            return _real(path, *args, **options)

        monkeypatch.setattr(Path, name, watched)
    return paths


def assert_no_answer(opened, fake, jobs):
    assert not any(ANSWERS in path.parents or path.name == "grades.json" for path in opened)
    sent = json.dumps(fake.bodies)
    for text in {job.id for job in jobs} | {job.case.name for job in jobs}:
        assert text not in sent
    assert command.RESULTS.name not in sent


def test_no_answer_is_opened_or_sent(fake, tmp_path, opened):
    fake.replies = [REFUSED, DECLINE] * 7
    assert main(["all", "--spend"], fake.client, tmp_path) == 0
    assert any(CASES / "tuning" in path.parents for path in opened)
    assert_no_answer(opened, fake, tuning_jobs("all"))


# The final runs, with a fake OpenAI and without running the app's tests each time.


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(fixer, "passing_tests", lambda folder: frozenset({"x"}))
    monkeypatch.setattr(
        command, "check_unchanged", lambda also, answers: check_frozen(CASES, answers)
    )


def saved(folder):
    return [json.loads(path.read_text()) for path in sorted(folder.iterdir())]


def test_the_final_plan_is_free(quick, fake, tmp_path, capsys):
    assert main(["final"], fake.client, tmp_path) == 0
    shown = capsys.readouterr().out
    assert "50 fixes, 3 run(s)" in shown
    for count in (15, 17, 18):
        assert f"{count} findings of " in shown
    assert fake.requests == [] and list(tmp_path.iterdir()) == []


def test_each_final_finding_is_fixed_once_and_never_again(quick, fake, tmp_path, capsys, opened):
    fake.replies = [DECLINE] * 50
    assert main(["final", "--spend"], fake.client, tmp_path) == 0
    files = {data["findings_from"]: data for data in saved(tmp_path)}
    wanted = final_jobs()
    assert set(files) == set(wanted)
    for source, jobs in wanted.items():
        assert [fix["finding_id"] for fix in files[source]["fixes"]] == [job.id for job in jobs]
    everything = [job for jobs in wanted.values() for job in jobs]
    assert_no_answer(opened, fake, everything)
    assert "It can't happen" not in capsys.readouterr().out
    assert main(["final", "--spend"], fake.client, tmp_path) == 1
    assert "never another one" in capsys.readouterr().err
    assert len(fake.requests) == 50


def test_a_final_run_that_stopped_can_be_finished(quick, fake, tmp_path, capsys):
    fake.replies = [error(400), *[DECLINE] * 2, error(401)]
    assert main(["final", "--spend"], fake.client, tmp_path) == 1
    (first,) = tmp_path.iterdir()
    assert f"--finish {first.name}" in capsys.readouterr().out
    # A new run is refused until this one is complete.
    assert main(["final", "--spend"], fake.client, tmp_path) == 1
    assert "A run has stopped" in capsys.readouterr().err
    # A failure of the agent itself stays. Only the lost fix and the rest are made.
    fake.replies = [DECLINE] * 12
    assert main(["final", "--spend", "--finish", first.name], fake.client, tmp_path) == 0
    (rest,) = [data for data in saved(tmp_path) if data["finishes"]]
    assert (rest["finishes"], len(rest["fixes"])) == (first.name, 12)
    assert main(["final", "--spend", "--finish", first.name], fake.client, tmp_path) == 1
    assert "is complete" in capsys.readouterr().err
    fake.replies = [DECLINE] * 35
    assert main(["final", "--spend"], fake.client, tmp_path) == 0
    assert len(list(tmp_path.iterdir())) == 4


def test_a_changed_agent_cannot_finish_a_run(quick, fake, tmp_path, capsys):
    fake.replies = [error(401)]
    main(["final", "--spend"], fake.client, tmp_path)
    (first,) = tmp_path.iterdir()
    first.write_text(json.dumps(json.loads(first.read_text()) | {"prompt_version": 9}))
    assert main(["final", "--spend", "--finish", first.name], fake.client, tmp_path) == 1
    assert "changed since the run stopped" in capsys.readouterr().err


def test_changes_that_are_not_committed_stop_the_final_runs(fake, tmp_path, capsys, monkeypatch):
    def refuse(also, answers):
        raise command.EvalError(f"Commit these first: {also} {answers}")

    monkeypatch.setattr(command, "check_unchanged", refuse)
    assert main(["final", "--spend"], fake.client, tmp_path) == 1
    assert "eval/results/004-agent-tools'] False" in capsys.readouterr().err
    assert fake.requests == []


def test_the_frozen_check_can_leave_out_the_answers(opened, tmp_path):
    assert check_frozen(CASES, answers=False) == ("1.0", [])
    assert opened and not any(ANSWERS in path.parents for path in opened)
    assert check_frozen(CASES) == ("1.0", [])
    assert any(ANSWERS in path.parents for path in opened)
