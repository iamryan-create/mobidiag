#!/usr/bin/env python3
"""Cut phones out of photos under free licences, for ``src/mobidiag/art/phones``.

    scripts/cut_phone_photos.py FOLDER

FOLDER holds the photos under the names in PHOTOS. Each phone is straightened from its four corners,
which are looked for near those given here, and gets the outline of a rectangle with round corners.
Where the photo shows a dark screen, the screen is cut out too: the app puts a wallpaper there.
Needs Pillow and NumPy. The authors and licences are in ``credits.json``.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

TARGET = Path(__file__).resolve().parent.parent / "src/mobidiag/art/phones"
HEIGHT = 940

#: name: (file, size of the phone in mm, radius of its corners in mm, corners in the photo clockwise from
#: the top left, how far from there to look for the edges in parts of the photo, the screen to cut out or None).
#: The screen is left, top, right, bottom and radius, and the camera in it x, y and radius, all in mm.
PHOTOS = {
    "galaxy_s25_ultra": ("s25u.webp", (77.6, 162.8), 5.5, ((437, 101), (930, 200), (822, 1246), (340, 1269)), 0, None),
    "galaxy_s25_edge": ("s25e.webp", (75.6, 158.2), 9.0, ((543, 124), (993, 127), (963, 1058), (523, 1050)), 0.009, None),
    "galaxy_s24": ("s24.webp", (70.6, 147.0), 9.0, ((452, 163), (972, 141), (932, 1268), (462, 1193)), 0.009, None),
    "galaxy_s23_ultra": ("s23u.webp", (78.1, 163.4), 2.2, ((265, 56), (636, 56), (636, 845), (265, 845)), 0.009, None),
    "galaxy_s23_plus": ("s23trio.jpg", (76.2, 157.8), 9.5, ((361, 70), (628, 66), (672, 652), (379, 660)), 0.004, None),
    "galaxy_s23": ("s23trio.jpg", (70.9, 146.3), 9.5, ((636, 69), (873, 66), (944, 577), (682, 600)), 0.005, None),
    "galaxy_z_fold7": ("fold7.webp", (72.8, 158.4), 2.5, ((398, 105), (1006, 109), (951, 1253), (470, 1249)), 0.009, None),
    "galaxy_z_flip7": ("flip7.webp", (75.2, 166.7), 8.5, ((442, 15), (968, 98), (986, 1258), (470, 1328)), 0.009, None),
    "galaxy_z_flip6": ("flip6.webp", (71.9, 165.1), 8.5, ((411, 77), (945, 74), (945, 1318), (411, 1323)), 0.009, ((2.6, 2.9, 69.6, 162.6, 6.5), (35.8, 6.0, 2.4))),
    "galaxy_a55_5g": ("a55.jpg", (77.4, 161.1), 11.0, ((12, 5), (475, 3), (430, 843), (55, 843)), 0.009, None),
    "galaxy_s22": ("s22.png", (70.6, 146.0), 9.0, ((0, 0), (330, 0), (330, 681), (0, 681)), 0, ((2.3, 2.3, 68.3, 143.6, 7.5), (35.3, 6.0, 1.9))),
    "galaxy_a53_5g": ("a53.png", (74.8, 159.6), 9.5, ((0, 0), (275, 0), (275, 587), (0, 587)), 0, ((3.0, 3.4, 71.8, 156.4, 7.0), (37.4, 8.4, 2.0))),
    "galaxy_s21_ultra": ("s21u.png", (75.6, 165.1), 9.5, ((16, 17), (331, 17), (331, 707), (16, 707)), 0, ((2.6, 2.4, 73.0, 162.4, 7.5), (37.9, 5.4, 2.1))),
    "galaxy_s20_ultra": ("s20u.png", (76.0, 166.9), 9.0, ((1, 0), (498, 0), (498, 1080), (1, 1080)), 0, ((3.8, 2.4, 72.0, 163.6, 6.5), (37.6, 5.3, 2.3))),
    "p30_pro": ("p30.jpg", (73.4, 158.0), 7.5, ((551, 48), (862, 47), (865, 714), (549, 714)), 0.002, None),
    "phone_1": ("nothing1.png", (75.8, 159.2), 9.0, ((0, 0), (330, 0), (330, 683), (0, 683)), 0, None),
    "redmi_note_12": ("rn12.jpg", (76.0, 165.7), 9.5, ((91, 27), (384, 24), (372, 640), (106, 646)), 0.009, ((1.9, 3.2, 74.1, 160.9, 7.0), (38.0, 5.9, 2.2))),
}  # fmt: skip


def refine(image: Image.Image, corners, reach: int):
    """Move each side to the strongest edge within ``reach`` pixels, and give where the sides then cross."""
    pixels = np.asarray(image.convert("RGB"), dtype=float)
    corners = np.array(corners, dtype=float)
    lines = []
    for index in range(4):
        a, b = corners[index], corners[(index + 1) % 4]
        along = (b - a) / np.linalg.norm(b - a)
        out = np.array([along[1], -along[0]])
        points = []
        for part in np.linspace(0.16, 0.84, 60):
            places = a + (b - a) * part + out * np.arange(-reach - 2, reach + 3)[:, None]
            x = np.clip(places[:, 0].round().astype(int), 0, pixels.shape[1] - 1)
            y = np.clip(places[:, 1].round().astype(int), 0, pixels.shape[0] - 1)
            steps = np.abs(pixels[y, x][4:] - pixels[y, x][:-4]).sum(axis=1)
            points.append(places[2 + int(steps.argmax())])
        points = np.array(points)
        keep = np.ones(len(points), dtype=bool)
        for _ in range(6):  # a line through most of them, without those that found something else
            middle = points[keep].mean(axis=0)
            direction = np.linalg.svd(points[keep] - middle)[2][0]
            distance = np.abs((points - middle) @ np.array([direction[1], -direction[0]]))
            keep = distance <= max(1.2, np.median(distance[keep]) * 2)
        lines.append((middle, direction))
    found = []
    for index in range(4):
        (p, d), (q, e) = lines[index - 1], lines[index]
        t = np.linalg.solve(np.array([d, -e]).T, q - p)
        found.append(p + d * t[0])
    return np.array(found)


def straighten(image: Image.Image, corners, size: tuple[int, int]) -> Image.Image:
    width, height = size
    rows, values = [], []
    for (u, v), (x, y) in zip([(0, 0), (width, 0), (width, height), (0, height)], corners, strict=True):
        rows += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]
        values += [x, y]
    how = np.linalg.solve(np.array(rows, dtype=float), np.array(values, dtype=float))
    return image.convert("RGB").transform(size, Image.Transform.PERSPECTIVE, tuple(how), Image.Resampling.BICUBIC)


def rounded(size: tuple[int, int], box, radius: float) -> Image.Image:
    big = Image.new("L", (size[0] * 4, size[1] * 4))
    ImageDraw.Draw(big).rounded_rectangle([v * 4 for v in box], radius * 4, fill=255)
    return big.resize(size, Image.Resampling.LANCZOS)


def cut_screen(phone: Image.Image, scale: float, screen, camera) -> None:
    """Make the screen transparent, with a black border where some of its light may still show."""
    *box, radius = (value * scale for value in screen)
    around = 0.9 * scale
    border = rounded(phone.size, [box[0] - around, box[1] - around, box[2] + around, box[3] + around], radius + around)
    alpha = phone.getchannel("A")
    x, y, r = (value * scale for value in camera)
    lens = phone.crop([round(x - r), round(y - r), round(x + r), round(y + r)])
    phone.paste((5, 5, 6), mask=border)
    phone.paste(lens, (round(x - r), round(y - r)))
    hole = rounded(phone.size, box, radius)
    hole.paste(0, mask=rounded(phone.size, (x - r, y - r, x + r, y + r), r))
    phone.putalpha(Image.composite(Image.new("L", phone.size), alpha, hole))


def main(folder: str) -> None:
    frames = json.loads((TARGET / "frames.json").read_text(encoding="utf-8"))
    for name, (file, (wide, high), radius, corners, reach, screen) in PHOTOS.items():
        source = Image.open(Path(folder) / file)
        image = source.convert("RGB")
        found = refine(image, corners, round(max(image.size) * reach)) if reach else np.array(corners, dtype=float)
        # Twice as large, then half: smoother than straightening to the size wanted.
        size = (round(HEIGHT * wide / high), HEIGHT)
        phone = straighten(image, found, (size[0] * 2, size[1] * 2)).resize(size, Image.Resampling.LANCZOS)
        scale = HEIGHT / high
        outline = rounded(size, (1, 1, size[0] - 2, size[1] - 2), radius * scale)
        if source.mode == "RGBA":  # somebody has already taken the background away
            outline = ImageChops.multiply(outline, straighten(source.getchannel("A"), found, size).convert("L"))
        phone.putalpha(outline)
        if screen:
            cut_screen(phone, scale, *screen)
            left, top, right, bottom, _ = screen[0]
            parts = (left / wide, top / high, (right - left) / wide, (bottom - top) / high)
            frames[name] = [round(part, 5) for part in parts]
        phone.save(TARGET / f"{name}.webp", quality=86, method=6)
        print(name, (TARGET / f"{name}.webp").stat().st_size)
    (TARGET / "frames.json").write_text(json.dumps(frames, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
