"""A review that can read other files. The steps and their limits are in ``loop.py``."""

import secrets

from openai import OpenAI

from sentinelpr.diff import Diff
from sentinelpr.findings import CheckedAnswer, check_answer
from sentinelpr.loop import Conversation
from sentinelpr.model import Try
from sentinelpr.project import Project
from sentinelpr.request import PullRequest, build_tools_request
from sentinelpr.settings import Settings


def explore(
    pr: PullRequest, diff: Diff, project: Project, settings: Settings, client: OpenAI
) -> tuple[CheckedAnswer, tuple[Try, ...], str | None]:
    """Return the findings, every call, and the reading limit that was reached, if any."""
    code = secrets.token_hex(8)
    conversation = Conversation(
        client,
        build_tools_request(pr, diff, settings, project.paths, code),
        project,
        settings.tools,
        settings.limits,
        code,
        lambda text: check_answer(text, diff, settings.limits.max_findings),
    )
    answer = conversation.next_answer()
    return answer, conversation.tries, conversation.reading_limit
