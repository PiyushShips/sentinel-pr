"""The whole run on a pull request, with a fake GitHub.

It covers 002 R1, R3-R6, R8, R9, R11, R14, and 004 R16.
"""

import json

import httpx2
import pytest
import requests

from sentinelpr import github, github_review, project
from sentinelpr.comments import FINDING_MARKER
from sentinelpr.github_review import main
from tests.github.conftest import DIFF, REPOSITORY, TOKEN, archive, sha
from tests.reviewer.conftest import KEY, reply
from tests.reviewer.test_agent import call, results, step


def finding(line=2, last=None, **changes):
    return {
        "file": "x.py",
        "first_line": line,
        "last_line": last or line,
        "severity": "high",
        "title": "Wrong total",
        "reason": "It adds twice.",
        "suggested_code": "fixed",
    } | changes


def answer(*findings):
    return reply(json.dumps({"findings": findings}))


class Runner:
    def __init__(self, hub, fake, connect, folder, capsys):
        self.hub, self.fake, self.connect, self.capsys = hub, fake, connect, capsys
        self.event_file = folder / "event.json"
        self.results = folder / "results"
        self.env = {
            "GITHUB_REPOSITORY": REPOSITORY,
            "GITHUB_EVENT_PATH": str(self.event_file),
            "GITHUB_TOKEN": TOKEN,
            "SENTINELPR_RESULTS": str(self.results),
        }
        self.pull = {
            "number": 7,
            "draft": False,
            "head": {"sha": hub.head, "repo": {"full_name": REPOSITORY}},
        }
        self.shown = ""

    def run(self, *replies):
        self.fake.replies = list(replies)
        self.pull["head"]["sha"] = self.hub.head
        self.event_file.write_text(json.dumps({"pull_request": self.pull}))
        return self.start()

    def start(self):
        code = main(self.env, self.connect, self.fake.client)
        output = self.capsys.readouterr()
        self.shown += output.out + output.err
        assert self.fake.replies == [], "fewer calls to OpenAI than expected"
        return code

    @property
    def saved(self):
        return [json.loads(path.read_text()) for path in sorted(self.results.glob("*.json"))]

    @property
    def summary(self):
        (only,) = [item for item in self.hub.summaries if "sentinelpr:summary" in item["body"]]
        return only["body"]


@pytest.fixture
def job(hub, fake, quick_connect, tmp_path, capsys):
    return Runner(hub, fake, quick_connect, tmp_path, capsys)


def test_a_first_run_posts_one_review_and_one_summary(job, hub):
    assert job.run(answer(finding(), finding(3, 4, severity="low", title="Slow @x"))) == 0
    (review,) = hub.reviews
    assert review["event"] == "COMMENT"
    assert review["commit_id"] == sha(1)
    assert review["body"].startswith("2 new comments for commit 0000000.")
    one, two = review["comments"]
    assert (one["path"], one["line"], one["side"]) == ("x.py", 2, "RIGHT")
    assert "start_line" not in one
    assert "```suggestion\nfixed\n```" in one["body"]
    assert (two["start_line"], two["line"]) == (3, 4)
    assert job.summary.startswith(f"<!-- sentinelpr:summary commit={sha(1)} status=finished -->\n")
    assert "2 problems found" in job.summary
    assert f"Reviewed commit {sha(1)}" in job.summary
    assert "**High:** Wrong total (x.py, line 2)" in job.summary
    assert "**Low:** Slow @\u200bx (x.py, lines 3-4)" in job.summary
    assert "Cost: $0.000232" in job.summary
    assert hub.changes[-1][1] == "/issues/7/comments"


def test_the_model_gets_the_pull_request(job, hub, fake):
    hub.body = None
    job.run(answer())
    sent = fake.bodies[0]["input"][0]["content"]
    assert "Add lines" in sent and "2 + two" in sent
    assert "None" not in sent and REPOSITORY not in sent


def test_a_clean_pull_request_gets_only_a_summary(job, hub):
    assert job.run(answer()) == 0
    assert hub.reviews == []
    assert "No problems found" in job.summary


def test_updates_keep_one_summary_and_repeat_nothing(job, hub):
    job.run(answer(finding()))
    for number in (2, 3, 4):
        hub.head = sha(number)
        same = finding(title=f"Other words {number}", reason="Said differently.")
        assert job.run(answer(same)) == 0
    assert len(hub.summaries) == 1
    assert f"commit={sha(4)}" in job.summary and "Other words 4" in job.summary
    assert len(hub.reviews) == 1

    hub.head = sha(5)
    job.run(answer(finding(), finding(5, title="Near"), finding(6, title="New one")))
    assert [comment["line"] for comment in hub.reviews[1]["comments"]] == [6]
    assert "Near" in job.summary
    assert hub.reviews[1]["body"].startswith("1 new comment for")


def test_comments_are_compared_where_they_are_now(job, hub):
    job.run(answer(finding(2)))
    hub.comments[0]["line"] = 10
    hub.head = sha(2)
    job.run(answer(finding(10, title="Moved"), finding(2, title="Really new")))
    assert [comment["line"] for comment in hub.reviews[1]["comments"]] == [2]
    for comment in hub.comments:
        comment["line"] = None
    hub.head = sha(3)
    job.run(answer(finding(10)))
    assert len(hub.reviews) == 3


