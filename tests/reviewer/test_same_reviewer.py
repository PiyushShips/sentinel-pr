"""The reviewer is still the one that 004 measured, after its loop moved to a file of its own.

``reviews_of_004.json`` was made with ``agent.py`` of commit 330780c, before the move. It has every
request and result of these made-up reviews. Don't make it again to get a test to pass.
"""

import hashlib
import json
import re
from dataclasses import asdict
from pathlib import Path

import pytest

from sentinelpr.cases import CASES, load_case, load_project
from sentinelpr.model import ReviewError
from sentinelpr.review import read_case
from sentinelpr.reviewer import review
from tests.reviewer.conftest import reply
from tests.reviewer.test_agent import PROJECT, TEXT, call, other, step
from tests.reviewer.test_reviewer import AGAIN, AT_ONCE, GOOD, PR, error

SAVED = Path(__file__).with_name("reviews_of_004.json")
W3K7 = CASES / "tuning" / "w3k7"
REVIEWS = {
    "no tools used": ([GOOD], {}),
    "several steps": (
        [step(call()), step(call("search_code", 2, text="TWO"), other(5, 9)), GOOD],
        {},
    ),
    "wrong calls": (
        [
            step(call(path="no.py", first_line=1, last_line=2), call("run_code", 2, code="1")),
            step(call() | {"arguments": "{"}, call("search_code", 4, text="")),
            reply(),
        ],
        {},
    ),
    "all steps": ([step(call(number=number)) for number in range(7)] + [GOOD], {}),
    "too many calls": ([step(*[call(number=number) for number in range(14)]), GOOD], {}),
    # These end exactly on a limit, or just before it.
    "11 calls": ([step(*[call(number=number) for number in range(11)]), GOOD], {}),
    "12 calls": ([step(*[call(number=number) for number in range(12)]), GOOD], {}),
    "13 calls": ([step(*[call(number=number) for number in range(13)]), GOOD], {}),
    "6 steps": ([step(call(number=number)) for number in range(6)] + [GOOD], {}),
    "199,999 tokens": ([step(call(), tokens=(199_999, 1)), GOOD], {}),
    "200,000 tokens": ([step(call(), tokens=(200_000, 1)), GOOD], {}),
    "1,000 characters left": ([step(call()), GOOD], {"max_result_characters": 1_027}),
    "999 characters left": ([step(call()), GOOD], {"max_result_characters": 1_026}),
    "16 output tokens left": ([step(call(), tokens=(1, 49_984)), GOOD], {}),
    "15 output tokens left": ([step(call(), tokens=(1, 49_985))], {}),
    "no room": ([step(*[other()] * 3), GOOD], {"max_result_characters": 10_000}),
    "much input": ([step(call(), tokens=(150_000, 1)), step(call(), tokens=(60_000, 1)), GOOD], {}),
    "little output left": (
        [step(call(), tokens=(1, 20_000)), step(call(), tokens=(1, 20_000)), GOOD],
        {},
    ),
    "no output left": ([step(call(), tokens=(1, 25_000)), step(call(), tokens=(1, 25_000))], {}),
    "unknown tokens": (
        [step(call()) | {"usage": None}, step(call("search_code", text=TEXT)), GOOD],
        {},
    ),
    "repeated calls": ([step(call()), error(500), AGAIN["not json"][0], GOOD], {}),
    "given up": ([error(500), step(call()), AGAIN["refusal"][0], AGAIN["cut off"][0]], {}),
    "wrong key": ([step(call()), AT_ONCE["wrong key"][0]], {}),
    "a real case": ([step(call("search_code", text="def month_report")), reply()], {}),
}


def record(name, fake, settings):
    """Return everything that this review sent and gave, without what is random."""
    replies, limits = REVIEWS[name]
    fake.replies = list(replies)
    tools = settings.tools.model_copy(update=limits)
    settings = settings.model_copy(update={"tools": tools})
    pr, project = PR, PROJECT
    if name == "a real case":
        pr, project = read_case(W3K7), load_project(load_case(W3K7))
    try:
        made = review(pr, settings, fake.client, project)
        result = {"answer": asdict(made.answer) | {"findings": [
            finding.model_dump() for finding in made.answer.findings
        ]}, "reading_limit": made.reading_limit}
        tries = made.tries
    except ReviewError as problem:
        result, tries = {"error": str(problem)}, problem.tries
    bodies = json.dumps(fake.bodies)
    code = re.search(r"end in ([0-9a-f]{16})\.", bodies)[1]
    bodies = json.loads(bodies.replace(code, "CODE"))
    for body in bodies:
        body["instructions"] = hashlib.sha256(body["instructions"].encode()).hexdigest()
    shown = [asdict(item) | {"seconds": None} for item in tries]
    timeouts = [request.extensions["timeout"]["read"] for request in fake.requests]
    return json.loads(json.dumps({
        "requests": bodies,
        "result": result,
        "tries": shown,
        "waits": [round(wait) for wait in fake.waits],
        "timeouts": [round(timeout) for timeout in timeouts],
    }))


@pytest.mark.parametrize("name", REVIEWS)
def test_a_review_is_the_same_as_before(name, fake, settings):
    assert record(name, fake, settings) == json.loads(SAVED.read_text(encoding="utf-8"))[name]
