"""Pictures of controllers, in layers: what is pressed can then be shown without drawing it all again."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Property, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainterPath, QPen, QTransform
from PySide6.QtQuick import QQuickPaintedItem

from ..pictures import controller_credit, controller_photo
from .figure import paint_smooth
from .sketch import NOTHING, Sketch, corners, mirrored, polygon, shade

WHITE, GREY = QColor("#e9ebee"), QColor("#7d8288")
DARK = QColor("#26282c")


@dataclass(frozen=True)
class Control:
    """Where a button is, in millimetres from the top left of the body: its centre and its size."""

    x: float
    y: float
    w: float
    h: float
    #: Corner radius.
    r: float = 0
    angle: float = 0


@dataclass(frozen=True)
class Layout:
    width: float
    height: float
    color: str
    outline: Callable[[], QPainterPath]
    controls: dict[str, Control]
    #: Centre of each stick and the radius of its cap.
    sticks: dict[str, tuple[float, float, float]]
    decorate: Callable[[Sketch, Layout, QColor], None]
    stick_color: str = "#26282c"
    #: Shoulders and triggers, as paths that stand behind the body.
    shoulders: dict[str, Callable[[], QPainterPath]] = field(default_factory=dict)
    #: Room above the body for them.
    lift: float = 0
    #: Where a finger can slide. Their clicks are the controls "lpad" and "rpad".
    trackpads: dict[str, Control] = field(default_factory=dict)
    #: A photo to show instead of the drawing. The measures above are then in its pixels, and
    #: ``lights`` are the places that light up for the shoulder buttons.
    photo: QImage | None = None
    lights: dict[str, Control] = field(default_factory=dict)
    #: How tall the caps of the sticks look for their width, in a photo taken from the side.
    flat: float = 1


def _round(x: float, y: float, size: float) -> Control:
    return Control(x, y, size, size, size / 2)


def pad(x: float, y: float, size: float, arm: float) -> dict[str, Control]:
    """The four ends of a D-pad."""
    long = (size - arm) / 2
    off = arm / 2 + long / 2
    return {
        "up": Control(x, y - off, arm, long, 1.4),
        "down": Control(x, y + off, arm, long, 1.4),
        "left": Control(x - off, y, long, arm, 1.4),
        "right": Control(x + off, y, long, arm, 1.4),
    }


def faces(x: float, y: float, off: float, size: float) -> dict[str, Control]:
    return {
        "north": _round(x, y - off, size),
        "south": _round(x, y + off, size),
        "west": _round(x - off, y, size),
        "east": _round(x + off, y, size),
    }


def _pair(width: float, name: str, path: Callable[[], QPainterPath]) -> dict[str, Callable[[], QPainterPath]]:
    """The same shoulder on the left and, mirrored, on the right."""

    def right() -> QPainterPath:
        return QTransform(-1, 0, 0, 1, width, 0).map(path())

    return {"l" + name: path, "r" + name: right}


def _draw_faces(s: Sketch, layout: Layout, color: QColor) -> None:
    for name in ("north", "south", "west", "east"):
        c = layout.controls[name]
        s.button(c.x, c.y, c.w / 2, color)


def _shapes(s: Sketch, layout: Layout, tints: dict[str, QColor] | QColor, width: float = 0.75) -> None:
    """Triangle, cross, square and circle."""
    for name in ("north", "south", "west", "east"):
        c = layout.controls[name]
        k = c.w * 0.25
        ink = tints if isinstance(tints, QColor) else tints[name]
        if name == "north":
            s.line(
                [(c.x, c.y - k * 1.1), (c.x + k, c.y + k * 0.7), (c.x - k, c.y + k * 0.7), (c.x, c.y - k * 1.1)],
                ink,
                width,
            )
        elif name == "south":
            s.line([(c.x - k, c.y - k), (c.x + k, c.y + k)], ink, width)
            s.line([(c.x + k, c.y - k), (c.x - k, c.y + k)], ink, width)
        elif name == "west":
            s.line(
                [(c.x - k, c.y - k), (c.x + k, c.y - k), (c.x + k, c.y + k), (c.x - k, c.y + k), (c.x - k, c.y - k)],
                ink,
                width,
            )
        else:
            ring = QPainterPath()
            ring.addEllipse(QPointF(c.x, c.y), k * 1.12, k * 1.12)
            s.stroke(ring, ink, width)


def _letters(s: Sketch, layout: Layout, letters: str, tints: list[QColor]) -> None:
    for name, letter, ink in zip(("north", "south", "west", "east"), letters, tints):
        c = layout.controls[name]
        s.text(letter, c.x, c.y, c.w * 0.42, ink)


# --- PlayStation ---

_DUALSENSE = [
    (80, 3), (60, 2.4), (44, 3.2), (30, 4.6), (18, 10), (10, 22), (5, 42), (1.2, 66), (1, 86), (5, 100),
    (13, 105.4), (22, 102), (29, 92), (36, 81), (46, 75.5), (62, 74.5), (80, 74.5),
]  # fmt: skip
_DUALSENSE_CORE = [
    (80, 40), (66, 40), (54, 38.5), (46, 41), (40, 49), (35.5, 60), (31, 72), (26, 83), (22, 92), (24, 97),
    (29, 92), (36, 81), (46, 75.5), (62, 74.5), (80, 74.5),
]  # fmt: skip


def _dualsense(s: Sketch, layout: Layout, color: QColor) -> None:
    light = color.lightnessF() > 0.5
    core = mirrored(_DUALSENSE_CORE, 160)
    s.body(core, DARK if light else shade(color, 0.62), 0.5)
    # The touchpad, and the light around it.
    touch = polygon([(49, 3.4), (111, 3.4), (106.5, 34), (103, 37.4), (57, 37.4), (53.5, 34)])
    s.stroke(touch, QColor("#5aa9ff"), 1.5)
    s.fill(touch, shade(color, 0.96))
    s.stroke(touch, shade(color, 0.72), 0.35)
    _pad_arrows(s, layout, shade(color, 0.93))
    faces = shade(color, 0.99)
    _draw_faces(s, layout, faces)
    _shapes(s, layout, QColor("#8b9097") if light else QColor("#c9ccd1"))
    _ps_middle(s, layout, shade(color, 0.9))
    s.pill(80, 69.5, 7, 1.6, QColor("#4a4d52"))  # microphone button
    s.holes(73.6, 45, 7, 3, 2.1, 0.42, QColor("#07080a"))
    if layout is LAYOUTS["dualsense-edge"]:
        for x in (56, 104):
            s.pill(x, 74.6, 9, 2.6, QColor("#4a4d52"))
        s.pill(80, 34, 40, 0.5, shade(color, 0.7))


def _pad_arrows(s: Sketch, layout: Layout, color: QColor) -> None:
    """Sony's D-pad: four keys that point at the middle."""
    c = layout.controls
    cx, cy = c["up"].x, c["left"].y
    for name, (dx, dy) in {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}.items():
        w, near, far = 4.1, 2.6, 12.2
        along = [(near, 0), (near + 3.6, w), (far, w), (far, -w), (near + 3.6, -w)]
        key = polygon([(cx + dx * a - dy * b, cy + dy * a + dx * b) for a, b in along])
        s.fill(key.translated(0, 0.5), QColor(0, 0, 0, 60))
        s.body(key, color, 0.35)
        assert name in c


