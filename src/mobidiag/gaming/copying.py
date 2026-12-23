"""Copy files from a card, a mounted device or a console into a folder of this computer."""

from __future__ import annotations

import os
import shutil
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..net import Cancelled
from ..system import file_name
from ..tools import ToolError
from ..tools.media import CopyResult, FileProgress


@dataclass
class Item:
    """A file to copy: where it goes, how big it is, and how to write it."""

    relative: PurePosixPath
    size: int
    write: Callable[[Path], None]
    modified: float | None = None


def inside(folder: Path, relative: PurePosixPath) -> Path:
    """Names come from the console: keep them inside the folder."""
    parts = relative.parts
    if not parts or relative.is_absolute() or any(p in ("", ".", "..") or "/" in p or "\0" in p for p in parts):
        raise ToolError(f"The console sent an invalid file name: {str(relative)!r}")
    return folder.joinpath(*map(file_name, parts))


def from_disk(root: Path, files: Iterable[Path], stop: threading.Event) -> list[Item]:
    items = []
    for path in files:
        info = path.stat()
        items.append(
            Item(PurePosixPath(path.relative_to(root).as_posix()), info.st_size, _writer(path, stop), info.st_mtime)
        )
    return items


def _writer(source: Path, stop: threading.Event) -> Callable[[Path], None]:
    def write(target: Path) -> None:
        with source.open("rb") as data, target.open("wb") as out:
            while chunk := data.read(1 << 20):
                if stop.is_set():
                    raise Cancelled
                out.write(chunk)

    return write


def copy(items: list[Item], folder: Path, progress: FileProgress, stop: threading.Event) -> CopyResult:
    """Files already there with the same size are skipped, and nothing is ever replaced.

    A different file of the same name is kept beside the first one.
    """
    result = CopyResult()
    needed = sum(item.size for item in items)
    _check_space(folder, needed)
    for index, item in enumerate(items):
        if stop.is_set():
            raise Cancelled
        target = _free_name(inside(folder, item.relative), item.size)
        progress(index, len(items), item.relative.name)
        if target is None:
            result.skipped += 1
            continue
        part = target.with_name(target.name + ".part")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            item.write(part)
            if part.stat().st_size != item.size:
                raise OSError("the file is incomplete")
            if item.modified:
                os.utime(part, (item.modified, item.modified))
            part.replace(target)
        except Cancelled:
            part.unlink(missing_ok=True)
            raise
        except (OSError, ToolError):  # one unreadable file must not stop the others
            part.unlink(missing_ok=True)
            result.failed += 1
            continue
        result.copied += 1
        result.bytes += item.size
    progress(len(items), len(items), "")
    return result


def _free_name(target: Path, size: int) -> Path | None:
    """Where to write, or None when the same file is there already."""
    for number in range(1, 1000):
        path = target if number == 1 else target.with_name(f"{target.stem} ({number}){target.suffix}")
        try:
            if path.stat().st_size == size:
                return None
        except OSError:
            return path
    raise ToolError(f"Too many copies of {target.name}")


def _check_space(folder: Path, needed: int) -> None:
    place = folder
    while not place.is_dir() and place != place.parent:
        place = place.parent
    try:
        free = shutil.disk_usage(place).free
    except OSError:
        return
    if needed > free:
        raise ToolError(
            f"There is not enough room: up to {needed / 1e9:.1f} GB to copy and {free / 1e9:.1f} GB free in {place}."
        )
