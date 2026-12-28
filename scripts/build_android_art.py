#!/usr/bin/env python3
"""Make ``src/mobidiag/art/android``: the easter egg of each Android version, and its wallpaper.

Usage: python scripts/build_android_art.py FOLDER CHROMIUM

FOLDER holds ``platlogo`` (xml, png or jpg) and ``default_wallpaper`` from ``core/res/res`` of each release of
https://github.com/aosp-mirror/platform_frameworks_base, with the version in front: ``12-platlogo.xml``. For some
versions Android draws the rest in ``PlatLogoActivity.java``: that part is done here. Needs Pillow and Chromium.
"""

from __future__ import annotations

import base64
import math
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from PIL import Image, ImageDraw

TARGET = Path(__file__).resolve().parent.parent / "src/mobidiag/art/android"
LOGOS = ["2.3", "3", "4.0", "4.1", "4.4", *map(str, range(5, 18))]
#: The version that brought each wallpaper; those after it kept it.
WALLPAPERS = ["2.3", "4.1", "7", "13", "14"]
SIZE = 256
#: Tall enough for the largest phone on the page.
WALLPAPER = (660, 900)
ANDROID = "{http://schemas.android.com/apk/res/android}"
#: Android 12 and 13 take these from the wallpaper. This is how they look with a green one.
SYSTEM = {
    "system_accent3_500": "#3d7e6f",
    "system_accent1_400": "#5cab84",
    "system_accent3_800": "#0b3d33",
    "system_neutral1_100": "#e1f3e8",
}


def color(value: str) -> tuple[str, float]:
    if value.startswith("@"):
        return SYSTEM[value.split("/")[1]], 1
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(digit * 2 for digit in value)
    return "#" + value[-6:], int(value[:2], 16) / 255 if len(value) == 8 else 1


def drawing(path: Path) -> str:
    """The shapes of an Android vector drawing, as SVG."""
    clips: list[str] = []

    def shape(item: ElementTree.Element) -> str:
        def get(name: str, default: str = "") -> str:
            return item.get(ANDROID + name, default)

        gradient = item.find(".//gradient/item")
        fill = gradient.get(ANDROID + "color") if gradient is not None else get("fillColor")
        look = ['fill="none"']
        if fill:
            code, opacity = color(fill)
            look = [f'fill="{code}" fill-opacity="{opacity * float(get("fillAlpha", "1")):.3f}"']
        if get("fillType") == "evenOdd":
            look.append('fill-rule="evenodd"')
        if stroke := get("strokeColor"):
            code, opacity = color(stroke)
            look.append(f'stroke="{code}" stroke-opacity="{opacity:.3f}" stroke-width="{get("strokeWidth", "0")}"')
            look.append(f'stroke-linecap="{get("strokeLineCap", "butt")}"')
        return f'<path d="{get("pathData")}" {" ".join(look)}/>'

    def inside(parent: ElementTree.Element) -> str:
        found, clip = [], None
        for item in parent:
            if item.tag == "clip-path":
                clip = len(clips)
                clips.append(f'<clipPath id="clip{clip}"><path d="{item.get(ANDROID + "pathData")}"/></clipPath>')
            elif item.tag == "group":
                found.append(f"<g>{inside(item)}</g>")
            elif item.tag == "path":
                found.append(shape(item))
        body = "".join(found)
        return body if clip is None else f'<g clip-path="url(#clip{clip})">{body}</g>'

    body = inside(ElementTree.parse(path).getroot())
    return f"<defs>{''.join(clips)}</defs>{body}"


def box(path: Path) -> float:
    return float(ElementTree.parse(path).getroot().get(ANDROID + "viewportWidth"))


def pie() -> str:
    """Android 9 draws a P in the middle of rings of random colours."""
    radius = 10
    inner = radius * 0.667
    colors = ["#ffd400", "#00e5b0", "#1e88ff", "#7a00ff", "#ff2a7f"]
    rings, wide, i = [], 64.0, 0
    while wide > radius * 2 + inner * 2:
        rings.append(f'<circle cx="32" cy="32" r="{wide / 2:.2f}" fill="{colors[i % len(colors)]}"/>')
        wide -= inner * (0.75 + 0.25 * math.sin(i / 2))
        i += 1
    letter = f"M22 70V32A10 10 0 1 1 32 42H{22 + inner:.2f}"
    return (
        '<clipPath id="all"><circle cx="32" cy="32" r="32"/></clipPath><g clip-path="url(#all)" fill="none">'
        f'{"".join(rings)}<circle cx="32" cy="32" r="10" fill="#ffd400"/>'
        f'<path d="{letter}" stroke="#5a00c8" stroke-width="{inner * 2:.2f}"/>'
        f'<path d="{letter}" stroke="#ffffff" stroke-width="{inner:.2f}"/></g>'
    )


