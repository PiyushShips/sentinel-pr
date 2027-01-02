"""Review the pull request that started a GitHub Actions workflow.

The workflow runs ``python -m sentinelpr.github_review``. It needs the variables that GitHub sets,
and ``GITHUB_TOKEN``, ``OPENAI_API_KEY`` and ``SENTINELPR_RESULTS``, the folder for the result.
"""

import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from github import Github
from openai import OpenAI

from sentinelpr.comments import new_findings, safe_text
from sentinelpr.github import ACCOUNT, GitHubError, PullRequestPage, connect
from sentinelpr.model import ReviewError, make_client
from sentinelpr.project import ProjectError
from sentinelpr.results import RunFile, cost_text
from sentinelpr.reviewer import review
from sentinelpr.settings import Settings, load_settings


@dataclass(frozen=True)
class Target:
    """The pull request and commit to review."""

    repository: str
    number: int
    commit: str


class Skip(Exception):
    """There is a good reason not to review this. It isn't an error."""


def main(
    env: Mapping[str, str] = os.environ,
    connect: Callable[[str | None], Github] = connect,
    client: OpenAI | None = None,
) -> int:
    """Return 0 if the review was posted or skipped, and 1 if anything failed."""
    try:
        target = read_event(env)
        page = PullRequestPage(
            connect(env.get("GITHUB_TOKEN")), target.repository, target.number, target.commit
        )
        _check_still_needed(page)
    except Skip as reason:
        print(f"Skipped. {reason}")
        return 0
    except GitHubError as error:
        print(f"Review failed. {error}", file=sys.stderr)
        return 1

    try:
        text = _review_and_post(page, target, env, client)
    except (ReviewError, GitHubError, OSError) as error:
        problem = str(error) if not isinstance(error, OSError) else "The result can't be saved"
        print(f"Review failed. {problem}", file=sys.stderr)
        _write_failure(page, problem)
        return 1
    print(text)
    return 0


def read_event(env: Mapping[str, str]) -> Target:
    """Return what to review. Anything that isn't clearly ours is skipped."""
    repository = env.get("GITHUB_REPOSITORY", "")
    try:
        event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        pull = event["pull_request"]
        source = pull["head"]["repo"]["full_name"]
        number, commit, draft = pull["number"], pull["head"]["sha"], pull["draft"]
    except (KeyError, TypeError, OSError, ValueError):
        raise Skip("It isn't clear where this pull request comes from") from None
    if not repository or source != repository:
        raise Skip("The pull request comes from a fork")
    if draft is not False:
        raise Skip("The pull request is a draft")
    if type(number) is not int or not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
        raise Skip("It isn't clear which commit to review")
    return Target(repository, number, commit)


def _check_still_needed(page: PullRequestPage) -> None:
    if not page.is_newest:
        raise Skip("There is a newer commit, which has its own run")
    summary = page.find_summary()
    if summary and summary.finished and summary.commit == page.commit:
        raise Skip("This commit already has a finished review")


def _review_and_post(
    page: PullRequestPage, target: Target, env: Mapping[str, str], client: OpenAI | None
) -> str:
    """Review, save, comment, and only then write the summary. Return a line for the log."""
    settings = load_settings()
    client = client or make_client(env.get("OPENAI_API_KEY"), settings)
    name = f"{target.repository}#{target.number}"
    about = {"repository": target.repository, "number": target.number, "commit": target.commit}
    folder = Path(env.get("SENTINELPR_RESULTS") or "results")
    tools = settings.tools.enabled
    run = RunFile(settings, folder, pull_request=about, tools=tools)
    try:
        project = page.load_project() if tools else None
        result = review(page.read(), settings, client, project)
    except ReviewError as error:
        run.add_failure(name, error)
        raise
    except (GitHubError, ProjectError) as error:
        problem = ReviewError(str(error))
        run.add_failure(name, problem)
        raise problem from None
    entry = run.add_review(name, result)
    fresh = new_findings(result.answer.findings, page.line_comments(), ACCOUNT)
    page.post(fresh)
    page.write_summary(_finished_text(page.commit, entry, settings, run), finished=True)
    return f"{len(entry['findings'])} found, {len(fresh)} new comments. {cost_text(entry)}"


def _finished_text(
    commit: str, entry: dict[str, Any], settings: Settings, run: RunFile
) -> str:
    findings = entry["findings"]
    count = {0: "No problems found", 1: "1 problem found"}.get(
        len(findings), f"{len(findings)} problems found"
    )
    rows = [f"### SentinelPR: {count}", "", f"Reviewed commit {commit}.", ""]
    for finding in findings:
        first, last = finding["first_line"], finding["last_line"]
        lines = f"line {first}" if first == last else f"lines {first}-{last}"
        place = f"{safe_text(finding['file'], 300)}, {lines}"
        title = safe_text(finding["title"], 300)
        rows.append(f"- **{finding['severity'].capitalize()}:** {title} ({place})")
    if findings:
        rows += ["", "Suggested code is not tested. A person decides what to change and merge."]
    if entry["over_limit"]:
        rows += ["", f"{entry['over_limit']} less serious findings are not shown."]
    seconds = f"{entry['seconds']:.1f} seconds"
    rows += [
        "",
        f"<sub>{settings.model.name}, {seconds}. {cost_text(entry)}. "
        f"Agent version {run.agent_commit[:7]}.</sub>",
    ]
    return "\n".join(rows)


def _write_failure(page: PullRequestPage, problem: str) -> None:
    """Say on the pull request that there is no review. This can fail too."""
    text = (
        f"### SentinelPR: the review failed\n\nCommit {page.commit} has not been reviewed. "
        f"{safe_text(problem, 1_000)}.\n\nRun the job again to retry."
    )
    try:
        page.write_summary(text, finished=False)
    except GitHubError as error:
        print(f"The failure can't be shown on the pull request. {error}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
