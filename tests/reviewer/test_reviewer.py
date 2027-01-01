"""Failures are clear errors, tries are counted, and limits are kept (001 R3, R4, R9, R10)."""

import json
import traceback

import httpx2
import pytest

from sentinelpr.model import ReviewError, Tokens, make_client
from sentinelpr.request import PullRequest
from sentinelpr.reviewer import review
from tests.reviewer.conftest import KEY, reply

PR = PullRequest("Title", "Text", "--- a/x.py\n+++ b/x.py\n@@ -1 +1,2 @@\n one\n+two\n")
FINDING = {
    "file": "x.py",
    "first_line": 2,
    "last_line": 2,
    "severity": "high",
    "title": "Wrong",
    "reason": "It fails.",
    "suggested_code": None,
}
GOOD = reply(json.dumps({"findings": [FINDING, FINDING | {"first_line": 1}]}))
REFUSAL = reply(
    output=[{"type": "message", "content": [{"type": "refusal", "refusal": "I can't help."}]}]
)
CUT_OFF = reply('{"findings": [', status="incomplete", incomplete_details={"reason": "max_output_tokens"})


def error(status, code=None, kind=None, headers=None):
    body = {"error": {"message": f"Problem with {KEY}", "code": code, "type": kind}}
    return httpx2.Response(status, json=body, headers=headers)


def test_a_review_gives_checked_findings(fake, settings):
    fake.replies = [GOOD]
    result = review(PR, settings, fake.client)
    assert [finding.title for finding in result.answer.findings] == ["Wrong"]
    assert len(result.answer.dropped) == 1
    (only,) = result.tries
    assert (only.problem, only.model) == (None, "gpt-6-luna")
    assert only.tokens == Tokens(1_000, 200, 0, 300, 250)


def test_no_findings_is_a_finished_review(fake, settings):
    fake.replies = [reply()]
    assert review(PR, settings, fake.client).answer.findings == ()


AGAIN = {
    "cut off": (CUT_OFF, "cut off"),
    "filtered": (
        reply(status="incomplete", incomplete_details={"reason": "content_filter"}),
        "content_filter",
    ),
    "refusal": (REFUSAL, "refused to review"),
    "not json": (reply("Looks good!"), "valid JSON"),
    "no list": (reply("{}"), "no list"),
    "empty": (reply(""), "empty"),
    "no output": (reply(output=[]), "empty"),
    "failed": (reply(status="failed", output=[]), "status failed"),
    "no status": ({}, "status None"),
    "web page": (httpx2.Response(200, text="<html>"), "can't be read"),
    "broken json": (
        httpx2.Response(200, text="{", headers={"content-type": "application/json"}),
        "can't be read",
    ),
    "timeout": (httpx2.ReadTimeout("slow"), "too long"),
    "connection": (httpx2.ConnectError(f"failed {KEY}"), "can't be reached"),
    "server": (error(500), "error 500"),
    "too many": (error(429, "rate_limit_exceeded", "requests"), "too many requests"),
}
AT_ONCE = {
    "wrong key": (error(401, "invalid_api_key"), "refused the key"),
    "not allowed": (error(403), "refused the key"),
    "no credit": (error(429, "credit_balance_exhausted", "insufficient_quota"), "no credit"),
    "no credit, old code": (error(429, "insufficient_quota"), "no credit"),
    "spend limit": (error(429, "project_spend_limit_exceeded"), "no credit"),
    "bad request": (error(400, "invalid_json_schema"), "error 400 (invalid_json_schema)"),
    "unknown model": (error(404, "model_not_found"), "error 404"),
}


@pytest.mark.parametrize("name", AGAIN)
def test_these_failures_are_tried_once_more(name, fake, settings):
    bad, problem = AGAIN[name]
    fake.replies = [bad, GOOD]
    result = review(PR, settings, fake.client)
    assert len(result.answer.findings) == 1
    assert len(result.tries) == len(fake.requests) == 2
    assert problem in result.tries[0].problem
    assert result.tries[1].problem is None


