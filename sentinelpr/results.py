"""Work out what a review cost, and save every run so that it can be traced."""

import hashlib
import json
import os
import secrets
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sentinelpr.cases import CASES, ROOT
from sentinelpr.findings import Finding
from sentinelpr.fixer import RESULT_NAMES, Fix
from sentinelpr.model import ReviewError, Tokens, Try
from sentinelpr.request import (
    FIX_PROMPT_FILE,
    FIX_PROMPT_VERSION,
    PROMPT_FILE,
    PROMPT_VERSION,
    TOOLS_PROMPT_FILE,
    TOOLS_PROMPT_VERSION,
)
from sentinelpr.reviewer import Review
from sentinelpr.settings import Prices, Settings

RESULTS = ROOT / "eval" / "results" / "001-reviewer"
# The evaluation looks for its own runs one folder higher, so these are kept apart.
TOOLS_RESULTS = ROOT / "eval" / "results" / "004-agent-tools" / "tuning"
_MILLION = 1_000_000


def cost_of(tokens: Tokens | None, prices: Prices) -> Decimal | None:
    """Return the cost in US dollars, or None if it can't be known.

    Each input token has one price: normal, cached or cache write. Reasoning is part of the output.
    """
    if tokens is None:
        return None
    normal = tokens.input - tokens.cached_input - tokens.cache_write
    if min(normal, *asdict(tokens).values()) < 0:
        return None
    return (
        normal * prices.input
        + tokens.cached_input * prices.cached_input
        + tokens.cache_write * prices.cache_write
        + tokens.output * prices.output
    ) / _MILLION


class RunFile:
    """The result file of one run. It is written again after every review."""

    _list = "reviews"

    def __init__(
        self,
        settings: Settings,
        folder: Path = RESULTS,
        pull_request: dict[str, Any] | None = None,
        tools: bool = False,
    ):
        prompt, version = self._prompt(tools)
        now = datetime.now(UTC)
        self._prices = settings.prices
        self._data: dict[str, Any] = {
            "date": now.isoformat(timespec="seconds"),
            "git_commit": _git("rev-parse", "HEAD") or None,
            "uncommitted_changes": bool(_git("status", "--porcelain")),
            # A run reviews either test cases or one pull request on GitHub.
            "case_set_version": None if pull_request else _case_set_version(),
            "pull_request": pull_request,
            # Whether the agent could really read files, whatever the settings say.
            "tools": tools,
            "prompt_version": version,
            "prompt_sha256": hashlib.sha256(prompt.read_bytes()).hexdigest(),
            "settings": settings.model_dump(mode="json"),
            "totals": {},
            self._list: [],
        }
        self.path = folder / f"{now:%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}.json"
        folder.mkdir(parents=True, exist_ok=True)
        # Creating the file now shows that it can be saved before any money is spent.
        self.path.touch(exist_ok=False)
        self._save()

    def _prompt(self, tools: bool) -> tuple[Path, int]:
        if tools:
            return TOOLS_PROMPT_FILE, TOOLS_PROMPT_VERSION
        return PROMPT_FILE, PROMPT_VERSION

    def add_review(self, case_id: str, result: Review) -> dict[str, Any]:
        """Save a review that finished."""
        answer = result.answer
        return self._add(
            {
                "case": case_id,
                "status": "finished",
                "error": None,
                "findings": [finding.model_dump() for finding in answer.findings],
                "dropped": [asdict(item) for item in answer.dropped],
                "repeated": answer.repeated,
                "over_limit": answer.over_limit,
                "reading_limit": result.reading_limit,
            },
            result.tries,
        )

    def add_failure(self, case_id: str, error: ReviewError) -> dict[str, Any]:
        """Save a review that didn't finish. It has no list of findings, not even an empty one."""
        return self._add({"case": case_id, "status": "failed", "error": str(error)}, error.tries)

    @property
    def agent_commit(self) -> str:
        return self._data["git_commit"] or "unknown"

    @property
    def totals(self) -> dict[str, Any]:
        return self._data["totals"]

    def _add(self, entry: dict[str, Any], tries: tuple[Try, ...]) -> dict[str, Any]:
        costs = [cost_of(item.tokens, self._prices) for item in tries]
        entry |= _cost_fields(costs)
        entry["seconds"] = round(sum(item.seconds for item in tries), 2)
        entry["tries"] = [
            asdict(item) | {"seconds": round(item.seconds, 2), "cost_usd": _number(cost)}
            for item, cost in zip(tries, costs, strict=True)
        ]
        self._data[self._list].append(entry)
        self._save()
        return entry

    def _count(self, entries: list[dict[str, Any]]) -> dict[str, int]:
        return {
            "reviews": len(entries),
            "finished": sum(entry["status"] == "finished" for entry in entries),
            "findings": sum(len(entry.get("findings", [])) for entry in entries),
            "dropped": sum(len(entry.get("dropped", [])) for entry in entries),
        }

    def _save(self) -> None:
        entries = self._data[self._list]
        costs = [item["cost_usd"] for entry in entries for item in entry["tries"]]
        exact = [None if cost is None else Decimal(str(cost)) for cost in costs]
        self._data["totals"] = {
            **self._count(entries),
            "seconds": round(sum(entry["seconds"] for entry in entries), 2),
            **_cost_fields(exact),
        }
        temporary = self.path.with_name(self.path.name + ".tmp")
        temporary.write_text(json.dumps(self._data, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, self.path)


class FixFile(RunFile):
    """The result file of one run over findings."""

    _list = "fixes"

    def __init__(self, settings: Settings, folder: Path, findings_from: str):
        super().__init__(settings, folder, tools=True)
        self._data["findings_from"] = findings_from
        self._save()

    def _prompt(self, tools: bool) -> tuple[Path, int]:
        return FIX_PROMPT_FILE, FIX_PROMPT_VERSION

    def add_fix(
        self, case_id: str, finding_id: str, finding: Finding, made: Fix
    ) -> dict[str, Any]:
        """Save every patch, test, check and call of one fix."""
        entry = {
            "case": case_id,
            "finding_id": finding_id,
            "finding": finding.model_dump(),
            "result": made.result,
            "reason": made.reason,
            "attempts": [
                asdict(item) | {"edits": [edit.model_dump() for edit in item.edits]}
                for item in made.attempts
            ],
            "reading_limit": made.reading_limit,
            # The calls to OpenAI and the test runs. "seconds" has only the calls.
            "all_seconds": round(made.seconds, 2),
        }
        return self._add(entry, made.calls)

    def _count(self, entries: list[dict[str, Any]]) -> dict[str, int]:
        results = [entry["result"] for entry in entries]
        return {"fixes": len(results)} | {name: results.count(name) for name in RESULT_NAMES}


def cost_text(entry: dict[str, Any]) -> str:
    """Show the cost of a review or of a whole run."""
    if entry["cost_usd"] is None:
        return f"Cost: unknown, at least ${entry['known_cost_usd']:.6f}"
    return f"Cost: ${entry['cost_usd']:.6f}"


def _cost_fields(costs: list[Decimal | None]) -> dict[str, float | None]:
    """Return the full cost, which is None if any part is unknown, and the part that is known."""
    known = sum((cost for cost in costs if cost is not None), Decimal(0))
    return {
        "cost_usd": None if None in costs else _number(known),
        "known_cost_usd": _number(known),
    }


def _number(cost: Decimal | None) -> float | None:
    return None if cost is None else float(cost)


def _case_set_version() -> str:
    return json.loads((CASES / "manifest.json").read_text(encoding="utf-8"))["version"]


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip()
