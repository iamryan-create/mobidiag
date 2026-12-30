"""Free wallpapers, and how to put a picture on a phone."""

from __future__ import annotations

import json
import re
import secrets
import shlex
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from threading import Event
from typing import Any

from .models import DeviceReport
from .net import Progress, download, file_digest
from .paths import cache_dir, data_dir
from .ringtones import LICENCE_LINKS, clean_title
from .shapes import shape_for

#: Gives a file with the picture for a screen, as many pixels wide as asked.
Cut = Callable[[int], Path]

HOME, LOCK, BOTH = "home", "lock", "both"
_FLAGS = {HOME: 1, LOCK: 2, BOTH: 3}
_NAMES = {HOME: "home screen", LOCK: "lock screen", BOTH: "home and lock screen"}

#: The screen of a phone of our days, in pixels, for when none is connected.
USUAL = (1080, 2340)
#: The first Android that lets the shell change the wallpaper: 10.
_DIRECT = 29
_HELPER = "io.github.iamryan_create.mobidiag.helper.Wallpaper"
_THERE = "/data/local/tmp/mobidiag-"
_PICTURES = "/storage/emulated/0/Pictures/mobidiag"

LICENCES = LICENCE_LINKS | {"LGPL-3.0": "https://www.gnu.org/licenses/lgpl-3.0.html"}


class WallpaperError(RuntimeError):
    """The wallpaper could not be set; the message is for the user."""


@dataclass(frozen=True)
class Wallpaper:
    name: str
    title: str
    author: str
    licence: str
    source: str
    url: str
    kind: str  # "photo" or "drawing"
    dark: bool
    focus: float  # the part of a wide picture that a phone shows, from 0 (left) to 1 (right)
    width: int
    height: int
    bytes: int
    sha256: str

    @property
    def small(self) -> Path:
        return Path(str(files(__package__) / "art/wallpapers" / f"{self.name}.webp"))


@lru_cache(maxsize=1)
def catalog() -> list[Wallpaper]:
    text = (files(__package__) / "data/wallpapers.json").read_text(encoding="utf-8")
    return [Wallpaper(**entry) for entry in json.loads(text)]


def fetch(wanted: Wallpaper, progress: Progress | None = None, stop: Event | None = None) -> Path:
    """The picture in full, downloaded once and checked against the catalogue."""
    target = cache_dir() / "wallpapers" / f"{wanted.sha256[:24]}{Path(wanted.url).suffix}"
    if target.exists() and file_digest(target, "sha256") == wanted.sha256:
        return target
    return download(wanted.url, target, ("sha256", wanted.sha256), progress, stop)


def screen_pixels(report: DeviceReport | None) -> tuple[int, int]:
    """How many pixels the screen has, held upright: width and height."""
    if report is not None and report.screen_px:
        width, height = sorted(report.screen_px)
        return width, height
    shape = shape_for(report) if report is not None else None
    if shape is None or not shape.screen_mm[0]:
        return USUAL
    # An iPhone does not tell; its sharpness is 460 dots in an inch, or close to it.
    width, height = shape.screen_mm
    return round(width / 25.4 * 460), round(height / 25.4 * 460)


# --- Android -------------------------------------------------------------------------------------
#
# Since version 10 Android lets the shell change the wallpaper, but has no command for it. A few lines of Java do it
# (android/helper/Wallpaper.java): they are copied to the phone, run once and deleted. Nothing is installed.


def _android_device(serial: str) -> Any:
    from adbutils import adb

    return adb.device(serial=serial)


class _Helper:
    """The files on the phone, for as long as they are needed."""

    def __init__(self, device: Any) -> None:
        self.device = device
        token = secrets.token_hex(4)
        self.jar, self.picture = f"{_THERE}{token}.jar", f"{_THERE}{token}.img"

    def __enter__(self) -> _Helper:
        self.device.sync.push(Path(str(files(__package__) / "data/wallpaper.jar")), self.jar)
        return self

    def __exit__(self, *_: object) -> None:
        self.device.shell(f"rm -f {self.jar} {self.picture}", timeout=10)

    def run(self, order: str, which: int) -> str:
        """``done``, or why not."""
        said = self.device.shell(
            f"CLASSPATH={self.jar} app_process / {_HELPER} {order} {self.picture} {which} 2>&1", timeout=90
        )
        lines = [line.strip() for line in said.splitlines() if line.strip()]
        return next((line for line in lines if re.match(r"done|none|refused|failed", line)), lines[-1] if lines else "")


def _suffix(path: Path) -> str:
    head = path.read_bytes()[:12]
    if head.startswith(b"\x89PNG"):
        return ".png"
    return ".webp" if head[8:12] == b"WEBP" else ".jpg"


def _folder(serial: str) -> Path:
    return data_dir() / "wallpapers" / re.sub(r"[^\w.-]+", "_", serial)


