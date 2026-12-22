"""Pictures of consoles, one for each model, to scale.

Consoles that stand are seen from the front; those that lie down, from the front and a little from
above, because the top is where they differ. The ones to hold are seen as they are held.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Property, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainterPath, QTransform
from PySide6.QtQuick import QQuickPaintedItem

from ..gaming.models import MODELS, Model
from ..pictures import Picture, console_picture
from .figure import paint_smooth
from .pads_art import LAYOUTS, Control, Layout, faces, joycon, pad
from .sketch import BLACK, INK, NOTHING, Sketch, corners, mirrored, polygon, shade

GLOSS = QColor("#0d0e11")
BLUE = QColor("#6db2ff")
CREAM = QColor("#e9ebee")

#: How much of the depth shows above the front of a console that lies down.
TILT = 0.34

#: The last two are the colours of the left half, or of everything, and of the right half.
Drawing = Callable[[Sketch, Model, QColor, QColor], None]


def _rect(x: float, y: float, w: float, h: float, r: float = 0) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(x, y, w, h), r, r)
    return path


# --- PlayStation 5: a dark core between two white shells ---


def _ps5(digital: bool) -> Drawing:
    def draw(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
        w, h, _ = model.size_mm
        c = w / 2 - (0 if digital else 5)
        # The core, narrower at the waist.
        half = [(0, 11), (-25, 14), (-21, 120), (-20, 200), (-22, 300), (-25, h - 10), (0, h - 8)]
        core = mirrored(half, 0).translated(c, 0)
        s.fill(core, s.horizontal(c - 25, c + 25, QColor("#050607"), QColor("#24262b"), QColor("#0b0c0e")))
        for side in (-1, 1):
            shell = QPainterPath(QPointF(c + side * 30, 0))
            top, waist = c + side * 45, c + side * 38
            shell.cubicTo(c + side * 38, 1, top, 6, top, 22)
            shell.cubicTo(c + side * 42, 90, waist, 130, waist, h / 2)
            shell.cubicTo(waist, h - 130, c + side * 43, h - 60, c + side * 44, h - 8)
            shell.lineTo(c + side * 25, h - 5)
            shell.cubicTo(c + side * 23, h - 90, c + side * 18, h - 130, c + side * 18, h / 2)
            shell.cubicTo(c + side * 18, 130, c + side * 26, 70, c + side * 30, 0)
            shell.closeSubpath()
            s.body(shell, color, 1.2, 1.1)
            edge = QPainterPath(QPointF(c + side * 25.4, 34))
            edge.cubicTo(c + side * 22, 80, c + side * 19.5, 120, c + side * 18.6, 160)
            s.stroke(edge, BLUE, 1.5)
        if not digital:  # the drive bulges out of the right shell
            bulge = QPainterPath(QPointF(c + 38, h * 0.42))
            bulge.cubicTo(c + 40, h * 0.5, c + 56, h * 0.53, c + 56, h * 0.6)
            bulge.lineTo(c + 56, h * 0.92)
            bulge.cubicTo(c + 56, h * 0.97, c + 50, h * 0.985, c + 42, h * 0.985)
            bulge.lineTo(c + 36, h * 0.985)
            bulge.closeSubpath()
            s.body(bulge, color, 1.0, 1.08)
            s.pill(c + 44, h * 0.76, 2.4, 118, QColor("#0b0c0e"))
        _ports(s, c, h * 0.5)
        s.rounded(c - 42, h - 5, 84, 5, 2.5, QColor("#1a1b1e"))

    return draw


def _ports(s: Sketch, x: float, y: float) -> None:
    grey = QColor("#5a5e65")
    s.pill(x, y, 4, 11, grey)
    s.rounded(x - 2.6, y + 14, 5.2, 14, 1, grey)
    s.pill(x, y + 52, 1.8, 16, QColor("#8b9097"))


def _ps5_slim(digital: bool) -> Drawing:
    def draw(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
        w, h, _ = model.size_mm
        c = w / 2 - (0 if digital else 5)
        s.fill(_rect(c - 24, 8, 48, h - 16, 8), s.horizontal(c - 24, c + 24, QColor("#050607"), QColor("#26282d"),
                                                             QColor("#0b0c0e")))  # fmt: skip
        for side in (-1, 1):
            outer = 39.5 if digital or side < 0 else 40
            shell = QPainterPath(QPointF(c + side * 27, 0))
            shell.cubicTo(c + side * 36, 0, c + side * outer, 5, c + side * outer, 18)
            shell.cubicTo(c + side * 36, 90, c + side * 35, 130, c + side * 35, h / 2)
            shell.cubicTo(c + side * 35, h - 120, c + side * 37, h - 60, c + side * 38, h - 6)
            shell.lineTo(c + side * 22, h - 4)
            shell.cubicTo(c + side * 19, h - 90, c + side * 17, h - 130, c + side * 17, h / 2)
            shell.cubicTo(c + side * 17, 120, c + side * 23, 60, c + side * 27, 0)
            shell.closeSubpath()
            # Each shell is two panels: glossy above, matt below, with a gap that runs down to one side.
            gap = h * 0.5
            upper = polygon([(c - 60, -5), (c + 60, -5), (c + 60, gap - 4), (c - 60, gap + 10)])
            lower = polygon([(c - 60, gap + 15), (c + 60, gap + 1), (c + 60, h + 5), (c - 60, h + 5)])
            s.body(shell.intersected(upper), shade(color, 1.1), 1.0, 1.3)
            s.body(shell.intersected(lower), shade(color, 0.93), 1.0, 1.04)
        if not digital:
            drive = corners(c + 33, h * 0.52, 20, h * 0.46, 3, 16, 12, 2)
            s.body(drive, shade(color, 0.95), 1.0, 1.06)
            s.pill(c + 40.5, h * 0.75, 2.2, 116, QColor("#0b0c0e"))
        s.pill(c, h * 0.47, 3.6, 9, QColor("#5a5e65"))
        s.pill(c, h * 0.52, 3.6, 9, QColor("#5a5e65"))
        s.pill(c, h * 0.12, 1.8, 12, QColor("#8b9097"))
        for x in (c - 22, c + 14):
            s.rounded(x, h - 5, 8, 5, 1.5, QColor("#1a1b1e"))

    return draw


def _ps5_pro(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, _ = model.size_mm
    c = w / 2
    s.fill(_rect(c - 26, 8, 52, h - 16, 8), s.horizontal(c - 26, c + 26, QColor("#050607"), QColor("#26282d"),
                                                         QColor("#0b0c0e")))  # fmt: skip
    for side in (-1, 1):
        shell = QPainterPath(QPointF(c + side * 29, 0))
        shell.cubicTo(c + side * 40, 0, c + side * 44, 5, c + side * 44, 20)
        shell.cubicTo(c + side * 41, 100, c + side * 40, 140, c + side * 40, h / 2)
        shell.cubicTo(c + side * 40, h - 130, c + side * 41, h - 60, c + side * 42, h - 6)
        shell.lineTo(c + side * 23, h - 4)
        shell.cubicTo(c + side * 20, h - 90, c + side * 18, h - 130, c + side * 18, h / 2)
        shell.cubicTo(c + side * 18, 130, c + side * 25, 60, c + side * 29, 0)
        shell.closeSubpath()
        s.body(shell, color, 1.1, 1.12)
        # The three dark fins across the middle, its mark.
        s.p.save()
        s.p.setClipPath(shell)
        for i in range(3):
            y = h * 0.475 + i * 12
            s.fill(polygon([(c - 60, y + 7), (c + 60, y - 7), (c + 60, y - 1), (c - 60, y + 13)]), GLOSS)
        s.p.restore()
    for i in (0, 1):
        s.pill(c, h * 0.4 - i * 16, 3.6, 9, QColor("#5a5e65"))
    s.pill(c, h * 0.12, 1.8, 12, QColor("#8b9097"))
    for x in (c - 24, c + 16):
        s.rounded(x, h - 5, 8, 5, 1.5, QColor("#1a1b1e"))


# --- consoles that lie down ---


def _top(w: float, depth: float, inset: float = 0.06) -> tuple[QPainterPath, QTransform]:
    """The top face above the front one, and how to draw on it as if seen from above."""
    rise = depth * TILT
    back = w * inset
    path = polygon([(back, 0), (w - back, 0), (w, rise), (0, rise)])
    flat = QTransform()
    source = polygon([(0, 0), (w, 0), (w, depth), (0, depth)]).toFillPolygon()
    target = path.toFillPolygon()
    source.removeLast()
    target.removeLast()
    result = QTransform.quadToQuad(source, target)
    return path, result if result is not None else flat


def _ps4(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, flat = _top(w, d)
    rise = d * TILT
    s.body(top, shade(color, 1.06), 0.8, 1.16)
    # One third is glossy, and the light runs along the joint.
    gloss = flat.map(polygon([(0, 0), (w * 0.36, 0), (w * 0.36, d), (0, d)]))
    s.fill(gloss, s.vertical(0, rise, shade(color, 1.28), shade(color, 0.72)))
    s.fill(flat.map(polygon([(w * 0.36, 0), (w * 0.366, 0), (w * 0.366, d), (w * 0.36, d)])), QColor(0, 0, 0, 130))
    s.fill(flat.map(polygon([(w * 0.366, d * 0.62), (w * 0.376, d * 0.62), (w * 0.376, d), (w * 0.366, d)])), BLUE)
    # Two slabs, the lower one set back, with a groove between them.
    s.body(polygon([(0, rise), (w, rise), (w, rise + h * 0.46), (0, rise + h * 0.46)]), color, 0.7)
    s.fill(_rect(3, rise + h * 0.46, w - 6, h * 0.09), INK)
    s.body(
        polygon([(1, rise + h * 0.55), (w - 1, rise + h * 0.55), (w - 10, rise + h), (10, rise + h)]),
        shade(color, 0.86),
        0.7,
    )
    s.fill(_rect(0, rise + 0.5, w * 0.36, h * 0.44), QColor(255, 255, 255, 12))
    s.rounded(16, rise + h * 0.475, 78, 2.0, 0.8, QColor("#50545b"))  # the disc slot
    for x in (108, 124):
        s.rounded(x, rise + h * 0.475, 11, 2.6, 0.5, QColor("#6b7078"))


def _ps4_slim(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    _, flat = _top(w, d)
    rise = d * TILT
    r = 11.0
    s.body(flat.map(corners(0, 0, w, d + 4, 26, 26, 0, 0)), shade(color, 1.12), 0.9, 1.12)
    s.body(corners(0, rise, w, h * 0.5, 3, 3, r, r), color, 0.7)
    s.body(corners(0, rise + h * 0.56, w, h * 0.44, r, r, 9, 9), shade(color, 0.88), 0.7)
    s.fill(_rect(6, rise + h * 0.46, w - 12, h * 0.13, 2), INK)
    s.rounded(20, rise + h * 0.49, 84, 1.8, 0.8, QColor("#50545b"))
    for x in (120, 196):  # its two ports are far apart
        s.rounded(x, rise + h * 0.48, 11, 2.6, 0.5, QColor("#6b7078"))
    s.circle(w - 24, rise + h * 0.525, 1.3, BLUE)


def _ps4_pro(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, _ = _top(w, d)
    rise = d * TILT
    s.body(top, shade(color, 1.1), 0.8, 1.14)
    # Three slabs.
    each = h * 0.29
    for i in range(3):
        y = rise + i * (each + h * 0.065)
        inset = (0, 1.5, 7)[i]
        s.body(polygon([(inset, y), (w - inset, y), (w - inset - 2 - i * 2, y + each), (inset + 2 + i * 2, y + each)]),
               shade(color, 1 - i * 0.07), 0.7)  # fmt: skip
        if i < 2:
            s.fill(_rect(5, y + each - 0.4, w - 10, h * 0.065 + 0.8), INK)
    s.rounded(20, rise + each + 0.8, 82, 1.9, 0.8, QColor("#50545b"))
    s.rounded(w * 0.62, rise + each + 0.9, 30, 1.3, 0.6, BLUE)
    for x in (112, 128):
        s.rounded(x, rise + 2 * each + h * 0.065 + 0.6, 11, 2.6, 0.5, QColor("#6b7078"))


def _xbox_one(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, flat = _top(w, d, 0.05)
    rise = d * TILT
    s.body(top, shade(color, 1.1), 0.8, 1.12)
    vents = QPainterPath()
    for i in range(22):  # half of the top is a grille
        x = w * 0.53 + i * 6.6
        vents.addPath(polygon([(x, 12), (x + 3.6, 12), (x + 3.6, d - 12), (x, d - 12)]))
    s.fill(flat.map(vents), QColor(0, 0, 0, 150))
    s.body(_rect(0, rise, w, h * 0.72, 1.5), color, 0.8)
    s.fill(
        _rect(2, rise + 2, w * 0.5, h * 0.72 - 4),
        s.vertical(rise, rise + h * 0.7, shade(color, 1.32), shade(color, 0.9)),
    )
    s.body(_rect(5, rise + h * 0.75, w - 10, h * 0.25, 1.5), shade(color, 0.7), 0.7)
    s.rounded(20, rise + h * 0.3, 122, 2.2, 1, QColor("#050607"))
    s.line([(18, rise + h * 0.36), (146, rise + h * 0.36)], QColor(255, 255, 255, 46), 0.6)
    _lamp(s, w - 34, rise + h * 0.36, 8)


def _lamp(s: Sketch, x: float, y: float, r: float) -> None:
    """The lit power button, without the sphere of the logo."""
    s.circle(x, y, r * 1.5, QColor(255, 255, 255, 22))
    s.button(x, y, r, QColor("#dfe3e7"))
    s.circle(x, y, r * 0.34, QColor("#9ba1a8"))


def _xbox_one_s(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, flat = _top(w, d, 0.05)
    rise = d * TILT
    s.body(top, shade(color, 1.02), 0.8, 1.08)
    dots = QPainterPath()
    for row in range(17):  # a round vent of small holes
        for column in range(17):
            x, y = (column - 8) * 6.2, (row - 8) * 6.2
            if x * x + y * y < 52 * 52:
                dots.addEllipse(QPointF(w * 0.74 + x, d * 0.5 + y), 2.0, 2.0)
    s.fill(flat.map(dots), QColor(0, 0, 0, 170))
    s.body(_rect(0, rise, w, h * 0.86, 1.2), color, 0.8, 1.1)
    s.fill(_rect(6, rise + h * 0.86, w - 12, h * 0.14, 1), QColor("#17181b"))
    s.holes(w * 0.53, rise + 6, 26, 10, 5.0, 1.35, QColor(0, 0, 0, 170))
    s.rounded(20, rise + h * 0.3, 118, 2.2, 1, QColor("#0b0c0e"))
    s.rounded(22, rise + h * 0.58, 10, 3.6, 0.6, QColor("#3b3e44"))
    s.rounded(w * 0.86 - 6, rise + 5, 40, 26, 3, color)
    _lamp(s, w - 23, rise + 18, 7)


def _xbox_one_x(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, _ = _top(w, d, 0.05)
    rise = d * TILT
    s.body(top, shade(color, 1.16), 0.8, 1.1)
    s.body(_rect(0, rise, w, h * 0.7, 1), color, 0.8)
    s.fill(_rect(3, rise + h * 0.7, w - 6, h * 0.05), INK)
    s.body(_rect(9, rise + h * 0.75, w - 18, h * 0.25, 1), shade(color, 0.72), 0.7)
    s.rounded(26, rise + h * 0.69, 120, 1.8, 0.8, QColor("#4a4d53"))  # the slot hides under the edge
    s.rounded(16, rise + h * 0.85, 10, 3.4, 0.6, QColor("#50545b"))
    _lamp(s, w - 26, rise + h * 0.35, 6.5)


def _xbox_series_s(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, flat = _top(w, d, 0.05)
    rise = d * TILT
    s.body(top, shade(color, 1.02), 0.8, 1.06)
    disc = QPainterPath()
    disc.addEllipse(QPointF(w * 0.36, d * 0.5), 62, 62)
    s.fill(flat.map(disc), QColor("#131417"))
    dots = QPainterPath()
    for row in range(19):
        for column in range(19):
            x, y = (column - 9) * 6.2 + (row % 2) * 3.1, (row - 9) * 6.2
            if x * x + y * y < 56 * 56:
                dots.addEllipse(QPointF(w * 0.36 + x, d * 0.5 + y), 1.9, 1.9)
    s.fill(flat.map(dots), QColor("#33363b"))
    s.body(_rect(0, rise, w, h, 1.5), color, 0.8, 1.1)
    s.rounded(20, rise + h * 0.62, 11, 4, 0.7, QColor("#3b3e44"))
    s.button(42, rise + h * 0.655, 2.4, QColor("#2b2d31"))
    _lamp(s, w - 26, rise + h * 0.32, 6)


def _xbox_series_x(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, d = model.size_mm
    top, flat = _top(w, d, 0.07)
    rise = d * TILT
    s.body(top, shade(color, 0.8), 0.8)
    for row in range(6):  # a dished grille, green inside
        for column in range(6):
            x, y = w * (0.17 + column * 0.132), d * (0.17 + row * 0.132)
            hole = QPainterPath()
            hole.addEllipse(QPointF(x, y), 7.4, 7.4)
            s.fill(flat.map(hole), INK)
            glow = QPainterPath()
            glow.addEllipse(QPointF(x, y + 2.2), 5.6, 4.4)
            s.fill(flat.map(glow), QColor(38, 128, 46, 60 + row * 26))
    s.body(_rect(0, rise, w, h, 2), color, 1.0, 1.2)
    _lamp(s, 21, rise + 21, 8)
    s.pill(23, rise + h * 0.66, 2.4, 124, QColor("#050607"))
    s.circle(33, rise + h * 0.84, 2.0, QColor("#3b3e44"))
    s.rounded(w - 26, rise + h * 0.9, 12, 4.4, 0.8, QColor("#50545b"))
    s.circle(w - 34, rise + h * 0.91, 2.0, QColor("#3b3e44"))


# --- Nintendo Switch ---


def _pair_of(text: str) -> tuple[QColor, QColor]:
    left, _, right = text.partition("/")
    return QColor(left), QColor(right or left)


def _tablet(s: Sketch, x: float, w: float, h: float, screen_in: float, r: float, base: str, glow: QColor) -> None:
    """The middle of a Switch, with its screen at the real size."""
    s.body(_rect(x, 0, w, h, 2), QColor(base), 0.5)
    glass = _rect(x + 1.4, 1.4, w - 2.8, h - 2.8, 1.6)
    s.fill(glass, GLOSS)
    sw = screen_in * 25.4 * 0.8716
    sh = sw * 9 / 16
    s.screen(x + (w - sw) / 2, (h - sh) / 2, sw, sh, r, glow)
    s.glare(glass)


def _switch(s: Sketch, model: Model, left: QColor, right: QColor) -> None:
    w, h, _ = model.size_mm
    white = model.id == "switch-oled" and left.lightnessF() > 0.7
    side = 35.9
    glow = right if left.hslSaturationF() < 0.2 and right.hslSaturationF() > 0.2 else left
    _tablet(s, side, w - 2 * side, h, model.screen_in or 6.2, 1.0, "#1b1c1f", glow)
    if white:
        s.stroke(_rect(side + 0.4, 0.4, w - 2 * side - 0.8, h - 0.8, 2), QColor("#2b2d31"), 0.6)
    joycon(s, 0, 0, h, left, False)
    joycon(s, w - side, 0, h, right, True)
    for x, y, r in ((side / 2, 28, 7.6), (w - side / 2, 62, 7.6)):
        s.stick(x, y, r, QColor("#26282c"))


def _switch_2(s: Sketch, model: Model, left: QColor, right: QColor) -> None:
    w, h, _ = model.size_mm
    side = 35.9 * h / 102
    _tablet(s, side, w - 2 * side, h, model.screen_in or 7.9, 1.4, "#1b1c1f", left)
    joycon(s, 0, 0, h, left, False, True)
    joycon(s, w - side, 0, h, right, True, True)
    k = h / 102
    for x, y in ((side / 2, 28 * k), (w - side / 2, 62 * k)):
        s.stick(x, y, 7.6 * k, QColor("#26282c"))


def _switch_lite(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, _ = model.size_mm
    s.body(_rect(0, 0, w, h, 15), color, 0.6, 1.14)
    sw = (model.screen_in or 5.5) * 25.4 * 0.8716
    sh = sw * 9 / 16
    x = (w - sw) / 2
    glass = _rect(x - 5, (h - sh) / 2 - 5.5, sw + 10, sh + 11, 2)
    s.fill(glass, GLOSS)
    s.screen(x, (h - sh) / 2, sw, sh, 0.8, color)
    s.glare(glass)
    white = QColor("#eef0f2")
    lx, rx = 20.5, w - 20.5
    s.well(lx, 24, 9.4, color)
    s.stick(lx, 24, 7.6, QColor("#3b3e44") if color.hslSaturationF() > 0.2 else QColor("#d9dcdf"))
    s.cross(lx, 53, 19, 6.4, white)
    for dx, dy, letter in ((0, -1, "X"), (0, 1, "B"), (-1, 0, "Y"), (1, 0, "A")):
        s.button(rx + dx * 7.6, 25 + dy * 7.6, 3.6, white)
        s.text(letter, rx + dx * 7.6, 25 + dy * 7.6, 2.5, QColor("#6b7078"))
    s.well(rx, 55, 9.4, color)
    s.stick(rx, 55, 7.6, QColor("#3b3e44") if color.hslSaturationF() > 0.2 else QColor("#d9dcdf"))
    s.pill(lx + 11, 9, 5, 1.5, white)
    s.pill(rx - 11, 9, 5, 1.5, white)
    s.pill(rx - 11, 9, 1.5, 5, white)
    s.rounded(lx + 5, 70, 4.6, 4.6, 1, white)
    s.button(rx - 7, 72, 2.6, white)


# --- Nintendo 3DS, open ---


def _dual_screens(s: Sketch, model: Model, y: float, x0: float, top: tuple[float, float], bottom: tuple[float, float],
                  low: float, glow: QColor) -> None:  # fmt: skip
    w = model.size_mm[0]
    tw, th = top
    s.screen((w - tw) / 2 + x0, y, tw, th, 0.6, glow)
    bw, bh = bottom
    s.fill(_rect((w - bw) / 2 + x0 - 1.6, low - 1.6, bw + 3.2, bh + 3.2, 1), GLOSS)
    s.screen((w - bw) / 2 + x0, low, bw, bh, 0.6, shade(glow, 0.8))


def _screens_mm(top_in: float, bottom_in: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The upper one is 5:3, the lower one 4:3."""
    a, b = top_in * 25.4, bottom_in * 25.4
    return (a * 0.8575, a * 0.5145), (b * 0.8, b * 0.6)


