"""A pytest plugin that runs inside the box. It limits files, and saves what each test did.

It is loaded before any code of the project, and a limit can't be raised again.
"""

import json
import os
import resource

MAX_FILE_BYTES = 10_000_000
resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_BYTES, MAX_FILE_BYTES))

_report_file = os.environ.pop("BOX_REPORT")
_tests = {}
_errors = {}
_broken = []


def pytest_collectreport(report):
    if report.failed:
        _broken.append(report.nodeid)


def pytest_runtest_makereport(item, call):
    if call.excinfo is not None:
        _errors[item.nodeid, call.when] = call.excinfo.type.__name__


def pytest_runtest_logreport(report):
    # A test that is expected to fail says nothing, so it counts as skipped.
    outcome = "skipped" if hasattr(report, "wasxfail") else report.outcome
    if report.when == "call" or outcome != "passed":
        error = _errors.get((report.nodeid, report.when)) if outcome == "failed" else None
        _tests[report.nodeid] = {"outcome": outcome, "phase": report.when, "error": error}


def pytest_sessionfinish():
    with open(_report_file, "w", encoding="utf-8") as file:
        json.dump({"tests": _tests, "broken": _broken}, file)
