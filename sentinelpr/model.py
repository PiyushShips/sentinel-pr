"""Call OpenAI, and turn everything that can go wrong into a clear error."""

import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import openai
from openai import OpenAI

from sentinelpr.findings import AnswerError
from sentinelpr.settings import Settings

# Set here, so that an environment variable can't send the key somewhere else.
API_URL = "https://api.openai.com/v1"
WAIT_SECONDS = 2.0
LONGEST_WAIT_SECONDS = 30.0
_NO_CREDIT = {"insufficient_quota", "credit_balance_exhausted", "organization_usage_limit_exceeded"}


@dataclass(frozen=True)
class Tokens:
    """What OpenAI counted. ``input`` includes the cached and cache write tokens."""

    input: int
    cached_input: int
    cache_write: int
    output: int
    reasoning: int


@dataclass(frozen=True)
class Try:
    """One call to OpenAI. Without a problem, it gave an answer that can be read."""

    problem: str | None
    seconds: float
    tokens: Tokens | None
    model: str | None


class ReviewError(Exception):
    """The review didn't finish. This never means that the pull request is fine.

    ``tries`` holds the calls that were made, because they may have cost money.
    """

    def __init__(self, message: str, tries: tuple[Try, ...] = ()):
        super().__init__(message)
        self.tries = tries


class _Failure(Exception):
    """A call that gave no usable answer."""

    def __init__(self, problem: str, again: bool = True, wait: float = 0):
        super().__init__(problem)
        self.problem = problem
        self.again = again
        self.wait = wait


def make_client(key: str | None, settings: Settings) -> OpenAI:
    """Return a client that leaves repeating a request to us."""
    if not key or not key.strip():
        raise ReviewError("There is no OpenAI key. Add OPENAI_API_KEY to .env")
    return OpenAI(
        api_key=key.strip(),
        base_url=API_URL,
        max_retries=0,
        timeout=settings.limits.timeout_seconds,
    )


def ask[T](
    client: OpenAI,
    request: Mapping[str, Any],
    read: Callable[[str], T],
    max_tries: int,
) -> tuple[T, tuple[Try, ...]]:
    """Call the model until ``read`` accepts its answer, or the tries are used up."""
    tries: list[Try] = []
    while True:
        started = time.monotonic()
        response: dict[str, Any] = {}
        failure = None
        try:
            response = _call(client, request)
            result = read(_answer_text(response))
        except _Failure as error:
            failure = error
        except AnswerError as error:
            failure = _Failure(str(error))
        tries.append(
            Try(
                problem=failure.problem if failure else None,
                seconds=time.monotonic() - started,
                tokens=_read_tokens(response),
                model=response.get("model"),
            )
        )
        if failure is None:
            return result, tuple(tries)
        if not failure.again or len(tries) >= max_tries:
            raise ReviewError(failure.problem, tuple(tries))
        time.sleep(failure.wait)


def _call(client: OpenAI, request: Mapping[str, Any]) -> dict[str, Any]:
    """Make one call. Messages from OpenAI aren't repeated, as they can show part of the key."""
    try:
        response = client.responses.create(**request)
    except openai.APITimeoutError:
        raise _Failure("OpenAI took too long to answer") from None
    except openai.APIConnectionError:
        raise _Failure("OpenAI can't be reached", wait=WAIT_SECONDS) from None
    except openai.RateLimitError as error:
        codes = {str(error.code), str(error.type)}
        if codes & _NO_CREDIT or str(error.code).endswith("_spend_limit_exceeded"):
            raise _Failure("The OpenAI account has no credit left", again=False) from None
        wait = _wait_seconds(error.response.headers.get("retry-after"))
        raise _Failure("OpenAI got too many requests", wait=wait) from None
    except (openai.AuthenticationError, openai.PermissionDeniedError):
        raise _Failure("OpenAI refused the key", again=False) from None
    except openai.APIStatusError as error:
        again = error.status_code >= 500 or error.status_code in (408, 409)
        problem = f"OpenAI returned error {error.status_code} ({error.code or 'no code'})"
        raise _Failure(problem, again=again, wait=WAIT_SECONDS) from None
    except (openai.APIError, ValueError):
        raise _Failure("OpenAI sent a response that can't be read") from None
    if not isinstance(response, openai.BaseModel):
        raise _Failure("OpenAI sent a response that can't be read")
    return response.to_dict()


def _answer_text(response: dict[str, Any]) -> str:
    """Return the text of a complete answer."""
    parts = [
        part
        for item in response.get("output") or []
        if item.get("type") == "message"
        for part in item.get("content") or []
    ]
    if any(part.get("type") == "refusal" for part in parts):
        raise _Failure("The model refused to review this pull request")
    status = response.get("status")
    if status == "incomplete":
        reason = (response.get("incomplete_details") or {}).get("reason")
        if reason == "max_output_tokens":
            raise _Failure("The answer was cut off at the output limit")
        raise _Failure(f"The answer is incomplete ({reason or 'no reason given'})")
    if status != "completed":
        raise _Failure(f"The model didn't finish (status {status})")
    text = "".join(part.get("text") or "" for part in parts if part.get("type") == "output_text")
    if not text:
        raise _Failure("The answer is empty")
    return text


def _read_tokens(response: dict[str, Any]) -> Tokens | None:
    """Return the token counts, or None if any of them is missing."""
    try:
        usage = response["usage"]
        counts = (
            usage["input_tokens"],
            usage["input_tokens_details"]["cached_tokens"],
            usage["input_tokens_details"]["cache_write_tokens"],
            usage["output_tokens"],
            usage["output_tokens_details"]["reasoning_tokens"],
        )
    except (KeyError, TypeError):
        return None
    return Tokens(*counts) if all(type(count) is int for count in counts) else None


def _wait_seconds(header: str | None) -> float:
    """Return how long OpenAI asks us to wait, within reason."""
    try:
        seconds = float(header or WAIT_SECONDS)
    except ValueError:
        return WAIT_SECONDS
    if not math.isfinite(seconds):
        return WAIT_SECONDS
    return min(max(seconds, 0), LONGEST_WAIT_SECONDS)
