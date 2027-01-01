"""Show one finding at a time, and save the grade that the user gives it.

    uv run python -m scripts.eval.grade                  grade what is left
    uv run python -m scripts.eval.grade --change ID      change one grade
    uv run python -m scripts.eval.grade --practice       try it on 2 findings of the tuning cases

The screen never shows the run, the version, the severity or the cost.
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
import textwrap
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.cases.check import ANSWERS, load_answer
from scripts.eval.findings import Item, in_order, load_runs, second_look
from scripts.eval.proofs import Proof, load_proof
from scripts.eval.run import RUNS, EvalError, add_name
from sentinelpr.cases import CASES, ROOT, CaseError, load_case, prepare_folder

PLANTED, OTHER, WRONG = "planted bug", "other real problem", "wrong"
KEYS = {"1": PLANTED, "2": OTHER, "3": WRONG}
NEARBY_LINES = 3
CONTEXT = 6
WIDTH = 88
PRACTICE = ROOT / "eval" / "results" / "001-reviewer" / "20270101T071747Z-a75d67.json"
PRACTICE_PROOF = Path(__file__).with_name("practice_proof.py.txt")


class Stop(Exception):
    """The user wants to go on later."""


@dataclass(frozen=True)
class Place:
    """Where the cases, the runs and the grades are."""

    results: Path
    cases: Path = CASES / "final"
    runs: int = RUNS

    @property
    def grades(self) -> Path:
        return self.results / "grades.json"

    @property
    def case_ids(self) -> list[str]:
        return sorted(path.name for path in self.cases.iterdir() if path.is_dir())


def read_grades(path: Path) -> list[dict[str, Any]]:
    """Return every grade that was ever given, oldest first."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def current(grades: Sequence[dict[str, Any]], second: bool = False) -> dict[str, dict[str, Any]]:
    """Return the newest grade of each finding. The second look is kept apart."""
    return {grade["id"]: grade for grade in grades if grade["second_look"] == second}


def add_grade(path: Path, grade: dict[str, Any]) -> None:
    """Add one grade at the end. Older ones are never changed."""
    temporary = path.with_name(path.name + ".tmp")
    text = json.dumps([*read_grades(path), grade], indent=2, ensure_ascii=False)
    temporary.write_text(text + "\n", encoding="utf-8")
    os.replace(temporary, path)


def is_near(finding: dict[str, Any], answer: dict[str, Any]) -> bool:
    """Say whether a finding is within 3 lines of the planted bug."""
    if answer["kind"] != "bug" or finding["file"] != answer["file"]:
        return False
    first, last = answer["lines"]
    return (
        finding["first_line"] - NEARBY_LINES <= last
        and first <= finding["last_line"] + NEARBY_LINES
    )


def main(argv: Sequence[str] | None = None, ask: Callable[[str], str] = input) -> int:
    parser = argparse.ArgumentParser(description="Grade the findings of the evaluation.")
    add_name(parser)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--change", metavar="ID", help="change the grade of one finding")
    choice.add_argument("--practice", action="store_true", help="try it on 2 tuning findings")
    args = parser.parse_args(argv)
    try:
        if args.practice:
            return _practice(ask)
        return grade_all(Place(args.name), ask, args.change)
    except (EvalError, CaseError) as error:
        print(f"Stopped. {error}", file=sys.stderr)
        return 1


def grade_all(
    place: Place, ask: Callable[[str], str], change: str | None = None, limit: int | None = None
) -> int:
    """Ask for every missing grade, then for the second look. Return 0 if nothing is left."""
    runs, _ = load_runs(place.results, place.case_ids, place.runs)
    items = in_order(runs)[:limit]
    try:
        if change:
            chosen = [item for item in items if item.id == change]
            if not chosen or change not in current(read_grades(place.grades)):
                raise EvalError(f"There is no grade for {change}")
            _grade(place, chosen[0], ask, "Change a grade", changed=True)
            return 0
        _grade_missing(place, items, ask, second=False)
        if limit is None:
            _grade_missing(place, second_look(items), ask, second=True)
    except (Stop, EOFError, KeyboardInterrupt):
        print("\nSaved. Start the same command again to go on.")
        return 1
    print("\nEvery finding has a grade.")
    return 0


def _grade_missing(
    place: Place, items: Sequence[Item], ask: Callable[[str], str], second: bool
) -> None:
    skipped = set()
    title = "Second look" if second else "Finding"
    for number, item in enumerate(items, 1):
        if item.id in current(read_grades(place.grades), second):
            continue
        if not _grade(place, item, ask, f"{title} {number} of {len(items)}", second=second):
            skipped.add(item.id)
    if skipped:
        print(f"\n{len(skipped)} skipped: {', '.join(sorted(skipped))}")
        raise Stop


