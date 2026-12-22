#!/usr/bin/env python3
"""Make the Pixel frames in ``src/mobidiag/art/phones`` from the ones in Android Studio.

    git clone --depth 1 --filter=blob:none --no-checkout https://github.com/JetBrains/android
    scripts/build_phone_art.py android

They are under the Apache licence 2.0. Needs Pillow.
"""

import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ART = "artwork/resources/device-art-resources"
TARGET = Path(__file__).resolve().parent.parent / "src/mobidiag/art/phones"
HEIGHT = 940


def show(repository: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "-C", repository, "show", f"HEAD:{ART}/{path}"], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def main(repository: str) -> None:
    listing = subprocess.run(
        ["git", "-C", repository, "ls-tree", "--name-only", f"HEAD:{ART}"], capture_output=True, text=True, check=True
    )
    TARGET.mkdir(parents=True, exist_ok=True)
    screens = {}
    for name in listing.stdout.split():
        # Not the tablets, and not the foldables, which have a picture for each side.
        if not re.fullmatch(r"pixel(_\d+a?(_pro)?(_xl)?(_5g)?)?", name) and name != "pixel_xl":
            continue
        layout = (show(repository, f"{name}/layout") or b"").decode()
        back = show(repository, f"{name}/back.webp") or show(repository, f"{name}/port_back.webp")
        display = re.search(r"display \{\s*width (\d+)\s*height (\d+)", layout)
        portrait = re.search(
            r"portrait \{\s*width (\d+)\s*height (\d+).*?name device\s*x (\d+)\s*y (\d+)", layout, re.DOTALL
        )
        if not (back and display and portrait):
            print("skipped", name)
            continue
        width, height, x, y = map(int, portrait.groups())
        image = Image.open(io.BytesIO(back)).convert("RGBA")
        box = image.getbbox()
        image = image.crop(box)
        size = image.size
        screens[name] = [
            round(value, 5)
            for value in (
                (x - box[0]) / size[0],
                (y - box[1]) / size[1],
                int(display[1]) / size[0],
                int(display[2]) / size[1],
            )
        ]
        image.resize((round(size[0] * HEIGHT / size[1]), HEIGHT), Image.Resampling.LANCZOS).save(
            TARGET / f"{name}.webp", quality=86, method=6
        )
        print(name, size, screens[name], (TARGET / f"{name}.webp").stat().st_size)
    (TARGET / "frames.json").write_text(json.dumps(screens, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
