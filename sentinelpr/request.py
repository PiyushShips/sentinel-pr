"""Build the request for the model from a pull request, and from nothing else."""

import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from sentinelpr.diff import Diff, show_with_numbers
from sentinelpr.findings import Finding
from sentinelpr.patch import Edit
from sentinelpr.settings import Settings

PROMPT_FILE = Path(__file__).parent / "prompts" / "review.md"
# Raise this whenever review.md changes, so that results can be compared.
PROMPT_VERSION = 1
# The same for the version that can read other files.
TOOLS_PROMPT_FILE = PROMPT_FILE.with_name("review_with_tools.md")
TOOLS_PROMPT_VERSION = 2
# The same for fixing one finding.
FIX_PROMPT_FILE = PROMPT_FILE.with_name("fix.md")
FIX_PROMPT_VERSION = 1
MAX_LIST_CHARACTERS = 20_000


@dataclass(frozen=True)
class PullRequest:
    """Everything the agent may know about a pull request."""

    title: str
    description: str
    diff: str


class _Answer(BaseModel):
    """The format that the model has to use."""

    model_config = ConfigDict(extra="forbid")

    findings: list[Finding]


class FixAnswer(BaseModel):
    """The format of a fix: either a patch and a test, or a reason to decline."""

    model_config = ConfigDict(extra="forbid", strict=True)

    explanation: str
    edits: list[Edit]
    test: str | None
    decline_reason: str | None


class ReadFile(BaseModel):
    """What the model has to give to read a file."""

    model_config = ConfigDict(extra="forbid", strict=True)

    path: str
    first_line: int
    last_line: int


class SearchCode(BaseModel):
    """What the model has to give to search."""

    model_config = ConfigDict(extra="forbid", strict=True)

    text: str


TOOLS = {
    "read_file": (
        ReadFile,
        "Read lines of one file of the project, as it is after the pull request.",
    ),
    "search_code": (
        SearchCode,
        "Find every line of the project that has this exact text. It is not a pattern. "
        "Upper and lower case are the same.",
    ),
}


def build_request(pr: PullRequest, diff: Diff, settings: Settings) -> dict[str, Any]:
    """Return the arguments for the OpenAI call."""
    return {
        "model": settings.model.name,
        "reasoning": {"effort": settings.model.effort},
        "max_output_tokens": settings.limits.max_output_tokens,
        "store": False,
        "instructions": PROMPT_FILE.read_text(encoding="utf-8"),
        "input": _show(pr, diff, secrets.token_hex(8)),
        "text": _format("review", _Answer),
    }


def build_tools_request(
    pr: PullRequest, diff: Diff, settings: Settings, paths: Sequence[str], code: str
) -> dict[str, Any]:
    """Return the first request of a review that can read other files."""
    text = f"{_show(pr, diff, code)}\n\n{mark('files', _list(paths), code)}"
    return build_request(pr, diff, settings) | {
        "instructions": TOOLS_PROMPT_FILE.read_text(encoding="utf-8"),
        "input": [{"role": "user", "content": text}],
        "tools": _tools(),
    }


def build_fix_request(
    pr: PullRequest,
    diff: Diff,
    finding: Finding,
    settings: Settings,
    paths: Sequence[str],
    test_file: str,
    code: str,
) -> dict[str, Any]:
    """Return the first request of a fix."""
    sections = [
        _show(pr, diff, code),
        mark("files", _list(paths), code),
        mark("finding", finding.model_dump_json(indent=2), code),
        f"Our code will save your new test as {test_file}.",
    ]
    return {
        "model": settings.model.name,
        "reasoning": {"effort": settings.model.effort},
        "store": False,
        "instructions": FIX_PROMPT_FILE.read_text(encoding="utf-8"),
        "input": [{"role": "user", "content": "\n\n".join(sections)}],
        "text": _format("fix", FixAnswer),
        "tools": _tools(),
    }


def _format(name: str, answer: type[BaseModel]) -> dict[str, Any]:
    return {
        "format": {
            "type": "json_schema",
            "name": name,
            "strict": True,
            "schema": answer.model_json_schema(),
        }
    }


def _tools() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "name": name,
            "description": description,
            "strict": True,
            "parameters": arguments.model_json_schema(),
        }
        for name, (arguments, description) in TOOLS.items()
    ]


def mark(name: str, text: str, code: str) -> str:
    """Put text that we didn't write between markers that its author can't guess."""
    return f"<{name}-{code}>\n{text}\n</{name}-{code}>"


def _list(paths: Sequence[str]) -> str:
    """Return one path on each line, as long as there is room."""
    kept: list[str] = []
    used = 0
    for path in paths:
        used += len(path) + 1
        if used > MAX_LIST_CHARACTERS:
            return "\n".join([*kept, f"[{len(paths) - len(kept)} more files aren't listed]"])
        kept.append(path)
    return "\n".join(kept)


def _show(pr: PullRequest, diff: Diff, code: str) -> str:
    """Put each part of the pull request between its markers."""
    parts = {"title": pr.title, "description": pr.description, "diff": show_with_numbers(diff)}
    sections = [mark(name, text, code) for name, text in parts.items()]
    return "\n\n".join([f"The markers of this pull request end in {code}.", *sections])
