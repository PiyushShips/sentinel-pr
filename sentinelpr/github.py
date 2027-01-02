"""The few things the agent does on GitHub: read a pull request, and comment on it.

There is no function here that approves, merges, pushes or closes anything, and there must not be.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import requests
from github import Auth, Github, GithubException
from github.IssueComment import IssueComment

from sentinelpr.comments import PostedComment, is_own, to_github
from sentinelpr.findings import Finding
from sentinelpr.project import Project
from sentinelpr.request import PullRequest

# The account that a workflow uses for its comments.
ACCOUNT = "github-actions[bot]"
# Where GitHub keeps the archives of a repository.
DOWNLOADS = "codeload.github.com"
MAX_DOWNLOAD_BYTES = 50_000_000
DOWNLOAD_TIMEOUT = 30
_SUMMARY_START = "<!-- sentinelpr:summary"
_SUMMARY = re.compile(
    re.escape(_SUMMARY_START) + r" commit=([0-9a-f]{40}) status=(finished|failed) -->"
)


class GitHubError(Exception):
    """GitHub didn't do what was asked."""


@dataclass(frozen=True)
class Summary:
    """What an earlier run wrote down about itself."""

    commit: str
    finished: bool


def connect(token: str | None, pause: float = 1) -> Github:
    """Return a connection that never repeats a request, so nothing is posted twice."""
    if not token:
        raise GitHubError("There is no GITHUB_TOKEN")
    return Github(auth=Auth.Token(token), retry=None, seconds_between_writes=pause, lazy=True)


class PullRequestPage:
    """One pull request on GitHub, at one commit."""

    def __init__(self, connection: Github, repository: str, number: int, commit: str):
        self._connection = connection
        self._repository = repository
        self.commit = commit
        self._pull = self._repo().get_pull(number)
        # The package loads the pull request only when a field is used, so use one here.
        self._newest = _try("read the pull request", lambda: self._pull.head.sha)
        self._old_summary: IssueComment | None = None

    def _repo(self):
        return self._connection.get_repo(self._repository)

    @property
    def is_newest(self) -> bool:
        """Say whether nothing was pushed since this run started."""
        return self._newest == self.commit

    def read(self) -> PullRequest:
        """Return the title, the description and the changes up to this exact commit."""
        url = f"/repos/{self._repository}/compare/{self._pull.base.sha}...{self.commit}"
        _, data = _try(
            "read the diff",
            lambda: self._connection.requester.requestJsonAndCheck(
                "GET", url, headers={"Accept": "application/vnd.github.diff"}
            ),
        )
        # The package puts text that isn't JSON under "data", and returns None for no text.
        diff = "" if data is None else data.get("data")
        if not isinstance(diff, str):
            raise GitHubError("GitHub sent no diff")
        return PullRequest(self._pull.title or "", self._pull.body or "", diff)

    def load_project(self) -> Project:
        """Return the files of this exact commit, as text. Nothing is saved, installed or run."""
        link = _try(
            "find the code of the commit",
            lambda: self._repo().get_archive_link("tarball", self.commit),
        )
        return Project.from_archive(_try("download the code", lambda: _download(link)))

    def find_summary(self) -> Summary | None:
        """Return what the last run of the agent wrote, if it ran before."""
        comments = _try("read the comments", lambda: list(self._pull.get_issue_comments()))
        for comment in comments:
            body = comment.body or ""
            if is_own(_author(comment), body, _SUMMARY_START, ACCOUNT):
                self._old_summary = comment
                match = _SUMMARY.match(body)
                return Summary(match[1], match[2] == "finished") if match else Summary("", False)
        return None

    def line_comments(self) -> list[PostedComment]:
        """Return every line comment, with the lines where it is now."""
        comments = _try("read the comments", lambda: list(self._pull.get_review_comments()))
        return [
            PostedComment(
                author=_author(comment),
                body=comment.body or "",
                file=comment.path,
                first_line=comment.start_line,
                last_line=comment.line,
            )
            for comment in comments
        ]

    def post(self, findings: list[Finding]) -> None:
        """Comment on the lines of each finding, all in one review."""
        if not findings:
            return
        count = "1 new comment" if len(findings) == 1 else f"{len(findings)} new comments"
        _try(
            "post the comments",
            lambda: self._pull.create_review(
                commit=self._repo().get_commit(self.commit),
                body=f"{count} for commit {self.commit[:7]}. The summary is in its own comment.",
                event="COMMENT",
                comments=[to_github(finding) for finding in findings],
            ),
        )

    def write_summary(self, text: str, finished: bool) -> None:
        """Replace the summary of the last run, or add one. Call find_summary first."""
        status = "finished" if finished else "failed"
        body = f"{_SUMMARY_START} commit={self.commit} status={status} -->\n{text}"
        old = self._old_summary
        if old is None:
            self._old_summary = _try(
                "write the summary", lambda: self._pull.create_issue_comment(body)
            )
        else:
            _try("write the summary", lambda: old.edit(body))


def _download(link: str) -> bytes:
    """Return a file from GitHub. The link works without our token, so the token isn't sent."""
    place = urlsplit(link)
    if (place.scheme, place.netloc) != ("https", DOWNLOADS):
        raise GitHubError("GitHub gave a link to another place for the code")
    with requests.get(
        link, stream=True, timeout=DOWNLOAD_TIMEOUT, allow_redirects=False
    ) as response:
        if response.status_code != 200:
            raise GitHubError(
                f"GitHub didn't let us download the code (error {response.status_code})"
            )
        data = bytearray()
        for part in response.iter_content(64 * 1024):
            data += part
            if len(data) > MAX_DOWNLOAD_BYTES:
                raise GitHubError(
                    f"The code is too large. The limit is {MAX_DOWNLOAD_BYTES:,} bytes"
                )
    return bytes(data)


def _try[T](what: str, action: Callable[[], T]) -> T:
    """Do something on GitHub, and give a clear error without the details of the request."""
    try:
        return action()
    except GithubException as error:
        raise GitHubError(f"GitHub didn't let us {what} (error {error.status})") from None
    except (requests.RequestException, ValueError):
        raise GitHubError(f"GitHub can't be reached to {what}") from None


def _author(comment) -> str:
    return comment.user.login if comment.user else ""