def _ps_middle(s: Sketch, layout: Layout, color: QColor) -> None:
    for name in ("select", "start"):
        c = layout.controls[name]
        s.pill(c.x, c.y, c.w, c.h, color, c.angle)
    c = layout.controls["home"]
    s.button(c.x, c.y, c.w / 2, QColor("#17181b"))
    ring = QPainterPath()
    ring.addEllipse(QPointF(c.x, c.y), c.w * 0.26, c.w * 0.26)
    s.stroke(ring, QColor("#8b9097"), 0.6)


_DS4 = [
    (81, 2.5), (62, 2), (46, 2.4), (33, 2), (20, 6), (12, 17), (6.5, 36), (2, 60), (0.8, 78), (5, 92), (13, 97.4),
    (22, 94), (29, 83), (36, 73), (46, 68.5), (62, 69), (81, 69),
]  # fmt: skip


def _ds4(s: Sketch, layout: Layout, color: QColor) -> None:
    slim = layout is LAYOUTS["ds4-slim"]
    touch = corners(50, 2.6, 62, 32, 1.5, 1.5, 5, 5)
    s.fill(touch.translated(0, 0.4), QColor(0, 0, 0, 90))
    s.body(touch, shade(color, 1.05), 0.4)
    if slim:  # the light shows through the top of the touchpad
        s.pill(81, 6, 52, 1.3, QColor("#4f8dff"))
    s.holes(74.5, 41, 7, 3, 2.1, 0.45, QColor("#07080a"))
    for x in (33, 129):  # the discs around the buttons
        s.circle(x, 32, 17.5, shade(color, 0.86))
    _pad_arrows(s, layout, shade(color, 1.1))
    _draw_faces(s, layout, QColor("#1b1c1f"))
    _shapes(s, layout, {"north": QColor("#4fc3a1"), "south": QColor("#7ea6e0"), "west": QColor("#d98bbf"),
                        "east": QColor("#e2686f")})  # fmt: skip
    _ps_middle(s, layout, shade(color, 1.35))


_DS3 = [
    (78.5, 6), (62, 6), (50, 6), (38, 3), (24, 3), (13, 10), (8, 24), (3.5, 48), (0.8, 72), (4, 88), (12, 94.5),
    (20, 91), (25, 78), (31, 68), (42, 64), (60, 62), (78.5, 58),
]  # fmt: skip


def _ds3(s: Sketch, layout: Layout, color: QColor) -> None:
    for x in (29, 128):
        s.circle(x, 28, 18, shade(color, 1.16))
    _pad_arrows(s, layout, shade(color, 0.85))
    _draw_faces(s, layout, QColor("#1b1c1f"))
    _shapes(s, layout, {"north": QColor("#4fc3a1"), "south": QColor("#7ea6e0"), "west": QColor("#d98bbf"),
                        "east": QColor("#e2686f")})  # fmt: skip
    _ps_middle(s, layout, shade(color, 1.5))
    for i in range(4):
        s.circle(70 + i * 5.6, 12, 0.8, QColor("#c0444b") if i == 0 else QColor("#3b3d42"))


# --- Xbox ---

_XBOX = [
    (76.5, 1), (62, 1.2), (48, 4.4), (34, 5.4), (22, 10), (14, 23), (8, 42), (2.6, 66), (1, 84), (6, 98),
    (14, 101.4), (23, 96), (32, 84), (42, 76), (56, 73), (76.5, 72.4),
]  # fmt: skip


