"""A fake OpenAI. The real package runs, but nothing leaves the computer."""

import json

import httpx2
import pytest
from openai import OpenAI

from sentinelpr import model, review
from sentinelpr.settings import load_settings

KEY = "sk-fake-1234567890-secret"


def reply(text='{"findings": []}', **changes):
    """Return the body of a complete response from OpenAI."""
    return {
        "id": "resp_1",
        "object": "response",
        "created_at": 1,
        "model": "gpt-6-luna",
        "status": "completed",
        "output": [
            {"type": "reasoning", "id": "rs_1", "summary": []},
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            },
        ],
        "usage": {
            "input_tokens": 1_000,
            "input_tokens_details": {"cached_tokens": 200, "cache_write_tokens": 0},
            "output_tokens": 300,
            "output_tokens_details": {"reasoning_tokens": 250},
            "total_tokens": 1_300,
        },
    } | changes


class FakeOpenAI:
    """Gives the prepared replies in order, and remembers every request."""

    def __init__(self, settings):
        self.replies = []
        self.requests = []
        self.waits = []
        self.client = model.make_client(KEY, settings)
        transport = httpx2.MockTransport(self._answer)
        self.client = self.client.with_options(http_client=httpx2.Client(transport=transport))

    def _answer(self, request):
        self.requests.append(request)
        answer = self.replies.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx2.Response):
            return answer
        return httpx2.Response(200, json=answer)

    @property
    def bodies(self):
        return [json.loads(request.content) for request in self.requests]


@pytest.fixture
def settings():
    return load_settings()


@pytest.fixture
def fake(settings, monkeypatch):
    made = FakeOpenAI(settings)
    monkeypatch.setattr(model.time, "sleep", made.waits.append)
    assert isinstance(made.client, OpenAI)
    return made


@pytest.fixture
def no_tools(settings, monkeypatch):
    """Turn the tools off for the command, as in 001."""
    off = settings.model_copy(
        update={"tools": settings.tools.model_copy(update={"enabled": False})}
    )
    monkeypatch.setattr(review, "load_settings", lambda: off)
    return off
