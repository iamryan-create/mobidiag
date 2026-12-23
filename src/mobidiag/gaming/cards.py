"""Consoles that keep their files where a PC can read them: PSP, Nintendo 3DS and a Switch card.

A PSP connected with "USB Connection" and an SD card in a reader both appear as a disk. Which
console it belongs to follows from the folders in it.
"""

from __future__ import annotations

import re
import shutil
import struct
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ..system import WINDOWS, windows_disks
from ..tools import ToolError
from ..tools.media import CopyResult, FileProgress
from . import copying
from .models import Console

MOUNTS = Path("/proc/self/mounts")
_FILESYSTEMS = {"vfat", "exfat", "fuseblk", "msdos", "texfat"}


@dataclass
class Save:
    title: str
    detail: str
    bytes: int
    modified: float
    icon: Path | None = None


@dataclass
class Part:
    """Something on the card that can be copied."""

    id: str
    title: str
    icon: str
    roots: list[Path] = field(default_factory=list)
    files: int = 0
    bytes: int = 0
    #: Saves change without changing size or name, so every copy gets a folder of its own.
    dated: bool = False
    note: str = ""


@dataclass
class Card:
    root: Path
    total: int = 0
    free: int = 0
    parts: list[Part] = field(default_factory=list)
    saves: list[Save] = field(default_factory=list)


def mounted(mounts: Path = MOUNTS) -> list[Path]:
    """Where the disks with a card's file system are mounted."""
    if WINDOWS and mounts is MOUNTS:
        return windows_disks()
    try:
        lines = mounts.read_text(encoding="utf-8", errors="surrogateescape").splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        fields = line.split(" ")
        if len(fields) >= 3 and fields[2] in _FILESYSTEMS:
            # Spaces and a few others are written as octal numbers.
            found.append(Path(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), fields[1])))
    return found


def find(mounts: Path = MOUNTS) -> list[Console]:
    consoles = []
    for root in mounted(mounts):
        for recognise in (_psp, _3ds, _switch):
            try:
                console = recognise(root)
            except OSError:  # pulled out while it was being read
                console = None
            if console is not None:
                consoles.append(console)
    return consoles


def _child(folder: Path, name: str) -> Path | None:
    """FAT ignores case, but not every driver does."""
    try:
        return next((p for p in folder.iterdir() if p.name.lower() == name.lower() and p.is_dir()), None)
    except OSError:
        return None