def _xbox(s: Sketch, layout: Layout, color: QColor) -> None:
    kind = next(name for name, value in LAYOUTS.items() if value is layout)
    crown = polygon([(48, 4), (62, 1.2), (91, 1.2), (105, 4), (98, 17), (90, 21), (63, 21), (55, 17)])
    s.fill(
        crown, s.vertical(0, 21, QColor("#1a1b1e"), QColor("#2b2d31")) if kind != "xbox-series" else shade(color, 0.94)
    )
    home = layout.controls["home"]
    s.circle(home.x, home.y, home.w / 2 + 0.8, QColor(0, 0, 0, 80))
    s.button(home.x, home.y, home.w / 2, QColor("#dfe2e6"))
    s.circle(home.x, home.y, home.w * 0.16, QColor("#aeb3b9"))
    for name in ("select", "start"):
        c = layout.controls[name]
        s.button(c.x, c.y, c.w / 2, DARK)
    if "capture" in layout.controls:
        c = layout.controls["capture"]
        s.pill(c.x, c.y, c.w, c.h, DARK)
    c = layout.controls
    x, y = c["up"].x, c["left"].y
    if kind == "xbox-one":
        s.circle(x, y, 13, shade(color, 0.82))
        s.cross(x, y, 21, 7, DARK)
    else:  # a cross on a dish
        silver = QColor("#8c9197") if kind == "xbox-elite" else QColor("#1a1b1e")
        s.button(x, y, 12.6, silver)
        s.circle(x, y, 9.8, shade(silver, 0.75))
        s.cross(x, y, 22, 7, shade(silver, 1.12))
    _draw_faces(s, layout, QColor("#17181b"))
    if kind == "xbox-elite":
        tints = [QColor("#b6bac0")] * 4
    else:
        tints = [QColor("#e6b422"), QColor("#5fae3e"), QColor("#3f7fd6"), QColor("#d8453e")]
    _letters(s, layout, "YAXB", tints)
    if kind == "xbox-elite":
        s.pill(76.5, 40, 8, 1.6, QColor("#8c9197"))
        s.holes(12, 60, 6, 9, 2.4, 0.5, QColor(0, 0, 0, 90))
        s.holes(127, 60, 6, 9, 2.4, 0.5, QColor(0, 0, 0, 90))


_XBOX_360 = [
    (77, 5), (60, 4.6), (44, 4.2), (30, 6), (18, 14), (10, 30), (4, 54), (0.8, 76), (3, 95), (11, 104.4),
    (21, 101), (31, 89), (42, 80), (57, 77), (77, 77),
]  # fmt: skip


def _xbox_360(s: Sketch, layout: Layout, color: QColor) -> None:
    band = polygon([(56, 4.5), (98, 4.5), (93, 22), (61, 22)])
    s.fill(band, QColor("#b9bdc2"))
    home = layout.controls["home"]
    s.circle(home.x, home.y, home.w / 2 + 2, QColor("#c9cdd2"))
    for quarter in range(4):  # the ring of light; the first quarter is player one
        arc = QPainterPath()
        box = QRectF(home.x - home.w / 2 - 0.8, home.y - home.w / 2 - 0.8, home.w + 1.6, home.w + 1.6)
        arc.arcMoveTo(box, 96 + quarter * 90)
        arc.arcTo(box, 96 + quarter * 90, 78)
        s.stroke(arc, QColor("#63c234") if quarter == 0 else QColor("#8f949a"), 1.2)
    s.button(home.x, home.y, home.w / 2 - 0.6, QColor("#d9dce0"))
    for name in ("select", "start"):
        c = layout.controls[name]
        s.pill(c.x, c.y, c.w, c.h, shade(color, 0.9))
    c = layout.controls
    s.circle(c["up"].x, c["left"].y, 13.4, shade(color, 0.86))
    s.cross(c["up"].x, c["left"].y, 21, 7.4, QColor("#6e7379"))
    tints = [QColor("#e8b21e"), QColor("#58a934"), QColor("#2f74cf"), QColor("#d23a32")]
    for name, tint in zip(("north", "south", "west", "east"), tints):
        s.button(c[name].x, c[name].y, c[name].w / 2, tint)
    _letters(s, layout, "YAXB", [QColor(255, 255, 255, 220)] * 4)


# --- Nintendo ---

_SWITCH_PRO = [
    (76, 2.4), (58, 2.2), (42, 3), (28, 6), (17, 14), (10, 30), (5, 54), (1.4, 78), (3, 97), (10, 105.2),
    (19, 101), (26, 91), (35, 83.5), (48, 80.6), (62, 80), (76, 80),
]  # fmt: skip


def _nintendo_small(s: Sketch, layout: Layout, color: QColor) -> None:
    c = layout.controls
    if "select" in c:
        s.pill(c["select"].x, c["select"].y, c["select"].w, 1.7, color)
    if "start" in c:
        s.pill(c["start"].x, c["start"].y, c["start"].w, 1.7, color)
        s.pill(c["start"].x, c["start"].y, 1.7, c["start"].h, color)
    if "capture" in c:
        s.rounded(c["capture"].x - 2.6, c["capture"].y - 2.6, 5.2, 5.2, 1, color)
        s.circle(c["capture"].x, c["capture"].y, 1.4, shade(color, 0.6))
    if "home" in c:
        s.circle(c["home"].x, c["home"].y, 3.7, QColor("#9aa0a7"))
        s.button(c["home"].x, c["home"].y, 2.9, color)


def _switch_pro(s: Sketch, layout: Layout, color: QColor) -> None:
    second = layout is LAYOUTS["switch2-pro"]
    _nintendo_small(s, layout, QColor("#101113"))
    c = layout.controls
    s.cross(c["up"].x, c["left"].y, 23, 7.6, QColor("#1a1b1e"))
    _draw_faces(s, layout, QColor("#1a1b1e"))
    _letters(s, layout, "XBYA", [QColor("#d5d8dc")] * 4)
    if second:
        for x, tint in ((layout.sticks["left"][0], "#46b7e6"), (layout.sticks["right"][0], "#ff6a55")):
            y = layout.sticks["left"][1] if tint == "#46b7e6" else layout.sticks["right"][1]
            ring = QPainterPath()
            ring.addEllipse(QPointF(x, y), 13, 13)
            s.stroke(ring, QColor(tint), 0.7)
        s.rounded(73.6, 40, 5, 5, 1.2, QColor("#101113"))
        s.text("C", 76.1, 42.5, 2.4, QColor("#d5d8dc"))


