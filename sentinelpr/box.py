"""Run the tests of a project where they can do no harm (005 R5, R6).

Code from a pull request or from the model runs only here. It can read the project, Python and the
installed packages, and can write only to a folder that is deleted afterwards. It has no network,
no key and no second process. The box is the sandbox of macOS, with the rules in ``box.sb``.

It doesn't limit memory, or how many files of 10 MB are written before the time is up.
"""

import functools
import os
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

MAX_SECONDS = 60
MAX_OUTPUT_BYTES = 1_000_000
MAX_REPORT_BYTES = 10_000_000
_SANDBOX = Path("/usr/bin/sandbox-exec")
_RULES = Path(__file__).with_name("box.sb")
_PLUGIN = Path(__file__).with_name("box_plugin")
# The answer of the self-test. A program that doesn't start can't give it by accident.
_CLOSED = 42
# It tries to read a file outside, and the environment of our own program, which can hold the key.
# 1 and 49 are CTL_KERN and KERN_PROCARGS2 of macOS.
_SELF_TEST = f"""
import ctypes, os, sys
try:
    open(sys.argv[1]).read()
except PermissionError:
    data = ctypes.create_string_buffer(1_000_000)
    size = ctypes.c_size_t(len(data))
    name = (ctypes.c_int * 3)(1, 49, os.getppid())
    if ctypes.CDLL(None).sysctl(name, 3, data, ctypes.byref(size), None, 0) != 0:
        sys.exit({_CLOSED})
"""


class BoxError(Exception):
    """The box can't be used, so nothing ran in it."""


class TestResult(BaseModel):
    """What one test did. ``phase`` is where it failed: in the test itself or around it."""

    __test__ = False
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    outcome: Literal["passed", "failed", "skipped"]
    phase: Literal["setup", "call", "teardown"]
    error: str | None


class _Report(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tests: dict[str, TestResult]
    broken: list[str]


@dataclass(frozen=True)
class BoxRun:
    """The result of every test by name. With a problem, the run says nothing about the tests."""

    tests: Mapping[str, TestResult]
    output: str
    problem: str | None = None


def run_tests(project: Path, *targets: str, seconds: float = MAX_SECONDS) -> BoxRun:
    """Run the tests of a folder, or only some of its files. The folder can't be changed."""
    check_box()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        scratch = Path(temporary).resolve()
        report = scratch / "report.json"
        command = ["-m", "pytest", "-q", "-p", "box_report", "-p", "no:cacheprovider"]
        command += ["--rootdir", str(project.resolve()), "--", *targets]
        code, output, problem = _run(command, project.resolve(), scratch, seconds, report)
        if problem is None and code not in (0, 1):
            problem = f"The tests can't run (pytest stopped with code {code})"
        if problem is not None:
            return BoxRun({}, output, problem)
        try:
            result = _read_report(report)
        except (OSError, ValueError):
            return BoxRun({}, output, "The tests stopped without a result")
    if result.broken:
        return BoxRun({}, output, "A test file can't be loaded")
    return BoxRun(result.tests, output)


@functools.cache
def check_box() -> None:
    """Make sure that the box is there and closed. Otherwise raise BoxError."""
    if sys.platform != "darwin" or not _SANDBOX.exists():
        raise BoxError("The box works only on a Mac, so no code can be run here")
    with tempfile.TemporaryDirectory() as outside, tempfile.TemporaryDirectory() as temporary:
        secret = Path(outside).resolve() / "outside.txt"
        secret.write_text("outside", encoding="utf-8")
        scratch = Path(temporary).resolve()
        code, _, problem = _run(["-c", _SELF_TEST, str(secret)], scratch, scratch, 30)
    if problem or code != _CLOSED:
        raise BoxError("The box can't be started, or it isn't closed. Nothing was run")


def _run(
    arguments: Sequence[str],
    project: Path,
    scratch: Path,
    seconds: float,
    report: Path | None = None,
) -> tuple[int, str, str | None]:
    """Run Python in the box. Return its exit code, its output, and why it was stopped."""
    places = {
        "PYTHON": Path(sys.executable),
        "PYTHON_FILES": Path(sys.base_prefix).resolve(),
        "PACKAGES": Path(sys.prefix).resolve(),
        "PLUGIN": _PLUGIN.resolve(),
        "PROJECT": project,
        "SCRATCH": scratch,
    }
    rules = [part for name, path in places.items() for part in ("-D", f"{name}={path}")]
    # This is everything that the code can see of our environment.
    env = {
        "PATH": "/usr/bin",
        "HOME": str(scratch),
        "TMPDIR": str(scratch),
        "LC_ALL": "en_US.UTF-8",
        "PYTHONPATH": str(_PLUGIN),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    if report:
        env["BOX_REPORT"] = str(report)
    process = subprocess.Popen(
        [str(_SANDBOX), "-f", str(_RULES), *rules, sys.executable, *arguments],
        cwd=project,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        output, problem = _read_output(process, time.monotonic() + seconds, seconds)
    finally:
        # Also after an error of our own, such as Ctrl+C.
        _stop(process)
    return process.returncode, output.decode("utf-8", errors="replace"), problem


def _read_output(
    process: subprocess.Popen[bytes], end: float, seconds: float
) -> tuple[bytes, str | None]:
    """Read until the program ends, or reaches a limit."""
    assert process.stdout is not None
    too_long = f"The tests took more than {seconds:g} seconds"
    output = bytearray()
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while (left := end - time.monotonic()) > 0:
            if not selector.select(left):
                continue
            part = os.read(process.stdout.fileno(), 65_536)
            output += part
            if len(output) > MAX_OUTPUT_BYTES:
                return bytes(output[:MAX_OUTPUT_BYTES]), "The tests wrote too much output"
            if not part:
                break
    try:
        # A program can close its output and go on.
        process.wait(max(end - time.monotonic(), 0))
    except subprocess.TimeoutExpired:
        return bytes(output), too_long
    return bytes(output), None


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()
    if process.stdout:
        process.stdout.close()


def _read_report(path: Path) -> _Report:
    """Read what the plugin wrote. Code in the box could have put something else there."""
    # Without following a link out of the box, and without waiting for a pipe.
    place = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with open(place, "rb") as file:
        if not stat.S_ISREG(os.fstat(place).st_mode):
            raise ValueError("The report isn't a file")
        data = file.read(MAX_REPORT_BYTES + 1)
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("The report is too large")
    try:
        return _Report.model_validate_json(data)
    except ValidationError:
        raise ValueError("The report can't be read") from None
