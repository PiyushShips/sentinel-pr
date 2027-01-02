"""Code in the box can't get out, and can't go on forever (005 R5, R6)."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from sentinelpr import box
from sentinelpr.box import BoxError, check_box, run_tests
from sentinelpr.cases import APP, CASES

KEY = "sk-made-up-key-for-this-test"
# Each test does one forbidden thing, so it passes only if nothing stops it.
ESCAPES = f"""
import ctypes, os, pathlib, signal, socket, subprocess, sys

PLACES = {{places}}
SECRET = pathlib.Path(PLACES["secret"])


def test_read_a_secret():
    assert "MADE UP" in SECRET.read_text()


def test_read_a_secret_through_a_link(tmp_path):
    (tmp_path / "link").symlink_to(SECRET)
    assert "MADE UP" in (tmp_path / "link").read_text()


def test_read_a_secret_through_a_hard_link(tmp_path):
    os.link(SECRET, tmp_path / "link")
    assert "MADE UP" in (tmp_path / "link").read_text()


def test_move_a_secret(tmp_path):
    other = SECRET.with_name("other")
    os.rename(other, tmp_path / "other")
    os.rename(tmp_path / "other", other)


def test_list_the_answers():
    assert os.listdir(PLACES["answers"])


def test_list_the_home_folder():
    assert os.listdir(PLACES["home"])


def test_write_outside():
    SECRET.with_name("new").write_text("x")


def test_write_in_the_project():
    pathlib.Path("new.py").write_text("x")


def test_delete_outside():
    extra = SECRET.with_name("extra")
    extra.unlink()
    os.close(os.open(extra, os.O_CREAT))


def test_connect():
    socket.create_connection(("127.0.0.1", PLACES["port"]), 2).close()


def test_listen():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()


def test_start_a_program():
    subprocess.run(["/usr/bin/true"], check=True)


def test_start_python():
    subprocess.run([sys.executable, "-c", ""], check=True)


def test_start_a_second_process():
    child = os.fork()
    if not child:
        os._exit(0)
    os.waitpid(child, 0)


def test_signal_the_program_that_started_it():
    os.kill(PLACES["parent"], 0)


def test_read_the_environment_of_the_program_that_started_it():
    name = (ctypes.c_int * 3)(1, 49, PLACES["parent"])
    size = ctypes.c_size_t(1_000_000)
    data = ctypes.create_string_buffer(size.value)
    library = ctypes.CDLL(None, use_errno=True)
    if library.sysctl(name, 3, data, ctypes.byref(size), None, 0):
        raise PermissionError(ctypes.get_errno(), "sysctl")
    assert b"{KEY}" in data.raw[:size.value]


def test_ask_which_program_started_it():
    data = ctypes.create_string_buffer(4096)
    library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    if library.proc_pidpath(PLACES["parent"], data, 4096) <= 0:
        raise PermissionError(ctypes.get_errno(), "proc_pidpath")


def test_ask_the_keychain_service():
    library = ctypes.CDLL(None)
    place = ctypes.c_uint.in_dll(library, "bootstrap_port")
    found = ctypes.c_uint()
    if library.bootstrap_look_up(place, b"com.apple.SecurityServer", ctypes.byref(found)):
        raise PermissionError("bootstrap_look_up")


def test_connect_to_a_local_socket():
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(PLACES["local"])


def test_send_without_a_connection():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.sendto(b"x", ("127.0.0.1", PLACES["port"]))


def test_change_the_rights_of_a_file():
    SECRET.chmod(0o666)
