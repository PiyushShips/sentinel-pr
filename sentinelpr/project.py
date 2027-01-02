"""The files of a project, and the two tools that let the agent look at them.

All files are loaded before the first request. The tools only look in that copy. They never open a
path that the model wrote, so they can't leave the project and can't change anything.
"""

import gzip
import io
import os
import tarfile
import zlib
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

MAX_FILES = 2_000
MAX_FILE_BYTES = 200_000
MAX_TOTAL_BYTES = 20_000_000
# A small archive can unpack to a huge one. This counts everything, also what is left out.
MAX_UNPACKED_BYTES = 200_000_000
MAX_LINE_CHARACTERS = 300
_CUT = " [line cut]"


class ProjectError(Exception):
    """The project can't be loaded."""


@dataclass(frozen=True)
class ToolResult:
    """What a tool gives back. ``lines`` counts only the lines of files, not our own messages."""

    text: str
    lines: int = 0
    shortened: bool = False
    problem: str | None = None


class Project:
    """Every file that the agent may read, by its path from the top of the project."""

    def __init__(self, files: dict[str, str]):
        self._files = {path: _split(files[path]) for path in sorted(files)}

    @classmethod
    def load(cls, folder: Path) -> "Project":
        """Load the text files of a folder. Links, hidden files and very large files are left out."""
        return cls._collect((name, _read(path)) for path, name in _visible_files(folder))

    @classmethod
    def from_archive(cls, data: bytes) -> "Project":
        """Load the same kind of files from a ``.tar.gz`` of GitHub. Nothing is written to disk."""
        try:
            return cls._collect(_archived_files(data))
        except (tarfile.TarError, EOFError, OSError, ValueError, zlib.error) as error:
            raise ProjectError("The archive of the project can't be read") from error

    @classmethod
    def _collect(cls, found: Iterable[tuple[str, bytes | None]]) -> "Project":
        """Keep the files that are text, within the limits. ``None`` is a file that is too large."""
        files: dict[str, str] = {}
        total = 0
        for name, data in found:
            text = None if data is None else _as_text(data)
            if data is None or text is None:
                continue
            total += len(data)
            if len(files) == MAX_FILES or total > MAX_TOTAL_BYTES:
                raise ProjectError(
                    f"The project is too large. The limits are {MAX_FILES:,} files "
                    f"and {MAX_TOTAL_BYTES:,} bytes"
                )
            files[name] = text
        return cls(files)

    @property
    def paths(self) -> tuple[str, ...]:
        return tuple(self._files)

    def text_of(self, path: str) -> str:
        """Return a whole file, for our own scripts. The agent has only the two tools below."""
        return "".join(f"{line}\n" for line in self._files[path])

    def read_file(
        self, path: str, first_line: int, last_line: int, max_lines: int, max_characters: int
    ) -> ToolResult:
        """Return some lines of a file, with their numbers."""
        lines = self._files.get(path)
        if lines is None:
            return _problem("There is no such file. Use a path from the list of files")
        if not lines:
            return ToolResult("The file is empty.")
        if first_line < 1 or last_line < first_line:
            return _problem("The first line must be at least 1, and not after the last line")
        if first_line > len(lines):
            return _problem(f"The file has only {len(lines)} lines")
        last = min(last_line, len(lines))
        rows = [f"{number} {lines[number - 1]}" for number in range(first_line, last + 1)]
        kept = _fit(rows[:max_lines], max_characters)
        shortened = len(kept) < len(rows)
        if not kept:
            return _problem("There is no room left for this line", shortened=True)
        shown = f"Lines {first_line}-{first_line + len(kept) - 1} of {len(lines)}."
        if shortened:
            shown += f" Shortened. Ask again from line {first_line + len(kept)} for more."
        return ToolResult("\n".join([shown, *kept]), len(kept), shortened)

    def search_code(self, text: str, max_lines: int, max_characters: int) -> ToolResult:
        """Return every line that has this exact text. Upper and lower case are the same."""
        if not text.strip() or "\n" in text or "\r" in text:
            return _problem("The text to search for must be one line, and can't be empty")
        wanted = text.casefold()
        rows = [
            f"{path}:{number}: {_short(line)}"
            for path, lines in self._files.items()
            for number, line in enumerate(lines, 1)
            if wanted in line.casefold()
        ]
        if not rows:
            return ToolResult("No line has this text.")
        kept = _fit(rows[:max_lines], max_characters)
        shortened = len(kept) < len(rows)
        if not kept:
            return _problem("There is no room left for the results", shortened=True)
        shown = f"{len(kept)} of {len(rows)} lines with this text."
        if shortened:
            shown += " Shortened. Search for a longer text to get fewer."
        return ToolResult("\n".join([shown, *kept]), len(kept), shortened)