def kept(serial: str) -> dict[str, Path]:
    """What was on the phone before mobidiag changed it first. An empty file stands for the phone's own wallpaper."""
    found = {}
    for place in (HOME, LOCK):
        if pictures := sorted(p for p in _folder(serial).glob(f"{place}.*") if p.suffix != ".part"):
            found[place] = pictures[0]
    return found


def _keep(helper: _Helper, serial: str, place: str) -> None:
    """Save what is there now, once: later it would be one of ours."""
    if place in kept(serial):
        return
    said = helper.run("save", _FLAGS[place])
    folder = _folder(serial)
    folder.mkdir(parents=True, exist_ok=True)
    if said == "none":
        (folder / f"{place}.none").touch()
    elif said == "done":
        part = folder / f"{place}.part"
        helper.device.sync.pull(helper.picture, part)
        part.replace(folder / f"{place}{_suffix(part)}")


def _wanted_width(device: Any, width: int) -> int:
    """How wide the home screen wants its picture: some let it glide while the pages turn."""
    match = re.search(r"\bmWidth=(\d+)\s+mHeight=(\d+)", device.shell("dumpsys wallpaper", timeout=30))
    return min(max(int(match[1]), width), 3 * width) if match else width


def set_android(serial: str, cut: Cut, screen: tuple[int, int], title: str, place: str = BOTH) -> str:
    """Set the wallpaper, or, where Android does not allow that, open its own page for it.

    :param cut: makes the picture for the screen, as wide as it is asked for.
    :returns: what happened, for the user.
    """
    from adbutils.errors import AdbError

    device = _android_device(serial)
    width = min(screen)
    try:
        if int(re.sub(r"\D", "", device.shell("getprop ro.build.version.sdk", timeout=10)) or 0) >= _DIRECT:
            with _Helper(device) as helper:
                for one in _places(place):
                    _keep(helper, serial, one)
                wide = _wanted_width(device, width) if place != LOCK else width
                # The lock screen shows the middle of a wide picture, so it gets one of its own.
                parts = [(HOME, wide), (LOCK, width)] if place == BOTH and wide > width else [(place, wide)]
                for part, size in parts:
                    device.sync.push(cut(size), helper.picture)
                    if helper.run("set", _FLAGS[part]) != "done":
                        break
                else:
                    return f"“{title}” is now on the {_NAMES[place]}."
        return _ask_android(device, cut(width), title)
    except AdbError as exc:
        raise WallpaperError(f"The phone stopped answering: {exc}") from exc


def _places(place: str) -> tuple[str, ...]:
    return (HOME, LOCK) if place == BOTH else (place,)


def restore_android(serial: str) -> str:
    """Put back what was there before the first change."""
    from adbutils.errors import AdbError

    before = kept(serial)
    if not before:
        raise WallpaperError("There is no earlier wallpaper to put back.")
    device = _android_device(serial)
    try:
        with _Helper(device) as helper:
            for place, picture in before.items():
                own = picture.suffix == ".none"
                if not own:
                    device.sync.push(picture, helper.picture)
                if (said := helper.run("clear" if own else "set", _FLAGS[place])) != "done":
                    raise WallpaperError(f"The phone did not take it back ({said}). The picture is in {picture.parent}.")
                picture.unlink()
    except AdbError as exc:
        raise WallpaperError(f"The phone stopped answering: {exc}") from exc
    return "The earlier wallpaper is back."


def _ask_android(device: Any, picture: Path, title: str) -> str:
    """Put the picture in the gallery and open the page of Android that sets it: one tap is left."""
    remote = f"{_PICTURES}/{clean_title(title)}{_suffix(picture)}"
    device.shell(f"mkdir -p {shlex.quote(_PICTURES)}", timeout=10)
    device.sync.push(picture, remote)
    device.shell(f"content call --uri content://media --method scan_file --arg {shlex.quote(remote)}", timeout=30)
    row = _row(device, remote)
    if row is None:  # before Android 11
        device.shell(
            "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "
            + shlex.quote("file://" + remote.replace(" ", "%20")),
            timeout=30,
        )
        for _ in range(10):
            if (row := _row(device, remote)) is not None:
                break
            time.sleep(0.5)
    if row is not None:
        said = device.shell(
            "am start -a android.intent.action.ATTACH_DATA -c android.intent.category.DEFAULT "
            f"-d content://media/external/images/media/{row} -t image/* --es mimeType image/* "
            "--grant-read-uri-permission",
            timeout=30,
        )
        if "Error" not in said:
            return "Finish on the phone: it asks where to use the picture. A copy is in its gallery."
    return "This phone does not let a computer change it. The picture is in its gallery: open it and set it from there."


def _row(device: Any, path: str) -> int | None:
    where = f"_data='{path}'"
    said = device.shell(
        "content query --uri content://media/external/images/media --projection _id --where " + shlex.quote(where),
        timeout=20,
    )
    match = re.search(r"\b_id=(\d+)", said)
    return int(match[1]) if match else None
