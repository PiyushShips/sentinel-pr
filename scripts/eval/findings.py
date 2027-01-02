"""Collect the findings of every run, in an order that doesn't show which run they come from."""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.eval.run import NOT_THE_AGENT, SAME, EvalError, read_runs


@dataclass(frozen=True)
class Item:
    """One finding to grade. The ID says nothing about its run."""

    id: str
    case: str
    finding: dict[str, Any]


@dataclass(frozen=True)
class Run:
    """One complete run, which can be spread over several files."""

    name: str
    parts: tuple[dict[str, Any], ...]
    reviews: dict[str, dict[str, Any]]
    items: dict[str, tuple[Item, ...]]


def load_runs(results: Path, cases: Sequence[str], expected: int) -> tuple[list[Run], list[str]]:
    """Return the complete runs in order, and the files that belong to none of them."""
    files = read_runs(results)
    names = [name for name, data in files.items() if not data["finishes"]]
    if len(names) != expected:
        raise EvalError(f"There are {len(names)} runs, not {expected}")
    first = files[names[0]]
    for name, data in files.items():
        changed = [key for key in SAME if data[key] != first[key]]
        if changed:
            raise EvalError(f"{name} has another {', '.join(changed)} than {names[0]}")
    runs = [_join(name, files, cases) for name in names]
    unused = [name for name, data in files.items() if data["finishes"] not in (None, *names)]
    return runs, unused


def in_order(runs: Sequence[Run]) -> list[Item]:
    """Return all findings: cases in a fixed mixed order, and mixed inside each case."""
    items = [item for run in runs for found in run.items.values() for item in found]
    return sorted(items, key=lambda item: (_hash(item.case), item.id))


def second_look(items: Sequence[Item], count: int = 5) -> list[Item]:
    """Choose the findings that are graded twice."""
    return sorted(items, key=lambda item: _hash(f"second look {item.id}"))[:count]


def _join(name: str, files: dict[str, dict[str, Any]], cases: Sequence[str]) -> Run:
    parts = tuple(data for key, data in files.items() if name in (key, data["finishes"]))
    reviews = {}
    for part in parts:
        for entry in part["reviews"]:
            if entry["error"] in NOT_THE_AGENT:
                continue
            if entry["case"] in reviews:
                raise EvalError(f"{name} has two reviews of {entry['case']}")
            reviews[entry["case"]] = entry
    if set(reviews) != set(cases):
        raise EvalError(f"{name} isn't complete. Use scripts.eval.run --finish {name}")
    items = {
        case: tuple(
            Item(finding_id(name, case, position), case, finding)
            for position, finding in enumerate(reviews[case].get("findings", []))
        )
        for case in cases
    }
    return Run(name, parts, {case: reviews[case] for case in cases}, items)


def finding_id(file: str, case: str, position: int) -> str:
    """Return the ID of one saved finding. It is the same every time."""
    return _hash(f"{file} {case} {position}")[:10]


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