_BOTTOM_IN = {"3ds": 3.02, "3ds-xl": 4.18, "2ds": 3.02, "new-3ds": 3.33, "new-3ds-xl": 4.18, "new-2ds-xl": 4.18}
_FACES = {"X": "#3f7fd6", "A": "#d8453e", "B": "#e6b422", "Y": "#5fae3e"}


def _controls_3ds(s: Sketch, w: float, y: float, h: float, x: float, color: QColor, new: bool, plain: QColor) -> None:
    """The lower half: circle pad above the D-pad, buttons on the right."""
    s.circle(x, y + h * 0.27, 8.6, shade(color, 0.6))
    s.stick(x, y + h * 0.27, 7.0, QColor("#8f949a"))
    s.cross(x, y + h * 0.62, 17, 5.6, plain)
    for dx, dy, letter in ((0, -1, "X"), (0, 1, "B"), (-1, 0, "Y"), (1, 0, "A")):
        bx, by = w - x + dx * 6.4, y + h * 0.36 + dy * 6.4
        s.button(bx, by, 3.3, QColor("#e4e6e9") if new else plain)
        s.text(letter, bx, by, 2.5, QColor(_FACES[letter]) if new else QColor("#d5d8dc"))
    if new:
        s.button(w - x - 9.5, y + h * 0.1, 1.9, QColor("#8f949a"))  # the small second stick


