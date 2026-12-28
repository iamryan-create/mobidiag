"""Asks GitHub whether there is a newer version. Only when the user wants to know."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import REPOSITORY_URL
from .net import NetworkError, fetch_json

API = REPOSITORY_URL.replace("https://github.com/", "https://api.github.com/repos/") + "/releases/"


@dataclass(frozen=True)
class Update:
    #: As it is written on the page of the release: "1.2.0" or "Nightly 104".
    name: str
    url: str


def parse(version: str) -> tuple[tuple[int, ...], int | None]:
    """The numbers of a version, and that of the test build it is, if it is one."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)(?:\.dev(\d+))?", version.strip())
    if match is None:
        raise ValueError(version)
    return tuple(map(int, match[1].split("."))), int(match[2]) if match[2] else None


def _release(path: str) -> dict[str, str]:
    answer = fetch_json(API + path)
    if not isinstance(answer, dict) or not all(isinstance(answer.get(key), str) for key in ("tag_name", "html_url")):
        raise NetworkError("GitHub sent something unexpected.")
    return answer


def find_update(current: str) -> Update | None:
    """The newest version when it is newer than ``current``. Who runs a test build also hears of the next one."""
    numbers, build = parse(current)
    latest = _release("latest")
    try:
        published, _ = parse(latest["tag_name"])
    except ValueError as exc:
        raise NetworkError("GitHub sent something unexpected.") from exc
    # A test build comes before the version it is named after.
    if published > numbers or (build is not None and published == numbers):
        return Update(latest["tag_name"].removeprefix("v"), latest["html_url"])
    if build is not None:
        nightly = _release("tags/nightly")
        number = re.search(r"\d+", nightly.get("name") or "")
        if number is not None and int(number[0]) > build:
            return Update(f"Nightly {number[0]}", nightly["html_url"])
    return None
