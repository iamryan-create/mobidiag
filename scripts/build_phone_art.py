#!/usr/bin/env python3
"""Make the Nexus and Pixel frames in ``src/mobidiag/art/phones`` from the ones in Android Studio.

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

from PIL import Image, ImageDraw

ART = "artwork/resources/device-art-resources"
TARGET = Path(__file__).resolve().parent.parent / "src/mobidiag/art/phones"
HEIGHT = 940
#: Not the tablets.
MODELS = r"pixel(_\d+a?(_pro)?(_xl|_fold)?(_5g)?)?|pixel_(xl|fold)|galaxy_nexus|nexus_(one|s|4|5|5x|6|6p)"


def show(repository: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "-C", repository, "show", f"HEAD:{ART}/{path}"], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def open_screen(image: Image.Image, name: str, x: int, y: int, width: int, height: int) -> None:
    hole = Image.new("L", (width, height))
    draw = ImageDraw.Draw(hole)
    round_corners = re.match(r"pixel_(2_xl|3(?!a)|4)", name)
    draw.rounded_rectangle((0, 0, width, height), width * 0.055 if round_corners else 0, fill=255)
    if name == "pixel_3_xl":  # its notch reaches into the screen
        draw.rounded_rectangle((width * 0.325, -200, width * 0.675, height * 0.059), width * 0.05, fill=0)
    image.paste((0, 0, 0, 0), (x, y), hole)


def main(repository: str) -> None:
    listing = subprocess.run(
        ["git", "-C", repository, "ls-tree", "--name-only", f"HEAD:{ART}"], capture_output=True, text=True, check=True
    )
    TARGET.mkdir(parents=True, exist_ok=True)
    frames = TARGET / "frames.json"
    screens = json.loads(frames.read_text(encoding="utf-8")) if frames.exists() else {}
    for name in listing.stdout.split():
        if not re.fullmatch(MODELS, name):
            continue
        # A foldable has a picture for each side: the outer screen looks like a phone.
        part = f"{name}/closed" if name.endswith("fold") else name
        layout = (show(repository, f"{part}/layout") or b"").decode()
        back = show(repository, f"{part}/back.webp") or show(repository, f"{part}/port_back.webp")
        display = re.search(r"display \{\s*width (\d+)\s*height (\d+)", layout)
        portrait = re.search(
            r"portrait \{\s*width (\d+)\s*height (\d+).*?name device\s*x (\d+)\s*y (\d+)", layout, re.DOTALL
        )
        if not (back and display and portrait):
            print("skipped", name)
            continue
        width, height, x, y = map(int, portrait.groups())
        image = Image.open(io.BytesIO(back)).convert("RGBA")
        # The older ones come with a dark or a coloured screen: the app puts a wallpaper there.
        if image.getpixel((x + int(display[1]) // 2, y + int(display[2]) // 2))[3] == 255:
            open_screen(image, name, x, y, int(display[1]), int(display[2]))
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
    frames.write_text(json.dumps(dict(sorted(screens.items())), indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
