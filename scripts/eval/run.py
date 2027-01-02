"""Review the 20 final cases 3 times. This costs money, and is meant to be done once.

    uv run --env-file .env python -m scripts.eval.run --spend

It never opens an answer: the check of the frozen cases only compares checksums. The findings are
saved and not shown, because the person who grades them must not know which run they come from.
If the tools are on in the settings, the agent can read the files of each case.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from openai import OpenAI

from scripts.cases.check import check_frozen
from sentinelpr.cases import CASES, ROOT, CaseError, load_case, load_project
from sentinelpr.model import ReviewError, make_client
from sentinelpr.project import Project, ProjectError
from sentinelpr.request import PullRequest
from sentinelpr.results import RunFile, cost_text
from sentinelpr.review import read_case
from sentinelpr.reviewer import review
from sentinelpr.settings import Settings, load_settings

RESULTS = ROOT / "eval" / "results" / "003-baseline"
NAME = re.compile(r"\d{3}-[a-z0-9-]+")
RUNS = 3
# Everything that can change a score. It must be committed before a run.
MEASURED = ("sentinelpr", "cases", "scripts/eval", "scripts/fix", "pyproject.toml", "uv.lock")
# These say nothing about the agent, so the review may be made again (R4).
NOT_THE_AGENT = (
    "The OpenAI account has no credit left",
    "OpenAI refused the key",
    "OpenAI can't be reached",
)
# Two files belong to the same version of the agent only if these are equal (R2).
SAME = ("git_commit", "case_set_version", "prompt_version", "prompt_sha256", "settings")

Cases = Sequence[tuple[str, PullRequest]]
Projects = Mapping[str, Project]


class EvalError(Exception):
    """The evaluation can't start. Nothing was sent."""


class EvalRun(RunFile):
    """The result file of one run, or of the rest of a run that stopped."""

    def __init__(self, settings: Settings, folder: Path, finishes: str | None = None):
        super().__init__(settings, folder, tools=settings.tools.enabled)
        self._data["finishes"] = finishes
        self._save()

    def has_same_agent(self, other: dict[str, Any]) -> bool:
        return all(self._data[name] == other[name] for name in SAME)


