"""Photos of phones, controllers and consoles, and the picture of each version of iOS and Android.

Apple's pictures belong to Apple, so they are not part of this project: they are downloaded from
AppleDB the first time one is needed and kept in the cache. The Nexus and Pixel frames in ``art/phones``
come with Android Studio, the easter eggs and the wallpapers in ``art/android`` with Android itself, all
under the Apache licence 2.0. The other photos are from Wikimedia Commons, and the ``credits.json`` of each
folder names the author and licence of each. Some photos of consoles are downloaded when they are needed.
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
CONTROLLERS = files(__package__) / "art/controllers"
ANDROID = files(__package__) / "art/android"
#: What Samsung and others call their models in place of the name, up to the letters for the country.
MODEL_CODES = {
    "SM-S938": "galaxy_s25_ultra",
    "SM-S937": "galaxy_s25_edge",
    "SM-S921": "galaxy_s24",
    "SM-S918": "galaxy_s23_ultra",
    "SM-S916": "galaxy_s23_plus",
    "SM-S911": "galaxy_s23",
    "SM-S901": "galaxy_s22",
    "SM-G998": "galaxy_s21_ultra",
    "SM-G988": "galaxy_s20_ultra",
    "SM-F966": "galaxy_z_fold7",
    "SM-F766": "galaxy_z_flip7",
    "SM-F741": "galaxy_z_flip6",
    "SM-A556": "galaxy_a55_5g",
    "SM-A536": "galaxy_a53_5g",
    "VOG-": "p30_pro",
    "A063": "phone_1",
}


@dataclass(frozen=True)
class Picture:
    path: Path
    #: Whose picture it is, to show below it.
    credit: str
    #: Left, top, width and height of the display as parts of the picture, when the picture is a frame
    #: with a hole in its place.
    screen: tuple[float, float, float, float] | None = None
    #: It shows the back of the phone.
    back: bool = False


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


@lru_cache(maxsize=3)
def _credits(folder: str) -> dict[str, dict[str, str]]:
    return json.loads((files(__package__) / "art" / folder / "credits.json").read_text(encoding="utf-8"))


def _credit(photo: dict[str, str]) -> str:
    return "Photo: " + ", ".join(part for part in (photo["author"], photo["licence"]) if part)


def _phone_name(report: DeviceReport) -> str:
    """How the pictures here are named: ``galaxy_s23_plus`` for a Samsung Galaxy S23+, also from SM-S916B."""
    for code in (report.model, report.model_number):
        for start, name in MODEL_CODES.items():
            if code and code.upper().startswith(start):
                return name
    model = re.sub(r"^(google|samsung|xiaomi|huawei|nothing)\s+", "", (report.model or "").lower())
    return re.sub(r"\W+", "_", model.replace("+", " plus")).strip("_")


def _android(report: DeviceReport) -> Picture | None:
    name = _phone_name(report)
    screen, photo = _frames().get(name), _credits("phones").get(name)
    if screen is None and photo is None:
        return None
    return Picture(
        Path(str(ART / f"{name}.webp")),
        _credit(photo) if photo else "Picture: Android Open Source Project",
        tuple(screen) if screen else None,
        back=bool(photo) and photo.get("side") == "back",
    )


def console_credits() -> dict[str, dict[str, str]]:
    """For each model of console, the name of its photo on Wikimedia Commons, the author and the licence.

    ``file`` is the photo in ``art/consoles``, or empty when it is only on Wikimedia Commons.
    """
    return _credits("consoles")


def _console_file(photo: dict[str, str]) -> Path:
    if photo["file"]:
        return Path(str(CONSOLES / photo["file"]))
    return cache_dir() / "pictures" / re.sub(r"[^\w.,()-]+", "_", f"commons-{photo['source']}")


def own_photo(kind: str, name: str) -> Path | None:
    """A photo that the user put in ``~/.local/share/mobidiag/<kind>``, named after the model."""
    paths = (data_dir() / kind / f"{name}{ending}" for ending in (".png", ".webp", ".jpg"))
    return next((path for path in paths if path.is_file()), None)


def controller_photo(figure: str) -> Path | None:
    """The photo of a controller: the user's own, or the one that comes with mobidiag."""
    if (own := own_photo("controllers", figure)) is not None and own.with_suffix(".json").is_file():
        return own
    figure = {"ds4-slim": "ds4"}.get(figure, figure)
    return Path(str(CONTROLLERS / f"{figure}.webp")) if figure in _credits("controllers") else None


def controller_credit(figure: str) -> str:
    photo = controller_photo(figure)
    return _credit(_credits("controllers")[photo.stem]) if photo and photo.parent == Path(str(CONTROLLERS)) else ""


def console_picture(model: str) -> Picture | None:
    """The photo of a console from the catalogue, if it is on this computer. The user's own comes first."""
    if (own := own_photo("consoles", model)) is not None:
        return Picture(own, "")
    photo = console_credits().get(model)
    if photo is None or not (path := _console_file(photo)).exists():
        return None
    return Picture(path, _credit(photo))


def fetch_console_pictures(models: list[str], stop: threading.Event, found: Callable[[], None]) -> None:
    """Download the photos of these consoles that are missing, one at a time, and tell after each.

    When Wikimedia refuses one, the others wait for another day.
    """
    for model in models:
        photo = console_credits().get(model)
        if photo is None or stop.is_set() or own_photo("consoles", model) or (path := _console_file(photo)).exists():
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
        return _android(report)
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


def _android_art(version: str, names: dict[tuple[int, int], str]) -> Path | None:
    """The newest of these that is not newer than the version."""
    match = re.search(r"(\d+)(?:\.(\d+))?", version)
    if match is None:
        return None
    wanted = (int(match[1]), int(match[2] or 0))
    known = [since for since in names if since <= wanted]
    return Path(str(ANDROID / f"{names[max(known)]}.webp")) if known else None


#: The easter eggs, by the first version that has each.
EGGS = {(2, 3): "2.3", (3, 0): "3", (4, 0): "4.0", (4, 1): "4.1", (4, 4): "4.4"}
EGGS |= {(major, 0): str(major) for major in range(5, 18)}
WALLPAPERS = {
    (0, 0): "wallpaper-2.3",
    (4, 0): "wallpaper-4.1",
    (7, 0): "wallpaper-7",
    (13, 0): "wallpaper-13",
    (14, 0): "wallpaper-14",
}


def android_logo(version: str) -> Path | None:
    """The easter egg of a version of Android. A version newer than all of them has none yet."""
    major = major_version(version)
    return _android_art(version, EGGS) if major and int(major) <= max(EGGS)[0] else None


def android_wallpaper(version: str) -> Path | None:
    """What Android itself shows on the home screen before anybody changes it."""
    return _android_art(version, WALLPAPERS)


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