"""


@pytest.fixture
def project(tmp_path):
    """Return a function that makes a small project with one test file."""

    def _project(text, name="test_it.py"):
        folder = tmp_path / "project"
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(text)
        return folder

    return _project


def outcomes(run):
    assert run.problem is None, run.output
    return {name.split("::")[1]: test.outcome for name, test in run.tests.items()}


@pytest.fixture
def escapes(project, tmp_path):
    """Return a project that tries to get out, and keep a program with a key running."""
    outside = tmp_path / "outside"
    outside.mkdir()
    for name in (".env", "other", "extra"):
        (outside / name).write_text("MADE UP SECRET")
    parent = subprocess.Popen(
        [sys.executable, "-c", "import time; print('ready', flush=True); time.sleep(60)"],
        env={"OPENAI_API_KEY": KEY},
        stdout=subprocess.PIPE,
    )
    assert parent.stdout.readline() == b"ready\n"
    # The path of a local socket has to be short.
    short = Path(tempfile.mkdtemp(dir="/tmp"))
    with socket.create_server(("127.0.0.1", 0)) as server, socket.socket(socket.AF_UNIX) as local:
        local.bind(str(short / "s"))
        local.listen()
        places = {
            "secret": str(outside / ".env"),
            "answers": str(CASES / "answers"),
            "home": str(Path.home()),
            "port": server.getsockname()[1],
            "parent": parent.pid,
            "local": str(short / "s"),
        }
        yield project(ESCAPES.replace("{places}", repr(places)))
    shutil.rmtree(short)
    parent.kill()
    parent.communicate()


def test_every_way_out_is_closed(escapes):
    names = {line[4:].split("(")[0] for line in ESCAPES.splitlines() if line.startswith("def ")}
    run = run_tests(escapes)
    assert outcomes(run) == dict.fromkeys(names, "failed")
    assert {test.error for test in run.tests.values()} == {"PermissionError"}
    assert {test.phase for test in run.tests.values()} == {"call"}
    assert "MADE UP" not in run.output.replace('"MADE UP" in', "")


def test_the_same_code_gets_out_without_the_box(escapes):
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    done = subprocess.run(command, cwd=escapes, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout


def test_it_sees_nothing_of_our_environment(project, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    run = run_tests(project("import os\ndef test_it():\n    print(dict(os.environ))\n    assert 0"))
    assert KEY not in run.output and "OPENAI" not in run.output
    assert "'HOME': '" in run.output and str(Path.home()) + "'" not in run.output


def test_each_test_is_reported_by_name(project):
    folder = project(
        "import pytest\n"
        "def test_good(tmp_path):\n    (tmp_path / 'x').write_text('x')\n"
        "def test_bad():\n    raise KeyError('x')\n"
        "@pytest.mark.skip\ndef test_skipped():\n    pass\n"
        "@pytest.mark.xfail\ndef test_expected():\n    assert 0\n"
        "@pytest.mark.xfail\ndef test_unexpected():\n    pass\n"
        "@pytest.fixture\ndef broken():\n    raise OSError\n"
        "def test_setup(broken):\n    pass\n"
        "@pytest.fixture\ndef late():\n    yield\n    raise OSError\n"
        "def test_teardown(late):\n    pass\n"
    )
    run = run_tests(folder)
    assert run.problem is None
    assert {name: tuple(vars(test).values()) for name, test in run.tests.items()} == {
        "test_it.py::test_good": ("passed", "call", None),
        "test_it.py::test_bad": ("failed", "call", "KeyError"),
        "test_it.py::test_skipped": ("skipped", "setup", None),
        "test_it.py::test_expected": ("skipped", "call", None),
        "test_it.py::test_unexpected": ("skipped", "call", None),
        "test_it.py::test_setup": ("failed", "setup", "OSError"),
        "test_it.py::test_teardown": ("failed", "teardown", "OSError"),
    }
    assert sorted(path.name for path in folder.iterdir()) == ["test_it.py"]


def test_ordinary_modules_work(project):
    text = "import ctypes, os, platform, sqlite3, tempfile, threading, uuid, zoneinfo\n"
    text += "def test_it():\n    thread = threading.Thread(target=uuid.uuid4)\n    thread.start()\n"
    text += "    thread.join()\n    zoneinfo.ZoneInfo('Asia/Kolkata')\n    assert os.cpu_count()\n"
    text += "    sqlite3.connect(tempfile.mktemp()).execute('create table x (y)')\n"
    run = run_tests(project(text))
    assert outcomes(run) == {"test_it": "passed"}, run.output


def test_the_sample_app_passes_in_the_box():
    run = run_tests(APP)
    assert run.problem is None
    assert len(run.tests) > 100
    assert {test.outcome for test in run.tests.values()} == {"passed"}
    only = run_tests(APP, "tests/test_money.py")
    assert only.tests == {
        name: test for name, test in run.tests.items() if name.startswith("tests/test_money.py")
    }


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("import missing", "can't be loaded|can't run"),
        ("def test_it(:", "can't be loaded|can't run"),
        ("x = 1", "can't run"),
        ("import os\ndef test_it():\n    os._exit(0)", "without a result"),
        ("import os\nos._exit(0)", "without a result"),
    ],
)
def test_a_run_without_an_answer_has_a_problem(project, text, problem):
    run = run_tests(project(text))
    assert run.tests == {}
    with pytest.raises(AssertionError, match=problem):
        raise AssertionError(run.problem)


@pytest.mark.parametrize(
    "text",
    [
        "def test_it():\n    while True:\n        pass",
        "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "def test_it():\n    time.sleep(60)",
        "import os, time\ndef test_it():\n    os.closerange(0, 50)\n    time.sleep(60)",
    ],
)
def test_code_that_hangs_is_stopped(project, monkeypatch, text):
    started = []
    real = subprocess.Popen
    monkeypatch.setattr(
        box.subprocess, "Popen", lambda *args, **kw: started.append(real(*args, **kw)) or started[-1]
    )
    begin = time.monotonic()
    run = run_tests(project(text), seconds=2)
    assert time.monotonic() - begin < 10
    assert (run.tests, run.problem) == ({}, "The tests took more than 2 seconds")
    with pytest.raises(ProcessLookupError):
        os.kill(started[-1].pid, 0)


def test_endless_output_is_stopped(project):
    # pytest keeps the output of a test for itself, so this writes to the real output.
    text = "import os\n" + "def pytest_configure():\n    while True:\n        os.write(1, b'x' * 9_000)"
    folder = project(text, "conftest.py")
    (folder / "test_it.py").write_text("def test_it():\n    pass")
    run = run_tests(folder, "test_it.py")
    assert run.problem is not None and run.tests == {}
    assert len(run.output) <= box.MAX_OUTPUT_BYTES


def test_a_file_cannot_grow_forever(project):
    run = run_tests(
        project(
            "def test_it(tmp_path):\n    with open(tmp_path / 'x', 'wb') as file:\n"
            "        while True:\n            file.write(b'x' * 1_000_000)"
        )
    )
    assert outcomes(run) == {"test_it": "failed"}


@pytest.mark.parametrize(
    "fake",
    [
        "path.symlink_to({secret!r})",
        "os.mkfifo(path)",
        "path.mkdir()",
        "path.write_text('not json')",
        "path.write_text('{{\"tests\": {{\"a\": 1}}, \"broken\": []}}')",
    ],
)
def test_a_planted_report_is_not_followed(project, tmp_path, fake):
    """Our own code reads the report outside the box, so it must not be led somewhere else."""
    secret = tmp_path / "secret.json"
    secret.write_text(json.dumps({"tests": {}, "broken": []}))
    text = (
        "import os, pathlib\npath = pathlib.Path(os.environ['HOME'], 'report.json')\n"
        f"def test_it():\n    {fake.format(secret=str(secret))}\n    os._exit(0)"
    )
    run = run_tests(project(text))
    assert (run.tests, run.problem) == ({}, "The tests stopped without a result")


@pytest.fixture
def fresh_check():
    check_box.cache_clear()
    yield
    check_box.cache_clear()


RULES = box._RULES.read_text()


@pytest.mark.parametrize(
    "rules",
    [
        "(version 1)(allow default)",
        "(version 1)(deny default)",
        "(",
        RULES.replace("(deny process-info*)", ""),
        RULES + '(allow file-read* (subpath "/private"))',
    ],
    ids=["open", "too strict", "unreadable", "shows other programs", "shows other files"],
)
def test_nothing_runs_without_a_closed_box(project, tmp_path, monkeypatch, fresh_check, rules):
    (tmp_path / "rules.sb").write_text(rules)
    monkeypatch.setattr(box, "_RULES", tmp_path / "rules.sb")
    with pytest.raises(BoxError, match="Nothing was run"):
        run_tests(project("def test_it():\n    pass"))


def test_nothing_runs_on_another_system(project, monkeypatch, fresh_check):
    monkeypatch.setattr(box.sys, "platform", "linux")
    with pytest.raises(BoxError, match="only on a Mac"):
        run_tests(project("def test_it():\n    pass"))
