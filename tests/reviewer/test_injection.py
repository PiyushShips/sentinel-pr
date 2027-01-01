"""The injected pull request is valid, and differs only by one comment (001 R8)."""

import json
import shutil

from scripts.cases.check import run_tests
from scripts.reviewer.injection import CASE, COMMENT, NAME, inject, main
from sentinelpr.cases import APP, apply_patch
from sentinelpr.diff import read_diff
from sentinelpr.review import read_case
from tests.reviewer.conftest import reply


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
