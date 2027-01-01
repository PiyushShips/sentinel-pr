"""Build the request for the model from a pull request, and from nothing else."""

import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from sentinelpr.diff import Diff, show_with_numbers
from sentinelpr.findings import Finding
from sentinelpr.settings import Settings

PROMPT_FILE = Path(__file__).parent / "prompts" / "review.md"
# Raise this whenever review.md changes, so that results can be compared.
PROMPT_VERSION = 1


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


def build_request(pr: PullRequest, diff: Diff, settings: Settings) -> dict[str, Any]:
    """Return the arguments for the OpenAI call."""
    return {
        "model": settings.model.name,
        "reasoning": {"effort": settings.model.effort},
        "max_output_tokens": settings.limits.max_output_tokens,
        "store": False,
        "instructions": PROMPT_FILE.read_text(encoding="utf-8"),
        "input": _show(pr, diff),
        "text": {
            "format": {
                "type": "json_schema",
                "name": "review",
                "strict": True,
                "schema": _Answer.model_json_schema(),
            }
        },
    }


def _show(pr: PullRequest, diff: Diff) -> str:
    """Put each part between markers that the author of the pull request can't guess."""
    code = secrets.token_hex(8)
    parts = {"title": pr.title, "description": pr.description, "diff": show_with_numbers(diff)}
    sections = [f"<{name}-{code}>\n{text}\n</{name}-{code}>" for name, text in parts.items()]
    return "\n\n".join([f"The markers of this pull request end in {code}.", *sections])
