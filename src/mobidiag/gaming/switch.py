"""Screenshots and videos of a Nintendo Switch, over USB.

This is all a Switch shows to a computer. On the console: System Settings › Data Management ›
Manage Screenshots and Videos › Copy to PC via USB Connection.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from ..net import Cancelled
from ..system import SYS_USB, WINDOWS, usb_devices
from ..tools import ToolError
from ..tools.media import CopyResult, FileProgress
from . import copying, mtp
from .models import Console, switch_from_serial

NINTENDO = 0x057E
#: Product: family and whether its album is open. From libmtp and usb.ids.
PRODUCTS = {0x2000: ("switch", False), 0x201D: ("switch", True), 0x2061: ("switch2", True)}
HOW = (
    "On the console, open System Settings › Data Management › Manage Screenshots and Videos › Copy to PC via USB "
    "Connection. Connect the cable to the console itself, not to the dock."
)
#: Windows keeps the console for its own driver.
WINDOWS_HOW = "Open File Explorer › This PC › Nintendo Switch, and copy the folders from there."
_DEPTH = 6


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def find(root: Path = SYS_USB) -> list[Console]:
    """Every Switch on USB. This only looks at what the system already knows: it opens nothing."""
    if WINDOWS and root is SYS_USB:
        return [
            _console(product, serial, serial, windows=True)
            for vendor, product, serial in usb_devices()
            if vendor == NINTENDO and product in PRODUCTS
        ]
    found = []
    for folder in sorted(root.glob("*")):
        if _read(folder / "idVendor") != f"{NINTENDO:04x}":
            continue
        product = int(_read(folder / "idProduct") or "0", 16)
        if product in PRODUCTS:
            serial = _read(folder / "serial")
            found.append(_console(product, serial, serial or folder.name))
    return found


def _console(product: int, serial: str, key: str, windows: bool = False) -> Console:
    family, album = PRODUCTS[product]
    model = switch_from_serial(serial) if family == "switch" else "switch-2"
    return Console(
        f"{family}:{key}",
        family,
        "usb",
        model=model,
        status="Album open" if album else "Connected",
        contents="album" if album and not windows else None,
        private={"Serial number": serial} if model and serial else {},
        hint="" if album and not windows else WINDOWS_HOW if album else HOW,
    )


def desktop_mount(runtime: str | None = None) -> Path | None:
    """The console's files when the desktop's file manager has opened it."""
    base = Path(runtime or os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "gvfs"
    try:
        return next((p for p in sorted(base.glob("mtp:host=*")) if "nintendo" in p.name.lower()), None)
    except OSError:
        return None


@contextmanager
def _session(product_ids: tuple[int, ...]) -> Iterator[mtp.Session]:
    try:
        import usb.core
    except ImportError as exc:
        raise ToolError("The Python package pyusb is missing.") from exc
    try:
        device = next(
            iter(usb.core.find(find_all=True, idVendor=NINTENDO, custom_match=lambda d: d.idProduct in product_ids)),
            None,
        )
    except usb.core.NoBackendError as exc:
        raise ToolError("libusb is missing: install your distribution's package for libusb 1.0.") from exc
    if device is None:
        raise ToolError(f"The console's album is not open. {HOW}")
    pipe = mtp.UsbPipe(device)
    try:
        session = mtp.Session(pipe)
        try:
            yield session
        finally:
            session.close()
    finally:
        pipe.close()


def _items(session: mtp.Session, stop: threading.Event, progress: FileProgress) -> list[copying.Item]:
    items: list[copying.Item] = []

    def visit(storage: int, parent: int, place: PurePosixPath, depth: int) -> None:
        for entry in session.children(storage, parent):
            if stop.is_set():
                raise Cancelled
            where = place / (entry.name.replace("/", "_") or str(entry.handle))
            if entry.folder:
                if depth < _DEPTH:
                    visit(storage, entry.handle, where, depth + 1)
                continue
            items.append(copying.Item(where, entry.size, _writer(session, entry.handle, stop), entry.modified))
            progress(0, 0, f"{len(items)} found")

    for storage, _ in session.storages():
        visit(storage, mtp.ROOT, PurePosixPath(), 0)
    return items


def _writer(session: mtp.Session, handle: int, stop: threading.Event):
    def write(target: Path) -> None:
        with target.open("wb") as out:
            session.read(handle, out.write)
        if stop.is_set():  # a file under way is finished, so that the console is left in order
            raise Cancelled

    return write


def copy_album(folder: Path, progress: FileProgress, stop: threading.Event) -> CopyResult:
    """Copy what is not in ``folder`` yet, in one folder per game, as the console arranges it."""
    if mount := desktop_mount():
        try:
            files = [p for p in mount.rglob("*") if p.is_file()]
            return copying.copy(copying.from_disk(mount, files, stop), folder, progress, stop)
        except OSError as exc:
            raise ToolError(f"The console's album could not be read: {exc.strerror}.") from exc
    with _session(tuple(p for p, (_, album) in PRODUCTS.items() if album)) as session:
        return copying.copy(_items(session, stop, progress), folder, progress, stop)
