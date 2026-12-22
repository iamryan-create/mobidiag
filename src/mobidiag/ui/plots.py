"""The travel of a stick, as a round chart: where it is, where it rests and how far it got."""

from __future__ import annotations

import math

from PySide6.QtCore import Property, QPointF, Signal
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtQuick import QQuickPaintedItem

from .sketch import NOTHING

#: Sticks go a little beyond the circle on the diagonals.
ROOM = 1.12


class StickPlot(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._values = {
            "position": [],
            "reach": [],
            "center": [],
            "ink": QColor("#ffffff"),
            "grid": QColor(255, 255, 255, 40),
            "accent": QColor("#19b7c4"),
            "mark": QColor("#fbb315"),
        }
        self.setAntialiasing(True)

    def _get(name):  # noqa: N805
        return lambda self: self._values[name]

    def _set(name):  # noqa: N805
        def setter(self, value) -> None:
            if value != self._values[name]:
                self._values[name] = value
                self.changed.emit()
                self.update()

        return setter

    #: x and y now, from -1 to 1.
    position = Property("QVariantList", _get("position"), _set("position"), notify=changed)
    #: The farthest point in each direction, starting from the right and going down.
    reach = Property("QVariantList", _get("reach"), _set("reach"), notify=changed)
    #: Where it rests: x, y and how far from the middle it was seen.
    center = Property("QVariantList", _get("center"), _set("center"), notify=changed)
    ink = Property(QColor, _get("ink"), _set("ink"), notify=changed)
    grid = Property(QColor, _get("grid"), _set("grid"), notify=changed)
    accent = Property(QColor, _get("accent"), _set("accent"), notify=changed)
    mark = Property(QColor, _get("mark"), _set("mark"), notify=changed)

    def paint(self, p) -> None:
        p.setRenderHint(p.RenderHint.Antialiasing)
        middle = QPointF(self.width() / 2, self.height() / 2)
        full = min(self.width(), self.height()) / 2 / ROOM
        if full <= 4:
            return
        v = self._values
        reach = [min(float(r), ROOM) for r in v["reach"]]
        if any(reach):
            path = QPainterPath()
            step = 2 * math.pi / len(reach)
            # A single direction not measured is no notch: the outline goes straight past it.
            tried = [i for i, r in enumerate(reach) if r or not (reach[i - 1] and reach[(i + 1) % len(reach)])]
            for i in tried:
                r = reach[i]
                angle = (i + 0.5) * step
                point = middle + QPointF(math.cos(angle), math.sin(angle)) * (r * full)
                path.lineTo(point) if i != tried[0] else path.moveTo(point)
            path.closeSubpath()
            fill = QColor(v["accent"])
            fill.setAlphaF(0.22)
            p.fillPath(path, fill)
            p.strokePath(path, QPen(v["accent"], 1.5))
        p.setBrush(QColor(0, 0, 0, 0))
        p.setPen(QPen(v["grid"], 1))
        for r in (1.0, 0.5):
            p.drawEllipse(middle, r * full, r * full)
        for dx, dy in ((1, 0), (0, 1)):
            p.drawLine(middle - QPointF(dx, dy) * full, middle + QPointF(dx, dy) * full)
        if len(v["center"]) == 3:
            x, y, far = (float(value) for value in v["center"])
            ring = QColor(v["mark"])
            p.setPen(QPen(ring, 1.5))
            ring.setAlphaF(0.2)
            p.setBrush(ring)
            size = max(far * full, 3)
            p.drawEllipse(middle, size, size)
        if len(v["position"]) == 2:
            x, y = (float(value) for value in v["position"])
            at = middle + QPointF(x, y) * full
            p.setPen(QPen(v["ink"], 1.5))
            p.drawLine(middle, at)
            p.setPen(NOTHING)
            p.setBrush(v["ink"])
            p.drawEllipse(at, 5, 5)
