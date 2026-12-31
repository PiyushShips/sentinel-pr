"""A pytest plugin that saves why each test failed, for the case checker."""

import json
import os
from pathlib import Path

_result = {"collection_errors": 0, "passed": 0, "failures": []}


def pytest_collectreport(report):
    if report.failed:
        _result["collection_errors"] += 1


def pytest_runtest_makereport(item, call):
    if call.excinfo is not None:
        _result["failures"].append(
            {"test": item.name, "phase": call.when, "error": call.excinfo.type.__name__}
        )
    elif call.when == "call":
        _result["passed"] += 1


def pytest_sessionfinish():
    Path(os.environ["OUTCOMES_FILE"]).write_text(json.dumps(_result))
