"""Check every test case, and prove that each bug is real and each fix works.

Run it from the project folder: ``uv run python -m scripts.cases.check``
It is free: it uses no key and no network.
"""

import argparse
import ast
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sentinelpr.cases import (
    APP,
    CASES,
    ROOT,
    Case,
    CaseError,
    Diff,
    apply_patch,
    case_folders,
    load_case,
    prepare_folder,
    read_diff,
)

ANSWERS = CASES / "answers"
REPORT = ROOT / "eval" / "results" / "000-cases" / "report.json"
PLUGINS = Path(__file__).parent / "pytest_plugins"
CHANGED_LINES = range(10, 151)
BUG_TYPES = (
    "wrong condition",
    "off by one",
    "missing empty or None check",
    "wrong error handling",
    "changed shared data",
    "broken caller",
    "unsafe input handling",
)
LEVELS = ("easy", "medium", "hard")
BUG_KEYS = {
    "id",
    "kind",
    "type",
    "level",
    "file",
    "lines",
    "function",
    "explanation",
    "needs_file",
    "expected_failure",
}
SETUP_ERRORS = ("ImportError", "ModuleNotFoundError", "SyntaxError", "NameError")
HINT = re.compile(
    r"(?<![a-z])(bugs?|buggy|planted|seeded|defects?|flaws?|faulty|fixme|todo|deliberate(ly)?"
    r"|intentional(ly)?|hidden[ _]tests?|answer[ _]keys?|clean[ _]cases?|test[ _]cases?)(?![a-z])",
    re.IGNORECASE,
)
NOT_CHECKED_YET = "R4, the counts in R7 and R8, and R14 (added in T8). R12 is the user's review."


@dataclass(frozen=True)
class Problem:
    """One reason to reject a case."""

    requirement: str
    text: str


@dataclass
class CaseResult:
    """What the checker found out about one case."""

    id: str
    set: str
    kind: str = "unknown"
    type: str | None = None
    level: str | None = None
    needs_file: str | None = None
    changed_lines: int = 0
    problems: list[Problem] = field(default_factory=list)


@dataclass(frozen=True)
class TestRun:
    """The outcome of running some of the app's tests."""

    __test__ = False

    passed: int
    failures: list[dict[str, str]]
    broken: str = ""

    @property
    def all_passed(self) -> bool:
        return self.passed > 0 and not self.failures and not self.broken

    @property
    def summary(self) -> str:
        if self.broken:
            return self.broken
        names = [f"{item['test']} ({item['phase']}: {item['error']})" for item in self.failures]
        return ", ".join(names) or f"{self.passed} passed"


def check_case(folder: Path, answers: Path = ANSWERS, app: Path = APP) -> CaseResult:
    """Run every automatic check on one case."""
    result = CaseResult(id=folder.name, set=folder.parent.name)
    with tempfile.TemporaryDirectory() as temporary:
        try:
            case = load_case(folder)
            diff = read_diff(case.patch.read_text(encoding="utf-8"))
            result.changed_lines = diff.changed_count
            workspace = prepare_folder(case, Path(temporary) / "agent", app)
        except CaseError as error:
            result.problems.append(Problem("R5", str(error)))
            return result
        try:
            answer = load_answer(answers / case.id)
        except CaseError as error:
            result.problems.append(Problem("R6", str(error)))
            return result

        result.kind = answer["kind"]
        result.type = answer.get("type")
        result.level = answer.get("level")
        result.needs_file = answer.get("needs_file")
        result.problems += _check_size(diff)
        result.problems += _check_hints(workspace)
        result.problems += _check_no_answers(workspace, diff, answers / case.id, app)

        existing = run_tests(workspace / "app")
        if not existing.all_passed:
            result.problems.append(
                Problem("R11", f"the existing tests don't pass: {existing.summary}")
            )
        if answer["kind"] == "bug":
            result.problems += _check_answer(workspace / "app", diff, answer)
            result.problems += _check_proof(case, answers / case.id, answer, app, Path(temporary))
    return result


