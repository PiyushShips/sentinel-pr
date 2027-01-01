"""Loading a case and preparing the agent's folder (000 R5, R13)."""

import json
import shutil

import pytest

from sentinelpr.cases import (
    APP,
    CASES,
    CaseError,
    case_folders,
    load_case,
    prepare_folder,
)
from sentinelpr.diff import read_diff

CASE = CASES / "tuning" / "w3k7"


def test_the_agent_folder_has_the_change_and_no_answers(tmp_path):
    for folder in case_folders():
        prepared = prepare_folder(load_case(folder), tmp_path / folder.name)
        assert {path.name for path in prepared.iterdir()} == {"app", "change.patch", "pr.json"}
        names = {path.name for path in prepared.rglob("*")}
        assert not names & {"answer.json", "fix.patch", "test_hidden.py", "answers"}
        assert (prepared / "app/splitapp/cli.py").is_file()


def test_the_change_is_applied_to_a_copy(tmp_path):
    before = (APP / "splitapp/reports.py").read_text()
    prepare_folder(load_case(CASE), tmp_path / "agent")
    assert "def month_report" in (tmp_path / "agent/app/splitapp/reports.py").read_text()
    assert (APP / "splitapp/reports.py").read_text() == before


@pytest.mark.parametrize(
    "changes", [{"id": "other"}, {"title": " "}, {"description": 5}, {"kind": "clean"}]
)
def test_bad_pr_files_are_refused(tmp_path, changes):
    folder = shutil.copytree(CASE, tmp_path / CASE.name)
    data = json.loads((folder / "pr.json").read_text()) | changes
    (folder / "pr.json").write_text(json.dumps(data))
    with pytest.raises(CaseError):
        load_case(folder)


def test_read_diff_numbers_lines_after_the_change():
    diff = read_diff(
        "--- a/x.py\n+++ b/x.py\n@@ -1,3 +1,4 @@\n one\n-two\n+++ two\n+three\n four\n"
        "@@ -10 +11 @@\n--- old\n+new\n\\ No newline at end of file\n"
        "--- /dev/null\n+++ b/y.py\n@@ -0,0 +1 @@\n+first\n"
    )
    assert diff.added == {"x.py": {2, 3, 11}, "y.py": {1}}
    assert diff.removed_count == 2
    assert diff.changed_count == 6
