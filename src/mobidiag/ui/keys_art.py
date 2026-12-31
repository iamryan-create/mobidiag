"""The drawing of a keyboard, on which every key that answers lights up."""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainterPath, QPen
from PySide6.QtQuick import QQuickPaintedItem

from .. import keymap

_ARROWS = {keymap.UP: (0, -1), keymap.DOWN: (0, 1), keymap.LEFT: (-1, 0), keymap.RIGHT: (1, 0)}


class KeyboardFigure(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._values = {
            "language": "us",
            "size": keymap.FULL,
            "pressed": [],
            "tried": [],
            "bounced": [],
            "absent": [],
            "family": "",
            "ink": QColor("#ffffff"),
            "quiet": QColor("#9c9c9c"),
            "edge": QColor(255, 255, 255, 40),
            "well": QColor(255, 255, 255, 15),
            "lit": QColor(255, 255, 255, 50),
            "accent": QColor("#ffffff"),
            "accentInk": QColor("#000000"),
            "mark": QColor("#fbb315"),
        }
        self._keys = keymap.plan()
        self.setAntialiasing(True)

    def _get(name):  # noqa: N805
        return lambda self: self._values[name]

    def _set(name):  # noqa: N805
        def setter(self, value) -> None:
            if value != self._values[name]:
                self._values[name] = value
                if name in ("language", "size"):
                    self._plan()
                self.changed.emit()
                self.update()

        return setter

    def _plan(self) -> None:
        language, size = self._values["language"], self._values["size"]
        if language in keymap.LANGUAGES and size in keymap.SIZES:
            self._keys = keymap.plan(language, size)

    language = Property(str, _get("language"), _set("language"), notify=changed)
    size = Property(str, _get("size"), _set("size"), notify=changed)
    pressed = Property("QVariantList", _get("pressed"), _set("pressed"), notify=changed)
    tried = Property("QVariantList", _get("tried"), _set("tried"), notify=changed)
    #: Came down twice for one press.
    bounced = Property("QVariantList", _get("bounced"), _set("bounced"), notify=changed)
    #: Not on this keyboard, says the user.
    absent = Property("QVariantList", _get("absent"), _set("absent"), notify=changed)
    family = Property(str, _get("family"), _set("family"), notify=changed)
    ink = Property(QColor, _get("ink"), _set("ink"), notify=changed)
    quiet = Property(QColor, _get("quiet"), _set("quiet"), notify=changed)
    edge = Property(QColor, _get("edge"), _set("edge"), notify=changed)
    well = Property(QColor, _get("well"), _set("well"), notify=changed)
    lit = Property(QColor, _get("lit"), _set("lit"), notify=changed)
    accent = Property(QColor, _get("accent"), _set("accent"), notify=changed)
    accentInk = Property(QColor, _get("accentInk"), _set("accentInk"), notify=changed)
    mark = Property(QColor, _get("mark"), _set("mark"), notify=changed)
    #: Width divided by height.
    ratio = Property(float, lambda self: (lambda w, h: w / h)(*keymap.extent(self._keys)), notify=changed)

    def _unit(self) -> float:
        width, height = keymap.extent(self._keys)
        return min(self.width() / width, self.height() / height)

    @Slot(float, float, result=int)
    def keyAt(self, x: float, y: float) -> int:  # noqa: N802
        """The number of the key at a place on the item, or -1."""
        unit = self._unit()
        for key in self._keys:
            left, right = key.x * unit, (key.x + key.width) * unit
            if left <= x < right and key.y * unit <= y < (key.y + key.height) * unit:
                return key.code
        return -1

    def _outline(self, key: keymap.Key, unit: float) -> QPainterPath:
        gap = max(1.0, unit * 0.05)
        radius = min(unit * 0.2, 9.0)
        path = QPainterPath()
        body = QRectF(key.x * unit, key.y * unit, key.width * unit, key.height * unit)
        path.addRoundedRect(body.adjusted(gap, gap, -gap, -gap), radius, radius)
        if key.notch:
            top = QRectF((key.x - key.notch) * unit, key.y * unit, (key.width + key.notch) * unit, unit)
            nose = QPainterPath()
            nose.addRoundedRect(top.adjusted(gap, gap, -gap, -gap), radius, radius)
            path = path.united(nose).simplified()
        return path

    def paint(self, p) -> None:
        p.setRenderHint(p.RenderHint.Antialiasing)
        unit, v = self._unit(), self._values
        if unit < 4:
            return
        pressed, tried, bounced, absent = (set(map(int, v[n])) for n in ("pressed", "tried", "bounced", "absent"))
        for key in self._keys:
            path = self._outline(key, unit)
            missing = key.code in absent or key.code == keymap.FN
            down, answered = key.code in pressed, key.code in tried
            fill = v["accent"] if down else v["lit"] if answered else v["well"]
            p.setBrush(Qt.BrushStyle.NoBrush if missing else fill)
            pen = QPen(v["mark"] if key.code in bounced else v["edge"], 1.6 if key.code in bounced else 1.0)
            if missing:
                pen.setStyle(Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.drawPath(path)
            ink = QColor(v["accentInk"] if down else v["ink"] if answered else v["quiet"])
            if missing:
                ink.setAlphaF(0.45)
            self._print(p, key, unit, ink)

    def _print(self, p, key: keymap.Key, unit: float, ink: QColor) -> None:
        area = QRectF(key.x * unit, key.y * unit, key.width * unit, key.height * unit)
        if key.code in _ARROWS:
            self._arrow(p, area.center(), min(unit * 0.13, area.height() * 0.17), _ARROWS[key.code], ink)
            return
        if not key.text:
            return
        p.setPen(ink)
        letter = len(key.text) == 1
        size = min(unit * (0.36 if letter else 0.28), 15.0 if letter else 12.5)
        # Both signs of a key fit from here on.
        both = bool(key.above) and unit >= 26
        font = QFont(v) if (v := self._values["family"]) else QFont()
        font.setWeight(QFont.Weight.Medium)
        font.setPixelSize(max(6, round(min(unit * 0.29, 12.5) if both else size)))
        room = area.width() - unit * 0.18
        while QFontMetricsF(font).horizontalAdvance(key.text) > room and font.pixelSize() > 5:
            font.setPixelSize(font.pixelSize() - 1)
        p.setFont(font)
        middle = Qt.AlignmentFlag.AlignCenter
        if both:
            half = min(area.height(), unit) / 2
            upper, lower = QRectF(area), QRectF(area)
            upper.setHeight(half * 1.12)
            lower.setTop(area.top() + half * 0.88)
            p.drawText(lower, middle, key.text)
            faint = QColor(ink)
            faint.setAlphaF(ink.alphaF() * 0.72)
            p.setPen(faint)
            p.drawText(upper, middle, key.above)
        else:
            p.drawText(area, middle, key.text)

    @staticmethod
    def _arrow(p, middle: QPointF, reach: float, way: tuple[int, int], ink: QColor) -> None:
        dx, dy = way
        p.setPen(QPen(ink, max(1.2, reach * 0.32), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        tip = middle + QPointF(dx, dy) * (reach * 0.5)
        for side in (-1, 1):
            p.drawLine(tip, tip + QPointF(-dx * reach + dy * side * reach, -dy * reach + dx * side * reach))
