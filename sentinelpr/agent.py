"""The loop: the model asks for a file or a search, we answer, until it reports its findings."""

import json
import secrets
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from sentinelpr.diff import Diff
from sentinelpr.findings import CheckedAnswer, check_answer
from sentinelpr.model import (
    Attempt,
    Failure,
    ReviewError,
    ToolCall,
    Try,
    answer_text,
    attempt,
    check_complete,
)
from sentinelpr.project import Project, ToolResult
from sentinelpr.request import TOOLS, PullRequest, build_tools_request, mark
from sentinelpr.settings import Settings

# Our own message in a result is always shorter than this.
MESSAGE_CHARACTERS = 200
# With less room than this, another result isn't worth a step.
LEAST_ROOM = 1_000
# OpenAI accepts no smaller output limit.
LEAST_OUTPUT = 16
MAX_SAVED_CHARACTERS = 200

Calls = list[dict[str, Any]]


def explore(
    pr: PullRequest, diff: Diff, project: Project, settings: Settings, client: OpenAI
) -> tuple[CheckedAnswer, tuple[Try, ...], str | None]:
    """Return the findings, every call, and the reading limit that was reached, if any."""
    return _Exploration(pr, diff, project, settings, client).run()


class _Exploration:
    """One review, and what it has used so far."""

    def __init__(
        self, pr: PullRequest, diff: Diff, project: Project, settings: Settings, client: OpenAI
    ):
        self._diff = diff
        self._project = project
        self._settings = settings
        self._limits = settings.tools
        self._client = client
        self._code = secrets.token_hex(8)
        self._request = build_tools_request(pr, diff, settings, project.paths, self._code)
        self._history: list[dict[str, Any]] = self._request.pop("input")
        self._tries: list[Try] = []
        self._started = time.monotonic()
        self._tool_calls = 0
        self._characters = 0
        self._input = 0
        self._output = 0

    def run(self) -> tuple[CheckedAnswer, tuple[Try, ...], str | None]:
        steps = repeats = 0
        while True:
            limit = self._reading_limit(steps)
            made, output = self._ask(may_read=limit is None)
            self._count(made, output)
            failure = made.failure
            if failure is None:
                if isinstance(made.result, CheckedAnswer):
                    return made.result, tuple(self._tries), limit
                steps += 1
                self._answer_calls(made)
                continue
            out_of_output = self._output_left() < LEAST_OUTPUT
            if not failure.again or repeats == self._limits.max_repeats or out_of_output:
                raise ReviewError(failure.problem, tuple(self._tries))
            repeats += 1
            time.sleep(min(failure.wait, max(self._seconds_left(), 0)))

    def _reading_limit(self, steps: int) -> str | None:
        """Say why the next step has to be the answer."""
        limits = self._limits
        if steps >= limits.max_steps - 1:
            return "steps"
        if self._tool_calls >= limits.max_tool_calls:
            return "tool calls"
        if limits.max_result_characters - self._characters < LEAST_ROOM:
            return "characters"
        if self._input >= limits.max_input_tokens:
            return "input tokens"
        return None

    def _ask(self, may_read: bool) -> tuple[Attempt[Calls | CheckedAnswer], int]:
        """Make the next call, with what is left of the time and the output tokens."""
        seconds = self._seconds_left()
        if seconds <= 0:
            raise ReviewError("The review took too long", tuple(self._tries))
        output = min(self._settings.limits.max_output_tokens, self._output_left())
        if output < LEAST_OUTPUT:
            raise ReviewError("The review used all its output tokens", tuple(self._tries))
        request = self._request | {
            "input": self._history,
            "max_output_tokens": output,
            "tool_choice": "auto" if may_read else "none",
            "timeout": min(self._settings.limits.timeout_seconds, seconds),
        }
        read: Callable[[dict[str, Any]], Calls | CheckedAnswer] = (
            self._read_step if may_read else self._read_answer
        )
        return attempt(self._client, request, read), output

    def _read_step(self, response: dict[str, Any]) -> Calls | CheckedAnswer:
        """Return the whole output if it asks for a tool, and the findings if not."""
        check_complete(response)
        output = response.get("output") or []
        calls = [item for item in output if item.get("type") == "function_call"]
        if not calls:
            return self._read_answer(response)
        if not all(isinstance(call.get("call_id"), str) for call in calls):
            raise Failure("The model asked for a tool in a way that can't be answered")
        return output

    def _read_answer(self, response: dict[str, Any]) -> CheckedAnswer:
        text = answer_text(response)
        return check_answer(text, self._diff, self._settings.limits.max_findings)

    def _count(self, made: Attempt[Any], output: int) -> None:
        """Add up the tokens. If OpenAI doesn't report them, count the most it can have been."""
        self._tries.append(made.tried)
        tokens = made.tried.tokens
        if tokens is not None:
            self._input += tokens.input
            self._output += tokens.output
        elif made.failure is None or not made.failure.rejected:
            # A token is at least one character, so this can't be too low.
            self._input += len(json.dumps([self._request, self._history]))
            self._output += output

    def _answer_calls(self, made: Attempt[Any]) -> None:
        """Run every tool that was asked for, and add the results to what is sent next."""
        # The model's own output goes back unchanged, because OpenAI doesn't store it for us.
        self._history += made.result
        saved = []
        for call in made.result:
            if call.get("type") != "function_call":
                continue
            result, entry = self._use_tool(call)
            saved.append(entry)
            self._history.append(
                {
                    "type": "function_call_output",
                    "call_id": call["call_id"],
                    "output": mark("result", result.text, self._code),
                }
            )
        self._tries[-1] = replace(made.tried, calls=tuple(saved))

    def _use_tool(self, call: dict[str, Any]) -> tuple[ToolResult, ToolCall]:
        name, text = str(call.get("name")), str(call.get("arguments"))
        arguments: Any = text
        room = self._limits.max_result_characters - self._characters - MESSAGE_CHARACTERS
        if name not in TOOLS:
            result = _message("There is no such tool")
        else:
            try:
                wanted = TOOLS[name][0].model_validate_json(text)
            except ValidationError:
                result = _message("The arguments of this tool call can't be used")
            else:
                arguments = wanted.model_dump()
                if self._tool_calls >= self._limits.max_tool_calls or room <= 0:
                    result = _message("The limit for reading is reached. Report your findings now")
                else:
                    result = self._run_tool(name, arguments, room)
        self._tool_calls += 1
        self._characters += len(result.text)
        entry = ToolCall(
            name=_short(name),
            arguments=(
                {key: _short(value) for key, value in arguments.items()}
                if isinstance(arguments, dict)
                else _short(arguments)
            ),
            lines=result.lines,
            characters=len(result.text),
            shortened=result.shortened,
            problem=result.problem,
        )
        return result, entry

    def _run_tool(self, name: str, arguments: dict[str, Any], room: int) -> ToolResult:
        if name == "read_file":
            return self._project.read_file(
                **arguments, max_lines=self._limits.max_lines_per_read, max_characters=room
            )
        return self._project.search_code(
            **arguments, max_lines=self._limits.max_lines_per_search, max_characters=room
        )

    def _seconds_left(self) -> float:
        return self._limits.max_seconds - (time.monotonic() - self._started)

    def _output_left(self) -> int:
        return self._limits.max_output_tokens - self._output


def _message(text: str) -> ToolResult:
    return ToolResult(f"{text}.", problem=text)


def _short(value: Any) -> Any:
    """Cut long text before it is saved."""
    if isinstance(value, str) and len(value) > MAX_SAVED_CHARACTERS:
        return value[:MAX_SAVED_CHARACTERS] + "..."
    return value