def joycon(s: Sketch, x: float, y: float, height: float, color: QColor, right: bool, second: bool = False) -> None:
    """One Joy-Con with its top left corner at x, y. Shared with the picture of the console."""
    k = height / 102
    w = 35.9 * k
    outer = 17 * k
    s.p.save()
    s.p.translate(x, y)
    outline = corners(0, 0, w, height, 1, outer, outer, 1) if right else corners(0, 0, w, height, outer, 1, 1, outer)
    base = QColor("#24262a") if second else color
    s.body(outline, base, 0.6)
    if second:  # colour only on the inner edge and under the stick
        s.rounded(0 if right else w - 1.6, 1, 1.6, height - 2, 0.4, color)
    ink = QColor("#1b1c1f")
    cx = w / 2
    stick_y, keys_y = (62 * k, 28 * k) if right else (28 * k, 62 * k)
    if second:
        s.circle(cx, stick_y, 10.6 * k, color)
    s.well(cx, stick_y, 9.6 * k, base)
    for dx, dy, letter, arrow in ((0, -1, "X", 0), (0, 1, "B", 180), (-1, 0, "Y", 270), (1, 0, "A", 90)):
        bx, by = cx + dx * 7.6 * k, keys_y + dy * 7.6 * k
        s.button(bx, by, 3.6 * k, ink)
        if right:
            s.text(letter, bx, by, 2.6 * k, QColor("#d5d8dc"))
        else:
            s.p.save()
            s.p.translate(bx, by)
            s.p.rotate(arrow)
            s.fill(polygon([(0, -1.3 * k), (1.2 * k, 0.8 * k), (-1.2 * k, 0.8 * k)]), QColor("#d5d8dc"))
            s.p.restore()
    if right:
        s.pill(8 * k, 11 * k, 5.4 * k, 1.5 * k, ink)
        s.pill(8 * k, 11 * k, 1.5 * k, 5.4 * k, ink)
        s.circle(11 * k, 83 * k, 3.6 * k, QColor("#9aa0a7"))
        s.button(11 * k, 83 * k, 2.8 * k, ink)
        if second:
            s.rounded(8.6 * k, 91 * k, 4.8 * k, 4.8 * k, 1.1, ink)
            s.text("C", 11 * k, 93.4 * k, 2.4 * k, QColor("#d5d8dc"))
    else:
        s.pill(w - 8 * k, 11 * k, 5.4 * k, 1.5 * k, ink)
        s.rounded(w - 13.6 * k, 80.4 * k, 5.2 * k, 5.2 * k, 1, ink)
        s.circle(w - 11 * k, 83 * k, 1.4 * k, shade(ink, 1.5))
    s.p.restore()


def _joycon_controls(x: float, y: float, height: float, right: bool) -> dict[str, Control]:
    k = height / 102
    cx, keys_y = x + 17.95 * k, y + (28 if right else 62) * k
    off, size = 7.6 * k, 7.2 * k
    if right:
        found = faces(cx, keys_y, off, size)
        found |= {
            "start": Control(x + 8 * k, y + 11 * k, 6 * k, 6 * k, 3 * k),
            "home": _round(x + 11 * k, y + 83 * k, 5.8 * k),
        }
        rail = x + 0.4
    else:
        found = dict(zip(("up", "down", "left", "right"), faces(cx, keys_y, off, size).values()))
        found |= {"select": Control(x + 27.9 * k, y + 11 * k, 6 * k, 3 * k, 1.5 * k),
                  "capture": Control(x + 24.9 * k, y + 83 * k, 5.6 * k, 5.6 * k, 1)}  # fmt: skip
        rail = x + 35.5 * k
    found |= {"sl": Control(rail, y + 34 * k, 2.6, 13 * k, 1.3), "sr": Control(rail, y + 70 * k, 2.6, 13 * k, 1.3)}
    return found


def _joycon_shoulder(x: float, y: float, height: float, right: bool, trigger: bool) -> Callable[[], QPainterPath]:
    k = height / 102
    w = 35.9 * k

    def path() -> QPainterPath:
        if trigger:
            left, width, top = (x + 2 * k if right else x + 14 * k), 20 * k, y - 6.4
            return corners(left, top, width, 16, 4, 4, 0, 0)
        rise = 2.6
        return corners(x, y - rise, w, 40, 1, 18 * k, 0, 0) if right else corners(x, y - rise, w, 40, 18 * k, 1, 0, 0)

    return path


def _joycon_alone(right: bool, second: bool):
    height = 116 if second else 102
    k = height / 102
    tint = ("#ff6a55" if right else "#46b7e6") if second else ("#ff4b3e" if right else "#00b7d8")

    def decorate(s: Sketch, layout: Layout, color: QColor) -> None:
        joycon(s, 0, 0, height, color, right, second)

    side = "r" if right else "l"
    return Layout(
        35.9 * k,
        height,
        tint,
        QPainterPath,
        _joycon_controls(0, 0, height, right),
        {"right" if right else "left": (17.95 * k, (62 if right else 28) * k, 7.6 * k)},
        decorate,
        shoulders={
            side + "2": _joycon_shoulder(0, 0, height, right, True),
            side + "1": _joycon_shoulder(0, 0, height, right, False),
        },
        lift=7,
    )


_GRIP = [
    (70, 4), (58, 4), (46, 5), (30, 10), (18, 40), (8, 70), (1.5, 94), (3, 113), (13, 120), (25, 116), (35, 103),
    (45, 92), (56, 88), (70, 88),
]  # fmt: skip


def _joycon_pair(s: Sketch, layout: Layout, color: QColor) -> None:
    joycon(s, 0, 0, 102, QColor("#00b7d8"), False)
    joycon(s, 104.1, 0, 102, QColor("#ff4b3e"), True)
    middle = corners(35.9, 2, 68.2, 84, 2, 2, 9, 9)
    s.body(middle, QColor("#2b2d31"), 0.6)
    s.body(corners(50, 14, 40, 46, 5, 5, 5, 5), QColor("#33363b"), 0.5)
    for i in range(4):
        s.circle(62.5 + i * 5, 70, 0.9, QColor("#6fd36a") if i == 0 else QColor("#17181b"))


# --- Valve ---

