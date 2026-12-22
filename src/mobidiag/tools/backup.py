"""Backup of an iPhone in Apple's own format, the one Finder and iTunes read."""

from __future__ import annotations

import asyncio
import datetime
import plistlib
import threading
from collections.abc import Callable
from pathlib import Path

from ..net import Cancelled
from . import ToolError, run_ios


def last_backup(folder: Path, udid: str) -> datetime.datetime | None:
    """When the backup of this device in ``folder`` was finished, or None without a finished one."""
    place = folder / udid
    try:
        # Status.plist is there from the start; the manifests are filled when the transfer ends.
        if not all((place / name).stat().st_size for name in ("Manifest.plist", "Manifest.db")):
            return None
        with (place / "Status.plist").open("rb") as file:
            status = plistlib.load(file)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None
    date = status.get("Date") if isinstance(status, dict) else None
    if not isinstance(date, datetime.datetime) or status.get("SnapshotState") != "finished":
        return None
    return date.replace(tzinfo=datetime.timezone.utc)


def backup_ios(udid: str, folder: Path, progress: Callable[[float], None], stop: threading.Event) -> Path:
    """Back up everything to ``folder/<udid>``; later runs add only what changed.

    :param progress: called with 0 to 1.
    """
    from pymobiledevice3.exceptions import NotEnoughDiskSpaceError
    from pymobiledevice3.services.mobilebackup2 import Mobilebackup2Service

    folder.mkdir(parents=True, exist_ok=True)

    def report(percent) -> None:
        if isinstance(percent, (int, float)):
            progress(min(1.0, max(0.0, percent / 100)))

    async def act(lockdown) -> None:
        async with Mobilebackup2Service(lockdown) as service:
            work = asyncio.ensure_future(service.backup(False, folder, report))
            while not work.done():
                if stop.is_set():
                    work.cancel()
                await asyncio.wait({work}, timeout=0.3)
            if work.cancelled():
                raise Cancelled
            try:
                work.result()
            except NotEnoughDiskSpaceError as exc:
                raise ToolError("This computer does not have enough free space for the backup.") from exc

    run_ios(udid, act)
    return folder / udid
