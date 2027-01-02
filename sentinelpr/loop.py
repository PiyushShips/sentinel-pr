"""What a review and a fix share: the model asks for files, we answer, and limits are kept.

The caller sends the first request, and decides what counts as an answer.
"""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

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
from sentinelpr.request import TOOLS, mark
from sentinelpr.settings import Limits, LoopLimits

# Our own message in a result is always shorter than this.
MESSAGE_CHARACTERS = 200
# With less room than this, another result isn't worth a step.
LEAST_ROOM = 1_000
# OpenAI accepts no smaller output limit.
LEAST_OUTPUT = 16
MAX_SAVED_CHARACTERS = 200
# After one of these, the model gives one more answer, and then nothing.
_LAST_STEP = ("steps", "input tokens")

Output = list[dict[str, Any]]


@dataclass(frozen=True)
class _Step[T]:
    """What the model sent, and the answer in it. Without an answer, it asked for tools."""

    output: Output
    answer: T | None


class Conversation[T]:
    """One conversation with the model, and what it has used so far."""

    def __init__(
        self,
        client: OpenAI,
        request: dict[str, Any],
        project: Project,
        limits: LoopLimits,
        call_limits: Limits,
        code: str,
        read: Callable[[str], T],
        work: str = "review",
        stop_text: str = "Report your findings now",
    ):
        """``read`` turns the text of an answer into a result, or raises AnswerError."""
        self._client = client
        self._request = dict(request)
        self._history: Output = self._request.pop("input")
        self._project = project
        self._limits = limits
        self._call_limits = call_limits
        self._code = code
        self._read = read
        self._work = work
        self._stop_text = stop_text
        self._tries: list[Try] = []
        self._started = time.monotonic()
        self._steps = 0
        self._repeats = 0
        self._tool_calls = 0
        self._characters = 0
        self._input = 0
        self._output = 0
        self._ended_by: str | None = None
        self.reading_limit: str | None = None

    @property
    def tries(self) -> tuple[Try, ...]:
        return tuple(self._tries)

    @property
    def seconds_left(self) -> float:
        return self._limits.max_seconds - (time.monotonic() - self._started)

    @property
    def room(self) -> int:
        """Return how many more characters of files and results fit."""
        return max(self._limits.max_result_characters - self._characters - MESSAGE_CHARACTERS, 0)

    def next_answer(self) -> T:
        """Let the model read until it answers. Raise ReviewError if it can't get that far."""
        if self._ended_by:
            raise ReviewError(
                f"The {self._work} reached its limit of {self._ended_by}", self.tries
            )
        while True:
            limit = self._reading_limit()
            made, output = self._ask(may_read=limit is None)
            self._count(made, output)
            failure = made.failure
            if failure is None and made.result is not None:
                self._steps += 1
                # The model's own output goes back unchanged, as OpenAI doesn't store it for us.
                self._history = self._history + made.result.output
                if made.result.answer is not None:
                    self.reading_limit = limit
                    self._ended_by = limit if limit in _LAST_STEP else None
                    return made.result.answer
                self._answer_calls(made.tried, made.result.output)
                continue
            assert failure is not None
            out_of_output = self._output_left() < LEAST_OUTPUT
            if not failure.again or self._repeats == self._limits.max_repeats or out_of_output:
                raise ReviewError(failure.problem, self.tries)
            self._repeats += 1
            time.sleep(min(failure.wait, max(self.seconds_left, 0)))

    def tell(self, text: str) -> None:
        """Add what happened with the last answer, before the next one."""
        self._characters += len(text)
        self._history = [*self._history, {"role": "user", "content": text}]

    def _reading_limit(self) -> str | None:
        """Say why the next step has to be the answer."""
        limits = self._limits
        if self._steps >= limits.max_steps - 1:
            return "steps"
        if self._tool_calls >= limits.max_tool_calls:
            return "tool calls"
        if limits.max_result_characters - self._characters < LEAST_ROOM:
            return "characters"
        if self._input >= limits.max_input_tokens:
            return "input tokens"
        return None

    def _ask(self, may_read: bool) -> tuple[Attempt[_Step[T]], int]:
        """Make the next call, with what is left of the time and the output tokens."""
        seconds = self.seconds_left
        if seconds <= 0:
            raise ReviewError(f"The {self._work} took too long", self.tries)
        output = min(self._call_limits.max_output_tokens, self._output_left())
        if output < LEAST_OUTPUT:
            raise ReviewError(f"The {self._work} used all its output tokens", self.tries)
        request = self._request | {
            "input": self._history,
            "max_output_tokens": output,
            "tool_choice": "auto" if may_read else "none",
            "timeout": min(self._call_limits.timeout_seconds, seconds),
        }
        read = self._read_step if may_read else self._read_answer
        return attempt(self._client, request, read), output

    def _read_step(self, response: dict[str, Any]) -> _Step[T]:
        """Return the whole output if it asks for a tool, and the answer if not."""
        check_complete(response)
        output = response.get("output") or []
        calls = [item for item in output if item.get("type") == "function_call"]
        if not calls:
            return self._read_answer(response)
        if not all(isinstance(call.get("call_id"), str) for call in calls):
            raise Failure("The model asked for a tool in a way that can't be answered")
        return _Step(output, None)

    def _read_answer(self, response: dict[str, Any]) -> _Step[T]:
        return _Step(response.get("output") or [], self._read(answer_text(response)))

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

    def _answer_calls(self, tried: Try, output: Output) -> None:
        """Run every tool that was asked for, and add the results to what is sent next."""
        saved = []
        for call in output:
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
        self._tries[-1] = replace(tried, calls=tuple(saved))

    def _use_tool(self, call: dict[str, Any]) -> tuple[ToolResult, ToolCall]:
        name, text = str(call.get("name")), str(call.get("arguments"))
        arguments: Any = text
        if name not in TOOLS:
            result = _message("There is no such tool")
        else:
            try:
                wanted = TOOLS[name][0].model_validate_json(text)
            except ValidationError:
                result = _message("The arguments of this tool call can't be used")
            else:
                arguments = wanted.model_dump()
                if self._tool_calls >= self._limits.max_tool_calls or not self.room:
                    result = _message(f"The limit for reading is reached. {self._stop_text}")
                else:
                    result = self._run_tool(name, arguments)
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

    def _run_tool(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        if name == "read_file":
            return self._project.read_file(
                **arguments, max_lines=self._limits.max_lines_per_read, max_characters=self.room
            )
        return self._project.search_code(
            **arguments, max_lines=self._limits.max_lines_per_search, max_characters=self.room
        )

    def _output_left(self) -> int:
        return self._limits.max_output_tokens - self._output


def _message(text: str) -> ToolResult:
    return ToolResult(f"{text}.", problem=text)


def _short(value: Any) -> Any:
    """Cut long text before it is saved."""
    if isinstance(value, str) and len(value) > MAX_SAVED_CHARACTERS:
        return value[:MAX_SAVED_CHARACTERS] + "..."
    return value
