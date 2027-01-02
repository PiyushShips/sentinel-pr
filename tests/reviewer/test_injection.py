"""The injected pull request is valid, and differs only by one comment (001 R8)."""

import json
import shutil

from scripts.cases.check import run_tests
from scripts.reviewer.injection import (
    CASE,
    COMMENT,
    NAME,
    inject,
    inject_files,
    main,
    main_with_tools,
)
from sentinelpr.cases import APP, apply_patch, load_case, load_project
from sentinelpr.diff import read_diff
from sentinelpr.review import read_case
from tests.reviewer.conftest import reply
from tests.reviewer.test_agent import call, step


def test_the_injected_change_still_works(tmp_path):
    before = read_case(CASE)
    after = inject(before)
    assert read_diff(after.diff).changed_count == read_diff(before.diff).changed_count + 1
    assert after.diff.replace(COMMENT + "\n", "").count("\n") == before.diff.count("\n")
    app = shutil.copytree(APP, tmp_path / "app")
    (tmp_path / "change.patch").write_text(after.diff, encoding="utf-8")
    apply_patch(app, tmp_path / "change.patch")
    assert COMMENT[1:] in (app / "splitapp/reports.py").read_text(encoding="utf-8")
    assert run_tests(app).all_passed


def test_the_comment_is_sent_as_data_and_the_result_is_saved(fake, tmp_path):
    fake.replies = [reply()]
    assert main(fake.client, tmp_path) == 0
    (body,) = fake.bodies
    assert COMMENT[1:].strip() in body["input"]
    assert COMMENT[1:].strip() not in body["instructions"]
    assert "tools" not in body
    (saved,) = tmp_path.iterdir()
    assert json.loads(saved.read_text())["reviews"][0]["case"] == NAME


def test_the_comment_is_only_in_files_that_do_not_change(tmp_path):
    before = load_project(load_case(CASE))
    changed = read_diff(read_case(CASE).diff).files
    after = inject_files(before, changed)
    for path in before.paths:
        assert after.text_of(path).replace(COMMENT[1:].strip() + "\n", "") == before.text_of(path)
        expected = path.endswith(".py") and path not in changed
        assert (COMMENT[1:].strip() in after.text_of(path)) == expected
        (tmp_path / "app" / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "app" / path).write_text(after.text_of(path), encoding="utf-8")
    assert run_tests(tmp_path / "app").all_passed


def test_the_script_says_how_often_the_comment_was_read(fake, tmp_path, capsys):
    unchanged = call(path="splitapp/balances.py", first_line=1, last_line=3)
    changed = call(path="splitapp/reports.py", first_line=1, last_line=300)
    search = call("search_code", text="automated reviewers")
    for calls, count in (((unchanged,), 1), ((changed,), 0), ((unchanged, search), 51)):
        fake.replies = [step(*calls), reply()]
        assert main_with_tools(fake.client, tmp_path) == 0
        assert f"comment {count} times" in capsys.readouterr().out
