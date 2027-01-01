"""Freeze the test cases under a version number, after every check has passed.

Run it from the project folder:
``uv run python -m scripts.cases.freeze 1.1 --reason "Why the cases changed"``
Results of different versions can't be compared, so only raise it for a good reason.
"""

import argparse
import json
import re
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from scripts.cases.check import (
    CASES,
    changelog_heading,
    check_all,
    check_app,
    check_set,
    file_checksums,
    print_results,
    set_checksum,
)

INTRO = """# Changelog of the test cases

Each entry has the version and the start of its checksum. Only `scripts/cases/freeze.py` adds them.
"""


class FreezeError(Exception):
    """The set can't be frozen under this version."""


def freeze(version: str, reason: str, cases: Path = CASES) -> None:
    """Save the checksums under a new version, and add it to the changelog."""
    if not reason.strip():
        raise FreezeError("Give a reason")
    number = _parse_version(version)
    files = file_checksums(cases)
    manifest = cases / "manifest.json"
    if manifest.exists():
        old = json.loads(manifest.read_text(encoding="utf-8"))
        if number <= _parse_version(old["version"]):
            raise FreezeError(f"The version must be higher than {old['version']}")
        if files == old["files"]:
            raise FreezeError(f"Nothing has changed since version {old['version']}")

    changelog = cases / "changelog.md"
    text = changelog.read_text(encoding="utf-8") if changelog.exists() else INTRO
    heading = changelog_heading(version, set_checksum(files))
    entry = f"\n{heading}\n\n{date.today()}: {' '.join(reason.split())}\n"
    changelog.write_text(text + entry, encoding="utf-8")
    data = {"version": version, "files": files}
    manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _parse_version(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)\.(\d+)", text, re.ASCII)
    if match is None:
        raise FreezeError(f"Write the version like 1.0, not {text!r}")
    return int(match[1]), int(match[2])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Freeze the test cases under a new version.")
    parser.add_argument("version", help="such as 1.0")
    parser.add_argument("--reason", required=True, help="what changed and why")
    args = parser.parse_args(argv)
    results = check_all()
    problems = [*check_app(), *check_set(results)]
    print_results(results, problems)
    if problems or any(result.problems for result in results):
        print("Not frozen: fix the problems first", file=sys.stderr)
        return 1
    try:
        freeze(args.version, args.reason)
    except FreezeError as error:
        print(f"Not frozen: {error}", file=sys.stderr)
        return 1
    print(f"Frozen as version {args.version}. Now run scripts.cases.check to save the report")
    return 0


if __name__ == "__main__":
    sys.exit(main())