_STEAM_2015 = [
    (76, 6), (60, 5), (44, 4), (28, 6), (14, 14), (6, 28), (3, 46), (2, 66), (1, 84), (4, 100), (12, 107.4),
    (22, 105), (31, 96), (42, 89.6), (58, 87), (76, 86.6),
]  # fmt: skip
_STEAM_2015_FACE = [
    (76, 11), (58, 10.4), (40, 12), (24, 17), (15, 28), (13, 42), (18, 56), (30, 66), (40, 78), (54, 83), (76, 83),
]  # fmt: skip
_STEAM_2026 = [
    (79.5, 5), (60, 4.6), (42, 4), (26, 4.6), (13, 10), (5, 24), (2, 44), (1, 66), (1.4, 86), (6, 102), (15, 109.4),
    (26, 106), (34, 99), (46, 96), (62, 95), (79.5, 95),
]  # fmt: skip


def _back_buttons(s: Sketch, layout: Layout, color: QColor) -> None:
    """The buttons under the grips, as outlines: they are on the other side."""
    for name in ("p1", "p2", "p3", "p4"):
        if name in layout.controls:
            c = layout.controls[name]
            s.p.save()
            s.p.translate(c.x, c.y)
            s.p.rotate(c.angle)
            path = QPainterPath()
            path.addRoundedRect(QRectF(-c.w / 2, -c.h / 2, c.w, c.h), c.r, c.r)
            s.stroke(path, shade(color, 1.7), 0.45)
            s.p.restore()


def _steam_middle(s: Sketch, layout: Layout) -> None:
    c = layout.controls["home"]
    s.button(c.x, c.y, c.w / 2, QColor("#17181b"))
    ring = QPainterPath()
    ring.addEllipse(QPointF(c.x, c.y), c.w * 0.24, c.w * 0.24)
    s.stroke(ring, QColor("#9aa0a7"), 0.7)
    for name in ("select", "start", "quick"):
        if name in layout.controls:
            c = layout.controls[name]
            s.pill(c.x, c.y, c.w, c.h, QColor("#4a4d52"))


def _steam_2015(s: Sketch, layout: Layout, color: QColor) -> None:
    s.body(mirrored(_STEAM_2015_FACE, 152), shade(color, 0.72), 0.6)
    for name, c in layout.trackpads.items():
        s.circle(c.x, c.y, c.w / 2 + 1.4, QColor("#0b0c0e"))
        s.button(c.x, c.y, c.w / 2, QColor("#2b2d31"))
        s.circle(c.x, c.y, c.w / 2 - 1.6, QColor("#1d1f22"))
        if name == "left":  # the cross pressed into it
            s.cross(c.x, c.y, c.w * 0.72, 9, QColor("#24262a"))
    _steam_middle(s, layout)
    _draw_faces(s, layout, QColor("#17181b"))
    tints = [QColor("#e6b422"), QColor("#5fae3e"), QColor("#3f7fd6"), QColor("#d8453e")]
    _letters(s, layout, "YAXB", tints)
    _back_buttons(s, layout, color)


def _steam_2026(s: Sketch, layout: Layout, color: QColor) -> None:
    for c in layout.trackpads.values():
        s.p.save()
        s.p.translate(c.x, c.y)
        s.p.rotate(c.angle)
        half = c.w / 2
        s.rounded(-half - 1, -half - 1, c.w + 2, c.w + 2, 4, QColor("#0b0c0e"))
        s.body(corners(-half, -half, c.w, c.w, 3.4, 3.4, 3.4, 3.4), shade(color, 0.86), 0.5, 1.1)
        s.p.restore()
    c = layout.controls
    s.cross(c["up"].x, c["left"].y, 21, 7, QColor("#17181b"))
    _draw_faces(s, layout, QColor("#17181b"))
    _letters(s, layout, "YAXB", [QColor("#d5d8dc")] * 4)
    _steam_middle(s, layout)
    _back_buttons(s, layout, color)


# --- others ---


def _generic(s: Sketch, layout: Layout, color: QColor) -> None:
    c = layout.controls
    s.cross(c["up"].x, c["left"].y, 23, 7.6, shade(color, 0.6))
    _draw_faces(s, layout, shade(color, 0.55))
    for name, number in (("south", "1"), ("east", "2"), ("west", "3"), ("north", "4")):
        s.text(number, c[name].x, c[name].y, 3.4, QColor("#d5d8dc"))
    for name in ("select", "start"):
        s.pill(c[name].x, c[name].y, c[name].w, c[name].h, shade(color, 0.6))
    s.button(c["home"].x, c["home"].y, 4, shade(color, 0.7))


def _sony_shoulders(width: float, x: float, top: float) -> dict[str, Callable[[], QPainterPath]]:
    return {
        **_pair(width, "2", lambda: corners(x + 1.5, top - 11, 22, 26, 7, 6, 0, 0)),
        **_pair(width, "1", lambda: corners(x - 1, top - 3.4, 28, 18, 6, 4, 0, 0)),
    }


def _xbox_shoulders(width: float, top: float) -> dict[str, Callable[[], QPainterPath]]:
    return {
        **_pair(width, "2", lambda: corners(22, top - 11, 18, 26, 8, 6, 0, 0)),
        **_pair(width, "1", lambda: corners(19, top - 2.6, 33, 16, 8, 3, 0, 0)),
    }


def _sony(x: float, y: float, px: float, small: tuple[float, float, float, float], home: tuple[float, float]):
    sx, sy, sw, sh = small
    width = px
    tilt = 14 if sh > sw else 0
    return {
        **{n: Control(c.x, c.y, c.w, c.h, 1.4) for n, c in pad(x, y, 24.4, 8).items()},
        **faces(width - x, y, 9.4, 10),
        "select": Control(sx, sy, sw, sh, min(sw, sh) / 2, tilt),
        "start": Control(width - sx, sy, sw, sh, min(sw, sh) / 2, -tilt),
        "home": _round(*home, 8),
    }


