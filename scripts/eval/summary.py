"""Work out the score from the saved runs and grades. Free, and the same every time.

    uv run python -m scripts.eval.summary
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import Any

from scripts.cases.check import ANSWERS, LEVELS, load_answer
from scripts.eval.findings import Item, Run, in_order, load_runs, second_look
from scripts.eval.grade import OTHER, PLANTED, WRONG, Place, current, read_grades
from scripts.eval.proofs import load_proof
from scripts.eval.run import SAME, EvalError, add_name
from sentinelpr.cases import CaseError, load_case

Counts = dict[str, int]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Work out the score from saved files.")
    add_name(parser)
    place = Place(parser.parse_args(argv).name)
    try:
        summary = summarize(place)
    except (EvalError, CaseError) as error:
        print(f"No summary. {error}", file=sys.stderr)
        return 1
    text = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (place.results / "summary.json").write_text(text, encoding="utf-8")
    (place.results / "summary.md").write_text(to_markdown(summary, place.results.name), encoding="utf-8")
    print(f"Saved in {place.results}")
    return 0


def summarize(place: Place) -> dict[str, Any]:
    """Return all metrics, or raise EvalError if anything is missing."""
    runs, unused = load_runs(place.results, place.case_ids, place.runs)
    items = in_order(runs)
    grades = _complete_grades(place, items)
    answers = {case: load_answer(ANSWERS / case) for case in place.case_ids}
    scores = [score(run, grades, answers) for run in runs]
    bugs = [case for case, answer in answers.items() if answer["kind"] == "bug"]
    times_caught = {
        case: sum(row["caught"] for each in scores for row in each["cases"] if row["case"] == case)
        for case in bugs
    }
    return {
        "reported_run": runs[0].name,
        "agent": {key: runs[0].parts[0][key] for key in SAME},
        "runs": scores,
        "range": {
            name: _range([each[name] for each in scores])
            for name in ("bugs_caught", "precision", "false_alarms")
        },
        "bugs_by_times_caught": {
            str(times): [case for case in bugs if times_caught[case] == times]
            for times in range(len(runs), -1, -1)
        },
        "second_look": _second_look(place, items, grades),
        "unused_files": {name: "It finishes a run that doesn't exist" for name in unused},
    }


def score(
    run: Run, grades: dict[str, dict[str, Any]], answers: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Return the metrics of one run."""
    rows = [_row(run, case, answer, grades) for case, answer in answers.items()]
    bugs = [row for row in rows if row["kind"] == "bug"]
    clean = [row for row in rows if row["kind"] == "clean"]
    given = [grades[item.id]["grade"] for found in run.items.values() for item in found]
    entries = [entry for part in run.parts for entry in part["reviews"]]
    costs = [entry["cost_usd"] for entry in entries]
    known = sum((Decimal(str(entry["known_cost_usd"])) for entry in entries), Decimal(0))
    seconds = [entry["seconds"] for entry in run.reviews.values()]
    return {
        "file": run.name,
        "bugs_caught": _caught(bugs),
        "precision": {"count": len(given) - given.count(WRONG), "of": len(given)},
        "false_alarms": {"count": sum(row["wrong"] > 0 for row in clean), "of": len(clean)},
        "findings": {name: given.count(name) for name in (PLANTED, OTHER, WRONG)},
        "failed_reviews": {
            "count": sum(row["failed"] for row in rows),
            "of": len(rows),
            "on_clean_cases": sum(row["failed"] for row in clean),
        },
        "by_level": {
            level: _caught([row for row in bugs if row["level"] == level]) for level in LEVELS
        },
        "needs_another_file": {
            "yes": _caught([row for row in bugs if row["needs_file"]]),
            "no": _caught([row for row in bugs if not row["needs_file"]]),
        },
        "cost_usd": None if None in costs else float(known),
        "known_cost_usd": float(known),
        "seconds_per_review": {
            "average": round(sum(seconds) / len(seconds), 2),
            "lowest": min(seconds),
            "highest": max(seconds),
        },
        "cases": rows,
    }


