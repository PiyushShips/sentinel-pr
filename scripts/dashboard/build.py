"""Make the data of the website from the saved results. Free, and the same every time.

    uv run python -m scripts.dashboard.build

It works out every number, list and label, so that the website only has to show them. It stops if
a file is missing, broken or unknown, or if a saved summary doesn't follow from its runs. Nothing
is written until everything is complete and has been searched for private text.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.compare import compare
from scripts.eval.findings import Run, load_runs
from scripts.eval.grade import OTHER, PLANTED, WRONG, Place, current, read_grades
from scripts.eval.run import RUNS, EvalError, read_runs
from scripts.eval.summary import text_of
from scripts.fix.run import results_of
from scripts.fix.score import ScoreError, decide, score_run, total
from sentinelpr.cases import CASES, ROOT, CaseError, load_case
from sentinelpr.diff import DiffError, read_diff

RESULTS = ROOT / "eval" / "results"
DATA = ROOT / "frontend" / "public" / "data"
FINAL = CASES / "final"
# The folders of the results, by the short name that is used in addresses.
VERSIONS = {"003": "003-baseline", "004": "004-agent-tools"}
FIXES = "005-fix-loop"
ON_GITHUB = ("002-github-review", "004-agent-tools/github")
GITHUB_REVIEWS = 8
OTHER_FILES = {
    "003-baseline": {"grades.json", "summary.json"},
    "004-agent-tools": {"grades.json", "summary.json", "comparison.json"},
    FIXES: {"score.json"},
    **{folder: set() for folder in ON_GITHUB},
}
# From section 2.5 of projectstackandspecs.md. These are targets, not results.
TARGETS = {
    "bugs_caught": "11 of 15",
    "precision": "70%",
    "false_alarms": "at most 1 of 5",
    "bugs_fixed": "8 of 15",
}

_PROJECT = re.compile(r"/(?:Users|home)/(?:[^/\s\"'<>]+/)+?(?:SentinelPR|sentinel-pr)(?![\w-])")
_HOME = re.compile(r"(?:/Users/|/home/|\\Users\\)[^/\\\s\"'<>]+")
# Temporary folders belong to one user of a Mac, and pytest writes the user's name in them.
_TEMPORARY = re.compile(r"(?:/private)?/var/folders/[^\s\"'<>]+|pytest-of-[^/\s\"'<>]+")
_KEY = re.compile(r"\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,})")

# The project comes first, because it is inside the folder of a user.
_PRIVATE = {_PROJECT: "<project>", _HOME: "<home>", _TEMPORARY: "<temporary>"}

Data = dict[str, Any]


class DataError(Exception):
    """The data of the website can't be made."""


