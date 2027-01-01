"""Read a unified diff, and show it with the line numbers of the changed files."""

import re
from dataclasses import dataclass

_HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class DiffError(Exception):
    """The diff can't be read."""


@dataclass(frozen=True)
class DiffLine:
    """One line of a diff. A removed line has no number, because it no longer exists."""

    kind: str
    number: int | None
    text: str


@dataclass(frozen=True)
class Block:
    """Lines of one file that are next to each other."""

    file: str
    lines: tuple[DiffLine, ...]

    def text_of(self, first: int, last: int) -> str:
        """Return the lines from ``first`` to ``last`` as they are after the change."""
        return "\n".join(
            line.text
            for line in self.lines
            if line.number is not None and first <= line.number <= last
        )


@dataclass(frozen=True)
class Diff:
    """Which lines a patch changes. Line numbers are the ones after the patch."""

    blocks: tuple[Block, ...]

    @property
    def files(self) -> set[str]:
        return {block.file for block in self.blocks}

    @property
    def added(self) -> dict[str, set[int]]:
        """Return the numbers of the added lines in each file that has any."""
        added: dict[str, set[int]] = {}
        for block in self.blocks:
            numbers = {line.number for line in block.lines if line.kind == "+"}
            if numbers:
                added.setdefault(block.file, set()).update(numbers)
        return added

    @property
    def removed_count(self) -> int:
        return sum(line.kind == "-" for block in self.blocks for line in block.lines)

    @property
    def changed_count(self) -> int:
        return sum(len(numbers) for numbers in self.added.values()) + self.removed_count

    def block_with(self, file: str, first: int, last: int) -> Block | None:
        """Return the block where both lines were added, if there is one."""
        for block in self.blocks:
            numbers = {line.number for line in block.lines if line.kind == "+"}
            if block.file == file and first in numbers and last in numbers:
                return block
        return None


def read_diff(text: str) -> Diff:
    """Read every block of a unified diff."""
    blocks: list[Block] = []
    lines: list[DiffLine] = []
    old_file = file = ""
    number = old_left = new_left = 0
    # Only "\n" ends a line of a diff. splitlines would also split at a form feed, for example.
    for row in text.removesuffix("\n").split("\n"):
        if old_left > 0 or new_left > 0:
            kind, content = row[:1], row[1:].removesuffix("\r")
            if kind == "+":
                lines.append(DiffLine("+", number, content))
            elif kind == "-":
                lines.append(DiffLine("-", None, content))
            elif kind == " " or row in ("", "\r"):
                lines.append(DiffLine(" ", number, content))
            elif kind == "\\":
                continue
            else:
                raise DiffError(f"Unexpected line in the diff: {row[:80]!r}")
            old_left -= kind != "+"
            new_left -= kind != "-"
            number += kind != "-"
            if old_left < 0 or new_left < 0:
                raise DiffError(f"A block of {file} has more lines than it says")
            if old_left == new_left == 0:
                blocks.append(Block(file, tuple(lines)))
                lines = []
        elif row.startswith("--- "):
            old_file = _file_name(row)
        elif row.startswith("+++ "):
            file = _file_name(row)
            if file == "/dev/null":
                file = old_file
        elif match := _HUNK.match(row):
            old_left = int(match[1] or 1)
            number = int(match[2])
            new_left = int(match[3] or 1)
    if old_left or new_left:
        raise DiffError("The diff ends in the middle of a block")
    return Diff(tuple(blocks))


def show_with_numbers(diff: Diff) -> str:
    """Show the diff with a number before every line that exists after the change."""
    rows = []
    file = None
    for block in diff.blocks:
        if block.file != file:
            file = block.file
            rows += ["", f"file: {file}"] if rows else [f"file: {file}"]
        else:
            rows.append("   ...")
        for line in block.lines:
            number = "" if line.number is None else line.number
            rows.append(f"{number:>6} {line.kind}" + (f" {line.text}" if line.text else ""))
    return "\n".join(rows)


def _file_name(row: str) -> str:
    """Return the file in a line such as ``+++ b/splitapp/cli.py``."""
    name = row[4:].removesuffix("\r").split("\t")[0]
    if name.startswith('"') and name.endswith('"'):
        # Git writes unusual names in quotes, with the bytes of each character as \303\251.
        name = name[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
        name = name.encode("latin-1", "replace").decode("utf-8", "replace")
    return name if name == "/dev/null" else re.sub(r"^[ab]/", "", name)
