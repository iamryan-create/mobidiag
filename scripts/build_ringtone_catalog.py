#!/usr/bin/env python3
"""Build src/mobidiag/data/ringtones.json from local clones of the sound collections.

Usage: build_ringtone_catalog.py DIR

DIR holds clones named aosp (aosp-mirror/platform_frameworks_base), Notifications
(akx/Notifications), plasma-mobile-sounds (KDE) and ubuntu-touch-sounds (ubports).
Needs git, ffmpeg and ffprobe. Every entry is pinned to a commit and carries the
SHA-256 of the file, its author and its licence, so the app can check what it downloads.
"""

from __future__ import annotations

import array
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

PEAKS = 48
OUTPUT = Path(__file__).resolve().parent.parent / "src/mobidiag/data/ringtones.json"
AOSP_SOUNDS = "data/sounds"
# Later folders win when two files share a name, so the newest recording is kept.
AOSP_FOLDERS = [
    ("newwavelabs", "ringtone"),
    ("ringtones/ogg", "ringtone"),
    ("ringtones/material/ogg", "ringtone"),
    ("notifications/ogg", "notification"),
    ("notifications/material/ogg", "notification"),
    ("alarms/ogg", "alarm"),
    ("alarms/material/ogg", "alarm"),
]
UBPORTS_AUTHORS = {
    "Wooden Drive": ("Amber Forest", "CC-BY-3.0"),
    "A440": ("Anonymous", "CC0-1.0"),
    "Ede": ("Anonymous", "CC0-1.0"),
    "Call me": ("Anonymous", "CC0-1.0"),
    "Sintesis": ("Mauricio Duarte", "CC-BY-4.0"),
    "Sintonia": ("Mauricio Duarte", "CC-BY-4.0"),
    "UBports": ("Mauricio Duarte", "CC-BY-4.0"),
    "Entropy": ("Mauricio Duarte", "CC-BY-4.0"),
    "Mangoré": ("Mauricio Duarte", "CC-BY-4.0"),
    "Time not Lost": ("Mauricio Duarte", "CC-BY-4.0"),
    "Sam's Song": ("Sam Hulick", "CC-BY-SA-3.0"),
    "sakenointi": ("TMetso", "CC-BY-4.0"),
    "Noti Karinding": ("Wayne Taylor", "CC-BY-4.0"),
}


def commit(clone: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(clone), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return round(float(out), 2)


def peaks(path: Path) -> str:
    """Loudness of PEAKS equal slices of the file, one hex digit each."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    samples = array.array("h", raw[: len(raw) // 2 * 2])
    if not samples:
        return "0" * PEAKS
    step = max(1, len(samples) / PEAKS)
    levels = []
    for index in range(PEAKS):
        chunk = samples[int(index * step) : int((index + 1) * step)] or [0]
        levels.append((sum(value * value for value in chunk) / len(chunk)) ** 0.5)
    top = max(levels) or 1
    return "".join(f"{round(level / top * 15):x}" for level in levels)


def split_words(stem: str) -> str:
    name = stem.replace("_", " ")
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    return re.sub(r"(?<=[a-z])(?=\d)", " ", name).strip()


def entry(source: str, clone: Path, repo: str, path: Path, kind: str, title: str, author: str, licence: str) -> dict:
    data = path.read_bytes()
    relative = path.relative_to(clone).as_posix()
    seconds = duration(path)
    return {
        "title": title,
        "kind": kind,
        "source": source,
        "author": author,
        "licence": licence,
        "seconds": seconds,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "url": f"https://raw.githubusercontent.com/{repo}/{commit(clone)}/{quote(relative)}",
        "peaks": peaks(path),
    }


def aosp(root: Path) -> list[dict]:
    clone = root / "aosp"
    chosen: dict[tuple[str, str], Path] = {}
    for folder, kind in AOSP_FOLDERS:
        for path in sorted((clone / AOSP_SOUNDS / folder).glob("*.ogg")):
            if path.stem.endswith("_48k"):
                continue
            chosen[(kind, path.stem)] = path
    return [
        entry("Android Open Source Project", clone, "aosp-mirror/platform_frameworks_base", path, kind,
              split_words(stem), "The Android Open Source Project", "Apache-2.0")
        for (kind, stem), path in chosen.items()
    ]


def notifications(root: Path) -> list[dict]:
    clone = root / "Notifications"
    return [
        entry("akx/Notifications", clone, "akx/Notifications", path, "notification",
              split_words(path.stem), "Aarni Koskela", "CC0-1.0")
        for path in sorted((clone / "OGG").glob("*.ogg"))
    ]


def plasma(root: Path) -> list[dict]:
    clone = root / "plasma-mobile-sounds"
    readme = subprocess.run(
        ["git", "-C", str(clone), "show", "HEAD:README.md"], check=True, capture_output=True, text=True
    ).stdout
    credits = {}
    for line in readme.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[2].startswith("CC"):
            licence = {"CC0": "CC0-1.0", "CC BY 4.0": "CC-BY-4.0", "CC BY-SA 4.0": "CC-BY-SA-4.0"}[cells[2]]
            credits[cells[0]] = (cells[3], licence)
    found = []
    for folder, kind in (("ringtones", "ringtone"), ("notifications", "notification")):
        for path in sorted((clone / "plasma-mobile/stereo" / folder).glob("*.oga")):
            author, licence = credits[path.stem]
            found.append(entry("KDE Plasma Mobile", clone, "KDE/plasma-mobile-sounds", path, kind,
                               path.stem, author, licence))
    return found


def ubports(root: Path) -> list[dict]:
    clone = root / "ubuntu-touch-sounds"
    found = []
    for folder, kind in (("ringtones", "ringtone"), ("notifications", "notification")):
        for path in sorted((clone / "share/sounds/ubports" / folder).glob("*.ogg")):
            author, licence = UBPORTS_AUTHORS.get(path.stem, ("Canonical Ltd.", "CC-BY-SA-3.0"))
            title = path.stem[0].upper() + path.stem[1:]
            found.append(entry("Ubuntu Touch", clone, "ubports/ubuntu-touch-sounds", path, kind,
                               title, author, licence))
    return found


def main() -> None:
    root = Path(sys.argv[1])
    entries = plasma(root) + ubports(root) + aosp(root) + notifications(root)
    seen: set[str] = set()
    unique = [item for item in entries if not (item["sha256"] in seen or seen.add(item["sha256"]))]
    lines = ",\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in unique)
    OUTPUT.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
    print(f"{len(unique)} sounds, {sum(item['bytes'] for item in unique) / 1e6:.1f} MB to download in all")


if __name__ == "__main__":
    main()
