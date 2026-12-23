"""Screenshots, and copying photos and videos to the computer."""

from __future__ import annotations

import os
import re
import shlex
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..net import Cancelled
from ..system import file_name
from . import ToolError, android_device, run_ios

_ANDROID_FOLDERS = ("/storage/emulated/0/DCIM", "/storage/emulated/0/Pictures", "/storage/emulated/0/Movies")
_SKIP = re.compile(r"/(\.|thumbnails?/)", re.IGNORECASE)

#: progress(files done, files in all, name of the current file)
FileProgress = Callable[[int, int, str], None]


@dataclass
class RemoteFile:
    path: str
    size: int
    modified: float


@dataclass
class CopyResult:
    copied: int = 0
    skipped: int = 0
    failed: int = 0
    bytes: int = 0


def screenshot(platform: str, address: str) -> bytes:
    """The screen as PNG (or TIFF, on old iOS versions)."""
    if platform == "android":
        data = android_device(address).shell("screencap -p", encoding=None, timeout=30)
        data = _undo_terminal(data)
        if not data.startswith(b"\x89PNG"):
            raise ToolError("The phone did not send a picture. Unlock it and try again.")
        return data

    from pymobiledevice3.exceptions import AlreadyMountedError, PyMobileDevice3Exception
    from pymobiledevice3.services.mobile_image_mounter import auto_mount
    from pymobiledevice3.services.screenshot import ScreenshotService

    async def capture(lockdown) -> bytes:
        if int(lockdown.product_version.split(".")[0]) >= 17:
            raise ToolError(
                "From iOS 17, screenshots over USB need a developer tunnel that mobidiag does not open yet. "
                "Press the side and volume up buttons on the iPhone instead."
            )
        try:
            await auto_mount(lockdown)
        except AlreadyMountedError:
            pass
        except PyMobileDevice3Exception as exc:
            raise ToolError(
                "The iPhone needs Apple's developer image for this, and it could not be loaded. "
                "On iOS 16, turn on Settings › Privacy & Security › Developer Mode first."
            ) from exc
        async with ScreenshotService(lockdown) as service:
            return await service.take_screenshot()

    return run_ios(address, capture)


def _undo_terminal(data: bytes) -> bytes:
    """Old Android versions run commands on a terminal, which turns every LF into CR LF."""
    if data.startswith(b"\x89PNG\r\r\n") or data.startswith(b"\x89PNG\r\n\x1a\r\n"):
        return data.replace(b"\r\n", b"\n")
    return data


def local_path(folder: Path, remote: str, root: str) -> Path:
    """Where a phone's file goes under ``folder``. The name comes from the phone: keep it inside."""
    parts = PurePosixPath(remote).relative_to(root).parts
    if not parts or any(part in ("", ".", "..") or "/" in part or "\0" in part for part in parts):
        raise ToolError(f"The phone sent an invalid file name: {remote!r}")
    return folder.joinpath(*map(file_name, parts))


def _already_copied(target: Path, size: int) -> bool:
    try:
        return target.stat().st_size == size
    except OSError:
        return False


def parse_file_list(output: str) -> list[RemoteFile]:
    found = []
    for line in output.splitlines():
        match = re.match(r"(\d+) (\d+) (/.+)$", line.strip("\r"))
        if match and not _SKIP.search(match[3]):
            found.append(RemoteFile(match[3], int(match[1]), float(match[2])))
    return sorted(found, key=lambda file: file.modified, reverse=True)


def _copy_android(serial: str, folder: Path, progress: FileProgress, stop: threading.Event) -> CopyResult:
    device = android_device(serial)
    places = " ".join(shlex.quote(place) for place in _ANDROID_FOLDERS)
    listing = device.shell(f"find {places} -type f -exec stat -c '%s %Y %n' {{}} + 2>/dev/null", timeout=300)
    files = parse_file_list(listing)
    result = CopyResult()
    for index, file in enumerate(files):
        if stop.is_set():
            raise Cancelled
        target = local_path(folder, file.path, "/storage/emulated/0")
        progress(index, len(files), target.name)
        if _already_copied(target, file.size):
            result.skipped += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        try:
            written = 0
            with part.open("wb") as out:
                for chunk in device.sync.iter_content(file.path):
                    if stop.is_set():
                        raise Cancelled
                    out.write(chunk)
                    written += len(chunk)
            if written != file.size:
                raise OSError(f"{written} bytes instead of {file.size}")
            os.utime(part, (file.modified, file.modified))
            part.replace(target)
        except Cancelled:
            part.unlink(missing_ok=True)
            raise
        except Exception:  # one unreadable photo must not stop the others
            part.unlink(missing_ok=True)
            result.failed += 1
            continue
        result.copied += 1
        result.bytes += written
    progress(len(files), len(files), "")
    return result


async def copy_from_afc(afc, folder: Path, progress: FileProgress, stop: threading.Event) -> CopyResult:
    from pymobiledevice3.exceptions import AfcException

    chunk_size = 1024 * 1024
    paths = []
    async for directory, _, names in afc.walk("/DCIM"):
        if stop.is_set():
            raise Cancelled
        paths.extend(f"{directory.rstrip('/')}/{name}" for name in names if not name.startswith("."))
    result = CopyResult()
    for index, path in enumerate(paths):
        if stop.is_set():
            raise Cancelled
        target = local_path(folder, path, "/")
        progress(index, len(paths), target.name)
        part = target.with_name(target.name + ".part")
        try:
            info = await afc.stat(path)
            size = int(info["st_size"])
            if _already_copied(target, size):
                result.skipped += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            handle = await afc.fopen(path)
            try:
                with part.open("wb") as out:
                    for offset in range(0, size, chunk_size):
                        if stop.is_set():
                            raise Cancelled
                        out.write(await afc.fread(handle, min(chunk_size, size - offset)))
            finally:
                await afc.fclose(handle)
            if part.stat().st_size != size:
                raise OSError("incomplete copy")
            modified = info["st_mtime"].timestamp()
            os.utime(part, (modified, modified))
            part.replace(target)
        except Cancelled:
            part.unlink(missing_ok=True)
            raise
        except (AfcException, OSError):
            part.unlink(missing_ok=True)
            result.failed += 1
            continue
        result.copied += 1
        result.bytes += size
    progress(len(paths), len(paths), "")
    return result


def copy_photos(
    platform: str, address: str, folder: Path, progress: FileProgress, stop: threading.Event
) -> CopyResult:
    """Copy the camera roll to ``folder``. Files already there are skipped; the phone is only read."""
    if platform == "android":
        from adbutils.errors import AdbError

        try:
            return _copy_android(address, folder, progress, stop)
        except AdbError as exc:
            raise ToolError(f"The phone stopped answering: {exc}") from exc

    from pymobiledevice3.services.afc import AfcService

    async def act(lockdown) -> CopyResult:
        async with AfcService(lockdown) as afc:
            return await copy_from_afc(afc, folder, progress, stop)

    return run_ios(address, act)
