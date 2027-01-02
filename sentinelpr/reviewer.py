"""Review one pull request: check its size, ask the model, and check the answer."""

from dataclasses import dataclass

from openai import OpenAI

from sentinelpr.agent import explore
from sentinelpr.diff import Diff, DiffError, read_diff
from sentinelpr.findings import CheckedAnswer, check_answer
from sentinelpr.model import ReviewError, Try, ask
from sentinelpr.project import Project
from sentinelpr.request import PullRequest, build_request
from sentinelpr.settings import Settings


@dataclass(frozen=True)
class Review:
    """A review that finished. No findings means that the model found no problem.

    ``reading_limit`` names the limit that stopped the agent from reading more, if one did.
    """

    answer: CheckedAnswer
    tries: tuple[Try, ...]
    reading_limit: str | None = None


def review(
    pr: PullRequest, settings: Settings, client: OpenAI, project: Project | None = None
) -> Review:
    """Return the checked findings, or raise ReviewError. It never returns half a review.

    With a project, the agent can read its files. Without one, it sees only the pull request.
    """
    diff = _read_within_limits(pr, settings)
    if project is not None:
        return Review(*explore(pr, diff, project, settings, client))
    answer, tries = ask(
        client,
        build_request(pr, diff, settings),
        lambda text: check_answer(text, diff, settings.limits.max_findings),
        settings.limits.max_tries,
    )
    return Review(answer, tries)


def _read_within_limits(pr: PullRequest, settings: Settings) -> Diff:
    """Refuse a pull request that is too large or has nothing to review."""
    limits = settings.limits
    characters = len(pr.title) + len(pr.description) + len(pr.diff)
    if characters > limits.max_characters:
        raise ReviewError(
            f"The pull request has {characters:,} characters. The limit is {limits.max_characters:,}"
        )
    try:
        diff = read_diff(pr.diff)
    except DiffError as error:
        raise ReviewError(f"The diff can't be read: {error}") from error
    if diff.changed_count > limits.max_changed_lines:
        raise ReviewError(
            f"The pull request changes {diff.changed_count:,} lines. "
            f"The limit is {limits.max_changed_lines:,}"
        )
    if not diff.added:
        raise ReviewError("The pull request adds no lines, so there is nothing to point to")
    return diff
