"""Compare a version of the agent with the baseline, and say whether its tools stay (004 R14, R15).

    uv run python -m scripts.eval.compare --name 004-agent-tools

It uses only saved files, so it is free, and gives the same result every time. Make the summary
of both versions first.
"""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from typing import Any

from scripts.cases.check import LEVELS
from scripts.eval.findings import Run, load_runs
from scripts.eval.grade import Place
from scripts.eval.run import RESULTS, EvalError, add_name
from scripts.eval.summary import Counts, summarize, text_of
from sentinelpr.cases import CaseError

# The rule of 004 R15, for all 3 runs together. It was fixed before the final runs.
RUNS = 3
BUGS, CLEAN = 45, 15
LEAST_CAUGHT = 36
MOST_FALSE_ALARMS = 6
LEAST_PRECISION = 70
METRICS = {
    "bugs_caught": "Bugs caught",
    "precision": "Precision",
    "false_alarms": "Clean cases with a false alarm",
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare a version with the baseline.")
    add_name(parser)
    place = Place(parser.parse_args(argv).name)
    try:
        result = compare(Place(RESULTS), place)
    except (EvalError, CaseError) as error:
        print(f"No comparison. {error}", file=sys.stderr)
        return 1
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    (place.results / "comparison.json").write_text(text, encoding="utf-8")
    (place.results / "comparison.md").write_text(to_markdown(result), encoding="utf-8")
    print(f"Saved in {place.results}")
    return 0


def compare(before: Place, after: Place) -> dict[str, Any]:
    """Return both versions side by side and the decision, or raise EvalError."""
    if before.results == after.results:
        raise EvalError("Use --name to say which version is compared with the baseline")
    old, new = _version(before), _version(after)
    for key in ("model", "case_set_version", "limits"):
        if old["agent"][key] != new["agent"][key]:
            raise EvalError(f"The two versions have another {key}, so more than the tools changed")
    if old["agent"]["tools"] or not new["agent"]["tools"]:
        raise EvalError("Only the second version may have tools")
    rows = zip(old.pop("cases"), new.pop("cases"), strict=True)
    return {
        "before": old,
        "after": new,
        "cases": [
            {key: first[key] for key in ("case", "kind", "level", "needs_file")}
            | {
                "before": {key: first[key] for key in ("caught", "other_real", "wrong", "failed")},
                "after": {key: second[key] for key in ("caught", "other_real", "wrong", "failed")},
            }
            for first, second in rows
        ],
        "decision": decide(new["all_runs"]),
    }


def decide(all_runs: dict[str, Any]) -> dict[str, Any]:
    """Apply the rule. The tools stay only if all three are true."""
    caught, alarms = all_runs["bugs_caught"], all_runs["false_alarms"]
    precision = all_runs["precision"]
    if (caught["of"], alarms["of"]) != (BUGS, CLEAN):
        raise EvalError(f"The rule needs {RUNS} runs over {BUGS // RUNS} bugs and 5 clean cases")
    checks = [
        {
            "measure": "bugs_caught",
            "needed": f"at least {LEAST_CAUGHT} of {BUGS}",
            "result": caught,
            "passed": caught["count"] >= LEAST_CAUGHT,
        },
        {
            "measure": "false_alarms",
            "needed": f"at most {MOST_FALSE_ALARMS} of {CLEAN}",
            "result": alarms,
            "passed": alarms["count"] <= MOST_FALSE_ALARMS,
        },
        {
            "measure": "precision",
            "needed": f"at least {LEAST_PRECISION}%",
            "result": precision,
            # Whole numbers, so that exactly 70% can't be lost by rounding. No findings isn't 100%.
            "passed": precision["of"] > 0
            and 100 * precision["count"] >= LEAST_PRECISION * precision["of"],
        },
    ]
    return {"keep_tools": all(check["passed"] for check in checks), "checks": checks}


def _version(place: Place) -> dict[str, Any]:
    """Return everything that is compared, for one version."""
    summary = summarize(place)
    try:
        saved = json.loads((place.results / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    if saved != summary:
        raise EvalError(f"Make the summary of {place.results.name} again first")
    runs, _ = load_runs(place.results, place.case_ids, place.runs)
    scores = summary["runs"]
    parts = [part for run in runs for part in run.parts]
    used_tools = {part.get("tools", False) for part in parts}
    if len(used_tools) != 1:
        raise EvalError(f"Only some files of {place.results.name} have tools")
    agent = summary["agent"]
    return {
        "name": place.results.name,
        "dates": sorted({part["date"][:10] for part in parts}),
        "agent": {
            "git_commit": agent["git_commit"],
            "prompt_version": agent["prompt_version"],
            "case_set_version": agent["case_set_version"],
            "model": agent["settings"]["model"],
            "limits": agent["settings"]["limits"],
            "tools": used_tools.pop(),
        },
        "reported_run": {name: scores[0][name] for name in METRICS},
        "range": summary["range"],
        "all_runs": {
            **{name: _add([score[name] for score in scores]) for name in METRICS},
            "failed_reviews": _add([score["failed_reviews"] for score in scores]),
            "failed_on_clean_cases": sum(
                score["failed_reviews"]["on_clean_cases"] for score in scores
            ),
            "by_level": {
                level: _add([score["by_level"][level] for score in scores]) for level in LEVELS
            },
            "needs_another_file": {
                answer: _add([score["needs_another_file"][answer] for score in scores])
                for answer in ("yes", "no")
            },
        },
        "per_review": _per_review(runs, scores),
        "cases": [
            {key: rows[0][key] for key in ("case", "kind", "level", "needs_file")}
            | {key: sum(row[key] for row in rows) for key in _COUNTED}
            for rows in zip(*(score["cases"] for score in scores), strict=True)
        ],
    }


_COUNTED = ("caught", "other_real", "wrong", "failed")


def _per_review(runs: Sequence[Run], scores: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Return cost, time and steps. A step is a call to OpenAI that could be used."""
    entries = [entry for run in runs for entry in run.reviews.values()]
    known = sum(score["known_cost_usd"] for score in scores)
    complete = all(score["cost_usd"] is not None for score in scores)
    tries = [entry["tries"] for entry in entries]
    return {
        "reviews": len(entries),
        "cost_is_complete": complete,
        "average_cost_usd": round(known / len(entries), 6),
        "total_cost_usd": round(known, 6),
        "seconds": _spread([entry["seconds"] for entry in entries]),
        "steps": _spread([sum(item["problem"] is None for item in made) for made in tries]),
        "tool_calls": _spread([sum(len(item.get("calls", [])) for item in made) for made in tries]),
        "reached_a_reading_limit": {
            "count": sum(bool(entry.get("reading_limit")) for entry in entries),
            "of": len(entries),
        },
    }


def _spread(values: Sequence[float]) -> dict[str, float]:
    return {
        "average": round(sum(values) / len(values), 2),
        "lowest": min(values),
        "highest": max(values),
    }


def _add(values: Sequence[Counts]) -> Counts:
    return {key: sum(value[key] for value in values) for key in ("count", "of")}


def to_markdown(result: dict[str, Any]) -> str:
    """Return the same numbers as tables."""
    old, new = result["before"], result["after"]

    def line(name: str, value: Callable[[dict[str, Any]], str]) -> str:
        return f"| {name} | {value(old)} | {value(new)} |"

    def cost(version: dict[str, Any], key: str) -> str:
        each = version["per_review"]
        return ("" if each["cost_is_complete"] else "at least ") + f"${each[key]:.4f}"

    def spread(version: dict[str, Any], key: str) -> str:
        value = version["per_review"][key]
        return f"{value['average']} ({value['lowest']} to {value['highest']})"

    decision = result["decision"]
    rows = [
        f"# {new['name']} compared with {old['name']}",
        "",
        "Made by `scripts/eval/compare.py` from saved files. Don't edit it.",
        "",
        f"**The rule says: {'keep' if decision['keep_tools'] else 'do not keep'} the tools.**",
        "",
        "| Measure, all 3 runs | Needed | Result | |",
        "| --- | --- | --- | --- |",
        *(
            f"| {METRICS[check['measure']]} | {check['needed']} | {text_of(check['result'])} "
            f"| {'passed' if check['passed'] else '**not passed**'} |"
            for check in decision["checks"]
        ),
        "",
        "## Both versions",
        "",
        f"| | {old['name']} | {new['name']} |",
        "| --- | --- | --- |",
        line("Date", lambda each: ", ".join(each["dates"])),
        line("Agent commit", lambda each: f"`{each['agent']['git_commit'][:7]}`"),
        line("Prompt version", lambda each: str(each["agent"]["prompt_version"])),
        *(
            line(f"{title}, reported run", lambda each, key=key: text_of(each["reported_run"][key]))
            for key, title in METRICS.items()
        ),
        *(
            line(f"{title}, all runs", lambda each, key=key: text_of(each["all_runs"][key]))
            for key, title in METRICS.items()
        ),
        *(
            line(
                f"Caught, {level}, all runs",
                lambda each, level=level: text_of(each["all_runs"]["by_level"][level]),
            )
            for level in LEVELS
        ),
        *(
            line(
                f"Caught, {title}, all runs",
                lambda each, key=key: text_of(each["all_runs"]["needs_another_file"][key]),
            )
            for key, title in (("yes", "needs another file"), ("no", "needs no other file"))
        ),
        line("Failed reviews", lambda each: text_of(each["all_runs"]["failed_reviews"])),
        line("Cost of a review", lambda each: cost(each, "average_cost_usd")),
        line("Cost of all runs", lambda each: cost(each, "total_cost_usd")),
        line("Seconds for a review", lambda each: spread(each, "seconds")),
        line("Steps in a review", lambda each: spread(each, "steps")),
        line("Tool calls in a review", lambda each: spread(each, "tool_calls")),
        line(
            "Reviews that reached a reading limit",
            lambda each: text_of(each["per_review"]["reached_a_reading_limit"]),
        ),
        "",
        "## Each case, all 3 runs",
        "",
        f"| Case | Level | Needs another file | {old['name']} | {new['name']} |",
        "| --- | --- | --- | --- | --- |",
        *(
            f"| {row['case']} | {row['level'] or 'clean'} | {'yes' if row['needs_file'] else ''} "
            f"| {_outcome(row, 'before')} | {_outcome(row, 'after')} |"
            for row in result["cases"]
        ),
    ]
    return "\n".join(rows) + "\n"


def _outcome(row: dict[str, Any], version: str) -> str:
    got = row[version]
    parts = [f"caught {got['caught']} of {RUNS}"] if row["kind"] == "bug" else []
    parts += [
        f"{got[key]} {name}"
        for key, name in (("other_real", "other real"), ("wrong", "wrong"), ("failed", "failed"))
        if got[key]
    ]
    return ", ".join(parts) or "no findings"


if __name__ == "__main__":
    sys.exit(main())
