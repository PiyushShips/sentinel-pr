"""Check the sample app and every test case, and prove that each bug is real.

Run it from the project folder: ``uv run python -m scripts.cases.check``
It is free: it uses no key and no network.
"""

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sentinelpr.cases import (
    APP,
    CASES,
    ROOT,
    SETS,
    Case,
    CaseError,
    apply_patch,
    case_folders,
    load_case,
    prepare_folder,
)
from sentinelpr.diff import Diff, DiffError, read_diff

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
LEFT_TO_THE_USER = "R12, the levels in R7 and the last part of R9 are the user's review."
APP_MODULES = range(8, 16)
APP_LINES = range(600, 1_201)
APP_RUNS = 10
FROZEN = ("app", *SETS, "answers")
WORKERS = min(4, os.cpu_count() or 1)


@dataclass(frozen=True)
class SetRules:
    """How many cases of each kind a set must have (R4, R7, R8)."""

    bugs: int
    clean: int
    max_easy: int
    min_hard: int
    min_needs_file: int
    min_types: int = 1
    max_of_one_type: int = 99


RULES = {
    "tuning": SetRules(bugs=6, clean=2, max_easy=1, min_hard=2, min_needs_file=2),
    "final": SetRules(15, 5, 3, 7, 7, min_types=5, max_of_one_type=4),
}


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
    function: str | None = None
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
        except (CaseError, DiffError) as error:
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
        if answer["kind"] == "bug":
            result.function = f"{answer['file']}:{answer['function']}"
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


def check_all(cases: Path = CASES) -> list[CaseResult]:
    """Check each case on its own, a few at a time."""
    folders = case_folders(cases)
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(
            pool.map(lambda folder: check_case(folder, cases / "answers", cases / "app"), folders)
        )


def check_app(app: Path = APP, runs: int = APP_RUNS) -> list[Problem]:
    """Check the size of the app, what it imports, and that its tests are repeatable."""
    problems = []
    modules = [path for path in (app / "splitapp").glob("*.py") if path.name != "__init__.py"]
    lines = sum(len(path.read_text(encoding="utf-8").splitlines()) for path in modules)
    if len(modules) not in APP_MODULES:
        problems.append(Problem("R1", f"the app has {len(modules)} modules, not 8-15"))
    if lines not in APP_LINES:
        problems.append(Problem("R1", f"the app has {lines} lines, not 600-1,200"))
    allowed = sys.stdlib_module_names | {"splitapp"}
    for path in sorted(modules):
        for name in sorted(_imports(path) - allowed):
            problems.append(Problem("R2", f"{path.name} imports {name}"))
    for attempt in range(1, runs + 1):
        run = run_tests(app)
        if not run.all_passed:
            requirement = "R1" if attempt == 1 else "R3"
            problems.append(Problem(requirement, f"run {attempt} of the app: {run.summary}"))
            break
    return problems


def check_set(results: Sequence[CaseResult], answers: Path = ANSWERS) -> list[Problem]:
    """Check the counts and the variety of all cases together."""
    problems = []
    for name, rules in RULES.items():
        kinds = Counter(result.kind for result in results if result.set == name)
        bugs = [result for result in results if result.set == name and result.kind == "bug"]
        types = Counter(result.type for result in bugs)
        levels = Counter(result.level for result in bugs)
        needs_file = sum(result.needs_file is not None for result in bugs)
        if kinds != {"bug": rules.bugs, "clean": rules.clean}:
            problems.append(
                Problem("R4", f"{name} has {dict(kinds)}, not {rules.bugs} bug, {rules.clean} clean")
            )
        if len(types) < rules.min_types:
            problems.append(Problem("R7", f"{name} has only {len(types)} types"))
        for kind, count in types.items():
            if count > rules.max_of_one_type:
                problems.append(Problem("R7", f"{name} has {count} of the type {kind}"))
        if levels["easy"] > rules.max_easy:
            problems.append(Problem("R7", f"{name} has {levels['easy']} easy bugs"))
        if levels["hard"] < rules.min_hard:
            problems.append(Problem("R7", f"{name} has only {levels['hard']} hard bugs"))
        if needs_file < rules.min_needs_file:
            problems.append(Problem("R8", f"{name} has only {needs_file} that need another file"))

    for case_id, count in Counter(result.id for result in results).items():
        if count > 1:
            problems.append(Problem("R4", f"{case_id} is used {count} times"))
    used = {name: {r.function for r in results if r.set == name and r.function} for name in RULES}
    for function in sorted(used["tuning"] & used["final"]):
        problems.append(Problem("R4", f"both sets have a bug in {function}"))
    known = {result.id for result in results}
    for folder in sorted(answers.iterdir()):
        if folder.is_dir() and folder.name not in known:
            problems.append(Problem("R4", f"the answer {folder.name} has no case"))
    return problems


