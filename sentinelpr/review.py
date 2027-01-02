"""Review tuning cases from the command line. Each run calls OpenAI and costs money.

One case:  ``uv run --env-file .env python -m sentinelpr.review w3k7``
All 8:     ``uv run --env-file .env python -m sentinelpr.review all``
"""

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from openai import OpenAI

from sentinelpr.cases import CASES, CaseError, load_case, load_project
from sentinelpr.model import ReviewError, make_client
from sentinelpr.project import Project, ProjectError
from sentinelpr.request import PullRequest
from sentinelpr.results import RESULTS, TOOLS_RESULTS, RunFile, cost_text
from sentinelpr.reviewer import review
from sentinelpr.settings import load_settings


def main(
    argv: Sequence[str] | None = None, client: OpenAI | None = None, results: Path | None = None
) -> int:
    """Return 0 if every review finished, and 1 if any failed."""
    parser = argparse.ArgumentParser(description="Review tuning cases. This costs money.")
    parser.add_argument("case", help="the ID of a tuning case, or all")
    args = parser.parse_args(argv)
    try:
        folders = _choose(args.case)
        cases = [(folder.name, read_case(folder)) for folder in folders]
        projects = None
        if load_settings().tools.enabled:
            projects = {folder.name: load_project(load_case(folder)) for folder in folders}
    except (ReviewError, CaseError, ProjectError) as error:
        print(f"Nothing was sent. {error}", file=sys.stderr)
        return 1
    return review_all(cases, client, results, projects)


def review_all(
    cases: Sequence[tuple[str, PullRequest]],
    client: OpenAI | None = None,
    results: Path | None = None,
    projects: Mapping[str, Project] | None = None,
) -> int:
    """Review each pull request, and show and save what was found. Return the exit code.

    With ``projects``, the agent can read the files of each case.
    """
    tools = projects is not None
    results = results or (TOOLS_RESULTS if tools else RESULTS)
    try:
        settings = load_settings()
        client = client or make_client(os.environ.get("OPENAI_API_KEY"), settings)
        run = RunFile(settings, results, tools=tools)
    except (ReviewError, OSError) as error:
        print(f"Nothing was sent. {error}", file=sys.stderr)
        return 1

    for case_id, pr in cases:
        try:
            project = projects[case_id] if projects is not None else None
            entry = run.add_review(case_id, review(pr, settings, client, project))
        except ReviewError as error:
            entry = run.add_failure(case_id, error)
        print(printable(_describe(entry)), flush=True)
    totals = run.totals
    print(f"{totals['finished']} of {totals['reviews']} reviews finished. {cost_text(totals)}")
    print(f"Saved in {run.path}")
    return 0 if totals["finished"] == totals["reviews"] else 1


def _choose(name: str) -> list[Path]:
    """Return the tuning cases to review. The final ones are only for the evaluation in 003."""
    tuning = {folder.name: folder for folder in sorted((CASES / "tuning").iterdir())}
    if name == "all":
        return list(tuning.values())
    if name in tuning:
        return [tuning[name]]
    if name in {folder.name for folder in (CASES / "final").iterdir()}:
        raise ReviewError(f"{name} is a final case. Those are only used for scoring, from 003")
    raise ReviewError(f"There is no tuning case {name!r}. Choose from: {', '.join(tuning)}")


def read_case(folder: Path) -> PullRequest:
    """Return what the agent may know about a case."""
    case = load_case(folder)
    return PullRequest(case.title, case.description, case.patch.read_text(encoding="utf-8"))


def _describe(entry: dict[str, Any]) -> str:
    """Return what a person wants to know about one review."""
    rows = [f"== {entry['case']} =="]
    if entry["status"] == "failed":
        rows.append(f"REVIEW FAILED: {entry['error']}. This says nothing about the pull request.")
    elif not entry["findings"]:
        rows.append("No problems found.")
    for finding in entry.get("findings", []):
        first, last = finding["first_line"], finding["last_line"]
        lines = f"{first}" if first == last else f"{first}-{last}"
        rows.append(f"[{finding['severity']}] {finding['file']}:{lines}  {finding['title']}")
        rows.append(f"    {finding['reason']}")
        if finding["suggested_code"] is not None:
            rows.append("    Suggested, not tested:")
            rows += [f"    | {row}" for row in finding["suggested_code"].split("\n")]
    rows += [f"Dropped: {item['problem']}" for item in entry.get("dropped", [])]
    if entry.get("repeated") or entry.get("over_limit"):
        rows.append(f"Left out: {entry['repeated']} repeated, {entry['over_limit']} over the limit")
    rows += steps_of(entry)
    tries = len(entry["tries"])
    rows.append(f"{tries} {'try' if tries == 1 else 'tries'}, {entry['seconds']} s. {cost_text(entry)}")
    return "\n".join(rows) + "\n"


def steps_of(entry: dict[str, Any]) -> list[str]:
    """Return one row for each tool call."""
    rows = []
    for number, item in enumerate(entry["tries"], 1):
        for call in item["calls"]:
            asked = call["arguments"]
            if isinstance(asked, dict):
                asked = ", ".join(str(value) for value in asked.values())
            got = call["problem"] or f"{call['lines']} lines"
            short = ", shortened" if call["shortened"] else ""
            rows.append(f"Call {number}: {call['name']}({asked}) gave {got}{short}")
    if entry.get("reading_limit"):
        rows.append(f"Reached the limit for reading: {entry['reading_limit']}")
    return rows


def printable(text: str) -> str:
    """Remove control characters, which could change what the terminal shows."""
    return "".join(char if char in "\n\t" or char.isprintable() else "?" for char in text)


if __name__ == "__main__":
    sys.exit(main())
