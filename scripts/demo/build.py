"""Build the demo repository in a new local folder. It never connects to the demo on GitHub.

    uv run python -m scripts.demo.build ../sentinel-pr-demo

``main`` gets the sample app and the workflow. Each pull request gets a branch with one commit,
whose message is the title and description, so that ``gh pr create --fill`` can open it.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from sentinelpr.cases import APP, CASES, ROOT, CaseError, apply_patch, load_case

DEMO = ROOT / "demo"
# Only tuning cases. The final cases must stay unseen.
BRANCHES = {
    "month-report": "w3k7",
    "correct-payments": "b9x3",
    "settle-all": "d5p1",
    "short-names": "t8m2",
}
IGNORED = "__pycache__/\n.pytest_cache/\n.venv/\n.DS_Store\nsplitapp.json\n"
AGENT_FILES = ("sentinelpr", "pyproject.toml", "uv.lock", ".python-version")


class BuildError(Exception):
    """The demo can't be built."""


def build(folder: Path, agent_commit: str) -> None:
    """Fill a new folder with the demo repository."""
    if folder.exists():
        raise BuildError(f"{folder} already exists")
    skip = shutil.ignore_patterns(*IGNORED.replace("/", "").split())
    shutil.copytree(APP, folder, ignore=skip)
    shutil.copyfile(DEMO / "README.md", folder / "README.md")
    (folder / ".gitignore").write_text(IGNORED, encoding="utf-8")
    workflow = (DEMO / "review.yml").read_text(encoding="utf-8")
    target = folder / ".github" / "workflows" / "review.yml"
    target.parent.mkdir(parents=True)
    target.write_text(workflow.replace("AGENT_COMMIT", agent_commit), encoding="utf-8")

    _git(folder, "init", "--quiet", "--initial-branch=main")
    _commit(folder, "Add the sample app and the review workflow")
    for branch, case_id in BRANCHES.items():
        case = load_case(CASES / "tuning" / case_id)
        _git(folder, "switch", "--quiet", "--create", branch, "main")
        apply_patch(folder, case.patch)
        _commit(folder, f"{case.title}\n\n{case.description}")
    _git(folder, "switch", "--quiet", "main")


def pushed_commit() -> str:
    """Return the newest commit on GitHub, if its agent is the same as the one here."""
    commit = _git(ROOT, "ls-remote", "origin", "refs/heads/main").split("\t")[0]
    if not commit:
        raise BuildError("The agent isn't on GitHub yet")
    files = [name for name in AGENT_FILES if (ROOT / name).exists()]
    try:
        changed = _git(ROOT, "diff", "--name-only", commit, "--", *files)
    except BuildError:
        raise BuildError("GitHub has commits that aren't here. Run git pull first") from None
    new = _git(ROOT, "ls-files", "--others", "--exclude-standard", "--", *files)
    if changed or new:
        raise BuildError("The agent here differs from the one on GitHub. Commit and push first")
    return commit


def _commit(folder: Path, message: str) -> None:
    _git(folder, "add", "--all")
    _git(folder, "commit", "--quiet", "--message", message)


def _git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise BuildError(f"git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the demo repository in a new folder.")
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder.resolve()
    try:
        if folder.is_relative_to(ROOT):
            raise BuildError("Choose a folder outside of this project")
        commit = pushed_commit()
        build(folder, commit)
    except (BuildError, CaseError) as error:
        print(f"Not built. {error}", file=sys.stderr)
        return 1
    print(f"Built {folder} with agent {commit}. Nothing was pushed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
