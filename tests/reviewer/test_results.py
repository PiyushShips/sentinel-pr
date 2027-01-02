"""The command, the cost and the saved result (001 R1, R4, R5, R9, R11-R14)."""

import json
from decimal import Decimal

import httpx2
import pytest

from sentinelpr.cases import CASES
from sentinelpr.model import Tokens
from sentinelpr.results import RunFile, cost_of
from sentinelpr.review import main
from tests.reviewer.conftest import KEY, reply

TUNING = sorted(folder.name for folder in (CASES / "tuning").iterdir())
# reply() has 1,000 input tokens, 200 of them cached, and 300 output tokens.
COST = (800 * 0.10 + 200 * 0.01 + 300 * 0.50) / 1_000_000


def finding(**changes):
    return {
        "file": "splitapp/reports.py",
        "first_line": 113,
        "last_line": 113,
        "severity": "high",
        "title": "Counts one day too many",
        "reason": "The first day of the next month is included.",
        "suggested_code": "    fixed = 1",
    } | changes


def answer(*findings):
    return reply(json.dumps({"findings": findings}))


@pytest.fixture
def run(fake, tmp_path, capsys, no_tools):
    """Run the command of 001 with the fake OpenAI. Return the code, both outputs and the saved file."""

    def _run(*args):
        before = set(tmp_path.glob("*.json"))
        code = main(args, fake.client, tmp_path)
        shown = capsys.readouterr()
        new = set(tmp_path.glob("*")) - before
        saved = json.loads(new.pop().read_text()) if new else None
        assert not new
        return code, shown.out, shown.err, saved

    return _run


@pytest.mark.parametrize(
    ("tokens", "cost"),
    [
        (Tokens(1_000_000, 0, 0, 0, 0), "0.10"),
        (Tokens(1_000_000, 1_000_000, 0, 0, 0), "0.01"),
        (Tokens(1_000_000, 0, 1_000_000, 0, 0), "0.125"),
        (Tokens(0, 0, 0, 1_000_000, 900_000), "0.50"),
        (Tokens(12_000, 4_000, 7_000, 300, 250), "0.001165"),
        (Tokens(0, 0, 0, 0, 0), "0"),
        (Tokens(10, 20, 0, 0, 0), None),
        (Tokens(10, 0, 0, -1, 0), None),
        (None, None),
    ],
)
def test_the_exact_cost(tokens, cost, settings):
    assert cost_of(tokens, settings.prices) == (None if cost is None else Decimal(cost))


def test_one_review_is_shown_and_saved(run, fake, settings):
    fake.replies = [answer(finding(), finding(first_line=1), finding(title="counts ONE day too many"))]
    code, output, _, saved = run("w3k7")
    assert code == 0
    assert "[high] splitapp/reports.py:113  Counts one day too many" in output
    assert "Suggested, not tested:\n    |     fixed = 1" in output
    assert "Dropped: lines 1-113" in output
    assert "Left out: 1 repeated, 0 over the limit" in output
    (review,) = saved["reviews"]
    assert review["case"] == "w3k7"
    assert review["status"] == "finished"
    assert review["findings"] == [finding()]
    assert review["dropped"][0]["finding"] == finding(first_line=1)
    assert review["repeated"] == 1
    assert review["cost_usd"] == pytest.approx(COST, abs=1e-12)
    assert review["tries"][0]["tokens"] == {
        "input": 1_000,
        "cached_input": 200,
        "cache_write": 0,
        "output": 300,
        "reasoning": 250,
    }
    assert review["tries"][0]["model"] == "gpt-6-luna"


def test_the_run_can_be_traced(run, fake, no_tools):
    fake.replies = [answer()]
    _, output, _, saved = run("w3k7")
    assert "No problems found." in output
    assert saved["date"].endswith("+00:00")
    assert len(saved["git_commit"]) == 40
    assert isinstance(saved["uncommitted_changes"], bool)
    assert saved["case_set_version"] == json.loads((CASES / "manifest.json").read_text())["version"]
    assert saved["prompt_version"] >= 1
    assert len(saved["prompt_sha256"]) == 64
    assert saved["settings"] == no_tools.model_dump(mode="json")
    assert saved["settings"]["model"] == {"name": "gpt-6-luna", "effort": "medium"}


def test_all_reviews_every_tuning_case_once(run, fake):
    fake.replies = [answer() for _ in TUNING]
    code, output, _, saved = run("all")
    assert code == 0
    assert [review["case"] for review in saved["reviews"]] == TUNING
    assert len(fake.requests) == 8
    assert saved["totals"]["finished"] == saved["totals"]["reviews"] == 8
    assert saved["totals"]["cost_usd"] == pytest.approx(8 * COST, abs=1e-12)
    assert "8 of 8 reviews finished" in output


def test_one_failure_does_not_stop_the_others(run, fake):
    timeout = httpx2.ReadTimeout("slow")
    fake.replies = [answer(), reply("not json"), timeout, *(answer() for _ in TUNING[2:])]
    code, output, _, saved = run("all")
    assert code == 1
    failed = saved["reviews"][1]
    assert (failed["status"], failed["error"]) == ("failed", "OpenAI took too long to answer")
    assert "findings" not in failed
    assert len(failed["tries"]) == 2
    assert failed["cost_usd"] is None
    assert failed["known_cost_usd"] == pytest.approx(COST, abs=1e-12)
    assert saved["totals"]["finished"] == 7
    assert saved["totals"]["cost_usd"] is None
    assert output.count("No problems found.") == 7
    assert "REVIEW FAILED: OpenAI took too long to answer" in output
    assert "Cost: unknown, at least $" in output


@pytest.mark.parametrize("name", ["c8v3", "nope", "../final/c8v3", "", "W3K7"])
def test_other_cases_are_refused_before_anything_is_sent(name, run, fake):
    code, output, error, saved = run(name)
    assert (code, output, saved) == (1, "", None)
    assert error.startswith("Nothing was sent.")
    assert fake.requests == []


def test_a_missing_key_is_refused(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["w3k7"], results=tmp_path / "results") == 1
    assert "no OpenAI key" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()


@pytest.mark.usefixtures("no_tools")
def test_nothing_is_sent_if_the_result_cannot_be_saved(fake, tmp_path, capsys):
    (tmp_path / "file").write_text("")
    assert main(["w3k7"], fake.client, tmp_path / "file" / "results") == 1
    assert fake.requests == []


def test_runs_never_overwrite_each_other(settings, tmp_path):
    assert len({RunFile(settings, tmp_path).path for _ in range(20)}) == 20
    assert len(list(tmp_path.iterdir())) == 20


def test_the_key_is_never_shown_or_saved(run, fake):
    body = {"error": {"message": f"Incorrect API key: {KEY}", "code": "invalid_api_key"}}
    fake.replies = [httpx2.Response(401, json=body)]
    code, output, error, saved = run("w3k7")
    assert code == 1
    assert "OpenAI refused the key" in output
    assert KEY not in output + error + json.dumps(saved)


def test_control_characters_are_not_printed(run, fake):
    fake.replies = [answer(finding(reason="Bad \x1b[2J\x07 text"))]
    _, output, _, saved = run("w3k7")
    assert "\x1b" not in output and "\x07" not in output
    assert saved["reviews"][0]["findings"][0]["reason"] == "Bad \x1b[2J\x07 text"
