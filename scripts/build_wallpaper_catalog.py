#!/usr/bin/env python3
"""Build src/mobidiag/data/wallpapers.json and the small pictures in src/mobidiag/art/wallpapers.

Usage: build_wallpaper_catalog.py DIR

DIR holds clones named kde (KDE/plasma-workspace-wallpapers) and elementary (elementary/wallpapers); a clone made with
--filter=blob:none is enough, and the pictures are kept in DIR/files. Needs git and Pillow. Every entry is pinned to a
commit and carries the SHA-256 of the file, its author and its licence, so the app can check what it downloads.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "src/mobidiag/data/wallpapers.json"
SMALL = ROOT / "src/mobidiag/art/wallpapers"
#: The last version of the KDE collection whose pictures Qt can read.
KDE_VERSION = "v6.4.0"
KDE_LICENCES = {"LGPLv3": "LGPL-3.0", "LGPLv3+": "LGPL-3.0", "LGPL": "LGPL-3.0", "CC-BY-SA": "CC-BY-SA-4.0"}
#: A phone shows a narrow strip of a wide picture: where to look, from 0 (left) to 1 (right). The middle for the others.
FOCUS = {
    "altai": 0.97, "autumn": 0.35, "canopee": 0.7, "canyon": 0.67, "cluster": 0.88, "cold-ripple": 0.43,
    "elarun": 0.75, "fallen-leaf": 0.85, "flow": 0.25, "flow-dark": 0.25, "flying-konqui": 0.81, "honeywave": 0.84,
    "ice-cold": 0.35, "kay": 0.57, "kay-dark": 0.6, "kite": 0.71, "milky-way": 0.43, "mountain": 0.54,
    "mountain-dark": 0.54, "nexus": 0.88, "nexus-dark": 0.88, "odin": 0.3, "odin-dark": 0.3, "one-stands-out": 0.85,
    "pastel-hills": 0.4, "patak": 0.74, "patak-dark": 0.74, "path": 0.22, "pier": 0.43, "lantern": 0.18,
    "scarlet-tree": 0.34, "scarlet-tree-dark": 0.34,
}  # fmt: skip
PHOTOS = {
    "by-the-water", "canazei", "canyon", "cold-ripple", "colorful-cups", "darkest-hour", "evening-glow", "fallen-leaf",
    "grey", "kite", "orbit", "mountain", "mountain-dark", "odin", "odin-dark", "one-stands-out", "path", "pier",
    "lantern", "summer-1am",
}  # fmt: skip
TITLES = {"Autumn 5.5": "Autumn"}
#: Only what is as free as mobidiag: photos under the licences of Unsplash and Pexels are left out.
ELEMENTARY = {
    "Ashim DSilva.jpg": ("Canyon", "Ashim D'Silva", "CC0-1.0"),
    "Canazei Granite Ridges.jpg": ("Canazei", "Benjamin Voros", "CC0-1.0"),
    "Mr. Lee.jpg": ("Lantern", "Mr. Lee", "CC0-1.0"),
    "Photo by SpaceX.jpg": ("Orbit", "SpaceX", "CC0-1.0"),
    "Sunset by the Pier.jpg": ("Pier", "Paul Carmona", "CC0-1.0"),
    "odin.jpg": ("Odin", "Ryan Gorley, Brendon Porter", "CC-BY-SA-4.0"),
    "odin-dark.jpg": ("Odin, dark", "Ryan Gorley, Brendon Porter", "CC-BY-SA-4.0"),
}


def git(clone: Path, *arguments: str) -> str:
    return subprocess.run(["git", "-C", str(clone), *arguments], check=True, capture_output=True, text=True).stdout


def kde(clone: Path) -> list[dict]:
    commit = git(clone, "rev-parse", f"{KDE_VERSION}^{{commit}}").strip()
    paths = git(clone, "ls-tree", "-r", "--name-only", KDE_VERSION).splitlines()
    sizes: dict[tuple[str, str], list[tuple[int, int, str]]] = {}
    for path in paths:
        if match := re.fullmatch(r"([^/]+)/contents/(images(?:_dark)?)/(\d+)x(\d+)\.(jpg|png)", path):
            sizes.setdefault((match[1], match[2]), []).append((int(match[3]), int(match[4]), path))
    found = []
    for (folder, kind), pictures in sorted(sizes.items()):
        about = json.loads(git(clone, "show", f"{KDE_VERSION}:{folder}/metadata.json"))["KPlugin"]
        # The tallest: on a phone the height counts, and the width is cut.
        _, _, path = max(pictures, key=lambda p: (min(p[1], 2880), -p[0]))
        found.append(
            {
                "title": TITLES.get(about["Name"], about["Name"]) + (", dark" if kind == "images_dark" else ""),
                "author": ", ".join(author["Name"] for author in about["Authors"]),
                "licence": KDE_LICENCES.get(about["License"], about["License"]),
                "source": "KDE Plasma",
                "url": f"https://raw.githubusercontent.com/KDE/plasma-workspace-wallpapers/{commit}/{quote(path)}",
            }
        )
    return found


def elementary(clone: Path) -> list[dict]:
    commit = git(clone, "rev-parse", "HEAD").strip()
    return [
        {
            "title": title,
            "author": author,
            "licence": licence,
            "source": "elementary OS",
            "url": f"https://raw.githubusercontent.com/elementary/wallpapers/{commit}/backgrounds/{quote(name)}",
        }
        for name, (title, author, licence) in ELEMENTARY.items()
    ]


def fetch(entry: dict, folder: Path) -> bytes:
    kept = folder / hashlib.sha256(entry["url"].encode()).hexdigest()[:20]
    if not kept.exists():
        with urllib.request.urlopen(entry["url"], timeout=120) as answer:
            kept.write_bytes(answer.read())
    return kept.read_bytes()


def finish(entry: dict, folder: Path) -> dict:
    data = fetch(entry, folder)
    picture = Image.open(io.BytesIO(data)).convert("RGB")
    plain = unicodedata.normalize("NFKD", entry["title"]).encode("ascii", "ignore").decode()
    name = re.sub(r"\W+", "-", plain.lower()).strip("-")
    focus = FOCUS.get(name, 0.5)
    height = 400
    small = picture.resize((round(picture.width * height / picture.height), height), Image.LANCZOS)
    width = min(small.width, 200)
    left = round((small.width - width) * focus)
    small = small.crop((left, 0, left + width, height))
    small.save(SMALL / f"{name}.webp", quality=72, method=6)
    grey = small.convert("L").resize((1, 1), Image.BOX).getpixel((0, 0))
    return {
        "name": name,
        **entry,
        "kind": "photo" if name in PHOTOS else "drawing",
        "dark": grey < 90,
        "focus": focus,
        "width": picture.width,
        "height": picture.height,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main(folder: Path) -> None:
    files = folder / "files"
    files.mkdir(exist_ok=True)
    SMALL.mkdir(parents=True, exist_ok=True)
    for old in SMALL.glob("*.webp"):
        old.unlink()
    entries = kde(folder / "kde") + elementary(folder / "elementary")
    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(lambda entry: finish(entry, files), entries))
    done.sort(key=lambda entry: entry["title"].lower())
    OUTPUT.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(done), "wallpapers,", sum(p.stat().st_size for p in SMALL.iterdir()) // 1000, "KB of small pictures")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
