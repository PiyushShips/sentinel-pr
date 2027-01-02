"""Say which fixes are verified, with the hidden tests. Free, and the same every time.

One tuning run:  ``uv run python -m scripts.fix.score 20270102T085259Z-fc6eb7.json``
The final runs:  ``uv run python -m scripts.fix.score final``

This is the only command of 005 that opens the answers. Patches run only in the box. The final
runs can be scored only when all 3 are complete, and the suggested code of 004 only with them.
"""

import argparse
import json
import sys
import tempfile
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path
from typing import Any

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.grade import OTHER, PLANTED, WRONG, current, read_grades
from scripts.eval.run import RUNS, SAME, EvalError, check_unchanged, read_runs
from scripts.eval.summary import text_of
from scripts.fix.run import (
    FINAL_REVIEWS,
    RESULTS,
    FixRunError,
    Job,
    final_jobs,
    missing_jobs,
    results_of,
    tuning_jobs,
)
from sentinelpr.box import BoxError, check_box
from sentinelpr.cases import CaseError, load_case, prepare_folder
from sentinelpr.findings import Finding
from sentinelpr.patch import Edit, Patch, PatchError, check_patch, new_test_file
from sentinelpr.project import Project
from sentinelpr.settings import Fix, load_settings
from sentinelpr.trial import passing_tests, try_patch

WORKERS = 4
# The rule of 005 R16, for all 3 runs together. It was fixed before the final runs.
BUGS = 45
LEAST_FIXED = 24
LEAST_TRUST = 80

Counts = dict[str, int]


class ScoreError(Exception):
    """The fixes can't be scored."""


@dataclass(frozen=True)
class Checked:
    """What the hidden test and the existing tests say about one change. None: it wasn't tried."""

    verified: bool | None
    problem: str | None = None


NOT_TRIED = Checked(None)