def scene(folder: Path, version: str) -> tuple[str, str]:
    """The view box and the contents of the logo as the activity shows it."""
    file = folder / f"{version}-platlogo.xml"
    if version == "9":
        return "0 0 64 64", pie()
    if version == "6":  # a circle in a random colour, half of it darker, under the M
        disc = '<circle cx="24" cy="24" r="24" fill="#99ffe5"/><path d="M7.03 40.97A24 24 0 0 1 40.97 7.03Z" '
        return "0 0 48 48", disc + 'fill="#80ffdf"/>' + drawing(folder / "6-platlogo_m.xml")
    side, body = box(file), drawing(file)
    if version == "5":  # a sweet in one of six flavours, on a stick
        stick = '<linearGradient id="stick" x2="0" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#aaa"/>'
        return "-95 0 750 750", (
            f'{stick}</linearGradient><rect x="262" y="540" width="36" height="210" fill="url(#stick)"/>'
            f'<circle cx="280" cy="280" r="280" fill="#9c27b0"/>{body}'
        )
    if version == "10":  # black, on the white page of the activity
        return "-5 -5 34 34", f'<circle cx="12" cy="12" r="17" fill="#fff"/>{body}'
    if version == "11":  # the dial at night
        return "-20 -20 552 552", f'<circle cx="256" cy="256" r="276" fill="#073042"/>{body}'
    return f"0 0 {side} {side}", body


def rendered(svg: str, chromium: str) -> Image.Image:
    big = SIZE * 2
    with tempfile.TemporaryDirectory() as folder:
        page, shot = Path(folder, "page.html"), Path(folder, "shot.png")
        code = base64.b64encode(svg.encode()).decode()
        page.write_text(f'<body style="margin:0"><img width={big} src="data:image/svg+xml;base64,{code}">')
        subprocess.run(
            [chromium, "--headless", "--no-sandbox", "--hide-scrollbars", "--default-background-color=00000000",
             f"--window-size={big},{big}", f"--screenshot={shot}", page.as_uri()],
            check=True, capture_output=True, timeout=30,
        )  # fmt: skip
        return Image.open(shot).convert("RGBA")


def logo(folder: Path, version: str, chromium: str) -> Image.Image:
    drawn = next(iter(folder.glob(f"{version}-platlogo.png")), None) or next(folder.glob(f"{version}-platlogo.jpg"), None)
    if drawn is None:
        view, body = scene(folder, version)
        image = rendered(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{body}</svg>', chromium)
    else:
        image = Image.open(drawn).convert("RGBA")
    if drawn is not None and drawn.suffix == ".jpg":  # the painting of Android 2.3: the two in front
        left = image.width * 0.20
        image = image.crop((round(left), 0, round(left) + image.height, image.height))
        mask = Image.new("L", image.size)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, *image.size), image.height * 0.12, fill=255)
        image.putalpha(mask)
    image = image.crop(image.getbbox())
    side = max(image.size)
    square = Image.new("RGBA", (side, side))
    square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    pixels = version == "4.0"  # pixel art stays sharp
    return square.resize((SIZE, SIZE), Image.Resampling.NEAREST if pixels else Image.Resampling.LANCZOS)


def main(folder: Path, chromium: str) -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    for version in LOGOS:
        logo(folder, version, chromium).save(TARGET / f"{version}.webp", quality=90, method=6)
    width, height = WALLPAPER
    for version in WALLPAPERS:
        image = Image.open(next(folder.glob(f"{version}-default_wallpaper.*"))).convert("RGB")
        scale = max(width / image.width, height / image.height)
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        left, top = (image.width - width) // 2, (image.height - height) // 2
        image = image.crop((left, top, left + width, top + height))
        image.save(TARGET / f"wallpaper-{version}.webp", quality=80, method=6)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
