"""Turns Lucide's SVG icons into Android vector drawables: icons.py FOLDER_WITH_SVG name..."""

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).parent.parent / "app/src/main/res/drawable"


def number(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def path(shape: ET.Element) -> str:
    kind, at = shape.tag.split("}")[-1], lambda name, other=0.0: float(shape.get(name, other))
    if kind == "path":
        return shape.get("d", "")
    if kind == "line":
        return f"M{number(at('x1'))} {number(at('y1'))}L{number(at('x2'))} {number(at('y2'))}"
    if kind in ("polyline", "polygon"):
        points = re.findall(r"-?[\d.]+", shape.get("points", ""))
        pairs = [" ".join(points[i : i + 2]) for i in range(0, len(points), 2)]
        return "M" + "L".join(pairs) + ("Z" if kind == "polygon" else "")
    if kind in ("circle", "ellipse"):
        rx, ry = (at("r"), at("r")) if kind == "circle" else (at("rx"), at("ry"))
        x, y, a, b = at("cx") - rx, at("cy"), number(rx), number(ry)
        return f"M{number(x)} {number(y)}a{a} {b} 0 1 0 {number(2 * rx)} 0a{a} {b} 0 1 0 {number(-2 * rx)} 0Z"
    if kind == "rect":
        x, y, w, h = at("x"), at("y"), at("width"), at("height")
        r = at("rx", at("ry"))
        n, across, down = number(r), number(w - 2 * r), number(h - 2 * r)
        return (
            f"M{number(x + r)} {number(y)}h{across}a{n} {n} 0 0 1 {n} {n}v{down}a{n} {n} 0 0 1 -{n} {n}"
            f"h-{across}a{n} {n} 0 0 1 -{n} -{n}v-{down}a{n} {n} 0 0 1 {n} -{n}Z"
        )
    raise SystemExit(f"unknown shape: {kind}")


for name in sys.argv[2:]:
    root = ET.parse(Path(sys.argv[1]) / f"{name}.svg").getroot()
    lines = [
        "<!-- Lucide, ISC licence. Made by tools/icons.py. -->",
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        '    android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">',
    ]
    for shape in root:
        lines += [
            f'    <path android:pathData="{path(shape)}" android:strokeColor="#000000" android:strokeWidth="2"',
            '        android:strokeLineCap="round" android:strokeLineJoin="round" />',
        ]
    (OUT / f"ic_{name.replace('-', '_')}.xml").write_text("\n".join([*lines, "</vector>", ""]), encoding="utf-8")
