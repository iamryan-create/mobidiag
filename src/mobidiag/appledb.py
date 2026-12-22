"""Facts about Apple devices from AppleDB (https://appledb.dev, MIT licence)."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from .net import NetworkError, get_json

#: The API is a static site: the branch it is published from serves as a second address.
BASES = (
    "https://api.appledb.dev/",
    "https://raw.githubusercontent.com/littlebyteorg/appledb/gh-pages/",
)
GUIDE_SITE = "https://ios.cfw.guide"
IPSW_ME = "https://api.ipsw.me/v4/device/"
DAY = 24 * 3600
#: How many of the newest builds to look through when ipsw.me does not answer.
FALLBACK_BUILDS = 14


def _fetch(path: str, max_age: float) -> Any:
    return get_json([base + quote(path, safe="/,;") for base in BASES], max_age)


@dataclass
class Jailbreak:
    name: str
    kind: str  # "Untethered", "Semi-tethered", ...
    versions: str
    website: str | None = None
    guide: str | None = None
    notes: str | None = None
    latest: str | None = None


@dataclass
class Firmware:
    version: str
    build: str
    url: str
    signed: bool
    released: str = ""
    size: int = 0
    #: Algorithm and digest, or None when the source publishes none.
    checksum: tuple[str, str] | None = None
    beta: bool = False


@dataclass
class DeviceInfo:
    name: str
    chip: str | None = None
    released: str | None = None
    #: Name and #rrggbb of the colours it was sold in.
    colors: list[tuple[str, str]] = field(default_factory=list)


def device_info(product_type: str) -> DeviceInfo:
    data = _fetch(f"device/{product_type}.json", 7 * DAY)
    released = data.get("released")
    colors = [
        (str(color["name"]), f"#{color['hex']}")
        for color in data.get("colors") or []
        if re.fullmatch(r"[0-9A-Fa-f]{6}", str(color.get("hex", "")))
    ]
    return DeviceInfo(
        name=data.get("name") or product_type,
        chip=data.get("soc") if isinstance(data.get("soc"), str) else None,
        released=min(released) if isinstance(released, list) and released else released or None,
        colors=colors,
    )


def _link(info: dict[str, Any], key: str) -> str | None:
    url = (info.get(key) or {}).get("url")
    return url if isinstance(url, str) and url.startswith(("https://", "http://")) else None


def parse_jailbreaks(data: list[dict[str, Any]], product_type: str) -> list[Jailbreak]:
    """The ones that work on this device and build, those with a guide and best maintained first."""
    found = []
    for entry in data:
        info = entry.get("info") or {}
        guides = [
            guide
            for guide in info.get("guide") or []
            if guide.get("validGuide") and product_type in (guide.get("devices") or [product_type])
        ]
        versions = [str(v) for v in info.get("firmwares") or []]
        jailbreak = Jailbreak(
            name=entry["name"],
            kind=(info.get("type") or "").replace("-T", "-t").replace("-U", "-u") or "Not stated",
            versions=" – ".join(dict.fromkeys(versions)),
            website=_link(info, "website") or _link(info, "wiki"),
            guide=GUIDE_SITE + guides[0]["url"] if guides else None,
            notes=info.get("notes"),
            latest=(info.get("latestVer") or "").splitlines()[0] if info.get("latestVer") else None,
        )
        priority = entry.get("priority")
        found.append(((not guides, priority is None, priority or 0, entry["name"].lower()), jailbreak))
    return [jailbreak for _, jailbreak in sorted(found, key=lambda item: item[0])]


def jailbreaks(product_type: str, build: str) -> list[Jailbreak]:
    """Jailbreaks AppleDB lists for exactly this device and build; empty when there is none."""
    return parse_jailbreaks(_fetch(f"compat/{product_type}/{build}.json", DAY), product_type)


def parse_ipswme(data: dict[str, Any]) -> list[Firmware]:
    firmwares = []
    for entry in data.get("firmwares") or []:
        checksum = None
        for key, algorithm in (("sha256sum", "sha256"), ("sha1sum", "sha1")):
            if entry.get(key):
                checksum = (algorithm, entry[key])
                break
        firmwares.append(
            Firmware(
                version=entry["version"],
                build=entry["buildid"],
                url=entry["url"],
                signed=bool(entry.get("signed")),
                released=str(entry.get("releasedate") or "")[:10],
                size=int(entry.get("filesize") or 0),
                checksum=checksum,
            )
        )
    return firmwares


def parse_appledb_build(data: dict[str, Any], product_type: str) -> Firmware | None:
    source = next(
        (s for s in data.get("sources") or [] if s.get("type") == "ipsw" and product_type in s.get("deviceMap", [])),
        None,
    )
    if source is None:
        return None
    links = [link for link in source.get("links") or [] if link.get("active", True)]
    if not links:
        return None
    hashes = source.get("hashes") or {}
    checksum = None
    for key, algorithm in (("sha2-256", "sha256"), ("sha1", "sha1")):
        if isinstance(hashes, dict) and hashes.get(key):
            checksum = (algorithm, hashes[key])
            break
    signed = data.get("signed")
    return Firmware(
        version=data["version"],
        build=data["build"],
        url=max(links, key=lambda link: bool(link.get("preferred")))["url"],
        signed=signed is True or (isinstance(signed, list) and product_type in signed),
        released=str(data.get("released") or ""),
        size=int(source.get("size") or 0),
        checksum=checksum,
        beta=bool(data.get("beta") or data.get("rc")),
    )


_BUILD = re.compile(r"(iOS|iPadOS);(\d+)([A-Z])(\d+)([a-z]?)")


def _newest_builds(index: list[str], system: str) -> list[str]:
    """Release builds, newest first. The numbers of betas end in a letter."""
    builds = [m for m in map(_BUILD.fullmatch, index) if m and m[1] == system and not m[5]]
    builds.sort(key=lambda m: (int(m[2]), m[3], int(m[4])), reverse=True)
    return [m[0] for m in builds]


def _firmwares_from_appledb(product_type: str) -> list[Firmware]:
    system = "iPadOS" if product_type.startswith("iPad") else "iOS"
    builds = _newest_builds(_fetch("ios/index.json", DAY / 4), system)[:FALLBACK_BUILDS]

    def read(key: str) -> Firmware | None:
        try:
            return parse_appledb_build(_fetch(f"ios/{key}.json", DAY / 4), product_type)
        except NetworkError:
            return None

    with ThreadPoolExecutor(max_workers=6) as pool:
        return [firmware for firmware in pool.map(read, builds) if firmware is not None and not firmware.beta]


def firmwares(product_type: str) -> tuple[list[Firmware], bool]:
    """Firmware files for a device, newest first, and whether the list is complete.

    ipsw.me knows every build of a device in one request. When it does not answer, the newest
    builds are looked up one by one in AppleDB: enough for a device Apple still updates.
    """
    try:
        data = get_json(f"{IPSW_ME}{quote(product_type, safe=',')}?type=ipsw", 1800)
        return parse_ipswme(data), True
    except (NetworkError, KeyError, TypeError):
        return _firmwares_from_appledb(product_type), False