def main(argv: Sequence[str] | None = None, results: Path = RESULTS, data: Path = DATA) -> int:
    parser = argparse.ArgumentParser(description="Make the data of the website.")
    parser.add_argument("--commit", help="the commit to name on the website")
    commit = parser.parse_args(argv).commit or _commit()
    try:
        files = to_files(make(results, commit))
    except (
        *(DataError, EvalError, ScoreError, CaseError, DiffError, OSError),
        # A saved file without a field, or with something else in it.
        *(ValueError, KeyError, TypeError, AttributeError),
    ) as error:
        print(f"No data. {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    # The folder holds only what this script made.
    shutil.rmtree(data, ignore_errors=True)
    for name, text in files.items():
        path = data / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    size = sum(len(text.encode()) for text in files.values())
    print(f"{len(files)} files, {size / 1000:.0f} KB. Saved in {data}")
    return 0


def to_files(made: Mapping[str, Data]) -> dict[str, str]:
    """Return the text of each file, without private text."""
    files = {
        name: json.dumps(public(data), ensure_ascii=False, separators=(",", ":"))
        for name, data in made.items()
    }
    for name, text in files.items():
        if found := private_text(text):
            raise DataError(f"{name} has private text, such as {found[:12]!r}")
    return files


def public(value: Any) -> Any:
    """Return a copy without the folders of a user, and with a text for every rate."""
    if isinstance(value, str):
        for pattern, name in _PRIVATE.items():
            value = pattern.sub(name, value)
        return value
    if isinstance(value, Mapping):
        made = {key: public(item) for key, item in value.items()}
        return made | {"text": text_of(made)} if {"count", "of"} <= set(made) else made
    if isinstance(value, list | tuple):
        return [public(item) for item in value]
    return value


def private_text(text: str) -> str | None:
    """Return the first user folder or key in a text."""
    # JSON writes a backslash twice.
    text = text.replace("\\\\", "\\")
    found = (pattern.search(text) for pattern in (_HOME, _TEMPORARY, _KEY))
    return next((match[0] for match in found if match), None)


def make(results: Path, commit: str) -> dict[str, Data]:
    """Return the content of every file of the website's data, by its name."""
    check_files(results)
    places = {version: Place(results / folder) for version, folder in VERSIONS.items()}
    comparison = compare(places["003"], places["004"])
    _same(comparison, results / VERSIONS["004"] / "comparison.json")
    runs = {
        version: load_runs(place.results, place.case_ids, RUNS)[0]
        for version, place in places.items()
    }
    grades = {
        version: current(read_grades(place.grades)) for version, place in places.items()
    }
    score = _read(results / FIXES / "score.json")
    fixes = join_fixes(results / FIXES, runs["004"], score)
    cases = {folder.name: _case(folder) for folder in sorted(FINAL.iterdir()) if folder.is_dir()}

    reviews = [
        _review(version, number, run, case, grades[version], _proofs(places[version]), fixes)
        for version, found in runs.items()
        for number, run in enumerate(found, 1)
        for case in cases
    ]
    on_github = _github_reviews(results)
    details = {f"reviews/{review['id']}.json": review for review in [*reviews, *on_github]}
    for review in reviews:
        review["pull_request"] = cases[review["case"]]
    details |= {f"fixes/{fix['id']}.json": fix for fix in fixes}
    site = {
        "commit": commit,
        "targets": TARGETS,
        "versions": {
            "003": comparison["before"],
            "004": comparison["after"],
            "005": _fix_summary(score),
        },
        "runs": {
            version: [_run_summary(run) for run in _read(place.results / "summary.json")["runs"]]
            for version, place in places.items()
        },
        "decisions": {"004": comparison["decision"], "005": score["decision"]},
        "cases": [_case_row(case, reviews, fixes) for case in cases.values()],
        "failures": find_failures(reviews, fixes, cases),
        "example": _example(reviews, fixes),
        "reviews": [_listed(review) for review in [*reviews, *on_github]],
        "fixes": [_listed_fix(fix) for fix in fixes],
    }
    return {"site.json": site, **details}


def check_files(results: Path) -> None:
    """Stop at a result that is missing, or that this script doesn't know."""
    for folder, known in OTHER_FILES.items():
        names = {path.name for path in (results / folder).glob("*.json")}
        runs = {name for name in names if re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{6}\.json", name)}
        if missing := known - names:
            raise DataError(f"{folder} has no {', '.join(sorted(missing))}")
        if unknown := names - runs - known:
            raise DataError(f"{folder} has an unknown file: {', '.join(sorted(unknown))}")


def join_fixes(folder: Path, reviewed: Sequence[Run], score: Data) -> list[Data]:
    """Return every final fix with its score, and check that the score follows from the runs."""
    files = read_runs(folder)
    first = {data["findings_from"]: name for name, data in files.items() if not data["finishes"]}
    if list(first) != [run.name for run in reviewed]:
        raise DataError("The fixes don't belong to the 3 runs of 004")
    if [run["file"] for run in score["runs"]] != list(first.values()):
        raise DataError("score.json belongs to other runs")
    cases = sorted(path.name for path in FINAL.iterdir() if path.is_dir())
    fixes = []
    for number, (run, name, scored) in enumerate(
        zip(reviewed, first.values(), score["runs"], strict=True), 1
    ):
        saved = {entry["finding_id"]: entry for entry in results_of(files, name)}
        findings = {item.id: item for found in run.items.values() for item in found}
        rows = {row["finding_id"]: row for row in scored["fixes"]}
        if not set(saved) == set(findings) == set(rows):
            raise DataError(f"{name} doesn't have one fix and one score for each finding")
        made = score_run(scored["fixes"], cases)
        if made != {key: scored[key] for key in made}:
            raise DataError(f"The score of {name} doesn't follow from its rows")
        for item in findings.values():
            row, entry = rows[item.id], saved[item.id]
            if (row["case"], row["result"], row["tries"], row["cost_usd"]) != (
                *(item.case, entry["result"], len(entry["attempts"]), entry["cost_usd"]),
            ):
                raise DataError(f"The score of {item.id} doesn't belong to its fix")
            part = next(data for data in files.values() if entry in data["fixes"])
            fixes.append(_fix(number, name, part, entry, row))
    if total(score["runs"]) != score["all_runs"] or decide(score["all_runs"]) != score["decision"]:
        raise DataError("The decision in score.json doesn't follow from its runs")
    return fixes


def find_failures(
    reviews: Sequence[Data], fixes: Sequence[Data], cases: Mapping[str, Data]
) -> dict[str, list[Data]]:
    """Return everything that went wrong, with the address of its details."""

    def row(item: Data, **more: Any) -> Data:
        kind = "fixes" if "attempts" in item else "reviews"
        keys = ("version", "run", "case")
        return {
            **{key: item[key] for key in keys},
            "title": cases[item["case"]]["title"],
            "address": f"{kind}/{item['id']}",
            **more,
        }

    runs = sorted({fix["run"] for fix in fixes})
    fixed = {(fix["run"], fix["case"]) for fix in fixes if fix["verified"]}
    last = max(review["version"] for review in reviews)
    return {
        "failed_reviews": [
            row(review, reason=review["error"])
            for review in reviews
            if review["status"] != "finished"
        ],
        "missed_bugs": [row(review) for review in reviews if review["outcome"] == "missed"],
        "wrong_findings": [
            row(review, finding=finding["title"], clean=review["kind"] == "clean")
            for review in reviews
            for finding in review["findings"]
            if finding["grade"] == WRONG
        ],
        "false_alarms": [row(review) for review in reviews if review["outcome"] == "false alarm"],
        "bugs_not_fixed": [
            {
                **{"version": "005", "run": run, "case": case, "title": cases[case]["title"]},
                # A bug without any finding has no fix, so its review is the place to look.
                "address": next(
                    (
                        f"fixes/{fix['id']}"
                        for fix in fixes
                        if (fix["run"], fix["case"]) == (run, case)
                    ),
                    f"reviews/{last}-{run}-{case}",
                ),
            }
            for run in runs
            for case in cases
            if cases[case]["kind"] == "bug" and (run, case) not in fixed
        ],
        "tested_not_verified": [
            row(fix, finding=fix["finding"]["title"]) for fix in fixes if fix["verified"] is False
        ],
        "wrong_findings_fixed": [
            row(fix, finding=fix["finding"]["title"])
            for fix in fixes
            if fix["grade"] == WRONG and fix["result"] == "tested"
        ],
    }


def _review(
    version: str,
    number: int,
    run: Run,
    case: str,
    grades: Mapping[str, Data],
    proofs: Mapping[str, Data],
    fixes: Sequence[Data],
) -> Data:
    entry, answer = run.reviews[case], load_answer(ANSWERS / case)
    part = next(part for part in run.parts if entry in part["reviews"])
    fix_of = {fix["finding_id"]: fix["id"] for fix in fixes} if version == "004" else {}
    findings = [
        {
            **item.finding,
            "grade": grades[item.id]["grade"],
            # For "other real problem", a small test showed that the claim is true.
            "shown_by": proofs[item.id]["tries"] if item.id in proofs else None,
            "fix": fix_of.get(item.id),
        }
        for item in run.items[case]
    ]
    return {
        "id": f"{version}-{number}-{case}",
        **{"version": version, "run": number, "reported": number == 1},
        **{"case": case, "kind": answer["kind"], "file": run.name},
        "outcome": outcome(entry["status"], answer["kind"], [item["grade"] for item in findings]),
        **_common(entry, part),
        "findings": findings,
    }


def outcome(status: str, kind: str, grades: Sequence[str]) -> str:
    """Say in a few words what a review was worth. A failed review is never a clean one."""
    if status != "finished":
        return "failed"
    if kind == "bug":
        return "caught" if PLANTED in grades else "missed"
    if WRONG in grades:
        return "false alarm"
    return "other real problem" if OTHER in grades else "nothing found"


def _github_reviews(results: Path) -> list[Data]:
    reviews = []
    for folder in ON_GITHUB:
        for name, data in _read_all(results / folder).items():
            (entry,) = data["reviews"]
            pull = data["pull_request"]
            number = len(reviews) + 1
            reviews.append(
                {
                    "id": f"github-{number}",
                    **{"version": "github", "run": number, "reported": False},
                    **{"case": None, "kind": None, "file": name},
                    "outcome": "failed" if entry["status"] != "finished" else "not graded",
                    **_common(entry, data),
                    "findings": [
                        finding | {"grade": None, "shown_by": None, "fix": None}
                        for finding in entry.get("findings", [])
                    ],
                    "pull_request": {
                        "repository": pull["repository"],
                        "number": int(pull["number"]),
                        "commit": pull["commit"],
                    },
                }
            )
    if len(reviews) != GITHUB_REVIEWS:
        raise DataError(f"There are {len(reviews)} reviews on GitHub, not {GITHUB_REVIEWS}")
    return reviews


def _common(entry: Data, part: Data) -> Data:
    """Return what every review and fix has: where it comes from, and its steps."""
    return {
        "date": part["date"],
        "git_commit": part["git_commit"],
        "prompt_version": part["prompt_version"],
        "model": part["settings"]["model"]["name"],
        "tools": part.get("tools", False),
        "status": entry.get("status"),
        "error": entry.get("error"),
        "dropped": entry.get("dropped", []),
        "reading_limit": entry.get("reading_limit"),
        "cost_usd": entry["cost_usd"],
        "known_cost_usd": entry["known_cost_usd"],
        "seconds": entry.get("all_seconds", entry["seconds"]),
        "steps": [step | {"calls": step.get("calls", [])} for step in entry["tries"]],
    }


def _fix(number: int, file: str, part: Data, entry: Data, row: Data) -> Data:
    case, common = entry["case"], _common(entry, part)
    # A step without a tool call handed in an answer, and each answer was one try.
    answers = [step for step in common["steps"] if step["problem"] is None and not step["calls"]]
    declined = entry["result"] == "declined"
    if len(answers) != len(entry["attempts"]) + declined and entry["result"] != "failed":
        raise DataError(f"The steps of the fix {entry['finding_id']} don't match its tries")
    for position, step in enumerate(answers[: len(entry["attempts"])], 1):
        step["attempt"] = position
    return {
        "id": f"{number}-{case}-{entry['finding_id']}",
        **{"version": "005", "run": number, "reported": number == 1},
        **{"case": case, "file": file, "review": f"004-{number}-{case}"},
        "finding_id": entry["finding_id"],
        "finding": entry["finding"],
        "grade": row["grade"],
        "result": entry["result"],
        "reason": entry["reason"],
        "verified": row["verified"],
        "hidden_test_problem": row["problem"],
        "label": fix_label(entry["result"], row["verified"]),
        "suggestion_verified": row["suggestion_verified"],
        "suggestion_problem": row["suggestion_problem"],
        **common,
        "attempts": [
            {
                **{key: attempt[key] for key in ("explanation", "test", "changed_lines")},
                **{key: attempt[key] for key in ("failed", "problem", "output")},
                "diff": _blocks(attempt["diff"]),
                # A patch that was refused has no diff, so its replacements are shown.
                "edits": [] if attempt["diff"] else attempt["edits"],
            }
            for attempt in entry["attempts"]
        ],
    }


def fix_label(result: str, verified: bool | None) -> str:
    """Return the words for a result. "Tested" and "verified" are never mixed up."""
    if result != "tested":
        return result
    return {True: "verified", False: "tested, but not verified", None: "tested, no hidden test"}[
        verified
    ]


def _case(folder: Path) -> Data:
    """Return a pull request and its known answer."""
    case, answer = load_case(folder), load_answer(ANSWERS / folder.name)
    planted = None
    if answer["kind"] == "bug":
        keys = ("type", "file", "lines", "function", "explanation")
        planted = {key: answer[key] for key in keys}
        planted["fix"] = _blocks((ANSWERS / case.id / "fix.patch").read_text(encoding="utf-8"))
    return {
        **{"id": case.id, "title": case.title, "description": case.description},
        **{"kind": answer["kind"], "level": answer.get("level")},
        "needs_file": answer.get("needs_file"),
        "planted": planted,
        "diff": _blocks(case.patch.read_text(encoding="utf-8")),
    }


def _case_row(case: Data, reviews: Sequence[Data], fixes: Sequence[Data]) -> Data:
    """Return one case with what happened to it in every run."""
    return {
        **{key: case[key] for key in ("id", "title", "kind", "level")},
        "needs_file": bool(case["needs_file"]),
        "reviews": {
            version: [
                {"outcome": review["outcome"], "address": f"reviews/{review['id']}"}
                for review in reviews
                if (review["version"], review["case"]) == (version, case["id"])
            ]
            for version in VERSIONS
        },
        "fixes": [
            [
                {"label": fix["label"], "address": f"fixes/{fix['id']}"}
                for fix in fixes
                if (fix["run"], fix["case"]) == (run, case["id"])
            ]
            for run in range(1, RUNS + 1)
        ],
    }


def _example(reviews: Sequence[Data], fixes: Sequence[Data]) -> Data:
    """Choose the example by a fixed rule, so that nobody can pick the nicest one.

    It is the first bug of the reported runs that was found, and fixed at the first try.
    """
    for fix in fixes:
        if fix["reported"] and fix["verified"] and len(fix["attempts"]) == 1:
            review = next(item for item in reviews if item["id"] == fix["review"])
            if review["outcome"] == "caught":
                return {
                    "rule": "The first bug of the reported runs, by its ID, that was found, "
                    "and fixed at the first try.",
                    "case": fix["case"],
                    "title": review["pull_request"]["title"],
                    "finding": fix["finding"],
                    "explanation": fix["attempts"][0]["explanation"],
                    "diff": fix["attempts"][0]["diff"],
                    "review": f"reviews/{review['id']}",
                    "fix": f"fixes/{fix['id']}",
                }
    raise DataError("No bug was found and fixed at the first try, so there is no example")


def _run_summary(run: Data) -> Data:
    return {key: value for key, value in run.items() if key != "cases"}


def _fix_summary(score: Data) -> Data:
    """Return the numbers of the 3 final runs of 005, and of all together."""
    runs = [{key: value for key, value in run.items() if key != "fixes"} for run in score["runs"]]
    rows = [row for run in score["runs"] for row in run["fixes"]]
    seconds = [row["seconds"] for row in rows]
    fixed_bugs, fixed_by_luck = set(), set()
    for number, run in enumerate(score["runs"]):
        verified = [row for row in run["fixes"] if row["verified"]]
        on_target = {row["case"] for row in verified if row["grade"] == PLANTED}
        fixed_bugs |= {(number, row["case"]) for row in verified}
        fixed_by_luck |= {(number, row["case"]) for row in verified if row["case"] not in on_target}
    rate: Callable[[Data], int] = lambda value: value["count"]
    fixed = [run["bugs_fixed"] for run in runs]
    return {
        "name": FIXES,
        "agent": {key: score["agent"][key] for key in ("git_commit", "prompt_version")},
        "reported_run": runs[0],
        "range": {
            "bugs_fixed": {"lowest": min(fixed, key=rate), "highest": max(fixed, key=rate)}
        },
        "runs": runs,
        "all_runs": score["all_runs"],
        # The finding was about another problem, and the planted bug was fixed along the way.
        "fixed_by_luck": {"count": len(fixed_by_luck), "of": len(fixed_bugs)},
        "declined": {
            "count": sum(row["result"] == "declined" for row in rows),
            "of": len(rows),
        },
        "wrong_findings_tested": {
            "count": sum(row["grade"] == WRONG and row["result"] == "tested" for row in rows),
            "of": sum(row["grade"] == WRONG for row in rows),
        },
        "per_fix": {
            "fixes": len(rows),
            "cost_is_complete": score["all_runs"]["cost_is_complete"],
            "average_cost_usd": round(score["all_runs"]["known_cost_usd"] / len(rows), 6),
            "seconds": {
                "average": round(sum(seconds) / len(seconds), 2),
                "lowest": min(seconds),
                "highest": max(seconds),
            },
        },
    }


def _listed(review: Data) -> Data:
    keys = ("id", "version", "run", "reported", "case", "kind", "outcome", "cost_usd", "seconds")
    pull = review["pull_request"]
    return {
        **{key: review[key] for key in keys},
        "title": pull.get("title"),
        "number": pull.get("number"),
        "findings": len(review["findings"]),
    }


def _listed_fix(fix: Data) -> Data:
    keys = ("id", "run", "reported", "case", "label", "cost_usd", "seconds")
    return {key: fix[key] for key in keys} | {
        "title": fix["finding"]["title"],
        "tries": len(fix["attempts"]),
    }


def _blocks(diff: str) -> list[Data]:
    return [asdict(block) for block in read_diff(diff).blocks] if diff else []


def _proofs(place: Place) -> dict[str, Data]:
    return _read(place.results / "proofs" / "proofs.json")


def _same(made: Data, path: Path) -> None:
    if made != _read(path):
        raise DataError(f"{path.name} doesn't follow from the saved runs")


def _read(path: Path) -> Data:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise DataError(f"{path.name} can't be read: {error}") from error


def _read_all(folder: Path) -> dict[str, Data]:
    return {path.name: _read(path) for path in sorted(folder.glob("*.json"))}


def _commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


if __name__ == "__main__":
    sys.exit(main())
