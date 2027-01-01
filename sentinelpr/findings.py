"""Check what the model found, and keep only what can be trusted."""

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from sentinelpr.diff import Diff

SEVERITIES = ("high", "medium", "low")


class AnswerError(Exception):
    """The whole answer can't be read, so nothing in it can be used."""


class Finding(BaseModel):
    """One problem in the pull request. The line numbers are the ones after the change."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    file: str
    first_line: int
    last_line: int
    severity: Literal["high", "medium", "low"]
    title: str
    reason: str
    suggested_code: str | None

    @field_validator("title", "reason")
    @classmethod
    def _has_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("can't be empty")
        return value.strip()

    @field_validator("title", "reason", "suggested_code")
    @classmethod
    def _can_be_saved(cls, value: str | None) -> str | None:
        if value is not None:
            value.encode("utf-8")
        return value

    @field_validator("title")
    @classmethod
    def _is_one_line(cls, value: str) -> str:
        return " ".join(value.split())


@dataclass(frozen=True)
class Dropped:
    """A finding that was rejected, and why."""

    problem: str
    finding: Any


@dataclass(frozen=True)
class CheckedAnswer:
    """The findings that passed every check, and what happened to the rest."""

    findings: tuple[Finding, ...]
    dropped: tuple[Dropped, ...] = ()
    repeated: int = 0
    over_limit: int = 0


def check_answer(text: str, diff: Diff, max_findings: int) -> CheckedAnswer:
    """Turn the model's answer into findings, the most serious first."""
    good: list[Finding] = []
    dropped: list[Dropped] = []
    for item in _read_items(text):
        try:
            good.append(_check_finding(item, diff))
        except ValidationError as error:
            first = error.errors()[0]
            field = ".".join(str(part) for part in first["loc"]) or "finding"
            dropped.append(Dropped(f"{field}: {first['msg']}", item))
        except ValueError as error:
            dropped.append(Dropped(str(error), item))

    good.sort(key=lambda finding: SEVERITIES.index(finding.severity))
    unique: dict[tuple[str, int, int, str], Finding] = {}
    for finding in good:
        key = (finding.file, finding.first_line, finding.last_line, finding.title.casefold())
        unique.setdefault(key, finding)
    kept = tuple(unique.values())[:max_findings]
    return CheckedAnswer(
        findings=kept,
        dropped=tuple(dropped),
        repeated=len(good) - len(unique),
        over_limit=len(unique) - len(kept),
    )


def _read_items(text: str) -> list[Any]:
    try:
        answer = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise AnswerError("The answer isn't valid JSON") from error
    if not isinstance(answer, dict) or not isinstance(answer.get("findings"), list):
        raise AnswerError("The answer has no list of findings")
    return answer["findings"]


def _check_finding(item: Any, diff: Diff) -> Finding:
    """Check the fields and the lines. Raise ValueError if something is wrong."""
    finding = Finding.model_validate(item)
    first, last = finding.first_line, finding.last_line
    if finding.file not in diff.files:
        raise ValueError(f"{finding.file!r} isn't a file in the diff")
    if first > last:
        raise ValueError(f"line {last} is before line {first}")
    block = diff.block_with(finding.file, first, last)
    if block is None:
        raise ValueError(f"lines {first}-{last} don't start and end on added lines of one block")
    code = finding.suggested_code
    if code is not None:
        code = code.replace("\r\n", "\n").removesuffix("\n")
        if not code.strip() or code == block.text_of(first, last):
            code = None
    return finding.model_copy(update={"suggested_code": code})
