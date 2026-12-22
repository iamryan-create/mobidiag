"""Drawing tools shared by the pictures of consoles and controllers.

Everything is in millimetres, seen from the front, with light from the top left. The pictures are
drawings of the shapes, without the makers' logos.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTransform,
)

from .figure import continuous_path, shade, wallpaper

NOTHING = Qt.PenStyle.NoPen
BLACK, INK = QColor("#141518"), QColor("#0b0c0e")

Point = tuple[float, float]


def smooth(points: Sequence[Point]) -> QPainterPath:
    """A closed curve through the points."""
    count = len(points)
    path = QPainterPath(QPointF(*points[0]))
    for i in range(count):
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = (points[(i + k) % count] for k in (-1, 0, 1, 2))
        path.cubicTo(
            bx + (cx - ax) / 6, by + (cy - ay) / 6, cx - (dx - bx) / 6, cy - (dy - by) / 6, cx, cy
        )  # fmt: skip
    path.closeSubpath()
    return path


def mirrored(half: Sequence[Point], width: float) -> QPainterPath:
    """A symmetric curve from its left half, listed from the top centre to the bottom centre."""
    rest = [(width - x, y) for x, y in reversed(half[1:-1])]
    return smooth([*half, *rest])


def polygon(points: Iterable[Point]) -> QPainterPath:
    path = QPainterPath()
    for index, point in enumerate(points):
        path.lineTo(QPointF(*point)) if index else path.moveTo(QPointF(*point))
    path.closeSubpath()
    return path


def corners(x: float, y: float, w: float, h: float, tl: float, tr: float, br: float, bl: float) -> QPainterPath:
    """A rectangle with a radius for each corner."""
    path = QPainterPath(QPointF(x + tl, y))
    path.lineTo(x + w - tr, y)
    path.arcTo(QRectF(x + w - 2 * tr, y, 2 * tr, 2 * tr), 90, -90) if tr else None
    path.lineTo(x + w, y + h - br)
    path.arcTo(QRectF(x + w - 2 * br, y + h - 2 * br, 2 * br, 2 * br), 0, -90) if br else None
    path.lineTo(x + bl, y + h)
    path.arcTo(QRectF(x, y + h - 2 * bl, 2 * bl, 2 * bl), 270, -90) if bl else None
    path.lineTo(x, y + tl)
    path.arcTo(QRectF(x, y, 2 * tl, 2 * tl), 180, -90) if tl else None
    path.closeSubpath()
    return path


class Sketch:
    """A painter whose unit is the millimetre."""

    def __init__(self, p: QPainter) -> None:
        self.p = p
        p.setPen(NOTHING)

    # --- surfaces ---

    def fill(self, path: QPainterPath, brush: QBrush | QColor | QLinearGradient | QRadialGradient) -> None:
        self.p.fillPath(path, brush)

    def body(self, path: QPainterPath, color: QColor, edge: float = 0.9, light: float = 1.22) -> None:
        """A solid part: lit from the top left, with a bright rim."""
        box = path.boundingRect()
        # Dark parts get a lighter rim, or they would vanish on a dark window.
        base = color if color.lightnessF() > 0.25 else shade(color, 1.16)
        rim = QLinearGradient(box.topLeft(), box.bottomRight())
        # Light parts get a darker one, for the same reason.
        light_rim = ((0, 1.1), (0.3, 0.84), (0.75, 0.7), (1, 0.8))
        dark_rim = ((0, 1.55), (0.35, 1.08), (0.75, 0.85), (1, 1.15))
        for stop, factor in light_rim if color.lightnessF() > 0.75 else dark_rim:
            rim.setColorAt(stop, shade(base, factor))
        self.fill(path, rim)
        surface = QLinearGradient(box.topLeft(), QPointF(box.left() + box.width() * 0.45, box.bottom()))
        surface.setColorAt(0, shade(color, light))
        surface.setColorAt(0.5, color)
        surface.setColorAt(1, shade(color, 0.88 if color.lightnessF() > 0.6 else 0.8))
        self.p.save()
        self.p.setClipPath(path)
        # The rim stays visible where the inside is moved away from the edge.
        inner = QTransform()
        inner.translate(box.center().x(), box.center().y())
        inner.scale(1 - 2 * edge / max(box.width(), 1), 1 - 2 * edge / max(box.height(), 1))
        inner.translate(-box.center().x(), -box.center().y())
        self.fill(inner.map(path), surface)
        self.p.restore()

    def rounded(self, x: float, y: float, w: float, h: float, r: float, brush) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, w, h), r, r)
        self.fill(path, brush)

    def circle(self, x: float, y: float, r: float, brush) -> None:
        path = QPainterPath()
        path.addEllipse(QPointF(x, y), r, r)
        self.fill(path, brush)

    def line(self, points: Sequence[Point], color: QColor, width: float) -> None:
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(QPointF(*point))
        self.stroke(path, color, width)

    def stroke(self, path: QPainterPath, color: QColor, width: float) -> None:
        pen = QPen(color, width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        self.p.strokePath(path, pen)

    def vertical(self, y1: float, y2: float, *colors: QColor) -> QLinearGradient:
        gradient = QLinearGradient(0, y1, 0, y2)
        for index, color in enumerate(colors):
            gradient.setColorAt(index / max(len(colors) - 1, 1), color)
        return gradient

    def horizontal(self, x1: float, x2: float, *colors: QColor) -> QLinearGradient:
        gradient = QLinearGradient(x1, 0, x2, 0)
        for index, color in enumerate(colors):
            gradient.setColorAt(index / max(len(colors) - 1, 1), color)
        return gradient

    def text(self, text: str, x: float, y: float, height: float, color: QColor) -> None:
        font = QFont("Instrument Sans")
        font.setPixelSize(100)
        font.setWeight(QFont.Weight.DemiBold)
        path = QPainterPath()
        path.addText(0, 0, font, text)
        box = path.boundingRect()
        if box.isEmpty():
            return
        scale = height / box.height()
        move = QTransform(scale, 0, 0, scale, x - box.center().x() * scale, y - box.center().y() * scale)
        self.fill(move.map(path), color)

    # --- parts ---

    def screen(self, x: float, y: float, w: float, h: float, r: float, color: QColor) -> None:
        wallpaper(self.p, QRectF(x, y, w, h), r, color)

    def glare(self, path: QPainterPath, strength: int = 30) -> None:
        """A reflection across a flat glass."""
        box = path.boundingRect()
        self.p.save()
        self.p.setClipPath(path)
        sheen = polygon(
            [
                (box.left() + box.width() * 0.58, box.top()),
                (box.right(), box.top()),
                (box.right(), box.bottom()),
                (box.left() + box.width() * 0.82, box.bottom()),
            ]
        )
        light = QLinearGradient(box.topRight(), box.bottomLeft())
        light.setColorAt(0, QColor(255, 255, 255, strength))
        light.setColorAt(1, QColor(255, 255, 255, 4))
        self.fill(sheen, light)
        self.p.restore()

    def button(self, x: float, y: float, r: float, color: QColor) -> None:
        self.circle(x, y + r * 0.1, r * 1.12, QColor(0, 0, 0, 70))
        top = QLinearGradient(x - r, y - r, x + r, y + r)
        top.setColorAt(0, shade(color, 1.35))
        top.setColorAt(0.5, color)
        top.setColorAt(1, shade(color, 0.7))
        self.circle(x, y, r, top)

    def pill(self, x: float, y: float, w: float, h: float, color: QColor, angle: float = 0) -> None:
        self.p.save()
        self.p.translate(x, y)
        self.p.rotate(angle)
        r = min(w, h) / 2
        self.rounded(-w / 2 - 0.3, -h / 2 - 0.2, w + 0.6, h + 0.7, r, QColor(0, 0, 0, 60))
        self.rounded(-w / 2, -h / 2, w, h, r, self.vertical(-h / 2, h / 2, shade(color, 1.3), shade(color, 0.8)))
        self.p.restore()

    def cross(self, x: float, y: float, size: float, arm: float, color: QColor) -> None:
        """A D-pad: ``size`` from end to end, ``arm`` wide."""
        a, s = arm / 2, size / 2
        path = QPainterPath()
        path.addRoundedRect(QRectF(x - a, y - s, arm, size), 1.1, 1.1)
        other = QPainterPath()
        other.addRoundedRect(QRectF(x - s, y - a, size, arm), 1.1, 1.1)
        path = path.united(other)
        self.fill(path.translated(0, 0.5), QColor(0, 0, 0, 80))
        self.body(path, color, 0.45)
        self.circle(x, y, a * 0.62, shade(color, 0.8))

    def well(self, x: float, y: float, r: float, color: QColor) -> None:
        """The hole a stick stands in."""
        hole = QRadialGradient(x, y - r * 0.25, r * 1.25)
        hole.setColorAt(0, shade(color, 0.35))
        hole.setColorAt(0.8, shade(color, 0.7))
        hole.setColorAt(1, shade(color, 1.2))
        self.circle(x, y, r, hole)

    def stick(self, x: float, y: float, r: float, color: QColor) -> None:
        self.circle(x, y + r * 0.13, r * 1.03, QColor(0, 0, 0, 90))
        rim = QLinearGradient(x - r, y - r, x + r, y + r)
        rim.setColorAt(0, shade(color, 1.4))
        rim.setColorAt(1, shade(color, 0.6))
        self.circle(x, y, r, rim)
        dish = QRadialGradient(x, y + r * 0.25, r)
        dish.setColorAt(0, shade(color, 1.16))
        dish.setColorAt(1, shade(color, 0.72))
        self.circle(x, y, r * 0.8, dish)

    def holes(self, x: float, y: float, columns: int, rows: int, step: float, r: float, color: QColor) -> None:
        path = QPainterPath()
        for row in range(rows):
            for column in range(columns):
                path.addEllipse(QPointF(x + (column + (row % 2) / 2) * step, y + row * step * 0.87), r, r)
        self.fill(path, color)


__all__ = [
    "BLACK", "INK", "NOTHING", "Sketch", "continuous_path", "corners", "mirrored", "polygon", "shade", "smooth",
]  # fmt: skip