def _row(
    run: Run, case: str, answer: dict[str, Any], grades: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    given = [grades[item.id]["grade"] for item in run.items[case]]
    return {
        "case": case,
        "kind": answer["kind"],
        "level": answer.get("level"),
        "needs_file": bool(answer.get("needs_file")),
        "failed": run.reviews[case]["status"] == "failed",
        "caught": PLANTED in given,
        "other_real": given.count(OTHER),
        "wrong": given.count(WRONG),
    }


def _caught(rows: Sequence[dict[str, Any]]) -> Counts:
    return {"count": sum(row["caught"] for row in rows), "of": len(rows)}


def _complete_grades(place: Place, items: Sequence[Item]) -> dict[str, dict[str, Any]]:
    grades = current(read_grades(place.grades))
    ids = {item.id for item in items}
    if missing := ids - set(grades):
        raise EvalError(f"{len(missing)} findings have no grade yet")
    if unknown := set(grades) - ids:
        raise EvalError(f"Grades without a finding: {', '.join(sorted(unknown))}")
    for item in items:
        if grades[item.id]["grade"] != OTHER:
            continue
        case = load_case(place.cases / item.case)
        proof = load_proof(place.results / "proofs", item.id, case)
        if proof is None or not proof.happened:
            raise EvalError(f"{item.id} is graded as a real problem, but no test shows it")
    return grades


def _second_look(
    place: Place, items: Sequence[Item], grades: dict[str, dict[str, Any]]
) -> Counts:
    """Count the equal grades. It is compared with the grade that counts now."""
    again = current(read_grades(place.grades), second=True)
    chosen = second_look(items)
    if any(item.id not in again for item in chosen):
        raise EvalError("The second look isn't finished")
    same = sum(again[item.id]["grade"] == grades[item.id]["grade"] for item in chosen)
    return {"count": same, "of": len(chosen)}


def _range(values: Sequence[Counts]) -> dict[str, Counts | None]:
    """Return the lowest and highest value. A rate of nothing can't be compared."""
    real = [value for value in values if value["of"]]
    key: Callable[[Counts], float] = lambda value: value["count"] / value["of"]
    return {
        "lowest": min(real, key=key) if real else None,
        "highest": max(real, key=key) if real else None,
    }


def text_of(value: Counts | None) -> str:
    """Show a rate with its count, such as ``9 of 12 (75%)``."""
    if not value or not value["of"]:
        return "none"
    return f"{value['count']} of {value['of']} ({100 * value['count'] / value['of']:.0f}%)"


def to_markdown(summary: dict[str, Any], name: str = "a test") -> str:
    """Return the same numbers as tables."""
    runs = summary["runs"]
    numbers = range(1, len(runs) + 1)
    agent = summary["agent"]

    def table(head: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
        return [
            "| " + " | ".join(row) + " |" for row in (head, ["---"] * len(head), *rows)
        ]

    def line(name: str, value: Callable[[dict[str, Any]], str]) -> list[str]:
        return [name, *(value(run) for run in runs)]

    def cost(run: dict[str, Any]) -> str:
        if run["cost_usd"] is None:
            return f"unknown, at least ${run['known_cost_usd']:.4f}"
        return f"${run['cost_usd']:.4f}"

    metrics = [
        line("Bugs caught", lambda run: text_of(run["bugs_caught"])),
        line("Precision", lambda run: text_of(run["precision"])),
        line("Clean cases with a false alarm", lambda run: text_of(run["false_alarms"])),
        *(
            line(f"Findings: {name}", lambda run, name=name: str(run["findings"][name]))
            for name in (PLANTED, OTHER, WRONG)
        ),
        line("Failed reviews", lambda run: text_of(run["failed_reviews"])),
        *(
            line(f"Caught, {level}", lambda run, level=level: text_of(run["by_level"][level]))
            for level in LEVELS
        ),
        line("Caught, needs another file", lambda run: text_of(run["needs_another_file"]["yes"])),
        line("Caught, needs no other file", lambda run: text_of(run["needs_another_file"]["no"])),
        line("Cost", cost),
        line("Average seconds per review", lambda run: str(run["seconds_per_review"]["average"])),
    ]
    cases = [
        [
            row["case"],
            "clean" if row["kind"] == "clean" else row["level"],
            *(_outcome(run["cases"][position]) for run in runs),
        ]
        for position, row in enumerate(runs[0]["cases"])
    ]
    rows = [
        f"# Results of {name}",
        "",
        "Made by `scripts/eval/summary.py` from the files in this folder. Don't edit it.",
        "",
        f"The reported run is run 1, `{summary['reported_run']}`. Agent commit "
        f"`{agent['git_commit'][:7]}`, {agent['settings']['model']['name']}, prompt version "
        f"{agent['prompt_version']}, cases {agent['case_set_version']}.",
        "",
        *table(["Metric", *(f"Run {number}" for number in numbers)], metrics),
        "",
        f"Equal grades in the second look: {text_of(summary['second_look'])}.",
        "",
        "## Each case",
        "",
        *table(["Case", "Level", *(f"Run {number}" for number in numbers)], cases),
        "",
        "The result files say `uncommitted_changes: true` from the second run on, because the "
        "first result file was new then. The command checks before the runs that the agent, the "
        "cases and the scoring have no changes.",
    ]
    rows += [f"\nNot used: `{name}`. {why}." for name, why in summary["unused_files"].items()]
    return "\n".join(rows) + "\n"


def _outcome(row: dict[str, Any]) -> str:
    if row["failed"]:
        return "review failed"
    parts = []
    if row["kind"] == "bug":
        parts.append("caught" if row["caught"] else "**missed**")
    if row["other_real"]:
        parts.append(f"{row['other_real']} other real")
    if row["wrong"]:
        parts.append(f"**{row['wrong']} wrong**")
    return ", ".join(parts) or "no findings"


if __name__ == "__main__":
    sys.exit(main())
