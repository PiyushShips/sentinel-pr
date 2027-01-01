"""Made-up runs and grades. The title of a finding says which grade it will get."""

import json

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.grade import OTHER, PLANTED, WRONG, add_grade
from sentinelpr.cases import CASES

IDS = sorted(path.name for path in (CASES / "tuning").iterdir() if path.is_dir())
KIND = {case: load_answer(ANSWERS / case)["kind"] for case in IDS}
BUG = [case for case in IDS if KIND[case] == "bug"]
CLEAN = [case for case in IDS if KIND[case] == "clean"]
GRADES = {"P": PLANTED, "O": OTHER, "W": WRONG}


def finding(title):
    return {
        "file": "splitapp/groups.py",
        "first_line": 10,
        "last_line": 11,
        "severity": "high",
        "title": title,
        "reason": f"Reason of {title}",
        "suggested_code": None,
    }


def review(*findings, failed=None):
    entry = {"status": "failed" if failed else "finished", "error": failed}
    if not failed:
        entry["findings"] = list(findings)
    return entry | {"cost_usd": 0.001, "known_cost_usd": 0.001, "seconds": 2.0}


def make_run(place, reviews, number=1, only=False, finishes=None, **changes):
    """Save a run. Cases that aren't named get a review without findings, unless ``only``."""
    cases = reviews if only else IDS
    data = {
        "git_commit": "a" * 40,
        "case_set_version": "1.0",
        "prompt_version": 1,
        "prompt_sha256": "b" * 64,
        "settings": {"model": {"name": "fake-model"}},
        "finishes": finishes,
        "reviews": [{"case": case} | reviews.get(case, review()) for case in cases],
    }
    place.results.mkdir(exist_ok=True)
    path = place.results / f"20270101T{number:06}Z-{number:06}.json"
    path.write_text(json.dumps(data | changes))


def grade_by(place, items):
    for item in items:
        add_grade(
            place.grades,
            {
                "id": item.id,
                "case": item.case,
                "grade": GRADES[item.finding["title"]],
                "reason": "Made up",
                "within_3_lines": False,
                "second_look": False,
                "changed": False,
                "date": "2027-01-01T00:00:00+00:00",
            },
        )