def _grade(
    place: Place,
    item: Item,
    ask: Callable[[str], str],
    title: str,
    second: bool = False,
    changed: bool = False,
) -> bool:
    """Show a finding and save its grade. Return False if the user skips it."""
    answer = load_answer(ANSWERS / item.case)
    case = load_case(place.cases / item.case)
    proof = load_proof(place.results / "proofs", item.id, case)
    print(_printable(screen(place, item, answer, title)))
    if proof:
        print(_printable(_test_of_claim(proof)))
    print(f"\n  1 {PLANTED}   2 {OTHER}   3 {WRONG}   s skip   q stop")
    while True:
        key = ask("Grade: ").strip().lower()
        if key == "q":
            raise Stop
        if key == "s":
            return False
        if key == "1" and answer["kind"] == "clean":
            print("This pull request has no planted bug.")
        elif key == "2" and not (proof and proof.happened):
            print("This needs a test that shows the problem. Skip it and ask for one, or choose 3.")
        elif key in KEYS:
            break
        else:
            print("Type 1, 2, 3, s or q.")
    question = "Why did it change? " if changed else "Why? "
    while not (reason := " ".join(ask(question).split())):
        print("Write a few words.")
    add_grade(
        place.grades,
        {
            "id": item.id,
            "case": item.case,
            "grade": KEYS[key],
            "reason": reason,
            "within_3_lines": is_near(item.finding, answer),
            "second_look": second,
            "changed": changed,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
        },
    )
    return True


def screen(place: Place, item: Item, answer: dict[str, Any], title: str) -> str:
    """Return what the user needs to grade one finding, and nothing about its run."""
    case = load_case(place.cases / item.case)
    finding = item.finding
    rows = [
        "",
        "=" * WIDTH,
        f"{title}   (ID {item.id})",
        "",
        f"PULL REQUEST {item.case}: {case.title}",
        *_wrapped(case.description),
        f"  All changes: {case.patch.relative_to(ROOT)}",
        "",
        f"CODE AFTER THE PULL REQUEST  {finding['file']}",
        *_code(place, item),
        "",
        f"THE FINDING  {_lines(finding['first_line'], finding['last_line'])}",
        *_wrapped(finding["title"]),
        *_wrapped(finding["reason"]),
        "",
    ]
    if answer["kind"] == "clean":
        return "\n".join([*rows, "THE PLANTED BUG  none, this pull request is clean"])
    near = "yes" if is_near(finding, answer) else "NO. If it is still the right place, say why"
    rows += [
        f"THE PLANTED BUG  {answer['file']}, {_lines(*answer['lines'])}",
        *_wrapped(answer["explanation"]),
        f"  Is the finding within {NEARBY_LINES} lines of it? {near}",
    ]
    return "\n".join(rows)


def _test_of_claim(proof: Proof) -> str:
    tries = "\n".join(_wrapped(proof.tries))
    if proof.file is None:
        return f"\nNO TEST OF THIS CLAIM\n{tries}"
    happened = "The problem HAPPENED" if proof.happened else "The problem did NOT happen"
    return f"\nTEST OF THIS CLAIM  {proof.file}\n{tries}\n  {happened}: {proof.result}"


def _code(place: Place, item: Item) -> list[str]:
    """Return the lines around a finding, with an arrow in front of its own lines."""
    first, last = item.finding["first_line"], item.finding["last_line"]
    with tempfile.TemporaryDirectory() as temporary:
        app = prepare_folder(load_case(place.cases / item.case), Path(temporary) / "work") / "app"
        text = (app / item.finding["file"]).read_text(encoding="utf-8").splitlines()
    start = max(1, first - CONTEXT)
    return [
        f"{'>' if first <= number <= last else ' '} {number:4} {line}"
        for number, line in enumerate(text[start - 1 : last + CONTEXT], start)
    ]


def _wrapped(text: str) -> list[str]:
    return textwrap.wrap(text, WIDTH, initial_indent="  ", subsequent_indent="  ")


def _lines(first: int, last: int) -> str:
    return f"line {first}" if first == last else f"lines {first}-{last}"


def _printable(text: str) -> str:
    return "".join(char if char in "\n\t" or char.isprintable() else "?" for char in text)


def practice_place(folder: Path) -> Place:
    """Copy the saved tuning results to a folder where grades don't count."""
    folder.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRACTICE.read_text(encoding="utf-8")) | {"finishes": None}
    (folder / PRACTICE.name).write_text(json.dumps(data), encoding="utf-8")
    place = Place(folder, CASES / "tuning", runs=1)
    # The first finding claims a crash in December 9999, so it shows what a test looks like.
    runs, _ = load_runs(folder, place.case_ids, place.runs)
    proofs = folder / "proofs"
    proofs.mkdir(exist_ok=True)
    shutil.copyfile(PRACTICE_PROOF, proofs / "practice.py")
    entry = {"file": "practice.py", "tries": "It asks for the report of December 9999."}
    index = {in_order(runs)[0].id: entry}
    (proofs / "proofs.json").write_text(json.dumps(index), encoding="utf-8")
    return place


def _practice(ask: Callable[[str], str]) -> int:
    folder = Path(tempfile.mkdtemp(prefix="sentinelpr-practice-"))
    print("Practice. These grades don't count and are thrown away.")
    try:
        return grade_all(practice_place(folder), ask, limit=2)
    finally:
        shutil.rmtree(folder)


if __name__ == "__main__":
    sys.exit(main())