def _3ds(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, half, _ = model.size_mm
    new = model.id.startswith("new")
    big = model.id.endswith("xl")
    r = 12 if big else 5
    top, bottom = _screens_mm(model.screen_in or 3.53, _BOTTOM_IN[model.id])
    lid = QColor("#1b1c1f") if model.id != "3ds-xl" else QColor("#202226")
    # The upper half, whose outside is coloured and inside is dark.
    s.body(corners(0, 0, w, half - 2, r, r, 2, 2), color, 1.0)
    s.fill(corners(1.6, 1.6, w - 3.2, half - 5, r - 1, r - 1, 1.5, 1.5), lid)
    y = 2 + half
    deck = color if model.id in ("3ds", "new-3ds") else shade(lid, 1.08)
    s.body(corners(0, y, w, half - 2, 2, 2, r, r), color, 1.0)
    s.fill(corners(1.2, y + 1.2, w - 2.4, half - 4.6, 1.5, 1.5, r - 1, r - 1), deck)
    s.fill(_rect(w * 0.14, half - 3, w * 0.72, 6, 1), shade(color, 0.72))
    s.line([(w * 0.14, half), (w * 0.86, half)], QColor(0, 0, 0, 120), 0.5)
    low = y + (half * 0.1 if big else half * 0.09)
    _dual_screens(s, model, (half - top[1]) / 2 - 1, 0, top, bottom, low, color)
    s.circle(w / 2, 4.4 if not big else 4.6, 1.0, QColor("#2a3c63"))
    side = (w - bottom[0]) / 4 + 0.4
    _controls_3ds(s, w, y, half, side, deck, new, QColor("#3b3e44") if deck.lightnessF() > 0.3 else QColor("#2b2d31"))
    if not new:
        for i in range(3):
            s.pill(w / 2 + (i - 1) * bottom[0] / 3, low + bottom[1] + 4.4, bottom[0] / 3.4, 2.6, shade(deck, 0.8))
    else:
        s.pill(w / 2, low + bottom[1] + 4.4, 9, 2.6, shade(deck, 0.7))
        for i in (0, 1):
            s.pill(w - side, y + half * 0.62 + i * 6, 6, 2.2, QColor("#3b3e44"))
    if not big:
        s.glare(corners(1.6, 1.6, w - 3.2, half - 5, r - 1, r - 1, 1.5, 1.5), 18)


def _2ds(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    """One slab that does not fold, with the controls half way up."""
    w, h, _ = model.size_mm
    s.body(corners(0, 0, w, h, 5, 5, 9, 9), color, 1.0)
    face = QColor("#1f2124") if color.lightnessF() < 0.8 else CREAM
    s.fill(corners(2, 2, w - 4, h - 4, 4, 4, 8, 8), face)
    top, bottom = _screens_mm(model.screen_in or 3.53, _BOTTOM_IN[model.id])
    s.fill(_rect((w - top[0]) / 2 - 5, 7, top[0] + 10, top[1] + 9, 2), GLOSS)
    _dual_screens(s, model, 11.5, 0, top, bottom, 68, color)
    x = (w - bottom[0]) / 4 + 0.6
    s.circle(x, 60, 8.6, shade(face, 0.6))
    s.stick(x, 60, 7.0, QColor("#8f949a"))
    s.cross(x, 84, 17, 5.6, color)
    for dx, dy, letter in ((0, -1, "X"), (0, 1, "B"), (-1, 0, "Y"), (1, 0, "A")):
        s.button(w - x + dx * 6.4, 66 + dy * 6.4, 3.3, color)
        s.text(letter, w - x + dx * 6.4, 66 + dy * 6.4, 2.5, QColor(255, 255, 255, 220))
    s.pill(w / 2, 119, 8, 2.6, QColor("#8f949a"))
    s.holes(8, 12, 3, 4, 2.6, 0.7, QColor(0, 0, 0, 150))


def _new_2ds_xl(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, half, _ = model.size_mm
    top, bottom = _screens_mm(model.screen_in or 4.88, _BOTTOM_IN[model.id])
    dark = QColor("#1f2124") if color.hslHueF() > 0.2 else CREAM
    s.body(corners(4, 0, w - 8, half - 4, 6, 6, 1, 1), dark, 0.8)
    s.fill(corners(5.4, 1.4, w - 10.8, half - 6.8, 5, 5, 1, 1), GLOSS)
    y = half + 2
    s.body(corners(0, y - 5, w, half - 1, 5, 5, 8, 8), dark, 0.9)
    # The hinge is outside, in the second colour.
    s.body(_rect(0, y - 7, w, 7, 3), color, 0.5)
    s.line([(7, y + half - 9), (w - 7, y + half - 9)], color, 0.8)
    _dual_screens(s, model, 8, 0, top, bottom, y + 6, color)
    _controls_3ds(s, w, y, half, (w - bottom[0]) / 4 + 0.6, dark, True, color)
    s.pill(w / 2, y + bottom[1] + 11, 9, 2.6, color)


# --- PSP ---


def _psp(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, _ = model.size_mm
    street = model.id == "psp-street"
    outline = corners(0, 0, w, h, *(h * (0.36 if street else 0.44),) * 4)
    s.body(outline, color, 0.9, 1.2)
    if model.id == "psp-1000":  # the first one has a metal band
        s.stroke(corners(1.2, 1.2, w - 2.4, h - 2.4, *(h * 0.43,) * 4), QColor("#a9aeb5"), 1.0)
    sw = (model.screen_in or 4.3) * 25.4 * 0.8716
    sh = sw * 9 / 16
    x, y = (w - sw) / 2, (h - sh) / 2 - 3
    glass = _rect(x - 3, 2.4, sw + 6, h - 4.8, 2)
    s.fill(glass, GLOSS if not street else shade(color, 0.8))
    s.fill(_rect(x - 1, y - 1, sw + 2, sh + 2, 1), GLOSS)
    s.screen(x, y, sw, sh, 0.5, color)
    light = color.lightnessF() > 0.5
    key = shade(color, 0.86) if light else shade(color, 1.18)
    lx, rx = x / 2 - 0.6, w - x / 2 + 0.6
    s.cross(lx + 0.6, h * 0.36, 16.5, 5.4, key)
    s.circle(lx + 1.4, h * 0.7, 6.0, shade(color, 0.55))
    s.stick(lx + 1.4, h * 0.7, 4.8, QColor("#5a5e65") if light else QColor("#3b3e44"))
    shapes = (("t", 0, -1), ("x", 0, 1), ("s", -1, 0), ("o", 1, 0))
    for shape, dx, dy in shapes:
        bx, by = rx - 0.6 + dx * 7.0, h * 0.37 + dy * 7.0
        s.button(bx, by, 3.6, key)
        _symbol(s, shape, bx, by, 1.5, QColor("#6b7078") if light else QColor("#c9ccd1"))
    keys = 6
    for i in range(keys):
        px = x + 6 + i * (sw - 12) / (keys - 1)
        if model.id == "psp-3000":
            s.pill(px, h - 7, 8, 3.2, shade(key, 0.9))
        elif street:
            s.pill(px, h - 7, 6.5, 2.2, shade(key, 0.8))
        else:
            s.fill(_rect(px - 4.2, h - 8.4, 8.4, 3, 1.5 if i in (0, keys - 1) else 0.6), shade(key, 0.9))
    if model.id == "psp-3000":
        s.circle(w / 2 + 20, h - 7, 0.6, QColor("#0b0c0e"))  # the microphone
    if not street:
        s.glare(glass, 34)


def _symbol(s: Sketch, shape: str, x: float, y: float, k: float, ink: QColor) -> None:
    if shape == "t":
        s.line([(x, y - k), (x + k, y + k * 0.7), (x - k, y + k * 0.7), (x, y - k)], ink, 0.5)
    elif shape == "x":
        s.line([(x - k, y - k), (x + k, y + k)], ink, 0.5)
        s.line([(x + k, y - k), (x - k, y + k)], ink, 0.5)
    elif shape == "s":
        s.line([(x - k, y - k), (x + k, y - k), (x + k, y + k), (x - k, y + k), (x - k, y - k)], ink, 0.5)
    else:
        ring = QPainterPath()
        ring.addEllipse(QPointF(x, y), k * 1.1, k * 1.1)
        s.stroke(ring, ink, 0.5)


#: How far the PSP Go's screen slides up.
_SLIDE = 26


def _psp_go(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, _ = model.size_mm
    s.body(corners(0, _SLIDE, w, h, 14, 14, 17, 17), shade(color, 0.92), 0.8)
    y = h + 2
    light = color.lightnessF() > 0.5
    key = shade(color, 0.8) if light else shade(color, 1.22)
    s.cross(17, y + 11, 14, 4.8, key)
    s.circle(38, y + 14, 5.2, shade(color, 0.5))
    s.stick(38, y + 14, 4.2, QColor("#5a5e65"))
    for shape, dx, dy in (("t", 0, -1), ("x", 0, 1), ("s", -1, 0), ("o", 1, 0)):
        bx, by = w - 17 + dx * 5.8, y + 11 + dy * 5.8
        s.button(bx, by, 2.9, key)
        _symbol(s, shape, bx, by, 1.2, QColor("#6b7078") if light else QColor("#c9ccd1"))
    for i in (0, 1):
        s.pill(w - 48 + i * 11, y + 19, 7.5, 2.4, key)
    lid = corners(0, 0, w, h - 1, 15, 15, 13, 13)
    s.body(lid, color, 0.8)
    glass = corners(2, 2, w - 4, h - 5, 13, 13, 11, 11)
    s.fill(glass, GLOSS)
    sw = (model.screen_in or 3.8) * 25.4 * 0.8716
    s.screen((w - sw) / 2, (h - sw * 9 / 16) / 2, sw, sw * 9 / 16, 0.5, color)
    s.glare(glass)


# --- handheld computers ---

_DECK = [
    (149, 1.5), (110, 1.5), (72, 1.5), (40, 0.6), (17, 5), (5, 20), (1, 44), (0.8, 74), (6, 100), (18, 114.6),
    (34, 116), (52, 109), (72, 106), (110, 106), (149, 106),
]  # fmt: skip


def _deck(s: Sketch, model: Model, color: QColor, _: QColor, sticks: bool = True) -> None:
    w = model.size_mm[0]
    oled = model.id == "deck-oled"
    s.body(mirrored(_DECK, w), color, 1.0, 1.16)
    light = color.lightnessF() > 0.5
    ink = QColor("#3b3e44") if light else QColor("#141518")
    # The OLED model has a larger screen in the same glass.
    sw = (model.screen_in or 7) * 25.4 * 0.848
    sh = sw * 10 / 16
    gw, gh = 166, 101
    glass = _rect((w - gw) / 2, 3, gw, gh, 4)
    s.fill(glass, GLOSS)
    s.screen(
        (w - sw) / 2, 3 + (gh - sh) / 2, sw, sh, 0.8 if oled else 0.4, QColor("#e2742f") if oled else QColor("#3a7bc8")
    )
    s.glare(glass)
    for side, x in ((-1, 47.0), (1, w - 47.0)):
        s.well(x, 26, 10.4, color)
        if sticks:
            s.stick(x, 26, 8.6, QColor("#1a1b1e") if oled else QColor("#3d4147"))
        # The square touch surfaces, tilted a little.
        s.p.save()
        s.p.translate(x - side * -4, 62)
        s.p.rotate(side * -6)
        s.body(_rect(-16.4, -16.4, 32.8, 32.8, 3), shade(color, 0.8) if not light else shade(color, 0.9), 0.5, 1.1)
        s.p.restore()
        s.pill(x + side * -8, 88, 9, 2.6, ink)
    s.cross(21, 25, 21, 7, ink)
    for dx, dy, letter in ((0, -1, "Y"), (0, 1, "A"), (-1, 0, "X"), (1, 0, "B")):
        s.button(w - 21 + dx * 7.6, 25 + dy * 7.6, 3.9, ink)
        s.text(letter, w - 21 + dx * 7.6, 25 + dy * 7.6, 2.8, QColor("#c9ccd1"))
    s.pill(w - 70, 0.9, 11, 1.6, QColor("#f07a2f") if oled else shade(color, 0.7))


def _handheld(s: Sketch, model: Model, color: QColor, _: QColor) -> None:
    w, h, _ = model.size_mm
    outline = mirrored([(140, 1), (90, 1), (50, 1), (24, 3), (8, 12), (1, 36), (2, 74), (10, 100), (22, 110), (36, 107),
                        (56, 103), (90, 103), (140, 103)], w)  # fmt: skip
    s.body(outline, color, 1.0, 1.16)
    sw = (model.screen_in or 7) * 25.4 * 0.8716
    sh = sw * 9 / 16
    glass = _rect((w - sw) / 2 - 6, 5, sw + 12, 94, 3)
    s.fill(glass, GLOSS)
    s.screen((w - sw) / 2, 5 + (94 - sh) / 2, sw, sh, 0.5, QColor("#7a4fc0"))
    s.glare(glass)
    key = shade(color, 0.6) if color.lightnessF() > 0.5 else shade(color, 1.2)
    for x, y in ((29, 25), (w - 29, 58)):
        s.well(x, y, 9.6, color)
        s.stick(x, y, 7.8, QColor("#33363b"))
    s.cross(29, 57, 19, 6.2, key)
    for dx, dy, letter in ((0, -1, "Y"), (0, 1, "A"), (-1, 0, "X"), (1, 0, "B")):
        s.button(w - 29 + dx * 7.4, 25 + dy * 7.4, 3.7, key)
        s.text(letter, w - 29 + dx * 7.4, 25 + dy * 7.4, 2.7, QColor("#c9ccd1"))


# The controls of a Steam Deck, for the page about controllers.
_DECK_PADS = {"lpad": Control(43, 62, 32.8, 32.8, 3, 6), "rpad": Control(255, 62, 32.8, 32.8, 3, -6)}
LAYOUTS["deck"] = Layout(
    298, 117, "#24272c", QPainterPath,
    {**pad(21, 25, 21, 7), **faces(277, 25, 7.6, 7.8), "home": Control(55, 88, 9, 2.6, 1.3),
     "quick": Control(243, 88, 9, 2.6, 1.3), **_DECK_PADS},
    {"left": (47, 26, 8.6), "right": (251, 26, 8.6)},
    lambda s, _, color: _deck(s, MODELS["deck-lcd"], color, color, sticks=False), "#3d4147",
    shoulders={
        "l2": lambda: corners(20, -9, 40, 30, 14, 8, 0, 0), "r2": lambda: corners(238, -9, 40, 30, 8, 14, 0, 0),
        "l1": lambda: corners(14, -2.6, 56, 26, 18, 3, 0, 0), "r1": lambda: corners(228, -2.6, 56, 26, 3, 18, 0, 0),
    },
    lift=10,
    trackpads={"left": _DECK_PADS["lpad"], "right": _DECK_PADS["rpad"]},
)  # fmt: skip


DRAWINGS: dict[str, Drawing] = {
    "ps5": _ps5(False),
    "ps5-digital": _ps5(True),
    "ps5-slim": _ps5_slim(False),
    "ps5-slim-digital": _ps5_slim(True),
    "ps5-pro": _ps5_pro,
    "ps4": _ps4,
    "ps4-slim": _ps4_slim,
    "ps4-pro": _ps4_pro,
    "xbox-one": _xbox_one,
    "xbox-one-s": _xbox_one_s,
    "xbox-one-x": _xbox_one_x,
    "xbox-series-s": _xbox_series_s,
    "xbox-series-x": _xbox_series_x,
    "switch": _switch,
    "switch-2019": _switch,
    "switch-oled": _switch,
    "switch-lite": _switch_lite,
    "switch-2": _switch_2,
    "3ds": _3ds,
    "3ds-xl": _3ds,
    "new-3ds": _3ds,
    "new-3ds-xl": _3ds,
    "2ds": _2ds,
    "new-2ds-xl": _new_2ds_xl,
    "psp-1000": _psp,
    "psp-2000": _psp,
    "psp-3000": _psp,
    "psp-street": _psp,
    "psp-go": _psp_go,
    "deck-lcd": _deck,
    "deck-oled": _deck,
    "handheld": _handheld,
}

_LYING = {"ps4", "ps4-slim", "ps4-pro", "xbox-one", "xbox-one-s", "xbox-one-x", "xbox-series-s", "xbox-series-x"}
_FOLDING = {"3ds", "3ds-xl", "new-3ds", "new-3ds-xl", "new-2ds-xl"}


def canvas(model: Model) -> tuple[float, float]:
    """The size of the picture in millimetres."""
    w, h, d = model.size_mm
    if model.id in _LYING:
        return w, h + d * TILT
    if model.id in _FOLDING:
        return w, 2 * h
    if model.id == "psp-go":
        return w, h + _SLIDE
    return w, h


def draw(s: Sketch, model: Model, finish: str = "") -> None:
    DRAWINGS[model.id](s, model, *_pair_of(finish or model.colors[0][1]))


def _trimmed(image: QImage) -> QImage:
    """Without the transparent margins, so that every console is as large as its place allows."""
    if image.isNull() or not image.hasAlphaChannel():
        return image
    alpha = image.convertToFormat(QImage.Format.Format_Alpha8)
    data, stride, width = bytes(alpha.constBits()), alpha.bytesPerLine(), alpha.width()
    left, right, rows = width, 0, []
    for y in range(alpha.height()):
        row = data[y * stride : y * stride + width]
        if row.strip(b"\0"):
            rows.append(y)
            left = min(left, width - len(row.lstrip(b"\0")))
            right = max(right, len(row.rstrip(b"\0")))
    return image.copy(left, rows[0], right - left, rows[-1] - rows[0] + 1) if rows else image


class ConsoleFigure(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._model, self._finish = "", ""
        self._fit = 0.0
        self._photos = True
        self._revision = 0
        self._shown, self._photo = "", QImage()
        self.setAntialiasing(True)

    def _put(self, name: str, value) -> None:
        if value != getattr(self, name):
            setattr(self, name, value)
            self.changed.emit()
            self.update()

    model = Property(str, lambda self: self._model, lambda self, v: self._put("_model", v), notify=changed)
    #: A colour of the catalogue, "#rrggbb" or "#left/#right".
    finish = Property(str, lambda self: self._finish, lambda self, v: self._put("_finish", v), notify=changed)
    #: Millimetres the item's height stands for, to compare models at the same scale; 0 fills the item.
    span = Property(float, lambda self: self._fit, lambda self, v: self._put("_fit", v), notify=changed)

    #: Whether to show a photo where there is one, instead of the drawing.
    photos = Property(bool, lambda self: self._photos, lambda self, v: self._put("_photos", v), notify=changed)

    def _picture(self) -> Picture | None:
        return console_picture(self._model) if self._photos else None

    #: Goes up when a photo has been downloaded.
    revision = Property(int, lambda self: self._revision, lambda self, v: self._put("_revision", v), notify=changed)
    pictured = Property(bool, lambda self: self._picture() is not None, notify=changed)
    credit = Property(str, lambda self: picture.credit if (picture := self._picture()) else "", notify=changed)

    def paint(self, painter) -> None:
        model = MODELS.get(self._model)
        if model is None or self.width() <= 0 or self.height() <= 0:
            return
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        if (picture := self._picture()) is not None:
            if self._shown != str(picture.path):
                self._shown = str(picture.path)
                self._photo = _trimmed(QImage(self._shown))
            if not self._photo.isNull():
                self._paint_photo(painter, model)
                return
        painter.setPen(NOTHING)
        w, h = canvas(model)
        margin = 0.012 * max(w, h)
        scale = min(self.width() / (w + 2 * margin), self.height() / (h + 2 * margin))
        if self._fit > 0:
            scale = min(scale, self.height() / self._fit)
        painter.translate((self.width() - w * scale) / 2, (self.height() - h * scale) / 2)
        painter.scale(scale, scale)
        draw(Sketch(painter), model, self._finish)

    def _paint_photo(self, painter, model: Model) -> None:
        image = self._photo
        scale = min(self.width() / image.width(), self.height() / image.height())
        if self._fit > 0:  # as wide as the drawing would be, next to others at the same scale
            scale = min(scale, canvas(model)[0] * self.height() / self._fit / image.width())
        w, h = image.width() * scale, image.height() * scale
        place = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        if not image.hasAlphaChannel():  # with what is behind the console
            card = QPainterPath()
            card.addRoundedRect(place, 10, 10)
            painter.setClipPath(card)
        paint_smooth(painter, place, image)


__all__ = ["BLACK", "DRAWINGS", "ConsoleFigure", "canvas", "draw"]