def load_answer(folder: Path) -> dict[str, Any]:
    """Read the answer of one case and check that it is complete."""
    try:
        answer = json.loads((folder / "answer.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CaseError(f"can't read answer.json: {error}") from error
    if not isinstance(answer, dict) or answer.get("id") != folder.name:
        raise CaseError("answer.json has the wrong id")
    files = {path.name for path in _files(folder)}
    if answer.get("kind") == "clean":
        if set(answer) != {"id", "kind"} or files != {"answer.json"}:
            raise CaseError("a clean case has only an id and a kind")
        return answer
    if answer.get("kind") != "bug" or set(answer) != BUG_KEYS:
        raise CaseError("answer.json has missing or unknown fields")
    if files != {"answer.json", "fix.patch", "test_hidden.py"}:
        raise CaseError("a bug needs answer.json, fix.patch and test_hidden.py")
    lines = answer["lines"]
    if not (isinstance(lines, list) and len(lines) == 2 and all(type(n) is int for n in lines)):
        raise CaseError("lines must be the first and last line number")
    return answer


def run_tests(app: Path, *targets: str) -> TestRun:
    """Run tests with the network blocked and no secrets passed on."""
    with tempfile.TemporaryDirectory() as temporary:
        outcomes = Path(temporary) / "outcomes.json"
        env = {
            "PATH": os.environ["PATH"],
            "PYTHONPATH": str(PLUGINS),
            "PYTHONDONTWRITEBYTECODE": "1",
            "OUTCOMES_FILE": str(outcomes),
        }
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no_network", "-p", "outcomes"]
        command += ["-p", "no:cacheprovider", *targets]
        try:
            done = subprocess.run(
                command, cwd=app, env=env, capture_output=True, text=True, timeout=60, check=False
            )
        except subprocess.TimeoutExpired:
            return TestRun(0, [], "the tests took more than 60 seconds")
        if not outcomes.exists():
            return TestRun(0, [], f"pytest didn't start: {(done.stdout + done.stderr)[-500:]}")
        data = json.loads(outcomes.read_text())
    if data["collection_errors"]:
        return TestRun(0, [], "a test file can't be imported")
    if done.returncode not in (0, 1):
        return TestRun(0, [], f"pytest stopped with code {done.returncode}")
    return TestRun(data["passed"], data["failures"])


def _check_size(diff: Diff) -> list[Problem]:
    if diff.changed_count in CHANGED_LINES:
        return []
    return [Problem("R5", f"changes {diff.changed_count} lines, not 10-150")]


def _check_hints(workspace: Path) -> list[Problem]:
    """Search everything the agent can read, including file names."""
    problems = []
    for path in _files(workspace):
        name = path.relative_to(workspace).as_posix()
        for match in HINT.finditer(f"{name}\n{path.read_text(encoding='utf-8')}"):
            problems.append(Problem("R9", f"{name} contains the hint {match[0]!r}"))
    return problems


def _check_no_answers(workspace: Path, diff: Diff, answer: Path, app: Path) -> list[Problem]:
    """Make sure the agent's folder has only the expected files, and no answer in them."""
    source = {f"app/{path.relative_to(app).as_posix()}" for path in _files(app)}
    allowed = {"change.patch", "pr.json"} | source | {f"app/{name}" for name in diff.added}
    secrets = {path.name: path.read_text(encoding="utf-8").strip() for path in _files(answer)}
    explanation = json.loads(secrets["answer.json"]).get("explanation")
    if explanation:
        secrets["the explanation"] = explanation
    problems = []
    for path in _files(workspace):
        name = path.relative_to(workspace).as_posix()
        if name not in allowed or path.name in ("answer.json", "fix.patch", "test_hidden.py"):
            problems.append(Problem("R13", f"unexpected file in the agent's folder: {name}"))
        text = path.read_text(encoding="utf-8")
        problems += [
            Problem("R13", f"{name} contains {label}")
            for label, secret in secrets.items()
            if secret in text
        ]
    return problems


def _check_answer(app: Path, diff: Diff, answer: dict[str, Any]) -> list[Problem]:
    """Compare the answer key with the code after the pull request."""
    problems = []
    first, last = answer["lines"]
    if first > last or not set(range(first, last + 1)) <= diff.added.get(answer["file"], set()):
        problems.append(Problem("R6", f"lines {first}-{last} aren't all added by the PR"))
    elif not _is_in_function(app / answer["file"], answer["function"], first, last):
        problems.append(Problem("R6", f"the lines aren't inside {answer['function']}"))
    if not str(answer["explanation"]).strip():
        problems.append(Problem("R6", "the explanation is empty"))
    if answer["type"] not in BUG_TYPES:
        problems.append(Problem("R7", f"unknown type {answer['type']!r}"))
    if answer["level"] not in LEVELS:
        problems.append(Problem("R7", f"unknown level {answer['level']!r}"))
    needed = answer["needs_file"]
    if needed is not None:
        if needed == answer["file"] or not (app / needed).is_file():
            problems.append(Problem("R8", f"needs_file isn't another file of the app: {needed}"))
        if answer["level"] != "hard":
            problems.append(Problem("R7", "a bug that needs another file is hard"))
    return problems


def _is_in_function(path: Path, name: str, first: int, last: int) -> bool:
    return any(
        isinstance(node, ast.FunctionDef)
        and node.name == name
        and node.lineno <= first
        and last <= (node.end_lineno or 0)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
    )


def _check_proof(
    case: Case, answer_folder: Path, answer: dict[str, Any], app: Path, temporary: Path
) -> list[Problem]:
    """Prove the bug: the hidden test fails with it, and passes once it is fixed."""
    problems = []
    target = "tests/test_hidden.py"
    hidden = (answer_folder / "test_hidden.py").read_text(encoding="utf-8")
    expected = answer["expected_failure"]

    with_bug = prepare_folder(case, temporary / "bug", app) / "app"
    (with_bug / target).write_text(hidden, encoding="utf-8")
    run = run_tests(with_bug, target)
    if expected in SETUP_ERRORS:
        problems.append(Problem("R10", f"{expected} doesn't prove a bug"))
    if run.broken:
        problems.append(Problem("R10", f"the hidden test doesn't run: {run.broken}"))
    elif not run.failures:
        problems.append(Problem("R10", "the hidden test passes with the bug"))
    elif any(item["phase"] != "call" or item["error"] != expected for item in run.failures):
        problems.append(Problem("R10", f"expected only {expected}, but got: {run.summary}"))

    fixed = prepare_folder(case, temporary / "fixed", app) / "app"
    try:
        apply_patch(fixed, answer_folder / "fix.patch")
    except CaseError as error:
        return [*problems, Problem("R10", str(error))]
    after = run_tests(fixed)
    if not after.all_passed:
        problems.append(Problem("R10", f"the fix breaks existing tests: {after.summary}"))
    (fixed / target).write_text(hidden, encoding="utf-8")
    run = run_tests(fixed, target)
    if not run.all_passed:
        problems.append(Problem("R10", f"the hidden test fails after the fix: {run.summary}"))
    return problems


def _files(folder: Path) -> list[Path]:
    ignored = {"__pycache__", ".pytest_cache", ".DS_Store", "splitapp.json"}
    return sorted(
        path
        for path in folder.rglob("*")
        if path.is_file() and not ignored & set(path.relative_to(folder).parts)
    )


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip()


def save_report(results: Sequence[CaseResult], path: Path) -> None:
    """Save what was checked, when, and on which version of the project."""
    report = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": _git("rev-parse", "HEAD") or None,
        "uncommitted_changes": bool(_git("status", "--porcelain")),
        "python": platform.python_version(),
        "case_set_version": None,
        "not_checked": NOT_CHECKED_YET,
        "passed": sum(not result.problems for result in results),
        "total": len(results),
        "cases": [asdict(result) for result in results],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the test cases.")
    parser.add_argument("--report", type=Path, default=REPORT, help="where to save the report")
    args = parser.parse_args(argv)
    results = [check_case(folder) for folder in case_folders()]
    for result in results:
        about = ", ".join(filter(None, [result.kind, result.type, result.level]))
        state = "FAILED" if result.problems else "ok"
        print(f"{state:6}  {result.set}/{result.id}  {about}, {result.changed_lines} lines")
        for problem in result.problems:
            print(f"        {problem.requirement}: {problem.text}")
    save_report(results, args.report)
    passed = sum(not result.problems for result in results)
    print(f"\n{passed} of {len(results)} cases passed. Report: {args.report}")
    print(f"Not checked: {NOT_CHECKED_YET}")
    return 0 if results and passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
