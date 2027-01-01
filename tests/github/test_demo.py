"""The workflow is locked down, and the demo gives nothing away (002 R7, R8, R9, R11-R13)."""

import re
import subprocess

import pytest

from scripts.demo.build import BRANCHES, DEMO, BuildError, build
from sentinelpr.cases import APP, CASES, case_folders, load_case

COMMIT = "a" * 40
WORKFLOW = (DEMO / "review.yml").read_text(encoding="utf-8")
# Without comments, so that a comment can't make a test pass.
LINES = [line.split(" #")[0].rstrip() for line in WORKFLOW.splitlines() if line.strip()[:1] != "#"]
STEPS = "\n".join(LINES).split("\n      - name: ")[1:]


def block(start, lines=LINES):
    """Return the lines that belong to one line of the workflow."""
    (at,) = [number for number, line in enumerate(lines) if line == start]
    indent = len(start) - len(start.lstrip())
    inside = []
    for line in lines[at + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        if line.strip():
            inside.append(line.strip())
    return inside


def test_it_runs_only_on_these_events():
    assert block("on:") == [
        "pull_request:",
        "types: [opened, synchronize, reopened, ready_for_review]",
    ]
    assert "pull_request_target" not in WORKFLOW and "workflow_run" not in WORKFLOW


def test_drafts_and_forks_are_skipped_before_any_step():
    assert block("    if: >-") == [
        "github.event.pull_request.draft == false &&",
        "github.event.pull_request.head.repo.full_name == github.repository",
    ]


def test_the_permissions_are_minimal():
    assert "permissions: {}" in LINES
    assert block("    permissions:") == ["contents: read", "pull-requests: write"]
    assert WORKFLOW.count("permissions:") == 2


def test_a_newer_commit_stops_the_older_run():
    assert block("concurrency:") == [
        "group: sentinelpr-${{ github.event.pull_request.number }}",
        "cancel-in-progress: true",
    ]


def test_every_version_is_fixed():
    used = [line.split("uses: ")[1] for line in LINES if "uses: " in line]
    assert len(used) == 3
    assert all(re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", action) for action in used)
    assert "uv sync --locked --no-dev" in WORKFLOW
    assert "enable-cache: false" in WORKFLOW
    assert re.search(r'version: "\d+\.\d+\.\d+"', WORKFLOW)


def test_only_the_agent_is_checked_out():
    (checkout,) = [step for step in STEPS if "actions/checkout" in step]
    assert "repository: PiyushShips/sentinel-pr\n" in checkout
    assert "ref: AGENT_COMMIT\n" in checkout
    assert "persist-credentials: false" in checkout
    assert "sparse-checkout: sentinelpr" in checkout
    assert WORKFLOW.count("AGENT_COMMIT") == 1
    assert "git " not in "\n".join(LINES) and "gh " not in "\n".join(LINES)


def test_only_the_review_step_gets_the_key():
    with_key = [step.splitlines()[0] for step in STEPS if "secrets." in step]
    assert with_key == ["Review"]
    assert "\n".join(LINES).count("secrets.") == 1


def test_no_text_of_the_pull_request_reaches_a_command():
    commands = [line.split("run: ")[1] for line in LINES if re.match(r"\s+run: ", line)]
    assert len(commands) == 2
    assert not any("${{" in command for command in commands)


def test_the_result_is_saved_after_a_failure_too():
    (save,) = [step for step in STEPS if "upload-artifact" in step]
    assert "if: always()" in save


def git(folder, *args):
    return subprocess.run(
        ["git", *args], cwd=folder, capture_output=True, text=True, check=True
    ).stdout


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo") / "repo"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
        for role in ("AUTHOR", "COMMITTER"):
            patch.setenv(f"GIT_{role}_NAME", "Test")
            patch.setenv(f"GIT_{role}_EMAIL", "test@example.com")
        build(folder, COMMIT)
    return folder


def test_main_has_the_app_the_workflow_and_nothing_else(demo):
    app = {str(path.relative_to(APP)) for path in APP.rglob("*.py")}
    files = set(git(demo, "ls-tree", "-r", "--name-only", "main").splitlines())
    assert files == app | {
        "pytest.ini",
        "README.md",
        ".gitignore",
        ".github/workflows/review.yml",
    }
    assert git(demo, "status", "--porcelain", "--ignored") == ""
    assert f"ref: {COMMIT}\n" in (demo / ".github/workflows/review.yml").read_text()


def test_each_branch_is_exactly_one_pull_request(demo):
    branches = git(demo, "branch", "--format=%(refname:short)").split()
    assert sorted(branches) == sorted(["main", *BRANCHES])
    for branch, case_id in BRANCHES.items():
        case = load_case(CASES / "tuning" / case_id)
        message = git(demo, "log", "--format=%B", f"main..{branch}").strip()
        assert message == f"{case.title}\n\n{case.description}"
        changed = git(demo, "diff", "--name-only", "main", branch).split()
        assert set(changed) == set(re.findall(r"^\+\+\+ b/(.+)$", case.patch.read_text(), re.M))


def test_the_demo_gives_nothing_away(demo):
    everything = git(demo, "log", "--all", "--patch", "--format=%B%D")
    for folder in case_folders():
        assert folder.name not in everything
        if folder.name not in BRANCHES.values():
            assert load_case(folder).title not in everything
    assert "test_hidden" not in everything
    for case_id in BRANCHES.values():
        hidden = CASES / "answers" / case_id / "test_hidden.py"
        if hidden.exists():
            names = re.findall(r"^def (test_\w+)", hidden.read_text(), re.M)
            assert names and not any(name in everything for name in names)


def test_an_existing_folder_is_left_alone(tmp_path):
    with pytest.raises(BuildError, match="already exists"):
        build(tmp_path, COMMIT)
    assert list(tmp_path.iterdir()) == []
