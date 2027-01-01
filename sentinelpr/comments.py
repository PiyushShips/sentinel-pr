"""Turn findings into safe GitHub comments, and leave out the ones that are already there.

The text of a finding comes from the model, which has read a pull request by someone we may not
know. It must not be able to notify people, load images or hide anything.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from sentinelpr.findings import Finding

FINDING_MARKER = "<!-- sentinelpr:finding -->"
MAX_LENGTH = 20_000
MAX_TITLE = 300
# The model may point at another line of the same problem after an update (002, Change 1).
NEARBY_LINES = 3

# An invisible space. GitHub looks for names, links and numbers after it has read the Markdown,
# so a backslash in front of them doesn't help.
_BREAK = "\u200b"
_CODE = re.compile(r"(?<!`)`[^`]+`(?!`)")
_MARKDOWN = re.compile(r"([\\`*_\[\]<>#|~!$])")
_ACTIVE = (
    (re.compile(r"@(?=\w)"), f"@{_BREAK}"),
    (re.compile(r"#(?=\d)"), f"#{_BREAK}"),
    (re.compile(r"\b(GH-)(?=\d)", re.IGNORECASE), rf"\1{_BREAK}"),
    (re.compile(r"://"), f":{_BREAK}//"),
    (re.compile(r"\b(www)\.", re.IGNORECASE), rf"\1{_BREAK}."),
)


@dataclass(frozen=True)
class PostedComment:
    """A line comment on GitHub. The lines are None if they no longer exist."""

    author: str
    body: str
    file: str
    first_line: int | None
    last_line: int | None


def is_own(author: str, body: str, marker: str, account: str) -> bool:
    """Say whether the agent wrote this. Anyone can copy the marker, but not the account."""
    return author == account and body.startswith(marker)


def new_findings(
    findings: Sequence[Finding], posted: Iterable[PostedComment], account: str
) -> list[Finding]:
    """Return the findings that aren't on or near a line the agent has already commented on."""
    taken = [
        comment
        for comment in posted
        if is_own(comment.author, comment.body, FINDING_MARKER, account)
        and comment.last_line is not None
    ]
    return [finding for finding in findings if not any(_is_near(finding, old) for old in taken)]


def to_github(finding: Finding) -> dict[str, Any]:
    """Return the line comment in the form that GitHub expects."""
    comment: dict[str, Any] = {
        "path": finding.file,
        "line": finding.last_line,
        "side": "RIGHT",
        "body": comment_text(finding),
    }
    if finding.first_line != finding.last_line:
        comment |= {"start_line": finding.first_line, "start_side": "RIGHT"}
    return comment


def comment_text(finding: Finding) -> str:
    """Return the text of a line comment, with the suggestion if there is one."""
    title = f"**{finding.severity.capitalize()}:** {safe_text(finding.title, MAX_TITLE)}"
    start = f"{FINDING_MARKER}\n{title}\n\n"
    text = start + safe_text(finding.reason, MAX_LENGTH - len(start) - 200)
    if finding.suggested_code is None:
        return text
    suggestion = _suggestion(finding.suggested_code)
    if suggestion is None:
        return f"{text}\n\nThe suggested code has characters that can't be seen, so it isn't shown."
    with_suggestion = f"{text}\n\nSuggested, not tested:\n\n{suggestion}"
    if len(with_suggestion) > MAX_LENGTH:
        return f"{text}\n\nThe suggested code is too long to show here."
    return with_suggestion


def safe_text(text: str, max_length: int = MAX_LENGTH) -> str:
    """Return one paragraph in which only code in single backticks keeps its meaning."""
    # On one line, the text can't start a list, a table, a quote or a block of code.
    text = "".join(char if char.isprintable() else " " for char in text)
    text = " ".join(text.split())
    safe = _escape(text)
    if len(safe) <= max_length:
        return safe
    # Cut the original and escape it again, because a cut could fall inside an escaped part.
    while len(safe) > max_length - 1:
        text = text[: min(len(text) - 1, len(text) * (max_length - 1) // len(safe))]
        safe = _escape(text)
    return f"{safe}…"


def _escape(text: str) -> str:
    parts = []
    end = 0
    for code in _CODE.finditer(text):
        parts += [_escape_plain(text[end : code.start()]), code[0]]
        end = code.end()
    return "".join([*parts, _escape_plain(text[end:])])


def _escape_plain(text: str) -> str:
    text = _MARKDOWN.sub(r"\\\1", text.replace("&", "&amp;"))
    for pattern, replacement in _ACTIVE:
        text = pattern.sub(replacement, text)
    # These can start a list or a heading at the beginning of a line.
    return re.sub(r"^(\d+)([.)])(?=\s|$)|^([-+=])", _escape_start, text)


def _escape_start(match: re.Match[str]) -> str:
    return f"{match[1]}\\{match[2]}" if match[1] else f"\\{match[3]}"


def _suggestion(code: str) -> str | None:
    """Return the block that GitHub can commit, or None if the code hides something."""
    if not all(char in "\n\t" or char.isprintable() for char in code):
        return None
    longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}suggestion\n{code}\n{fence}"


def _is_near(finding: Finding, comment: PostedComment) -> bool:
    last = comment.last_line
    assert last is not None
    first = last if comment.first_line is None else comment.first_line
    return (
        finding.file == comment.file
        and finding.first_line - NEARBY_LINES <= last
        and first <= finding.last_line + NEARBY_LINES
    )
