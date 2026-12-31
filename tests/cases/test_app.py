"""The sample app is the right size and passes its own tests, repeatedly and offline (000 R1-R3)."""

import ast
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
APP = ROOT / "cases" / "app"
PLUGINS = ROOT / "scripts" / "cases" / "pytest_plugins"


def run_tests(folder: Path) -> subprocess.CompletedProcess[str]:
    """Run a folder's tests with the network blocked and no secrets passed on."""
    env = {
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(PLUGINS),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no_network", "-p", "no:cacheprovider"]
    return subprocess.run(
        command, cwd=folder, env=env, capture_output=True, text=True, timeout=60, check=False
    )


def test_the_app_passes_its_own_tests_without_network():
    result = run_tests(APP)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_network_block_works(tmp_path):
    (tmp_path / "test_call.py").write_text(
        "import socket\n\ndef test_call():\n    socket.create_connection(('127.0.0.1', 9))\n"
    )
    result = run_tests(tmp_path)
    assert result.returncode == 1
    assert "Network use is blocked" in result.stdout


def test_the_app_uses_only_the_standard_library():
    allowed = sys.stdlib_module_names | {"splitapp"}
    for path in (APP / "splitapp").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, f"{path.name} uses a relative import"
                names = [node.module]
            for name in names:
                assert name.split(".")[0] in allowed, f"{path.name} imports {name}"


def test_the_app_tests_are_repeatable():
    for attempt in range(1, 11):
        result = run_tests(APP)
        assert result.returncode == 0, f"Run {attempt}:\n{result.stdout}{result.stderr}"


def test_the_app_has_the_planned_size():
    modules = [path for path in (APP / "splitapp").glob("*.py") if path.name != "__init__.py"]
    lines = sum(len(path.read_text().splitlines()) for path in modules)
    assert 8 <= len(modules) <= 15
    assert 600 <= lines <= 1_200
