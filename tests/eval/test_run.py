"""Each run is fair, complete and on purpose (003 R1-R6)."""

import io
import json
import shutil
import subprocess

import httpx2
import pytest

from scripts.eval import run as evaluation
from scripts.eval.run import EvalError, check_unchanged, main, read_runs
from sentinelpr import review as reviewer_command
from sentinelpr.cases import CASES, case_folders, load_case, load_project
from tests.reviewer.conftest import KEY, reply
from tests.reviewer.test_agent import call, step

FINAL = sorted(folder.name for folder in (CASES / "final").iterdir() if folder.is_dir())
FINDING = {
    "file": "splitapp/none.py",
    "first_line": 1,
    "last_line": 1,
    "severity": "high",
    "title": "Secret title",
    "reason": "Something.",
    "suggested_code": None,
}


def error(status, code):
    return httpx2.Response(status, json={"error": {"message": f"No {KEY}", "code": code}})


NO_CREDIT = error(429, "insufficient_quota")
BAD_KEY = error(401, "invalid_api_key")


@pytest.fixture(params=[False, True], ids=["no tools", "tools"])
def tools(request, settings, monkeypatch):
    """Measure the version of 003, and then the one of 004."""
    changed = settings.tools.model_copy(update={"enabled": request.param})
    chosen = settings.model_copy(update={"tools": changed})
    monkeypatch.setattr(evaluation, "load_settings", lambda: chosen)
    return request.param


@pytest.fixture
def start(fake, tmp_path, monkeypatch, tools):
    """Run the command as if everything were committed."""
    monkeypatch.setattr(evaluation, "check_unchanged", lambda: None)

    def run(*args, replies=()):
        fake.replies = list(replies)
        code = main(args, fake.client, tmp_path / "results")
        assert fake.replies == [], "fewer calls than expected"
        return code

    return run


@pytest.fixture
def names(tmp_path):
    return lambda: list(read_runs(tmp_path / "results"))


@pytest.fixture
def saved(tmp_path):
    return lambda: list(read_runs(tmp_path / "results").values())


def cases_of(run):
    return [entry["case"] for entry in run["reviews"]]


def test_three_runs_review_every_final_case_once(start, saved, fake, tools):
    assert len(FINAL) == 20
    assert start("--spend", replies=[reply()] * 60) == 0
    assert [cases_of(run) for run in saved()] == [FINAL] * 3
    assert [run["finishes"] for run in saved()] == [None] * 3
    assert len(fake.requests) == 60
    assert [run["tools"] for run in saved()] == [tools] * 3
    assert all(("tools" in body) == tools for body in fake.bodies)


def test_the_runs_have_the_same_agent(start, saved):
    start("--spend", replies=[reply()] * 60)
    first, *others = saved()
    for other in others:
        assert all(first[name] == other[name] for name in evaluation.SAME)


def test_nothing_is_sent_without_the_option(start, saved, fake, capsys):
    assert start() == 0
    assert (fake.requests, saved()) == ([], [])
    assert "60 reviews" in capsys.readouterr().out


def test_nothing_is_sent_if_something_changed(fake, tmp_path, monkeypatch, capsys):
    def changed():
        raise EvalError("Commit these first")

    monkeypatch.setattr(evaluation, "check_unchanged", changed)
    assert main(["--spend"], fake.client, tmp_path) == 1
    assert (fake.requests, list(tmp_path.iterdir())) == ([], [])
    assert "Commit these first" in capsys.readouterr().err


