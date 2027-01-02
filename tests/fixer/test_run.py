"""The command for the tuning findings (005 R1, R8, R10, R11)."""

import json
import re
from pathlib import Path

import pytest

from scripts.fix import run as command
from scripts.fix.run import TUNING_REVIEWS, main, tuning_jobs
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


def test_no_answer_is_opened_or_sent(fake, tmp_path, monkeypatch):
    opened = []
    for name in ("open", "read_text", "read_bytes"):
        real = getattr(Path, name)

        def watched(path, *args, _real=real, **options):
            opened.append(path)
            return _real(path, *args, **options)

        monkeypatch.setattr(Path, name, watched)
    fake.replies = [REFUSED, DECLINE] * 7
    assert main(["all", "--spend"], fake.client, tmp_path) == 0
    assert any(CASES / "tuning" in path.parents for path in opened)
    assert not any(ANSWERS in path.parents or path.name == "grades.json" for path in opened)
    sent = json.dumps(fake.bodies)
    assert not re.search("|".join(job.id for job in tuning_jobs("all")), sent)
    for case in (CASES / "tuning").iterdir():
        assert case.name not in sent
    assert command.RESULTS.name not in sent
