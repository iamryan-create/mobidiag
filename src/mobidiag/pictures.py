"""Photos of phones and consoles, and the pictures Apple gives to each version of iOS.

Apple's pictures belong to Apple, so they are not part of this project: they are downloaded from
AppleDB the first time one is needed and kept in the cache. The Pixel frames come with Android Studio
under the Apache licence 2.0, and are here in ``art/phones``. The photos of consoles are
from Wikimedia Commons: some are in ``art/consoles``, the others are downloaded in the same way, and
``credits.json`` names the author and licence of each.
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from urllib.parse import quote

from .appledb import device_facts
from .models import DeviceReport
from .net import NetworkError, download, get_json
from .paths import cache_dir, data_dir
from .shapes import colors_for

IMAGES = "https://img.appledb.dev/"
COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/"
#: One of the widths that Wikimedia keeps ready.
COMMONS_WIDTH = 500
COMMONS_PAUSE = 1
WEEK = 7 * 24 * 3600
ART = files(__package__) / "art/phones"
CONSOLES = files(__package__) / "art/consoles"


@dataclass(frozen=True)
class Picture:
    path: Path
    #: Whose picture it is, to show below it.
    credit: str
    #: Left, top, width and height of the display as parts of the picture, when the picture is a frame
    #: with a hole in its place.
    screen: tuple[float, float, float, float] | None = None


def _index(name: str) -> dict[str, list[dict]]:
    """What AppleDB has pictures of, and the variants of each."""
    return {entry["key"]: entry["index"] for entry in get_json(f"{IMAGES}{name}.json", WEEK)}


def _fetch(folder: str, key: str, variant: str) -> Path:
    target = cache_dir() / "pictures" / re.sub(r"[^\w.,()-]+", "_", f"{folder}-{key}-{variant}.webp")
    if not target.exists():
        address = "/".join(quote(part.replace("/", "_"), safe=",()") for part in (key, variant))
        download(f"{IMAGES}{folder}@main/{address}.webp", target)
    return target


def _apple(product_type: str, color: str) -> Picture | None:
    # Models sold in several countries share a picture, filed under one of them.
    key = device_facts(product_type).get("imageKey") or product_type
    variants = [str(entry["id"]) for entry in _index("main").get(key, [])]
    if not variants:
        return None
    variant = color if color in variants else variants[0]
    return Picture(_fetch("device", key, variant), "Picture: Apple, through AppleDB")


@lru_cache(maxsize=1)
def _frames() -> dict[str, list[float]]:
    return json.loads((ART / "frames.json").read_text(encoding="utf-8"))


def _pixel(model: str) -> Picture | None:
    name = re.sub(r"\W+", "_", model.lower()).strip("_")
    screen = _frames().get(name)
    if screen is None:
        return None
    return Picture(Path(str(ART / f"{name}.webp")), "Picture: Android Open Source Project", tuple(screen))


@lru_cache(maxsize=1)
def console_credits() -> dict[str, dict[str, str]]:
    """For each model of console, the name of its photo on Wikimedia Commons, the author and the licence.

    ``file`` is the photo in ``art/consoles``, or empty when it is only on Wikimedia Commons.
    """
    return json.loads((CONSOLES / "credits.json").read_text(encoding="utf-8"))


def _console_file(photo: dict[str, str]) -> Path:
    if photo["file"]:
        return Path(str(CONSOLES / photo["file"]))
    return cache_dir() / "pictures" / re.sub(r"[^\w.,()-]+", "_", f"commons-{photo['source']}")


def _own_console_photo(model: str) -> Path | None:
    """A photo that the user put in ``~/.local/share/mobidiag/consoles``, named after the model."""
    paths = (data_dir() / "consoles" / f"{model}{ending}" for ending in (".png", ".webp", ".jpg"))
    return next((path for path in paths if path.is_file()), None)


def console_picture(model: str) -> Picture | None:
    """The photo of a console from the catalogue, if it is on this computer. The user's own comes first."""
    if (own := _own_console_photo(model)) is not None:
        return Picture(own, "")
    photo = console_credits().get(model)
    if photo is None or not (path := _console_file(photo)).exists():
        return None
    return Picture(path, f"Photo: {photo['author']}, {photo['licence']}")


def fetch_console_pictures(models: list[str], stop: threading.Event, found: Callable[[], None]) -> None:
    """Download the photos of these consoles that are missing, one at a time, and tell after each.

    When Wikimedia refuses one, the others wait for another day.
    """
    for model in models:
        photo = console_credits().get(model)
        if photo is None or stop.is_set() or _own_console_photo(model) or (path := _console_file(photo)).exists():
            continue
        download(f"{COMMONS}{quote(photo['source'])}?width={COMMONS_WIDTH}", path, stop=stop)
        found()
        stop.wait(COMMONS_PAUSE)


def color_name(report: DeviceReport, value: str) -> str:
    """The maker's name for one of the colours the model was sold in."""
    return next((name for name, sold in colors_for(report) if sold.lower() == value.lower()), "")


def picture_of(report: DeviceReport, color: str = "") -> Picture | None:
    """A photo of this model in this colour (``#rrggbb``), or None when there is none.

    :raises NetworkError: it exists but could not be downloaded.
    """
    if report.platform == "android":
        return _pixel(report.model or "")
    if report.product_type:
        return _apple(report.product_type, color_name(report, color))
    return None


def major_version(version: str) -> str:
    """``"26"`` for ``"iOS 26.1"`` as for ``"26.1"``."""
    match = re.search(r"\d+", version)
    return match[0] if match else ""


def system_key(product_type: str, version: str) -> str:
    """How AppleDB files the picture of a system: ``ios18``, ``ipados26``."""
    major = major_version(version)
    if not major:
        return ""
    # The iPad got pictures of its own with iPadOS 16.
    ipad = product_type.startswith("iPad") and int(major) >= 16
    return f"{'ipados' if ipad else 'ios'}{major}"


def system_pictures(product_type: str, versions: list[str]) -> dict[str, Path]:
    """The picture of each version, by major version. Those that cannot be had are left out."""
    found: dict[str, Path] = {}
    index = _index("logos")
    for version in versions:
        major, key = major_version(version), system_key(product_type, version)
        if major in found or not index.get(key):
            continue
        try:
            found[major] = _fetch("images", key, str(index[key][0]["id"]))
        except NetworkError:
            continue
    return found