def _xbox_controls(
    w: float,
    left: tuple[float, float],
    cross: tuple[float, float],
    small: tuple[float, float, float, float],
    home: tuple[float, float, float],
    face: float = 9.6,
) -> dict[str, Control]:
    sx, sy, sw, sh = small
    return {
        **pad(*cross, 22, 7),
        **faces(w - left[0], left[1], 10.2, face),
        "select": Control(sx, sy, sw, sh, min(sw, sh) / 2),
        "start": Control(w - sx, sy, sw, sh, min(sw, sh) / 2),
        "home": _round(*home),
    }


def _xbox_like(color: str, share: bool = False) -> Layout:
    controls = _xbox_controls(153, (38, 33), (56.5, 56), (65.4, 33, 5.6, 5.6), (76.5, 13, 11))
    if share:
        controls["capture"] = Control(76.5, 40, 7.6, 3, 1.5)
    return Layout(
        153, 102, color, lambda: mirrored(_XBOX, 153), controls,
        {"left": (38, 33, 9.6), "right": (96.5, 56, 9.6)}, _xbox, "#1b1c1f", _xbox_shoulders(153, 7), 5,
    )  # fmt: skip


def _pro_like(color: str) -> Layout:
    controls = _xbox_controls(152, (37, 35), (54, 57), (0, 0, 1, 1), (88, 33, 7.4), 9.8)
    controls |= {
        "select": Control(60, 21, 6, 3, 1.5),
        "start": Control(92, 21, 6, 6, 3),
        "capture": Control(64, 33, 5.6, 5.6, 1),
    }
    return Layout(
        152, 106, color, lambda: mirrored(_SWITCH_PRO, 152), controls,
        {"left": (37, 35, 9.4), "right": (98, 57, 9.4)}, _switch_pro, "#1b1c1f", _xbox_shoulders(152, 7), 5,
    )  # fmt: skip


def _ps_like(outline, size, color, controls, sticks, decorate, stick_color="#1b1c1f", x=20, top=6) -> Layout:
    return Layout(
        *size, color, lambda: mirrored(outline, size[0]), controls, sticks, decorate, stick_color,
        _sony_shoulders(size[0], x, top), 6,
    )  # fmt: skip


_SENSE = _sony(31, 33, 160, (45, 14, 2.8, 7.4), (80, 60))
_FOUR = _sony(33, 32, 162, (45.6, 15, 3, 7), (81, 55))

LAYOUTS: dict[str, Layout] = {
    "dualsense": _ps_like(_DUALSENSE, (160, 106), "#eceef0", _SENSE,
                          {"left": (55, 57, 10.4), "right": (105, 57, 10.4)}, _dualsense),
    "dualsense-edge": _ps_like(_DUALSENSE, (160, 106), "#eceef0",
                               _SENSE | {"p1": Control(56, 74.6, 9, 2.6, 1.3), "p2": Control(104, 74.6, 9, 2.6, 1.3)},
                               {"left": (55, 57, 10.4), "right": (105, 57, 10.4)}, _dualsense),
    "ds4": _ps_like(_DS4, (162, 98), "#2b2d31", _FOUR,
                    {"left": (55, 56, 10), "right": (107, 56, 10)}, _ds4),
    "ds4-slim": _ps_like(_DS4, (162, 98), "#2b2d31", _FOUR,
                         {"left": (55, 56, 10), "right": (107, 56, 10)}, _ds4),
    "ds3": _ps_like(_DS3, (157, 95.5), "#26282c", _sony(29, 28, 157, (66, 28, 6, 3), (78.5, 37)),
                    {"left": (53, 51, 9.4), "right": (104, 51, 9.4)}, _ds3, x=17, top=6),
    "xbox-one": _xbox_like("#26282c"),
    "xbox-series": _xbox_like("#24262a", share=True),
    "xbox-elite": _xbox_like("#1f2124"),
    "xbox-360": Layout(154, 105, "#e2e4e7", lambda: mirrored(_XBOX_360, 154),
                       _xbox_controls(154, (38, 34), (56, 58), (59.5, 34, 7, 4), (77, 30, 13)),
                       {"left": (38, 34, 9.8), "right": (98, 58, 9.8)}, _xbox_360, "#6e7379",
                       _xbox_shoulders(154, 8), 5),
    "switch-pro": _pro_like("#33363b"),
    "switch2-pro": _pro_like("#24262a"),
    "joycon-left": _joycon_alone(False, False),
    "joycon-right": _joycon_alone(True, False),
    "joycon2-left": _joycon_alone(False, True),
    "joycon2-right": _joycon_alone(True, True),
    "joycon-pair": Layout(
        140, 120, "#2b2d31", lambda: mirrored(_GRIP, 140),
        {n: c for n, c in (_joycon_controls(0, 0, 102, False) | _joycon_controls(104.1, 0, 102, True)).items()
         if n not in ("sl", "sr")},
        {"left": (17.95, 28, 7.6), "right": (122.05, 62, 7.6)}, _joycon_pair,
        shoulders={"l2": _joycon_shoulder(0, 0, 102, False, True), "r2": _joycon_shoulder(104.1, 0, 102, True, True),
                   "l1": _joycon_shoulder(0, 0, 102, False, False), "r1": _joycon_shoulder(104.1, 0, 102, True, False)},
        lift=7,
    ),
    "steam-2015": Layout(
        152, 109, "#2f3136", lambda: mirrored(_STEAM_2015, 152),
        {**pad(38, 38, 28, 9), **faces(96, 72.5, 7.4, 7.6), "home": _round(76, 34, 10),
         "select": Control(65.4, 34, 5.4, 3, 1.5), "start": Control(86.6, 34, 5.4, 3, 1.5),
         "p1": Control(12, 80, 5, 24, 2.5, 4), "p2": Control(140, 80, 5, 24, 2.5, -4), "rpad": _round(114, 38, 40)},
        {"left": (56, 72.5, 9)}, _steam_2015, "#26282c", _xbox_shoulders(152, 8), 5,
        {"left": _round(38, 38, 40), "right": _round(114, 38, 40)},
    ),
    "steam-2026": Layout(
        159, 111, "#24262a", lambda: mirrored(_STEAM_2026, 159),
        {**pad(27, 30, 21, 7), **faces(132, 30, 8.2, 8), "home": _round(79.5, 40, 10),
         "select": Control(70, 19, 6, 3, 1.5), "start": Control(89, 19, 6, 3, 1.5),
         "quick": Control(79.5, 62, 7, 3, 1.5),
         "p1": Control(13, 62, 5, 13, 2.5, 4), "p2": Control(146, 62, 5, 13, 2.5, -4),
         "p3": Control(13.6, 80, 5, 13, 2.5, 2), "p4": Control(145.4, 80, 5, 13, 2.5, -2),
         "lpad": Control(53, 74, 32, 32, 3.4, 8), "rpad": Control(106, 74, 32, 32, 3.4, -8)},
        {"left": (53, 39, 9.2), "right": (106, 39, 9.2)}, _steam_2026, "#1b1c1f", _xbox_shoulders(159, 8), 5,
        {"left": Control(53, 74, 32, 32, 3.4, 8), "right": Control(106, 74, 32, 32, 3.4, -8)},
    ),
    "generic": Layout(
        156, 104, "#5b6068", lambda: mirrored(_XBOX_360, 154).translated(1, 0),
        _sony(33, 34, 156, (63, 33, 7, 3.4), (78, 22)) | pad(33, 34, 23, 7.6),
        {"left": (56, 58, 9.8), "right": (100, 58, 9.8)}, _generic, "#2b2d31", _sony_shoulders(156, 19, 9), 5,
    ),
}  # fmt: skip


