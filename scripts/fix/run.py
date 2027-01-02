"""Fix the findings of a saved review. With --spend this costs money.

One tuning case:  ``uv run --env-file .env python -m scripts.fix.run t8m2 --spend``
All of them:      ``uv run --env-file .env python -m scripts.fix.run all --spend``

It never opens an answer or a grade. The agent gets each finding as 004 saved it.
"""

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openai import OpenAI

from scripts.eval.findings import finding_id
from scripts.eval.run import NOT_THE_AGENT
from sentinelpr.box import BoxError, check_box
from sentinelpr.cases import CASES, ROOT, CaseError, load_case, prepare_folder
from sentinelpr.findings import Finding
from sentinelpr.fixer import Fix, fix
from sentinelpr.model import ReviewError, make_client
from sentinelpr.results import TOOLS_RESULTS, FixFile, cost_text
from sentinelpr.review import printable, read_case, steps_of
from sentinelpr.settings import Settings, load_settings

RESULTS = ROOT / "eval" / "results" / "005-fix-loop"
# The tuning run of 004 with the prompt that was kept.
TUNING_REVIEWS = TOOLS_RESULTS / "20270102T045632Z-ca491f.json"


class FixRunError(Exception):
    """The run can't start. Nothing was sent."""


@dataclass(frozen=True)
class Job:
    """One saved finding to fix. The IDs are for our files, and the agent doesn't see them."""

    id: str
    case: Path
    finding: Finding


def main(
    argv: Sequence[str] | None = None, client: OpenAI | None = None, results: Path | None = None
) -> int:
    """Return 0 if OpenAI and the limits stopped no fix, and 1 if they did."""
    parser = argparse.ArgumentParser(description="Fix saved findings. This can cost money.")
    parser.add_argument("case", help="the ID of a tuning case, or all")
    parser.add_argument("--spend", action="store_true", help="really call OpenAI")
    args = parser.parse_args(argv)
    try:
        jobs = tuning_jobs(args.case)
        check_box()
        print(f"{len(jobs)} {'finding' if len(jobs) == 1 else 'findings'} to fix. The box works.")
        if not args.spend:
            print("Nothing was sent. Add --spend to call OpenAI.")
            return 0
        settings = load_settings()
        client = client or make_client(os.environ.get("OPENAI_API_KEY"), settings)
        run = FixFile(settings, results or RESULTS / "tuning", findings_from=TUNING_REVIEWS.name)
    except (FixRunError, CaseError, BoxError, ReviewError, OSError) as error:
        print(f"Nothing was sent. {error}", file=sys.stderr)
        return 1
    complete = run_jobs(jobs, run, settings, client, show=True)
    totals = run.totals
    counts = ", ".join(f"{totals[name]} {name}" for name in ("tested", "not fixed", "declined"))
    print(f"{counts}, {totals['failed']} failed. {cost_text(totals)}")
    print(f"Saved in {run.path}")
    return 0 if complete and not totals["failed"] else 1


def tuning_jobs(name: str, reviews: Path = TUNING_REVIEWS) -> list[Job]:
    """Return the saved findings of one tuning case, or of all."""
    tuning = {folder.name: folder for folder in sorted((CASES / "tuning").iterdir())}
    if name in {folder.name for folder in (CASES / "final").iterdir()}:
        raise FixRunError(f"{name} is a final case. Those are only used for the final runs")
    if name != "all" and name not in tuning:
        raise FixRunError(f"There is no tuning case {name!r}. Choose from: {', '.join(tuning)}")
    saved = json.loads(reviews.read_text(encoding="utf-8"))
    jobs = [
        Job(
            finding_id(reviews.name, entry["case"], position),
            tuning[entry["case"]],
            Finding.model_validate(finding),
        )
        for entry in saved["reviews"]
        if name in ("all", entry["case"])
        for position, finding in enumerate(entry.get("findings", []))
    ]
    if not jobs:
        raise FixRunError(f"The saved review of {name} has no findings, so there is nothing to fix")
    return jobs


def run_jobs(
    jobs: Sequence[Job], run: FixFile, settings: Settings, client: OpenAI, show: bool
) -> bool:
    """Fix each finding, and save it at once. Stop if the account or the connection fails."""
    for job in jobs:
        made = _fix_one(job, settings, client)
        entry = run.add_fix(job.case.name, job.id, job.finding, made)
        if show:
            print(printable(describe(entry)), flush=True)
        if made.result == "failed" and made.reason in NOT_THE_AGENT:
            print("Stopped early, because the next fixes would fail too.", file=sys.stderr)
            return False
    return True


def _fix_one(job: Job, settings: Settings, client: OpenAI) -> Fix:
    with tempfile.TemporaryDirectory() as temporary:
        app = prepare_folder(load_case(job.case), Path(temporary) / "work") / "app"
        return fix(job.finding, read_case(job.case), app, settings, client)


def describe(entry: dict[str, Any]) -> str:
    """Return what a person wants to know about one fix."""
    finding = entry["finding"]
    rows = [
        f"== {entry['case']}: {finding['title']} ==",
        f"{finding['file']}:{finding['first_line']}  {finding['reason']}",
        "",
        *steps_of(entry),
    ]
    for number, made in enumerate(entry["attempts"], 1):
        state = "passed every check" if made["failed"] is None else f"failed: {made['failed']}"
        rows += ["", f"-- Try {number} {state}"]
        if made["problem"]:
            rows.append(made["problem"])
        rows += [f"Explanation: {made['explanation']}", ""]
        rows += [made["diff"] or "(The patch was refused, so there is no diff)", "New test:"]
        rows += [f"  | {row}" for row in made["test"].rstrip("\n").split("\n")]
    reason = f". {entry['reason']}" if entry["reason"] else ""
    calls = len(entry["tries"])
    rows += [
        "",
        f"RESULT: {entry['result'].upper()}{reason}",
        f"{calls} calls to OpenAI, {entry['all_seconds']} s with the tests. {cost_text(entry)}",
    ]
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    sys.exit(main())
