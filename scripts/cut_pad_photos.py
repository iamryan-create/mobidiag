#!/usr/bin/env python3
"""Cut controllers out of photos under free licences, for ``src/mobidiag/art/controllers``.

Usage: python scripts/cut_pad_photos.py FOLDER, with the photos named after the controllers.

Next to each picture goes a JSON file that tells where its buttons are, in the same format as for the user's own
photos (see the README). Authors and licences are in ``credits.json``. Needs Pillow and numpy.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

TARGET = Path(__file__).resolve().parent.parent / "src/mobidiag/art/controllers"
WIDTH = 1000

#: The outline of the white Xbox controller: its background is too light to tell the two apart.
SERIES = [
    (400, 48), (367, 37), (308, 40), (250, 60), (204, 92), (179, 138), (150, 200), (108, 308), (75, 408), (46, 533),
    (33, 633), (36, 733), (54, 812), (83, 858), (125, 884), (154, 880), (192, 842), (242, 775), (292, 718), (333, 655),
    (367, 614), (408, 590), (500, 582), (600, 576), (717, 572), (833, 570), (865, 577), (883, 612), (912, 690),
    (952, 750), (998, 797), (1033, 808), (1060, 802), (1100, 788), (1131, 733), (1147, 667), (1145, 583), (1122, 483),
    (1081, 350), (1031, 242), (965, 150), (915, 92), (867, 54), (800, 40), (752, 39), (740, 49), (500, 51),
]  # fmt: skip


def round_buttons(size: float, **places: tuple[float, float]) -> dict:
    return {name: (x, y, size, size, size / 2) for name, (x, y) in places.items()}


def cross(size: float, angle: float, **places: tuple[float, float]) -> dict:
    return {name: (x, y, size, size, size * 0.2, angle) for name, (x, y) in places.items()}


#: Where the buttons are in each photo, in its pixels once it is cropped, for a photo of the given width.
PLACES = {
    "dualsense": {
        "width": 1306,
        "controls": {
            **cross(66, 0, up=(266, 128), left=(203, 190), right=(337, 187), down=(271, 250)),
            **round_buttons(84, north=(1068, 104), east=(1167, 191), south=(1077, 279), west=(982, 191)),
            "select": (364, 62, 32, 54, 16, -10), "start": (966, 63, 32, 54, 16, 10), "home": (676, 356, 76, 66, 30),
        },
        "sticks": {"left": (475, 333, 76), "right": (893, 333, 76)},
        "shoulders": {
            "l1": (262, -16, 190, 26, 13, -3), "r1": (1068, -16, 190, 26, 13, 3),
            "l2": (262, -58, 150, 46, 18, -3), "r2": (1068, -58, 150, 46, 18, 3),
        },
        "lift": 92,
    },
    "ds4": {
        "width": 900,
        "controls": {
            **cross(48, 27, up=(304, 67), left=(240, 83), right=(318, 115), down=(255, 137)),
            **round_buttons(60, north=(797, 246), east=(823, 323), south=(733, 346), west=(707, 275)),
            "select": (406, 73, 24, 40, 12, 25), "start": (724, 197, 24, 40, 12, 25), "home": (460, 311, 48, 48, 24),
        },
        "sticks": {"left": (327, 214, 49), "right": (579, 319, 49)},
        "shoulders": {
            "l1": (356, -8, 110, 20, 10, 14), "r1": (838, 176, 110, 20, 10, 28),
            "l2": (364, -44, 90, 36, 14, 14), "r2": (858, 140, 90, 36, 14, 28),
        },
        "lift": 75,
    },
    "ds3": {
        "width": 785,
        "controls": {
            **cross(48, 14, up=(202, 119), left=(146, 148), right=(228, 169), down=(177, 196)),
            **round_buttons(60, north=(663, 196), east=(717, 265), south=(636, 310), west=(583, 239)),
            "select": (348, 196, 42, 26, 6, 10), "start": (488, 222, 48, 28, 6, 14), "home": (406, 253, 54, 54, 27),
        },
        "sticks": {"left": (260, 272, 55), "right": (506, 332, 55)},
        "shoulders": {
            "l1": (226, 28, 112, 40, 16, 7), "r1": (680, 114, 112, 40, 16, 12),
            "l2": (232, -18, 100, 38, 14, 7), "r2": (688, 66, 100, 38, 14, 12),
        },
        "lift": 44,
    },
    "xbox-one": {
        "width": 957,
        "offset": (23, 22),
        "controls": {
            **cross(50, -18, up=(383, 378), left=(350, 432), right=(456, 414), down=(422, 474)),
            **round_buttons(62, north=(640, 110), east=(722, 159), south=(698, 232), west=(612, 189)),
            "select": (388, 260, 44, 44, 22), "start": (513, 220, 44, 44, 22), "home": (400, 141, 78, 74, 36),
        },
        "sticks": {"left": (246, 286, 51), "right": (647, 312, 51)},
        "shoulders": {
            "l1": (150, 168, 200, 36, 14, -38), "r1": (572, 40, 130, 32, 12, 4),
            "l2": (40, 272, 34, 62, 14, 20), "r2": (640, 4, 110, 30, 12, 16),
        },
        "lift": 50,
    },
    "xbox-360": {
        "width": 957,
        "offset": (22, 22),
        "controls": {
            **cross(44, 5, up=(405, 184), left=(353, 220), right=(454, 222), down=(396, 250)),
            **round_buttons(58, north=(851, 146), east=(901, 214), south=(814, 248), west=(765, 183)),
            "select": (487, 140, 46, 30, 15, 5), "start": (670, 172, 46, 30, 15, 5), "home": (578, 159, 88, 66, 32),
        },
        "sticks": {"left": (326, 66, 54), "right": (653, 246, 55)},
        "shoulders": {
            "l1": (425, 6, 130, 22, 11, 10), "r1": (820, 82, 150, 22, 11, 6),
            "l2": (440, -30, 100, 36, 14, 10), "r2": (840, 46, 110, 36, 14, 6),
        },
        "lift": 80,
    },
    "switch-pro": {
        "width": 951,
        "offset": (24, 24),
        "controls": {
            **cross(46, 8, up=(396, 226), left=(336, 254), right=(430, 272), down=(369, 304)),
            **round_buttons(66, north=(822, 180), east=(880, 247), south=(791, 284), west=(735, 215)),
            "select": (470, 108, 44, 38, 19), "start": (694, 156, 44, 38, 19), "home": (626, 202, 48, 42, 21),
            "capture": (498, 174, 40, 34, 7, 8),
        },
        "sticks": {"left": (305, 117, 53), "right": (646, 299, 54)},
        "shoulders": {
            "l1": (372, 26, 150, 18, 9, 4), "r1": (868, 110, 160, 18, 9, 26),
            "l2": (378, -8, 120, 34, 14, 4), "r2": (890, 78, 120, 34, 14, 26),
        },
        "lift": 52,
    },
    "steam-2015": {
        "width": 900,
        "controls": {
            **cross(44, -8, up=(242, 74), left=(188, 132), right=(294, 118), down=(236, 176)),
            **round_buttons(45, north=(553, 178), east=(603, 225), south=(561, 263), west=(508, 218)),
            "select": (387, 108, 46, 22, 11), "start": (519, 108, 46, 22, 11), "home": (453, 98, 60, 56, 28),
            "rpad": (664, 129, 178, 178, 89),
            "p1": (52, 400, 22, 110, 11, 14), "p2": (846, 400, 22, 110, 11, -14),
        },
        "sticks": {"left": (354, 198, 50)},
        "trackpads": {"left": (240, 126, 188, 180, 90), "right": (664, 129, 178, 178, 89)},
        "shoulders": {
            "l1": (250, 10, 150, 20, 10, -16), "r1": (648, 10, 150, 20, 10, 16),
            "l2": (256, -26, 110, 36, 14, -10), "r2": (642, -26, 110, 36, 14, 10),
        },
        "lift": 56,
    },
    "xbox-series": {
        "width": 1200,
        "crop": (33, 36),
        "controls": {
            "up": (490, 334, 56, 48, 10), "left": (442, 392, 46, 54, 10), "right": (556, 390, 46, 54, 10),
            "down": (508, 440, 56, 48, 10),
            **round_buttons(70, north=(863, 148), east=(943, 220), south=(895, 282), west=(812, 211)),
            "select": (536, 213, 50, 48, 24), "start": (691, 211, 50, 48, 24), "home": (594, 111, 82, 74, 37),
            "capture": (624, 270, 60, 32, 15),
        },
        "sticks": {"left": (347, 184, 57), "right": (809, 333, 58)},
        "shoulders": {
            "l1": (290, 40, 170, 28, 14, -22), "r1": (880, 48, 170, 28, 14, 24),
            "l2": (300, 0, 120, 42, 16, -16), "r2": (872, 6, 120, 42, 16, 18),
        },
        "lift": 76,
    },
}  # fmt: skip


def without_white(image: Image.Image, limit: int, trim: int) -> Image.Image:
    """Take a white background away: all that is lighter than ``limit`` and reaches the edge of the photo."""
    light = image.convert("L").point(lambda value: 255 if value > limit else 0)
    framed = Image.new("L", (image.width + 2, image.height + 2), 255)
    framed.paste(light, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    solid = framed.crop((1, 1, image.width + 1, image.height + 1)).point(lambda value: 0 if value == 128 else 255)
    edge = solid.filter(ImageFilter.MinFilter(trim)).filter(ImageFilter.GaussianBlur(1.1))
    pieces = solid.filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(17))  # no specks and slivers
    image = image.convert("RGBA")
    image.putalpha(ImageChops.darker(edge, pieces))
    return image


def smooth(points: list[tuple[float, float]], steps: int = 12) -> list[tuple[float, float]]:
    """A closed Catmull-Rom curve through the points."""
    at = np.array(points, float)
    found = []
    for i in range(len(at)):
        a, b, c, d = (at[(i + k) % len(at)] for k in (-1, 0, 1, 2))
        for t in np.linspace(0, 1, steps, endpoint=False):
            curve = 2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3
            found.append(tuple(curve / 2))
    return found


def cut(name: str, image: Image.Image) -> Image.Image:
    if name == "dualsense":
        image = without_white(image.convert("RGB"), 200, 7)
    elif name == "ds3":
        image = without_white(image.convert("RGB"), 92, 3)
    elif name == "xbox-series":
        image = image.convert("RGB").crop((420, 800, 1220, 1400)).resize((1200, 900), Image.Resampling.LANCZOS)
        mask = Image.new("L", (4800, 3600))
        ImageDraw.Draw(mask).polygon([(x * 4, y * 4) for x, y in smooth(SERIES)], fill=255)
        mask = mask.resize(image.size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
        image.putalpha(mask.point(lambda value: max(0, value * 2 - 255)))
    image = image.convert("RGBA")
    # Traces of a shadow must not count as part of the controller.
    return image.crop(image.getchannel("A").point(lambda value: 255 if value > 60 else 0).getbbox())


def places(name: str, size: tuple[int, int]) -> dict:
    """The places in the pixels of the finished picture."""
    known = PLACES[name]
    dx, dy = known.get("offset") or known.get("crop") or (0, 0)
    crop_width = known["width"] if "crop" not in known else None
    scale = size[0] / (crop_width or 1116)

    def moved(values: tuple) -> list[float]:
        x, y, *sizes = values
        angle = sizes[3:]
        return [round((v) * scale, 1) for v in (x - dx, y - dy, *sizes[:3])] + list(angle)

    found = {"lift": round(known["lift"] * scale)}
    for part in ("controls", "sticks", "trackpads", "shoulders"):
        if part in known:
            found[part] = {key: moved(values) for key, values in known[part].items()}
    return found


def main(folder: str) -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in PLACES:
        source = next(Path(folder).glob(f"{name}.*"))
        image = cut(name, Image.open(source))
        print(name, image.size, end=" -> ")
        image = image.resize((WIDTH, round(image.height * WIDTH / image.width)), Image.Resampling.LANCZOS)
        image.save(TARGET / f"{name}.webp", quality=86, method=6)
        lines = json.dumps(places(name, image.size))
        (TARGET / f"{name}.json").write_text(lines + "\n", encoding="utf-8")
        print(image.size, (TARGET / f"{name}.webp").stat().st_size)


if __name__ == "__main__":
    main(sys.argv[1])