@pytest.mark.parametrize("name", AGAIN)
def test_a_second_failure_is_an_error(name, fake, settings):
    bad, problem = AGAIN[name]
    fake.replies = [bad, bad, GOOD]
    with pytest.raises(ReviewError) as caught:
        review(PR, settings, fake.client)
    assert problem in str(caught.value)
    assert len(caught.value.tries) == len(fake.requests) == 2
    assert_no_key(caught.value)


@pytest.mark.parametrize("name", AT_ONCE)
def test_these_failures_are_not_tried_again(name, fake, settings):
    bad, problem = AT_ONCE[name]
    fake.replies = [bad, GOOD]
    with pytest.raises(ReviewError) as caught:
        review(PR, settings, fake.client)
    assert problem in str(caught.value)
    assert len(caught.value.tries) == len(fake.requests) == 1
    assert_no_key(caught.value)


def assert_no_key(caught):
    shown = "".join(traceback.format_exception(caught)) + repr(caught.tries)
    assert KEY not in shown


def test_a_cut_off_answer_still_has_its_tokens(fake, settings):
    fake.replies = [CUT_OFF, httpx2.ReadTimeout("slow")]
    with pytest.raises(ReviewError) as caught:
        review(PR, settings, fake.client)
    assert [item.tokens for item in caught.value.tries] == [Tokens(1_000, 200, 0, 300, 250), None]


@pytest.mark.parametrize("usage", [None, {}, {"input_tokens": 5}])
def test_a_missing_token_count_is_unknown(usage, fake, settings):
    fake.replies = [reply(usage=usage)]
    assert review(PR, settings, fake.client).tries[0].tokens is None


@pytest.mark.parametrize(
    ("header", "seconds"), [("7", 7), ("900", 30), ("-1", 0), ("soon", 2), ("nan", 2), (None, 2)]
)
def test_it_waits_as_long_as_openai_asks(header, seconds, fake, settings):
    headers = {"retry-after": header} if header else None
    fake.replies = [error(429, "rate_limit_exceeded", headers=headers), GOOD]
    review(PR, settings, fake.client)
    assert fake.waits == [seconds]


def diff_of(lines, text="x"):
    return f"--- a/x\n+++ b/x\n@@ -0,0 +1,{lines} @@\n" + f"+{text}\n" * lines


def test_a_pull_request_at_the_limits_is_reviewed(fake, settings):
    fake.replies = [reply(), reply()]
    review(PullRequest("T", "D", diff_of(500)), settings, fake.client)
    size = len(PR.title) + len(PR.diff)
    review(PullRequest(PR.title, "d" * (100_000 - size), PR.diff), settings, fake.client)
    assert len(fake.requests) == 2


@pytest.mark.parametrize(
    ("pr", "problem"),
    [
        (PullRequest("T", "D", diff_of(501)), "changes 501 lines"),
        (PullRequest("T", "d" * 100_000, PR.diff), "characters"),
        (PullRequest("T", "D", diff_of(3)[:-3]), "can't be read"),
        (PullRequest("T", "D", ""), "adds no lines"),
        (PullRequest("T", "D", "--- a/x\n+++ b/x\n@@ -1 +0,0 @@\n-a\n"), "adds no lines"),
    ],
)
def test_these_pull_requests_are_refused_before_anything_is_sent(pr, problem, fake, settings):
    with pytest.raises(ReviewError, match=problem) as caught:
        review(pr, settings, fake.client)
    assert caught.value.tries == ()
    assert fake.requests == []


@pytest.mark.parametrize("key", [None, "", "  "])
def test_a_missing_key_is_a_clear_error(key, settings):
    with pytest.raises(ReviewError, match="no OpenAI key"):
        make_client(key, settings)


def test_the_client_has_our_limits_and_address(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.com/v1")
    client = make_client(KEY, settings)
    assert str(client.base_url) == "https://api.openai.com/v1/"
    assert (client.max_retries, client.timeout) == (0, 120)
    assert KEY not in repr(client)
