"""Fix the findings of saved reviews. With --spend this costs money.

One tuning case:   ``uv run --env-file .env python -m scripts.fix.run t8m2 --spend``
All of them:       ``uv run --env-file .env python -m scripts.fix.run all --spend``
The 3 final runs:  ``uv run --env-file .env python -m scripts.fix.run final --spend``

The final runs are done once. Run 1 fixes the findings of run 1 of 004, and so on.
It never opens an answer or a grade. The agent gets each finding as 004 saved it.
"""

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openai import OpenAI

from scripts.eval.findings import finding_id, load_runs
from scripts.eval.run import NOT_THE_AGENT, RUNS, SAME, EvalError, check_unchanged, read_runs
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
FINAL_REVIEWS = TOOLS_RESULTS.parent


class FixRunError(Exception):
    """The run can't start. Nothing was sent."""


@dataclass(frozen=True)
class Job:
    """One saved finding to fix. The IDs are for our files, and the agent doesn't see them."""

    id: str
    case: Path
    finding: Finding


class FinalFile(FixFile):
    """The result file of one final run, or of the rest of a run that stopped."""

    def __init__(self, settings: Settings, folder: Path, findings_from: str, finishes: str | None):
        super().__init__(settings, folder, findings_from)
        self._data["finishes"] = finishes
        self._save()

    def has_same_agent(self, other: Mapping[str, Any]) -> bool:
        return all(self._data[name] == other[name] for name in SAME)


def main(
    argv: Sequence[str] | None = None, client: OpenAI | None = None, results: Path | None = None
) -> int:
    """Return 0 if OpenAI and the limits stopped no fix, and 1 if they did."""
    parser = argparse.ArgumentParser(description="Fix saved findings. This can cost money.")
    parser.add_argument("case", help="the ID of a tuning case, all of them, or final")
    parser.add_argument("--spend", action="store_true", help="really call OpenAI")
    parser.add_argument("--finish", metavar="FILE", help="finish a final run that stopped")
    args = parser.parse_args(argv)
    if args.case == "final":
        return _final(args.spend, args.finish, client, results or RESULTS)
    if args.finish:
        parser.error("only a final run can be finished")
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


def _final(spend: bool, finish: str | None, client: OpenAI | None, results: Path) -> int:
    """Do the final runs that don't exist yet, or finish one."""
    try:
        check_unchanged(also=["eval/results/004-agent-tools"], answers=False)
        check_box()
        settings = load_settings()
        planned = plan_final(results, finish)
        if finish:
            _check_same_agent(settings, read_runs(results)[Path(finish).name])
        for source, jobs in planned:
            print(f"{len(jobs)} findings of {source}")
        print(f"{sum(len(jobs) for _, jobs in planned)} fixes, {len(planned)} run(s). The box works.")
        if not spend:
            print("Nothing was sent. Add --spend to call OpenAI.")
            return 0
        client = client or make_client(os.environ.get("OPENAI_API_KEY"), settings)
        for source, jobs in planned:
            finishes = Path(finish).name if finish else None
            run = FinalFile(settings, results, source, finishes)
            print(f"Findings of {source}", flush=True)
            complete = run_jobs(jobs, run, settings, client, show=False)
            print(f"  {run.totals['fixes']} fixes. {cost_text(run.totals)}")
            print(f"  Saved in {run.path}", flush=True)
            if not complete:
                print(f"Solve this, then use --finish {finishes or run.path.name}")
                return 1
    except (FixRunError, EvalError, CaseError, BoxError, ReviewError, OSError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        return 1
    return 0


def plan_final(results: Path, finish: str | None) -> list[tuple[str, list[Job]]]:
    """Return what is left to fix, by the review file that it comes from."""
    jobs = final_jobs()
    files = read_runs(results)
    first = {data["findings_from"]: name for name, data in files.items() if not data["finishes"]}
    left = {source: missing_jobs(jobs[source], files, name) for source, name in first.items()}
    if finish:
        name = Path(finish).name
        if name not in first.values():
            raise FixRunError(f"{name} isn't the first file of a run")
        source = files[name]["findings_from"]
        if not left[source]:
            raise FixRunError(f"{name} is complete. Nothing is left to fix")
        return [(source, left[source])]
    for source, missing in left.items():
        if missing:
            raise FixRunError(f"A run has stopped. Use --finish {first[source]}")
    planned = [(source, wanted) for source, wanted in jobs.items() if source not in first]
    if not planned:
        raise FixRunError(f"All {RUNS} final runs exist. There is never another one")
    return planned


def final_jobs() -> dict[str, list[Job]]:
    """Return the findings of each run of 004, by the name of its file."""
    folder = CASES / "final"
    cases = sorted(path.name for path in folder.iterdir() if path.is_dir())
    runs, _ = load_runs(FINAL_REVIEWS, cases, RUNS)
    return {
        run.name: [
            Job(item.id, folder / item.case, Finding.model_validate(item.finding))
            for found in run.items.values()
            for item in found
        ]
        for run in runs
    }


def missing_jobs(jobs: Sequence[Job], files: Mapping[str, Any], name: str) -> list[Job]:
    """Return the jobs of a run without a result. A problem with the account isn't a result."""
    done = {entry["finding_id"] for entry in results_of(files, name)}
    return [job for job in jobs if job.id not in done]


def results_of(files: Mapping[str, Any], name: str) -> list[dict[str, Any]]:
    """Return the fixes of a run that count, from its first file and the files that finish it."""
    return [
        entry
        for key, data in files.items()
        if name in (key, data["finishes"])
        for entry in data["fixes"]
        if entry["reason"] not in NOT_THE_AGENT or entry["result"] != "failed"
    ]


def _check_same_agent(settings: Settings, first: Mapping[str, Any]) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        if not FinalFile(settings, Path(temporary), "", None).has_same_agent(first):
            raise FixRunError("The agent, the cases or the commit changed since the run stopped")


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
        reason = f": {made.reason}" if made.result == "failed" else ""
        text = describe(entry) if show else f"  {job.case.name} {made.result}{reason}"
        print(printable(text), flush=True)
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