def main(
    argv: Sequence[str] | None = None, client: OpenAI | None = None, results: Path | None = None
) -> int:
    """Return 0 if every planned run is complete, and 1 if not."""
    parser = argparse.ArgumentParser(description="Review the final cases. This costs money.")
    add_name(parser)
    parser.add_argument("--spend", action="store_true", help="really call OpenAI")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--runs", type=int, default=RUNS, choices=range(1, RUNS + 1))
    choice.add_argument("--finish", metavar="FILE", help="finish a run that stopped")
    args = parser.parse_args(argv)
    results = results or args.name
    try:
        check_unchanged()
        settings = load_settings()
        cases = final_cases()
        runs = args.runs
        if args.finish:
            runs = 1
            cases = unfinished(cases, args.finish, results)
            _check_same_agent(settings, read_runs(results)[Path(args.finish).name])
        else:
            _check_room(runs, results)
        tools = "with" if settings.tools.enabled else "without"
        print(
            f"{runs * len(cases)} reviews: {len(cases)} final cases, {runs} time(s), {tools} tools."
        )
        if not args.spend:
            print("Nothing was sent. Add --spend to call OpenAI.")
            return 0
        client = client or make_client(os.environ.get("OPENAI_API_KEY"), settings)
        projects = load_projects(cases) if settings.tools.enabled else {}
        for number in range(1, runs + 1):
            print(f"Run {number} of {runs}", flush=True)
            if not _run(cases, projects, settings, client, results, args.finish):
                return 1
    except (EvalError, CaseError, ProjectError, ReviewError, OSError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        return 1
    return 0


def add_name(parser: argparse.ArgumentParser) -> None:
    """Let a later version of the agent keep its runs in a folder of its own."""

    def folder(name: str) -> Path:
        if not NAME.fullmatch(name):
            raise argparse.ArgumentTypeError("use the name of a feature, such as 004-agent-tools")
        return RESULTS.with_name(name)

    help_text = "the feature that is measured, 003-baseline if left out"
    parser.add_argument("--name", type=folder, default=RESULTS, help=help_text)


def final_cases(folder: Path = CASES / "final") -> Cases:
    """Return what the agent may know about each final case."""
    return [(case.name, read_case(case)) for case in sorted(folder.iterdir()) if case.is_dir()]


def load_projects(cases: Cases, folder: Path = CASES / "final") -> Projects:
    """Return the files that the agent may read in each case."""
    return {case_id: load_project(load_case(folder / case_id)) for case_id, _ in cases}


def check_unchanged(
    root: Path = ROOT, cases: Path = CASES, also: Sequence[str] = (), answers: bool = True
) -> None:
    """Make sure that the saved commit and case version describe what is measured."""
    done = subprocess.run(
        ["git", "status", "--porcelain", "--", *MEASURED, *also],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise EvalError("Git can't say whether the agent has changed")
    if done.stdout.strip():
        raise EvalError(f"Commit these first:\n{done.stdout.rstrip()}")
    _, problems = check_frozen(cases, answers)
    if problems:
        raise EvalError(f"The cases differ from the frozen version: {problems[0].text}")


def read_runs(results: Path) -> dict[str, dict[str, Any]]:
    """Return every saved result file by name: the runs in order, then the files that finish one."""
    files = sorted(results.glob("*T*Z-*.json"))
    runs = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in files}
    return dict(sorted(runs.items(), key=lambda item: item[1]["finishes"] is not None))


def unfinished(cases: Cases, name: str, results: Path) -> Cases:
    """Return the cases that a run still needs. A failure of the agent itself stays a failure."""
    runs = read_runs(results)
    name = Path(name).name
    if name not in runs:
        raise EvalError(f"There is no run {name}")
    if runs[name]["finishes"]:
        raise EvalError(f"Name the first file of this run: {runs[name]['finishes']}")
    parts = [run for key, run in runs.items() if name in (key, run["finishes"])]
    done = {
        entry["case"]
        for part in parts
        for entry in part["reviews"]
        if entry["error"] not in NOT_THE_AGENT
    }
    left = [(case_id, pr) for case_id, pr in cases if case_id not in done]
    if not left:
        raise EvalError(f"{name} is complete. Nothing is left to review")
    return left


def _check_room(runs: int, results: Path) -> None:
    """Refuse extra runs, so that nobody can repeat the evaluation until the score is good."""
    existing = [name for name, run in read_runs(results).items() if not run["finishes"]]
    if len(existing) + runs > RUNS:
        raise EvalError(
            f"{len(existing)} of {RUNS} runs exist already. "
            "Use --runs for fewer, or --finish for one that stopped"
        )


def _check_same_agent(settings: Settings, first: dict[str, Any]) -> None:
    # A throwaway file shows what a new run would say about the agent.
    with tempfile.TemporaryDirectory() as temporary:
        if not EvalRun(settings, Path(temporary)).has_same_agent(first):
            raise EvalError("The agent, the cases or the commit changed since the run that stopped")


def _run(
    cases: Cases,
    projects: Projects,
    settings: Settings,
    client: OpenAI,
    results: Path,
    finishes: str | None,
) -> bool:
    """Review each case once. Stop early if the account or the connection fails."""
    finishes = Path(finishes).name if finishes else None
    run = EvalRun(settings, results, finishes)
    for case_id, pr in cases:
        try:
            result = review(pr, settings, client, projects.get(case_id))
            entry = run.add_review(case_id, result)
        except ReviewError as error:
            entry = run.add_failure(case_id, error)
        problem = f": {entry['error']}" if entry["error"] else ""
        print(f"  {case_id} {entry['status']}{problem}", flush=True)
        if entry["error"] in NOT_THE_AGENT:
            print(f"Stopped early. Solve this, then use --finish {finishes or run.path.name}")
            return False
    totals = run.totals
    print(f"  {totals['finished']} of {totals['reviews']} finished. {cost_text(totals)}")
    print(f"  Saved in {run.path}", flush=True)
    return True


if __name__ == "__main__":
    sys.exit(main())