def check_frozen(
    cases: Path = CASES, answers: bool = True
) -> tuple[str | None, list[Problem]]:
    """Compare the files with the frozen version. Return that version and any problems.

    Without ``answers``, that folder isn't opened, and nothing is said about it.
    """
    try:
        manifest = json.loads((cases / "manifest.json").read_text(encoding="utf-8"))
        version, frozen = str(manifest["version"]), dict(manifest["files"])
    except FileNotFoundError:
        return None, [Problem("R14", "the set isn't frozen yet")]
    except (OSError, KeyError, TypeError, ValueError) as error:
        return None, [Problem("R14", f"can't read manifest.json: {error!r}")]
    problems = []
    now = file_checksums(cases, answers)
    names = {name for name in frozen if answers or not name.startswith("answers/")}
    for name in sorted(now.keys() | names):
        if now.get(name) != frozen.get(name):
            change = "added" if name not in frozen else "changed" if name in now else "removed"
            problems.append(Problem("R14", f"{change} after version {version}: {name}"))
    try:
        changelog = (cases / "changelog.md").read_text(encoding="utf-8")
    except OSError:
        changelog = ""
    # The entry holds the checksum, so the manifest can't be rewritten under the same version.
    if changelog_heading(version, set_checksum(frozen)) not in changelog.splitlines():
        problems.append(Problem("R14", f"changelog.md has no matching entry for {version}"))
    return version, problems


def file_checksums(cases: Path = CASES, answers: bool = True) -> dict[str, str]:
    """Return the checksum of every file of the app, the cases and the answers."""
    return {
        path.relative_to(cases).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for name in FROZEN
        if answers or name != "answers"
        for path in _files(cases / name)
    }


def set_checksum(files: dict[str, str]) -> str:
    """Return one checksum for the whole set."""
    text = "".join(f"{name} {files[name]}\n" for name in sorted(files))
    return hashlib.sha256(text.encode()).hexdigest()


def changelog_heading(version: str, checksum: str) -> str:
    return f"## {version} ({checksum[:16]})"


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


def _imports(path: Path) -> set[str]:
    """Return the top-level names of the modules that a file imports."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add("." if node.level else str(node.module).split(".")[0])
    return names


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


def save_report(
    results: Sequence[CaseResult], problems: Sequence[Problem], version: str | None, path: Path
) -> None:
    """Save what was checked, when, and on which version of the project."""
    report = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": _git("rev-parse", "HEAD") or None,
        "uncommitted_changes": bool(_git("status", "--porcelain")),
        "python": platform.python_version(),
        "case_set_version": version,
        "not_checked": LEFT_TO_THE_USER,
        "passed": sum(not result.problems for result in results),
        "total": len(results),
        "proven_bugs": sum(result.kind == "bug" and not result.problems for result in results),
        "set_problems": [asdict(problem) for problem in problems],
        "cases": [asdict(result) for result in results],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def print_results(results: Sequence[CaseResult], problems: Sequence[Problem]) -> None:
    """Show one line for each case, and every problem found."""
    for result in results:
        about = ", ".join(filter(None, [result.kind, result.type, result.level]))
        state = "FAILED" if result.problems else "ok"
        print(f"{state:6}  {result.set}/{result.id}  {about}, {result.changed_lines} lines")
        for problem in result.problems:
            print(f"        {problem.requirement}: {problem.text}")
    passed = sum(not result.problems for result in results)
    print(f"\n{passed} of {len(results)} cases passed")
    print("The app and the whole set: " + ("FAILED" if problems else "ok"))
    for problem in problems:
        print(f"        {problem.requirement}: {problem.text}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the sample app and the test cases.")
    parser.add_argument("--report", type=Path, default=REPORT, help="where to save the report")
    args = parser.parse_args(argv)
    results = check_all()
    version, frozen = check_frozen()
    problems = [*check_app(), *check_set(results), *frozen]
    print_results(results, problems)
    save_report(results, problems, version, args.report)
    print(f"Version: {version or 'not frozen'}. Report: {args.report}")
    print(f"Not checked: {LEFT_TO_THE_USER}")
    return 1 if problems or any(result.problems for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