def test_a_missing_key_stops_before_a_file_is_made(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(evaluation, "check_unchanged", lambda: None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["--spend"], None, tmp_path) == 1
    assert list(tmp_path.iterdir()) == []


def test_a_fourth_run_is_refused(start, saved, fake, capsys):
    start("--spend", "--runs", "2", replies=[reply()] * 40)
    assert start("--spend", "--runs", "2") == 1
    assert "2 of 3 runs exist" in capsys.readouterr().err
    assert start("--spend", "--runs", "1", replies=[reply()] * 20) == 0
    assert start("--spend", "--runs", "1") == 1
    assert len(saved()) == 3


def test_findings_are_saved_but_not_shown(start, saved, capsys):
    patch = (CASES / "final" / FINAL[0] / "change.patch").read_text()
    path = patch.split("+++ b/")[1].split("\n")[0]
    start_line = int(patch.split("@@ -")[1].split("+")[1].split(",")[0])
    lines = patch.split("@@ -")[1].split("\n")[1:]
    offset = next(number for number, line in enumerate(lines) if line.startswith("+"))
    line = start_line + sum(not text.startswith("-") for text in lines[:offset])
    finding = FINDING | {"file": path, "first_line": line, "last_line": line}
    answer = reply(json.dumps({"findings": [finding]}))
    start("--spend", "--runs", "1", replies=[answer] + [reply()] * 19)
    assert saved()[0]["reviews"][0]["findings"] == [finding]
    shown = capsys.readouterr().out
    assert "Secret title" not in shown and path not in shown


@pytest.mark.parametrize("stop", [[NO_CREDIT], [BAD_KEY], [httpx2.ConnectError("x")] * 2])
def test_a_run_that_stopped_can_be_finished(start, saved, names, stop):
    assert start("--spend", replies=[reply()] * 5 + stop) == 1
    (first,) = saved()
    assert cases_of(first) == FINAL[:6]
    name = names()[0]
    assert start("--spend", "--finish", name, replies=[reply()] * 15) == 0
    before, after = saved()
    assert before == first
    assert after["finishes"] == name
    assert cases_of(after) == FINAL[5:]
    assert start("--spend", "--finish", name) == 1


def test_a_failure_of_the_agent_stays_a_failure(start, saved, names, tools):
    bad = [reply("not json")] * (3 if tools else 2)
    assert start("--spend", "--runs", "1", replies=bad + [reply()] * 19) == 0
    (run,) = saved()
    assert run["reviews"][0]["status"] == "failed"
    assert run["totals"]["finished"] == 19
    assert start("--spend", "--finish", names()[0]) == 1


def test_finishing_twice_in_parts(start, saved, names):
    start("--spend", "--runs", "1", replies=[reply()] * 5 + [NO_CREDIT])
    name = names()[0]
    assert start("--spend", "--finish", name, replies=[reply()] * 3 + [NO_CREDIT]) == 1
    assert start("--spend", "--finish", name, replies=[reply()] * 12) == 0
    finished = [e["case"] for run in saved() for e in run["reviews"] if e["status"] == "finished"]
    assert sorted(finished) == FINAL
    part = names()[1]
    assert start("--spend", "--finish", part) == 1


def test_another_version_cannot_finish_a_run(start, saved, tmp_path):
    start("--spend", "--runs", "1", replies=[reply()] * 5 + [NO_CREDIT])
    (path,) = (tmp_path / "results").iterdir()
    path.write_text(json.dumps(json.loads(path.read_text()) | {"git_commit": "other"}))
    assert start("--spend", "--finish", path.name) == 1
    assert len(saved()) == 1


def test_an_unknown_file_cannot_be_finished(start):
    assert start("--spend", "--finish", "nothing.json") == 1


def test_no_answer_is_opened_and_no_case_id_is_sent(start, fake, monkeypatch):
    really_open = io.open

    def guarded(file, *args, **kwargs):
        assert "answers" not in str(file), f"opened {file}"
        return really_open(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", guarded)
    with pytest.raises(AssertionError, match="opened"):
        (CASES / "answers" / FINAL[0] / "answer.json").read_text()
    assert start("--spend", "--runs", "1", replies=[reply()] * 20) == 0
    sent = json.dumps(fake.bodies)
    assert not any(folder.name in sent for folder in case_folders())


@pytest.mark.parametrize("tools", [True], indirect=True)
def test_each_final_case_gets_its_own_files(start, saved, fake, tools):
    """The agent reads a changed file in every case, and no request holds a case ID (004 R4)."""
    replies, paths = [], []
    for case in FINAL:
        patch = (CASES / "final" / case / "change.patch").read_text()
        paths.append(patch.split("+++ b/")[1].split("\n")[0])
        first = call(path=paths[-1], first_line=1, last_line=300)
        replies += [step(first), reply()]
    assert start("--spend", "--runs", "1", replies=replies) == 0
    for case, path, body in zip(FINAL, paths, fake.bodies[1::2], strict=True):
        whole = load_project(load_case(CASES / "final" / case)).text_of(path)
        got = body["input"][-1]["output"].split("\n")[2:-1]
        assert [row.split(" ", 1)[1] for row in got] == whole.split("\n")[:-1]
    sent = json.dumps(fake.bodies)
    assert not any(folder.name in sent for folder in case_folders())
    assert all(len(entry["tries"][0]["calls"]) == 1 for entry in saved()[0]["reviews"])


def test_the_first_command_still_refuses_final_cases(fake, tmp_path):
    assert reviewer_command.main([FINAL[0]], fake.client, tmp_path) == 1
    assert fake.requests == []


@pytest.fixture
def project(tmp_path):
    """A small project where everything is committed."""
    root = tmp_path / "project"
    (root / "sentinelpr").mkdir(parents=True)
    (root / "sentinelpr" / "a.py").write_text("x = 1\n")
    shutil.copytree(CASES, root / "cases", ignore=shutil.ignore_patterns("__pycache__"))
    user = ["-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q"], ["add", "-A"], [*user, "commit", "-qm", "All"]):
        subprocess.run(["git", *args], cwd=root, check=True)
    return root


def test_an_unchanged_project_is_accepted(project):
    check_unchanged(project, project / "cases")
    results = project / "eval" / "results"
    results.mkdir(parents=True)
    (results / "new.json").write_text("{}")
    check_unchanged(project, project / "cases")


@pytest.mark.parametrize("name", ["sentinelpr/a.py", "sentinelpr/new.py", "uv.lock"])
def test_changed_code_is_refused(project, name):
    (project / name).write_text("x = 2\n")
    with pytest.raises(EvalError, match="Commit these first"):
        check_unchanged(project, project / "cases")


def test_a_committed_change_to_a_case_is_refused(project):
    path = project / "cases" / "final" / FINAL[0] / "pr.json"
    path.write_text(path.read_text() + "\n")
    user = ["-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *user, "commit", "-qam", "Change"], cwd=project, check=True)
    with pytest.raises(EvalError, match="differ from the frozen version"):
        check_unchanged(project, project / "cases")


def test_no_project_is_refused(tmp_path):
    with pytest.raises(EvalError, match="Git"):
        check_unchanged(tmp_path, CASES)