def _visible_files(folder: Path) -> Iterator[tuple[Path, str]]:
    """Return each normal file and its path in the project, in a fixed order."""
    for parent, folders, names in os.walk(folder, onerror=_refuse, followlinks=False):
        folders[:] = sorted(name for name in folders if not name.startswith("."))
        for name in sorted(names):
            path = Path(parent, name)
            inside = path.relative_to(folder).as_posix()
            if not _is_visible(inside):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            yield path, inside


def _is_visible(path: str) -> bool:
    """Say whether a path is inside the project and not hidden. ``..`` starts with a dot too."""
    # A name with a line break could pretend to be more than one file.
    return path.isprintable() and all(
        part and not part.startswith(".") for part in path.split("/")
    )


class _Unpacked(io.RawIOBase):
    """The unpacked archive. It stops with an error when too much comes out."""

    def __init__(self, data: bytes):
        self._file = gzip.GzipFile(fileobj=io.BytesIO(data))
        self._left = MAX_UNPACKED_BYTES

    def read(self, size: int = -1) -> bytes:
        # Never everything at once, whatever is asked for.
        data = self._file.read(size if 0 <= size <= self._left else self._left + 1)
        self._left -= len(data)
        if self._left < 0:
            raise ProjectError(
                f"The project is too large. The limit is {MAX_UNPACKED_BYTES:,} bytes unpacked"
            )
        return data


def _archived_files(data: bytes) -> Iterator[tuple[str, bytes | None]]:
    """Return each normal file. GitHub puts all of them in one folder, which isn't in the path."""
    with tarfile.open(fileobj=_Unpacked(data), mode="r|") as archive:
        for member in archive:
            top, _, inside = member.name.partition("/")
            if not member.isreg() or not _is_visible(top) or not _is_visible(inside):
                continue
            if member.size > MAX_FILE_BYTES:
                yield inside, None
                continue
            file = archive.extractfile(member)
            yield inside, None if file is None else file.read()


def _refuse(error: OSError) -> None:
    raise ProjectError("A folder of the project can't be read") from error


def _read(path: Path) -> bytes | None:
    """Return the content, or None if the file is too large."""
    try:
        with path.open("rb") as file:
            data = file.read(MAX_FILE_BYTES + 1)
    except OSError as error:
        raise ProjectError("A file of the project can't be read") from error
    return data if len(data) <= MAX_FILE_BYTES else None


def _as_text(data: bytes) -> str | None:
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _split(text: str) -> tuple[str, ...]:
    """Split at line breaks only, so that the numbers are the same as in the diff."""
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return tuple(line.removesuffix("\r") for line in lines)


def _fit(rows: Sequence[str], max_characters: int) -> list[str]:
    """Keep whole rows, as long as there is room."""
    kept: list[str] = []
    used = 0
    for row in rows:
        used += len(row) + 1
        if used > max_characters:
            break
        kept.append(row)
    return kept


def _short(line: str) -> str:
    return line if len(line) <= MAX_LINE_CHARACTERS else line[:MAX_LINE_CHARACTERS] + _CUT


def _problem(text: str, shortened: bool = False) -> ToolResult:
    return ToolResult(f"{text}.", shortened=shortened, problem=text)