@lru_cache(maxsize=8)
def _photo_layout(photo: str, places: str) -> Layout | None:
    """A controller in a photo, with the file that tells where its buttons are, or None if either is broken."""
    image = QImage(photo)
    if image.isNull():
        return None
    try:
        at = json.loads(Path(places).read_text(encoding="utf-8"))
        controls, trackpads, lights = (
            {name: Control(*map(float, values)) for name, values in at.get(part, {}).items()}
            for part in ("controls", "trackpads", "shoulders")
        )
        sticks = {name: (float(x), float(y), float(r)) for name, (x, y, r) in at.get("sticks", {}).items()}
        lift, flat = float(at.get("lift", 0)), float(at.get("flat", 1))
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return Layout(
        image.width(), image.height(), "#24262a", QPainterPath, controls, sticks, lambda *_: None,
        lift=lift, trackpads=trackpads, photo=image, lights=lights, flat=flat,
    )  # fmt: skip


def layout_of(figure: str, photos: bool = False) -> Layout:
    """The drawing of a controller, or with ``photos`` a photo of it where there is one."""
    if photos and (photo := controller_photo(figure)) is not None:
        if (layout := _photo_layout(str(photo), str(photo.with_suffix(".json")))) is not None:
            return layout
    return LAYOUTS.get(figure) or LAYOUTS["generic"]


def _light(s: Sketch, c: Control, amount: float, accent: QColor) -> None:
    """A shoulder button on a photo: as much of it lights up as it is pressed."""
    s.p.save()
    s.p.translate(c.x, c.y)
    s.p.rotate(c.angle)
    path = QPainterPath()
    path.addRoundedRect(QRectF(-c.w / 2, -c.h / 2, c.w, c.h), c.r, c.r)
    s.p.setClipPath(path)
    s.p.fillRect(QRectF(-c.w / 2, c.h / 2 - c.h * amount, c.w, c.h * amount), accent)
    if amount > 0.02:  # the accent can be as dark as the controller
        edge = QColor("#000000" if accent.lightnessF() > 0.5 else "#ffffff")
        s.p.strokePath(path, QPen(edge, max(c.h * 0.12, 1)))
    s.p.restore()


def _photo_body(s: Sketch, layout: Layout) -> None:
    paint_smooth(s.p, QRectF(0, 0, layout.width, layout.height), layout.photo)
    for x, y, r in layout.sticks.values():  # what is left behind when the stick moves away
        s.p.setBrush(QColor("#0c0d0f"))
        s.p.drawEllipse(QPointF(x, y), r - 1, (r - 1) * layout.flat)


def _photo_stick(s: Sketch, layout: Layout, side: str, size: float) -> None:
    """The cap of a stick, cut out of the photo."""
    x, y, r = layout.sticks[side]
    cap = QPainterPath()
    cap.addEllipse(QPointF(0, 0), r, r * layout.flat)
    s.p.scale(size / r, size / r)
    s.p.setClipPath(cap)
    paint_smooth(s.p, QRectF(-x, -y, layout.width, layout.height), layout.photo)


def draw_shoulders(s: Sketch, layout: Layout, color: QColor, pressure: dict[str, float], accent: QColor) -> None:
    for name in ("l2", "r2", "l1", "r1"):  # the triggers stand behind the bumpers
        if name not in layout.shoulders:
            continue
        path = layout.shoulders[name]()
        plain = color.lightnessF() < 0.5 and color.hslSaturationF() < 0.3
        base = shade(color, 0.85) if plain else DARK
        s.body(path, shade(base, 0.9) if name[1] == "2" else base, 0.4)
        amount = min(max(pressure.get(name, 0.0), 0.0), 1.0)
        if amount > 0.02:
            box = path.boundingRect()
            s.p.save()
            s.p.setClipPath(path)
            # Pressure fills the trigger from below its visible edge.
            visible = min(box.height(), 13 if name[1] == "2" else 6)
            level = visible * amount if name[1] == "2" else visible
            s.p.fillRect(QRectF(box.left(), box.top() + visible - level, box.width(), box.height()), accent)
            s.p.restore()


