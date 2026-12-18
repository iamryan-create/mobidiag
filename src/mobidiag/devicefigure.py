"""A to-scale drawing of the device's front, with its charge on the screen."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from .models import DeviceReport
from .shapes import FULL_SCREEN, HOME_BUTTON, ISLAND, NOTCH, DeviceShape, shape_for

BODY = QColor("#1c1c1e")
FRAME = QColor("#8e8e93")
BUTTON = QColor("#6e6e73")
CUTOUT = QColor("#000000")

#: Corner radius as a share of the width, by front style.
_CORNER = {HOME_BUTTON: 0.13, NOTCH: 0.155, ISLAND: 0.16, FULL_SCREEN: 0.12}


class DeviceFigure(QWidget):
    """Draws ``shape_for(report)``; shows nothing when the device has no known shape."""

    MARGIN = 6  # room for the side buttons

    def __init__(self, report: DeviceReport, height: int = 260) -> None:
        super().__init__()
        self.report = report
        self.shape: DeviceShape | None = shape_for(report)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        if self.shape is None:
            self.setFixedSize(0, 0)
            self.hide()
            return
        self.scale = (height - 2 * self.MARGIN) / self.shape.height_mm
        width = round(self.shape.width_mm * self.scale) + 2 * self.MARGIN
        self.setFixedSize(width, height)
        size = f"{self.shape.height_mm:g} × {self.shape.width_mm:g} mm"
        if self.shape.approximate:
            basis = "screen proportions" if report.platform == "android" else "a similar model"
            self.setToolTip(f"Approximate outline, from {basis}")
        else:
            self.setToolTip(f"Drawn to scale: {size}")

    # --- drawing ---------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self.shape is None:
            return
        shape = self.shape
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m = self.MARGIN
        w = shape.width_mm * self.scale
        h = shape.height_mm * self.scale
        body = QRectF(m, m, w, h)
        corner = _CORNER[shape.style] * w

        self._draw_buttons(p, body)

        p.setPen(QPen(FRAME, max(1.5, w * 0.012)))
        p.setBrush(BODY)
        p.drawRoundedRect(body, corner, corner)

        screen, screen_corner = self._screen_rect(body, corner)
        gradient = QLinearGradient(screen.topLeft(), screen.bottomRight())
        gradient.setColorAt(0, QColor("#2c4a6e"))
        gradient.setColorAt(1, QColor("#101828"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(screen, screen_corner, screen_corner)

        self._draw_front_details(p, body, screen)
        self._draw_screen_content(p, screen)
        p.end()

    def _screen_rect(self, body: QRectF, corner: float) -> tuple[QRectF, float]:
        shape = self.shape
        assert shape is not None
        if shape.style == HOME_BUTTON:
            sw = body.width() * 0.86
            sh = min(sw * (shape.screen_aspect or 1.5), body.height() * 0.78)
            return QRectF(body.center().x() - sw / 2, body.center().y() - sh / 2, sw, sh), 2.0
        inset = body.width() * 0.035
        return body.adjusted(inset, inset, -inset, -inset), max(corner - inset, 2.0)

    def _draw_front_details(self, p: QPainter, body: QRectF, screen: QRectF) -> None:
        style = self.shape.style
        w, h = body.width(), body.height()
        p.setBrush(CUTOUT)
        if style == HOME_BUTTON:
            d = w * 0.17
            cy = (screen.bottom() + body.bottom()) / 2
            p.setPen(QPen(FRAME, 1.2))
            p.drawEllipse(QRectF(body.center().x() - d / 2, cy - d / 2, d, d))
            p.setPen(Qt.PenStyle.NoPen)
            slot_w, slot_h = w * 0.16, max(h * 0.011, 2.0)
            sy = (body.top() + screen.top()) / 2
            p.drawRoundedRect(QRectF(body.center().x() - slot_w / 2, sy - slot_h / 2, slot_w, slot_h), 1.5, 1.5)
        elif style == NOTCH:
            nw, nh = screen.width() * 0.46, h * 0.032
            notch = QPainterPath()
            notch.addRoundedRect(QRectF(body.center().x() - nw / 2, screen.top() - nh, nw, 2 * nh), nh * 0.6, nh * 0.6)
            p.setClipRect(screen)
            p.drawPath(notch)
            p.setClipping(False)
        elif style == ISLAND:
            iw, ih = w * 0.30, h * 0.034
            p.drawRoundedRect(QRectF(body.center().x() - iw / 2, screen.top() + h * 0.014, iw, ih), ih / 2, ih / 2)

    def _draw_buttons(self, p: QPainter, body: QRectF) -> None:
        shape = self.shape
        w, h = body.width(), body.height()
        t = max(2.5, w * 0.03)  # how far buttons stand out
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(BUTTON)

        def left(y: float, length: float) -> None:
            p.drawRoundedRect(QRectF(body.left() - t, body.top() + y * h, t + 1, length * h), 1, 1)

        def right(y: float, length: float) -> None:
            p.drawRoundedRect(QRectF(body.right() - 1, body.top() + y * h, t + 1, length * h), 1, 1)

        if self.report.platform == "android":
            right(0.20, 0.13)  # volume
            right(0.38, 0.07)  # power
            return
        if shape.style == FULL_SCREEN:  # iPad
            right(0.08, 0.05)
            return
        left(0.13, 0.035)  # ring / silent switch
        left(0.20, 0.065)  # volume up
        left(0.29, 0.065)  # volume down
        if shape.power_on_top:
            p.drawRoundedRect(QRectF(body.left() + 0.66 * w, body.top() - t, 0.18 * w, t + 1), 1, 1)
        else:
            right(0.22, 0.10)

    def _draw_screen_content(self, p: QPainter, screen: QRectF) -> None:
        battery = self.report.battery
        level = battery.level_percent if battery else None
        p.setPen(QColor("#ffffff"))
        big = QFont(self.font())
        big.setPixelSize(max(10, round(screen.width() * 0.22)))
        big.setBold(True)
        small = QFont(self.font())
        small.setPixelSize(max(8, round(screen.width() * 0.085)))

        center_y = screen.top() + screen.height() * 0.42
        if level is not None:
            p.setFont(big)
            text_rect = QRectF(screen.left(), center_y - big.pixelSize(), screen.width(), big.pixelSize() * 1.3)
            p.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, f"{level}%")
            self._draw_battery_glyph(p, screen, center_y + big.pixelSize() * 0.55, level)
        if self.report.os_version:
            p.setFont(small)
            p.setPen(QColor(255, 255, 255, 190))
            text_rect = QRectF(screen.left(), screen.bottom() - screen.height() * 0.16, screen.width(), small.pixelSize() * 1.5)
            p.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self.report.os_version.split(" (")[0])

    def _draw_battery_glyph(self, p: QPainter, screen: QRectF, top: float, level: int) -> None:
        gw = screen.width() * 0.34
        gh = gw * 0.45
        x = screen.center().x() - gw / 2
        outline = QRectF(x, top, gw, gh)
        p.setPen(QPen(QColor(255, 255, 255, 220), max(1.0, gw * 0.04)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(outline, gh * 0.22, gh * 0.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 220))
        p.drawRoundedRect(QRectF(outline.right() + gw * 0.02, top + gh * 0.3, gw * 0.05, gh * 0.4), 1, 1)
        fill = QColor("#34c759") if level > 20 else QColor("#ff3b30")
        pad = gw * 0.07
        p.setBrush(fill)
        inner = outline.adjusted(pad, pad, -pad, -pad)
        inner.setWidth(inner.width() * max(level, 3) / 100)
        p.drawRoundedRect(inner, gh * 0.12, gh * 0.12)