def main(argv: Sequence[str] | None = None, results: Path = RESULTS) -> int:
    parser = argparse.ArgumentParser(description="Run the hidden tests on saved fixes.")
    parser.add_argument("run", help="the name of a tuning file, or final")
    name = parser.parse_args(argv).run
    try:
        check_box()
        if name == "final":
            score, text, place = score_final(results)
        else:
            score, text, place = score_tuning(results / "tuning" / Path(name).name)
        place.parent.mkdir(exist_ok=True)
        place.write_text(json.dumps(score, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if name == "final":
            place.with_suffix(".md").write_text(text, encoding="utf-8")
    except (ScoreError, FixRunError, EvalError, CaseError, BoxError, OSError) as error:
        print(f"No score. {error}", file=sys.stderr)
        return 1
    print(text)
    print(f"Saved in {place}")
    return 0


def score_tuning(path: Path) -> tuple[dict[str, Any], str, Path]:
    """Return the score of one tuning run. There are no grades for these findings."""
    data = json.loads(path.read_text(encoding="utf-8"))
    jobs = {job.id: job for job in tuning_jobs("all")}
    entries = data["fixes"]
    rows = check_all([jobs[entry["finding_id"]] for entry in entries], entries, {})
    score = {
        "run": path.name,
        "prompt_version": data["prompt_version"],
        **score_run(rows, sorted({row["case"] for row in rows})),
    }
    return score, tuning_text(score), path.parent / "scores" / path.name


def score_final(
    results: Path, reviews: Path = FINAL_REVIEWS
) -> tuple[dict[str, Any], str, Path]:
    """Return the score of the 3 final runs, and the decision that the rule gives."""
    check_unchanged()
    wanted = final_jobs()
    files = read_runs(results)
    first = {data["findings_from"]: name for name, data in files.items() if not data["finishes"]}
    if set(first) != set(wanted) or len(first) != RUNS:
        raise ScoreError(f"{len(first)} of {RUNS} final runs exist. Nothing was scored")
    for source, name in first.items():
        if missing := missing_jobs(wanted[source], files, name):
            raise ScoreError(f"{name} still misses {len(missing)} fixes. Nothing was scored")
    agents = [{key: data[key] for key in SAME} for data in files.values()]
    if any(agent != agents[0] for agent in agents):
        raise ScoreError("The runs are from different versions of the agent")

    grades = {
        item: grade["grade"]
        for item, grade in current(read_grades(reviews / "grades.json")).items()
    }
    cases = sorted(path.name for path in (ANSWERS.parent / "final").iterdir() if path.is_dir())
    runs = []
    for source, jobs in wanted.items():
        by_id = {entry["finding_id"]: entry for entry in results_of(files, first[source])}
        rows = check_all(jobs, [by_id[job.id] for job in jobs], grades)
        runs.append({"file": first[source], "findings_from": source, **score_run(rows, cases)})
    everything = total(runs)
    score = {
        "agent": agents[0],
        "runs": runs,
        "all_runs": everything,
        "decision": decide(everything),
    }
    return score, final_text(score), results / "score.json"


def check_all(
    jobs: Sequence[Job], entries: Sequence[dict[str, Any]], grades: Mapping[str, str]
) -> list[dict[str, Any]]:
    """Run the hidden test on every tested fix, and on every suggested code."""
    limits = load_settings().fix

    def check(pair: tuple[Job, dict[str, Any]]) -> dict[str, Any]:
        job, entry = pair
        fixed, suggested = check_one(job, entry, limits)
        return {
            "case": job.case.name,
            "finding_id": job.id,
            "grade": grades.get(job.id),
            "result": entry["result"],
            "tries": len(entry["attempts"]),
            "verified": fixed.verified,
            "problem": fixed.problem,
            "suggestion_verified": suggested.verified,
            "suggestion_problem": suggested.problem,
            "cost_usd": entry["cost_usd"],
            "known_cost_usd": entry["known_cost_usd"],
            "seconds": entry["all_seconds"],
        }

    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(check, zip(jobs, entries, strict=True)))


def check_one(job: Job, entry: dict[str, Any], limits: Fix) -> tuple[Checked, Checked]:
    """Return what the hidden test says about the fix, and about the suggested code."""
    answer = ANSWERS / job.case.name
    if load_answer(answer)["kind"] != "bug":
        return NOT_TRIED, NOT_TRIED
    hidden = (answer / "test_hidden.py").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as temporary:
        app = prepare_folder(load_case(job.case), Path(temporary) / "work") / "app"
        passing = passing_tests(app)

        def verify(patch: Patch) -> Checked:
            trial = try_patch(app, replace(patch, test=hidden), passing)
            if trial.failed == "new test without the patch":
                raise ScoreError(f"The hidden test of {job.case.name} doesn't show the bug")
            return Checked(trial.failed is None, trial.problem)

        fixed = suggested = NOT_TRIED
        if entry["result"] == "tested":
            last = entry["attempts"][-1]
            edits = [Edit.model_validate(edit) for edit in last["edits"]]
            try:
                patch = check_patch(app, Project.load(app).paths, edits, last["test"], limits)
            except PatchError as error:
                raise ScoreError(f"The saved fix {job.id} can't be used: {error}") from error
            fixed = verify(patch)
        if job.finding.suggested_code is not None:
            suggested = verify(suggestion(app, job.finding))
    return fixed, suggested


def suggestion(app: Path, finding: Finding) -> Patch:
    """Put the suggested code in place of its lines, as GitHub does with one click."""
    path = app / finding.file
    lines = path.read_text(encoding="utf-8").split("\n")
    lines[finding.first_line - 1 : finding.last_line] = (finding.suggested_code or "").split("\n")
    content = "\n".join(lines).encode("utf-8")
    return Patch({finding.file: content}, "", 0, new_test_file(app), "")


def score_run(rows: Sequence[dict[str, Any]], cases: Sequence[str]) -> dict[str, Any]:
    """Return the metrics of one run. A bug without a finding counts as not fixed."""
    bugs = [case for case in cases if load_answer(ANSWERS / case)["kind"] == "bug"]
    clean = set(cases) - set(bugs)

    def bugs_with(name: str) -> list[str]:
        good = {row["case"] for row in rows if row[name]}
        return [case for case in bugs if case in good]

    fixed = bugs_with("verified")
    verified = [row for row in rows if row["verified"]]
    planted = [row for row in rows if row["grade"] == PLANTED and row["result"] == "tested"]
    doubtful = {
        "graded_wrong": [row for row in rows if row["grade"] == WRONG],
        "graded_other_real": [row for row in rows if row["grade"] == OTHER],
        "on_clean_cases": [row for row in rows if row["case"] in clean],
    }
    seconds = [row["seconds"] for row in rows]
    return {
        "bugs_fixed": _counts(len(fixed), len(bugs)),
        "bugs_fixed_by_suggested_code": _counts(len(bugs_with("suggestion_verified")), len(bugs)),
        # Without this, a bug without a suggestion would look like a wrong suggestion.
        "suggestions_on_bugs": sum(row["suggestion_verified"] is not None for row in rows),
        "trust": _counts(sum(bool(row["verified"]) for row in planted), len(planted)),
        "tested_but_not_verified": [
            row["finding_id"] for row in rows if row["verified"] is False
        ],
        "results": {
            name: sum(row["result"] == name for row in rows)
            for name in ("tested", "not fixed", "declined", "failed")
        },
        "fixed_at_the_first_try": _counts(
            len({row["case"] for row in verified if row["tries"] == 1}), len(bugs)
        ),
        "tries_of_verified_fixes": {
            "sum": sum(row["tries"] for row in verified),
            "of": len(verified),
        },
        "doubtful_findings": {
            name: {
                "findings": len(found),
                "declined": sum(row["result"] == "declined" for row in found),
                "tested": sum(row["result"] == "tested" for row in found),
            }
            for name, found in doubtful.items()
        },
        "known_cost_usd": _add_costs(rows),
        "cost_is_complete": all(row["cost_usd"] is not None for row in rows),
        "seconds": {
            "sum": round(sum(seconds), 2),
            "lowest": min(seconds, default=0),
            "highest": max(seconds, default=0),
        },
        "bugs_not_fixed": [case for case in bugs if case not in fixed],
        "fixes": list(rows),
    }


def total(runs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Add up what the rule needs, and the cost."""
    names = ("bugs_fixed", "bugs_fixed_by_suggested_code", "trust", "fixed_at_the_first_try")
    return {
        **{
            name: {key: sum(run[name][key] for run in runs) for key in ("count", "of")}
            for name in names
        },
        "fixes": sum(len(run["fixes"]) for run in runs),
        "known_cost_usd": _add_costs(runs),
        "cost_is_complete": all(run["cost_is_complete"] for run in runs),
    }


def decide(all_runs: dict[str, Any]) -> dict[str, Any]:
    """Apply the rule. 007 is built on this loop only if all three are true."""
    fixed, trust = all_runs["bugs_fixed"], all_runs["trust"]
    suggested = all_runs["bugs_fixed_by_suggested_code"]
    if fixed["of"] != BUGS:
        raise ScoreError(f"The rule needs {BUGS} bugs, and there are {fixed['of']}")
    checks = [
        {
            "measure": "Bugs with a verified fix",
            "needed": f"at least {LEAST_FIXED} of {BUGS}",
            "result": fixed,
            "passed": fixed["count"] >= LEAST_FIXED,
        },
        {
            "measure": "Compared with the suggested code of 004",
            "needed": f"more than {suggested['count']} of {BUGS}",
            "result": fixed,
            "passed": fixed["count"] > suggested["count"],
        },
        {
            "measure": "Tested fixes for planted bugs that are verified",
            "needed": f"at least {LEAST_TRUST}%",
            "result": trust,
            # Whole numbers, so that rounding can't decide. No tested fixes isn't 100%.
            "passed": trust["of"] > 0 and 100 * trust["count"] >= LEAST_TRUST * trust["of"],
        },
    ]
    return {"build_fix_command": all(check["passed"] for check in checks), "checks": checks}


def tuning_text(score: dict[str, Any]) -> str:
    """Return the score of a tuning run for the terminal."""
    rows = [
        f"Tuning run {score['run']}, prompt version {score['prompt_version']}",
        f"Bugs with a verified fix: {text_of(score['bugs_fixed'])}",
        "Bugs fixed by the suggested code of 004: "
        + text_of(score["bugs_fixed_by_suggested_code"])
        + f", with {score['suggestions_on_bugs']} suggestions",
        f"Tested, but not verified: {len(score['tested_but_not_verified'])}",
        f"Cost: {_money(score)}",
        "",
    ]
    return "\n".join(rows + [f"  {row['case']}: {_outcome(row)}" for row in score["fixes"]])


def final_text(score: dict[str, Any]) -> str:
    """Return the final score as tables."""
    runs, everything, decision = score["runs"], score["all_runs"], score["decision"]
    agent = score["agent"]

    def line(title: str, *values: str) -> str:
        return f"| {title} | {' | '.join(values)} |"

    def doubtful(run: dict[str, Any], name: str) -> str:
        found = run["doubtful_findings"][name]
        return f"{found['declined']} declined, {found['tested']} tested, of {found['findings']}"

    def average(run: dict[str, Any]) -> str:
        tries = run["tries_of_verified_fixes"]
        return f"{tries['sum'] / tries['of']:.2f}" if tries["of"] else "none"

    def seconds(run: dict[str, Any]) -> str:
        each = run["seconds"]
        return f"{each['sum'] / len(run['fixes']):.1f} ({each['lowest']} to {each['highest']})"

    def all_three(name: str) -> list[str]:
        return [*(text_of(run[name]) for run in runs), text_of(everything[name])]

    verdict = "build" if decision["build_fix_command"] else "the user decides about"
    rows = [
        "# Results of 005-fix-loop",
        "",
        "Made by `scripts/fix/score.py` from saved files and the hidden tests. Don't edit it.",
        "",
        f"The reported run is run 1, `{runs[0]['file']}`. Agent commit `{agent['git_commit'][:7]}`, "
        f"{agent['settings']['model']['name']}, prompt version {agent['prompt_version']}, "
        f"cases {agent['case_set_version']}.",
        "",
        f"**The rule says: {verdict} `/fix` (007).**",
        "",
        "| Measure, all 3 runs | Needed | Result | |",
        "| --- | --- | --- | --- |",
        *(
            line(
                check["measure"],
                check["needed"],
                text_of(check["result"]),
                "passed" if check["passed"] else "**not passed**",
            )
            for check in decision["checks"]
        ),
        "",
        "## Each run",
        "",
        "| Metric | Run 1 | Run 2 | Run 3 | All runs |",
        "| --- | --- | --- | --- | --- |",
        line("Bugs with a verified fix", *all_three("bugs_fixed")),
        line("Bugs fixed by the suggested code of 004", *all_three("bugs_fixed_by_suggested_code")),
        line(
            "Findings on bugs with suggested code in 004",
            *(str(run["suggestions_on_bugs"]) for run in runs),
            "",
        ),
        line("Tested fixes for planted bugs that are verified", *all_three("trust")),
        line("Bugs fixed at the first try", *all_three("fixed_at_the_first_try")),
        line("Average tries of a verified fix", *map(average, runs), ""),
        *(
            line(f"Findings: {name}", *(str(run["results"][name]) for run in runs), "")
            for name in ("tested", "not fixed", "declined", "failed")
        ),
        line("Findings graded wrong", *(doubtful(run, "graded_wrong") for run in runs), ""),
        line(
            "Findings graded other real problem",
            *(doubtful(run, "graded_other_real") for run in runs),
            "",
        ),
        line("Findings on clean cases", *(doubtful(run, "on_clean_cases") for run in runs), ""),
        line("Cost", *map(_money, runs), _money(everything)),
        line("Seconds for a fix, with the tests", *map(seconds, runs), ""),
        "",
        "## Each finding",
        "",
        "| Run | Case | Grade in 004 | Fix | Suggested code of 004 |",
        "| --- | --- | --- | --- | --- |",
        *(
            line(str(number), row["case"], row["grade"] or "", _outcome(row), _suggested(row))
            for number, run in enumerate(runs, 1)
            for row in run["fixes"]
        ),
        "",
        "## Bugs without a verified fix",
        "",
        *(
            f"- Run {number}: {', '.join(run['bugs_not_fixed']) or 'none'}"
            for number, run in enumerate(runs, 1)
        ),
    ]
    return "\n".join(rows) + "\n"


def _outcome(row: dict[str, Any]) -> str:
    tries = f"{row['tries']} {'try' if row['tries'] == 1 else 'tries'}"
    if row["result"] != "tested":
        return f"{row['result']}, {tries}"
    if row["verified"] is None:
        return f"tested, no hidden test, {tries}"
    return f"{'verified' if row['verified'] else '**tested, but not verified**'}, {tries}"


def _suggested(row: dict[str, Any]) -> str:
    return {True: "verified", False: "not verified", None: ""}[row["suggestion_verified"]]


def _money(part: dict[str, Any]) -> str:
    return ("" if part["cost_is_complete"] else "at least ") + f"${part['known_cost_usd']:.4f}"


def _add_costs(rows: Sequence[dict[str, Any]]) -> float:
    return float(sum((Decimal(str(row["known_cost_usd"])) for row in rows), Decimal(0)))


def _counts(count: int, of: int) -> Counts:
    return {"count": count, "of": of}


if __name__ == "__main__":
    sys.exit(main())