def _walk(folder: Path) -> Iterator[Path]:
    """Every file below, skipping links and what cannot be read."""
    try:
        entries = sorted(folder.iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.is_symlink():
            continue
        if entry.is_dir():
            yield from _walk(entry)
        elif entry.is_file():
            yield entry


def _measure(folder: Path) -> tuple[int, int, float]:
    """Files, bytes and the last change."""
    count, size, modified = 0, 0, 0.0
    for path in _walk(folder):
        try:
            info = path.stat()
        except OSError:
            continue
        count, size, modified = count + 1, size + info.st_size, max(modified, info.st_mtime)
    return count, size, modified


def _add(card: Card, part: Part, roots: list[Path | None]) -> None:
    part.roots = [root for root in roots if root is not None]
    for root in part.roots:
        files, size, _ = _measure(root)
        part.files, part.bytes = part.files + files, part.bytes + size
    if part.files:
        card.parts.append(part)


def _console(root: Path, card: Card, family: str, name: str) -> Console:
    usage = shutil.disk_usage(root)
    card.total, card.free = usage.total, usage.free
    return Console(f"{family}:{root}", family, "card", name=name, status="Connected", contents=card)


# --- PSP ---


def _psp(root: Path) -> Console | None:
    psp = _child(root, "PSP")
    if psp is None:
        return None
    card = Card(root)
    saves = _child(psp, "SAVEDATA")
    note = "Copy a folder back to PSP/SAVEDATA to restore a save."
    _add(card, Part("saves", "Saved games", "save", dated=True, note=note), [saves])
    _add(card, Part("photos", "Photos", "images"), [_child(root, "PICTURE"), _child(psp, "PHOTO")])
    _add(card, Part("videos", "Videos", "play"), [_child(root, "VIDEO")])
    _add(card, Part("music", "Music", "music"), [_child(root, "MUSIC"), _child(psp, "MUSIC")])
    card.saves = psp_saves(saves) if saves else []
    return _console(root, card, "psp", "")


def psp_saves(folder: Path) -> list[Save]:
    found = []
    for entry in sorted(folder.iterdir()):
        if not entry.is_dir() or entry.is_symlink():
            continue
        try:
            with (entry / "PARAM.SFO").open("rb") as file:
                fields = parse_sfo(file.read(1 << 16))
        except (OSError, ValueError):
            fields = {}
        _, size, modified = _measure(entry)
        icon = entry / "ICON0.PNG"
        title = _line(fields.get("TITLE")) or entry.name
        detail = _line(fields.get("SAVEDATA_TITLE")) or (entry.name if title != entry.name else "")
        found.append(Save(title, detail, size, modified, icon if icon.is_file() else None))
    return sorted(found, key=lambda save: save.modified, reverse=True)


def _line(value: object) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def parse_sfo(data: bytes) -> dict[str, str | int]:
    """A PARAM.SFO file: a table of names and values that Sony puts beside games and saves."""
    try:
        magic, _version, keys, values, count = struct.unpack_from("<4s4I", data)
        if magic != b"\0PSF" or count > 256:
            raise ValueError("not a PARAM.SFO file")
        fields: dict[str, str | int] = {}
        for index in range(count):
            key, kind, length, _room, offset = struct.unpack_from("<HHIII", data, 20 + 16 * index)
            name = data[keys + key : data.index(b"\0", keys + key)].decode("ascii", errors="replace")
            raw = data[values + offset : values + offset + length]
            if kind == 0x0404:
                fields[name] = struct.unpack("<I", raw)[0]
            elif kind in (0x0204, 0x0004):
                fields[name] = raw.split(b"\0")[0].decode("utf-8", errors="replace")
        return fields
    except (struct.error, IndexError) as exc:
        raise ValueError("a damaged PARAM.SFO file") from exc


# --- Nintendo 3DS ---


def _3ds(root: Path) -> Console | None:
    system = _child(root, "Nintendo 3DS")
    if system is None:
        return None
    card = Card(root)
    # Nintendo 3DS/<console>/<card>/title/<kind>/<game>/data
    data = [p for p in system.glob("*/*/title/*/*/data") if p.is_dir()]
    extra = [p for p in system.glob("*/*/extdata") if p.is_dir()]
    note = (
        "The console encrypts these files: they work again only on this same console and card. "
        "Saves of cartridges are in the cartridges, not here."
    )
    _add(card, Part("saves", "Saves of installed games", "save", dated=True, note=note), [*data, *extra])
    homebrew = _child(root, "3ds")
    tools = [_child(homebrew, name) for name in ("Checkpoint", "JKSV", "JKSM")] if homebrew else []
    _add(card, Part("exports", "Saves exported on the console", "archive", dated=True), [*tools, _child(root, "JKSV")])
    _add(card, Part("photos", "Photos and videos", "images"), [_child(root, "DCIM")])
    return _console(root, card, "3ds", "")


# --- Nintendo Switch ---


def _switch(root: Path) -> Console | None:
    system = _child(root, "Nintendo")
    album = _child(system, "Album") if system else None
    if system is None or (album is None and _child(system, "Contents") is None):
        return None
    card = Card(root)
    note = "Only what was saved on the microSD card. Saved games are inside the console and never on the card."
    _add(card, Part("photos", "Screenshots and videos", "images", note=note), [album])
    return _console(root, card, "switch", "")


def copy_part(
    card: Card, part: Part, folder: Path, progress: FileProgress, stop: threading.Event, now: float | None = None
) -> tuple[Path, CopyResult]:
    """Copy into ``folder``, keeping the card's own folders. Returns where it went."""
    if not card.root.is_dir() or not any(root.is_dir() for root in part.roots):
        raise ToolError("The card is no longer connected.")
    if part.dated:
        folder = folder / time.strftime(f"{part.title} %Y-%m-%d %H.%M.%S", time.localtime(now))
    try:
        files = [path for root in part.roots for path in _walk(root)]
        items = copying.from_disk(card.root, files, stop)
    except OSError as exc:
        raise ToolError(f"The card could not be read: {exc.strerror}.") from exc
    return folder, copying.copy(items, folder, progress, stop)
