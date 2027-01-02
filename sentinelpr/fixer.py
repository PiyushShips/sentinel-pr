"""Fix one finding: ask for a patch and a test, try them, and say what happened (005).

The model never runs anything. It hands in an answer, our code tries it in the box, and the model
hears which check failed. What "tested" means is in ``trial.py``.
"""

import secrets
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from openai import OpenAI
from pydantic import ValidationError

from sentinelpr.box import BoxError
from sentinelpr.findings import AnswerError, Finding
from sentinelpr.loop import Conversation
from sentinelpr.model import ReviewError, Try
from sentinelpr.patch import Edit, PatchError, check_patch, new_test_file
from sentinelpr.project import Project, ProjectError
from sentinelpr.request import FixAnswer, PullRequest, build_fix_request, mark
from sentinelpr.reviewer import read_within_limits
from sentinelpr.settings import Fix as Limits
from sentinelpr.settings import Settings
from sentinelpr.trial import TrialError, passing_tests, try_patch

# The end of the output is the useful part: pytest shows the errors there.
MAX_OUTPUT_CHARACTERS = 6_000
Result = Literal["tested", "not fixed", "declined", "failed"]
RESULT_NAMES: tuple[str, ...] = get_args(Result)


@dataclass(frozen=True)
class FixAttempt:
    """One patch and its test. ``failed`` is the check that it didn't pass, or None."""

    explanation: str
    edits: tuple[Edit, ...]
    test: str
    diff: str | None
    changed_lines: int | None
    test_file: str | None
    failed: str | None
    problem: str | None
    output: str


@dataclass(frozen=True)
class Fix:
    """What happened with one finding. ``reason`` says why it was declined or failed."""

    result: Result
    attempts: tuple[FixAttempt, ...]
    calls: tuple[Try, ...]
    seconds: float
    reason: str | None = None
    reading_limit: str | None = None


def fix(
    finding: Finding, pr: PullRequest, folder: Path, settings: Settings, client: OpenAI
) -> Fix:
    """Try to fix one finding in the project in ``folder``, which isn't changed."""
    started = time.monotonic()
    attempts: list[FixAttempt] = []
    conversation: Conversation[FixAnswer] | None = None

    def end(result: Result, reason: str | None = None) -> Fix:
        return Fix(
            result,
            tuple(attempts),
            conversation.tries if conversation else (),
            time.monotonic() - started,
            reason,
            conversation.reading_limit if conversation else None,
        )

    try:
        # Before any money is spent: the box works, and the project's own tests can be used.
        passing = passing_tests(folder)
        project = Project.load(folder)
        conversation, code = _start(finding, pr, folder, project, settings, client)
        while True:
            answer = conversation.next_answer()
            if answer.decline_reason is not None:
                return end("declined", answer.decline_reason.strip())
            if conversation.seconds_left <= 0:
                raise ReviewError("The fix took too long")
            made = make_attempt(answer, folder, project.paths, passing, settings.fix)
            attempts.append(made)
            if made.failed is None:
                return end("tested")
            if len(attempts) == settings.fix.max_tries:
                return end("not fixed")
            conversation.tell(
                _what_happened(made, len(attempts), settings.fix.max_tries, conversation.room, code)
            )
    except (ReviewError, BoxError, TrialError, ProjectError) as error:
        return end("failed", str(error))


def make_attempt(
    answer: FixAnswer,
    folder: Path,
    paths: Sequence[str],
    passing: frozenset[str],
    limits: Limits,
) -> FixAttempt:
    """Check and try one patch. A saved patch gives the same result again."""
    edits, test = tuple(answer.edits), answer.test or ""
    try:
        patch = check_patch(folder, paths, edits, test, limits)
    except PatchError as error:
        return FixAttempt(
            answer.explanation, edits, test, None, None, None, "patch", str(error), ""
        )
    trial = try_patch(folder, patch, passing)
    return FixAttempt(
        explanation=answer.explanation,
        edits=edits,
        test=test,
        diff=patch.diff,
        changed_lines=patch.changed_lines,
        test_file=patch.test_file,
        failed=trial.failed,
        problem=trial.problem,
        output=trial.output[-MAX_OUTPUT_CHARACTERS:],
    )


def _start(
    finding: Finding,
    pr: PullRequest,
    folder: Path,
    project: Project,
    settings: Settings,
    client: OpenAI,
) -> tuple[Conversation[FixAnswer], str]:
    code = secrets.token_hex(8)
    diff = read_within_limits(pr, settings)
    request = build_fix_request(
        pr, diff, finding, settings, project.paths, new_test_file(folder), code
    )
    conversation = Conversation(
        client,
        request,
        project,
        settings.fix,
        settings.limits,
        code,
        read_answer,
        work="fix",
        stop_text="Give your answer now",
    )
    return conversation, code


def read_answer(text: str) -> FixAnswer:
    """Return the answer, or raise AnswerError if it isn't clearly a fix or a refusal."""
    try:
        answer = FixAnswer.model_validate_json(text)
        answer.model_dump_json()
    except (ValidationError, ValueError):
        raise AnswerError("The answer isn't in the format of a fix") from None
    declined = bool((answer.decline_reason or "").strip())
    given = bool(answer.edits), bool((answer.test or "").strip())
    if declined == any(given) or not (declined or all(given)):
        raise AnswerError("The answer needs a patch and a test, or a reason to decline")
    return answer if declined else answer.model_copy(update={"decline_reason": None})


def _what_happened(made: FixAttempt, number: int, of: int, room: int, code: str) -> str:
    """Tell the model which check failed. Everything that the tests could have written is marked."""
    shown = f"{made.problem}\n\n{made.output}".strip()
    # The code of the markers can't be in it, unless the model's own test wrote it.
    shown = shown.replace(code, "")
    if len(shown) > room:
        shown = shown[:room]
    left = of - number
    return (
        f"Try {number} of {of} didn't pass. The check that failed: {made.failed}.\n\n"
        f"{mark('tests', shown, code)}\n\n"
        f"The project is as it was before your patch. You have {left} more "
        f"{'try' if left == 1 else 'tries'}. Give the whole patch and the whole test again, "
        "or decline."
    )