def test_old_comments_are_found_on_later_pages(job, hub):
    hub.page_size = 2
    for number in range(5):
        hub.add_comment(f"Comment {number}", author="somebody")
        hub.add_line_comment("y.py", number, "A comment")
    job.run(answer(finding()))
    hub.head = sha(2)
    job.run(answer(finding()))
    assert len(hub.reviews) == 1
    assert f"commit={sha(2)}" in job.summary


def test_a_copied_marker_is_ignored(job, hub):
    marker = f"<!-- sentinelpr:summary commit={sha(1)} status=finished -->"
    hub.add_comment(marker, author="somebody")
    hub.add_line_comment("x.py", 2, FINDING_MARKER)
    hub.comments[0]["user"] = {"login": "somebody"}
    hub.comments.append(hub.comments[0] | {"user": None})
    assert job.run(answer(finding())) == 0
    assert hub.summaries[0]["body"] == marker
    assert len(hub.summaries) == 2
    assert len(hub.reviews) == 1


def test_a_finished_commit_is_not_reviewed_again(job, hub, fake):
    job.run(answer(finding()))
    changes = len(hub.changes)
    assert job.run() == 0
    assert len(fake.requests) == 1
    assert len(hub.changes) == changes
    assert "already has a finished review" in job.shown


def test_a_failed_commit_can_be_reviewed_again(job, hub):
    bad = reply("not json")
    assert job.run(bad, bad, bad) == 1
    assert "status=failed" in job.summary
    assert job.run(answer(finding())) == 0
    assert "status=finished" in job.summary
    assert len(hub.summaries) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"draft": True},
        {"draft": None},
        {"head": {"sha": sha(1), "repo": {"full_name": "stranger/demo"}}},
        {"head": {"sha": sha(1), "repo": None}},
        {"head": {"sha": "main", "repo": {"full_name": REPOSITORY}}},
        {"number": "7"},
    ],
)
def test_drafts_forks_and_unclear_events_are_skipped(job, hub, fake, change):
    job.event_file.write_text(json.dumps({"pull_request": job.pull | change}))
    assert job.start() == 0
    assert "Skipped." in job.shown
    assert (fake.requests, hub.calls, job.saved) == ([], [], [])


@pytest.mark.parametrize("event", ["{}", '{"pull_request": {}}', "[]", "", None])
def test_an_empty_event_is_skipped(job, hub, fake, event):
    if event is not None:
        job.event_file.write_text(event)
    assert job.start() == 0
    assert (fake.requests, hub.calls) == ([], [])


def test_an_older_commit_is_skipped(job, hub, fake):
    job.event_file.write_text(json.dumps({"pull_request": job.pull}))
    hub.head = sha(2)
    assert job.start() == 0
    assert (fake.requests, hub.changes) == ([], [])


def assert_failed(job, problem):
    assert "the review failed" in job.summary and "status=failed" in job.summary
    assert problem in job.summary
    assert "No problems found" not in job.summary + job.shown


def test_a_large_pull_request_fails_without_a_call(job, hub, fake):
    hub.diff = "--- a/x\n+++ b/x\n@@ -0,0 +1,501 @@\n" + "+x\n" * 501
    assert job.run() == 1
    assert fake.requests == []
    assert_failed(job, "changes 501 lines")
    assert job.saved[0]["reviews"][0]["status"] == "failed"


def test_an_openai_error_is_shown(job, hub):
    error = {"error": {"message": f"Bad key {KEY}", "code": "invalid_api_key"}}
    assert job.run(httpx2.Response(401, json=error)) == 1
    assert_failed(job, "OpenAI refused the key")


def test_a_missing_key_is_shown(job, hub):
    job.event_file.write_text(json.dumps({"pull_request": job.pull}))
    assert main(job.env, job.connect) == 1
    assert_failed(job, "There is no OpenAI key")


@pytest.mark.parametrize(
    ("call", "replies", "problem"),
    [
        (("GET", "compare/" + f"{sha(0)}...{sha(1)}"), 0, "read the diff"),
        (("GET", "pulls/comments"), 1, "read the comments"),
        (("POST", "pulls/reviews"), 1, "post the comments"),
    ],
)
@pytest.mark.parametrize("failure", [422, 500, requests.ConnectionError(f"failed {TOKEN}")])
def test_a_github_error_is_shown(job, hub, call, replies, problem, failure):
    hub.broken[call] = failure
    assert job.run(*[answer(finding())] * replies) == 1
    assert_failed(job, problem)
    assert len([item for item in hub.calls if item[:2] == ("POST", "/pulls/7/reviews")]) <= 1
    hub.broken.clear()
    assert job.run(answer(finding())) == 0
    assert "status=finished" in job.summary