def draw_body(s: Sketch, layout: Layout, color: QColor) -> None:
    outline = layout.outline()
    if not outline.isEmpty():
        s.body(outline, color, 0.9)
    layout.decorate(s, layout, color)
    for x, y, r in layout.sticks.values():
        if layout.outline().isEmpty() or layout.decorate is _joycon_pair:
            continue  # the Joy-Con draw their own
        s.well(x, y, r * 1.24, color if color.lightnessF() < 0.5 else DARK)


class PadFigure(QQuickPaintedItem):
    """One layer of a controller: "shoulders", "body" or "stick"."""

    changed = Signal()
    #: Only the kind of controller: the item's own size must not depend on what its size changes.
    figureChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._figure, self._part, self._side = "generic", "body", "left"
        self._photos = False
        self._color, self._accent = QColor(), QColor("#19b7c4")
        self._pressure: dict[str, float] = {}
        self.setAntialiasing(True)
        self.widthChanged.connect(self._refresh)
        self.heightChanged.connect(self._refresh)

    def _refresh(self) -> None:
        self.changed.emit()
        self.update()

    def _get(name):  # noqa: N805
        return lambda self: getattr(self, name)

    def _set(name):  # noqa: N805
        def setter(self, value) -> None:
            if value != getattr(self, name):
                setattr(self, name, value)
                self._refresh()

        return setter

    def _set_figure(self, value: str) -> None:
        if value != self._figure:
            self._figure = value
            self.figureChanged.emit()
            self._refresh()

    figure = Property(str, _get("_figure"), _set_figure, notify=figureChanged)
    part = Property(str, _get("_part"), _set("_part"), notify=changed)
    #: Which stick, for the part "stick".
    side = Property(str, _get("_side"), _set("_side"), notify=changed)

    def _set_photos(self, value: bool) -> None:
        if value != self._photos:
            self._photos = value
            self.figureChanged.emit()
            self._refresh()

    #: Whether to show a photo where there is one.
    photos = Property(bool, _get("_photos"), _set_photos, notify=figureChanged)
    color = Property(QColor, _get("_color"), _set("_color"), notify=changed)
    accent = Property(QColor, _get("_accent"), _set("_accent"), notify=changed)

    def _set_pressure(self, value) -> None:
        # Steps too small to see are not worth a new picture.
        steps = {name: round(float(amount) * 24) / 24 for name, amount in dict(value or {}).items()}
        if steps != self._pressure:
            self._pressure = steps
            self.update()

    #: How far each shoulder button is pressed, 0 to 1.
    pressure = Property("QVariantMap", lambda self: self._pressure, _set_pressure)

    @property
    def _layout(self) -> Layout:
        return layout_of(self._figure, self._photos)

    def _scale(self) -> tuple[float, float, float]:
        """Pixels per millimetre and where the body's corner falls."""
        layout = self._layout
        height = layout.height + layout.lift
        if self.width() <= 0 or self.height() <= 0:
            return 1.0, 0.0, 0.0
        scale = min(self.width() / (layout.width + 2), self.height() / (height + 2))
        x = (self.width() - layout.width * scale) / 2
        return scale, x, (self.height() - height * scale) / 2 + layout.lift * scale

    def _places(self, controls: dict[str, Control]) -> list[dict]:
        scale, x, y = self._scale()
        return [
            {
                "name": name,
                "x": x + (c.x - c.w / 2) * scale,
                "y": y + (c.y - c.h / 2) * scale,
                "w": c.w * scale,
                "h": c.h * scale,
                "r": c.r * scale,
                "angle": c.angle,
            }
            for name, c in controls.items()
        ]

    def _sticks(self) -> dict:
        scale, x, y = self._scale()
        return {
            n: {"x": x + a * scale, "y": y + b * scale, "r": r * scale} for n, (a, b, r) in self._layout.sticks.items()
        }

    #: Where the buttons and the sticks are, in the item's own coordinates.
    controls = Property("QVariantList", lambda self: self._places(self._layout.controls), notify=changed)
    trackpads = Property("QVariantList", lambda self: self._places(self._layout.trackpads), notify=changed)
    sticks = Property("QVariantMap", _sticks, notify=changed)
    pictured = Property(bool, lambda self: self._layout.photo is not None, notify=figureChanged)
    #: Whose photo it is.
    credit = Property(
        str, lambda self: controller_credit(self._figure) if self._layout.photo else "", notify=figureChanged
    )
    ratio = Property(
        float, lambda self: self._layout.width / (self._layout.height + self._layout.lift), notify=figureChanged
    )

    def paint(self, painter) -> None:
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        painter.setPen(NOTHING)
        layout = self._layout
        color = self._color if self._color.isValid() and self._color.alpha() else QColor(layout.color)
        if self._part == "stick":
            radius = min(self.width(), self.height()) / 2.3
            painter.translate(self.width() / 2, self.height() / 2)
            if layout.photo is not None:
                if self._side in layout.sticks:
                    _photo_stick(Sketch(painter), layout, self._side, radius)
                return
            painter.scale(radius / 10, radius / 10)
            Sketch(painter).stick(0, 0, 10, QColor(layout.stick_color))
            return
        scale, x, y = self._scale()
        painter.translate(x, y)
        painter.scale(scale, scale)
        sketch = Sketch(painter)
        if layout.photo is not None:
            if self._part == "body":
                _photo_body(sketch, layout)
            else:
                for name, place in layout.lights.items():
                    _light(sketch, place, min(max(self._pressure.get(name, 0.0), 0.0), 1.0), self._accent)
        elif self._part == "shoulders":
            draw_shoulders(sketch, layout, color, self._pressure, self._accent)
        else:
            draw_body(sketch, layout, color)


__all__ = ["LAYOUTS", "Layout", "PadFigure", "draw_body", "draw_shoulders", "faces", "joycon", "layout_of", "pad"]