@pytest.mark.parametrize("call", [("GET", "pulls/7"), ("GET", "issues/comments")])
def test_no_openai_call_if_github_is_down(job, hub, fake, call):
    hub.broken[call] = 503
    assert job.run() == 1
    assert (fake.requests, hub.changes) == ([], [])
    assert "Review failed." in job.shown


def test_the_job_fails_if_the_summary_cannot_be_written(job, hub):
    hub.broken[("POST", "issues/comments")] = 403
    assert job.run(answer(finding())) == 1
    assert "can't be shown" in job.shown
    hub.broken.clear()
    assert job.run(answer(finding())) == 0
    assert len(hub.reviews) == 1


def test_the_result_names_the_pull_request_and_commit(job):
    job.run(answer(finding()))
    (saved,) = job.saved
    assert saved["pull_request"] == {"repository": REPOSITORY, "number": 7, "commit": sha(1)}
    assert saved["case_set_version"] is None
    assert saved["reviews"][0]["case"] == f"{REPOSITORY}#7"
    assert saved["reviews"][0]["findings"] == [finding()]
    assert saved["reviews"][0]["cost_usd"] > 0


def test_no_key_is_shown_or_saved(job, hub, fake):
    hub.broken[("POST", "pulls/reviews")] = 422
    job.run(answer(finding()))
    everything = job.shown + json.dumps([job.saved, hub.changes, fake.bodies])
    assert KEY not in everything and TOKEN not in everything


def test_only_comments_are_ever_written(job, hub):
    job.run(answer(finding()))
    hub.head = sha(2)
    job.run(answer())
    written = {(method, path.split("/")[1], path.split("/")[-1]) for method, path, _ in hub.changes}
    assert written == {
        ("POST", "pulls", "reviews"),
        ("POST", "issues", "comments"),
        ("PATCH", "issues", "100"),
    }
    assert DIFF == hub.diff


def test_the_agent_reads_the_reviewed_commit(job, hub, fake):
    read = call(path="other.py", first_line=1, last_line=9)
    assert job.run(step(read), answer(finding())) == 0
    assert hub.downloads == [f"https://codeload.github.com/{REPOSITORY}/legacy.tar.gz/{sha(1)}"]
    assert "other.py" in fake.bodies[0]["input"][0]["content"]
    assert results(fake.bodies[1]) == ["Lines 1-2 of 2.\n1 def other():\n2     return 1"]
    (saved,) = job.saved
    assert (saved["tools"], saved["prompt_version"]) == (True, 2)
    first, last = saved["reviews"][0]["tries"]
    assert [item["name"] for item in first["calls"]] == ["read_file"] and not last["calls"]
    assert "def other" not in json.dumps(saved)
    assert len(hub.reviews) == 1


def test_without_the_setting_nothing_is_downloaded(job, hub, fake, settings, monkeypatch):
    off = settings.tools.model_copy(update={"enabled": False})
    monkeypatch.setattr(
        github_review, "load_settings", lambda: settings.model_copy(update={"tools": off})
    )
    assert job.run(answer()) == 0
    assert hub.downloads == [] and "tools" not in fake.bodies[0]
    assert (job.saved[0]["tools"], job.saved[0]["prompt_version"]) == (False, 1)


@pytest.mark.parametrize("failure", [302, 404, 500, requests.ConnectionError(f"failed {TOKEN}")])
def test_a_failed_download_is_a_failed_review(job, hub, fake, failure):
    hub.broken["download"] = failure
    assert job.run() == 1
    assert fake.requests == [] and hub.reviews == []
    assert_failed(job, "download the code")
    assert job.saved[0]["reviews"][0]["status"] == "failed"
    assert TOKEN not in job.shown + job.summary
    hub.broken.clear()
    assert job.run(answer()) == 0


@pytest.mark.parametrize("failure", [404, requests.ConnectionError("no")])
def test_a_commit_without_an_archive_is_a_failed_review(job, hub, fake, failure):
    hub.broken[("GET", f"tarball/{sha(1)}")] = failure
    assert job.run() == 1
    assert (fake.requests, hub.downloads) == ([], [])
    assert_failed(job, "find the code of the commit")


@pytest.mark.parametrize(
    "link",
    [
        "https://example.com/x",
        "http://codeload.github.com/x",
        "https://codeload.github.com@example.com/x",
        "https://codeload.github.com.example.com/x",
        "file:///etc/passwd",
    ],
)
def test_a_link_to_another_place_is_not_used(job, hub, fake, link):
    hub.link = link
    assert job.run() == 1
    assert (fake.requests, hub.downloads) == ([], [])
    assert_failed(job, "another place")


def test_too_much_code_is_a_failed_review(job, hub, fake, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(github, "MAX_DOWNLOAD_BYTES", 50)
        assert job.run() == 1
        assert_failed(job, "The code is too large")
    monkeypatch.setattr(project, "MAX_FILES", 1)
    assert job.run() == 1
    assert_failed(job, "The project is too large")
    assert fake.requests == []


def test_a_broken_archive_is_a_failed_review(job, hub, fake):
    hub.archive = archive({"x.py": "one\n"})[:-20]
    assert job.run() == 1
    assert fake.requests == []
    assert_failed(job, "archive of the project can't be read")
