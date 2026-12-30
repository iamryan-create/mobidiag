"""Draws a device to scale, front or back, from its ``DeviceShape``."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import Property, QPointF, QRectF, Qt, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtQuick import QQuickPaintedItem

from ..pictures import Picture, android_wallpaper
from ..shapes import HOME_BUTTON, ISLAND, NOTCH, DeviceShape

#: Room around the body for the buttons, in millimetres.
MARGIN_MM = 1.6
NEUTRAL = QColor("#5b5f66")
_NOTHING = Qt.PenStyle.NoPen


def continuous_path(rect: QRectF, radius: float) -> QPainterPath:
    """A rectangle whose corners ease into the sides, as on the devices themselves."""
    path = QPainterPath()
    r = min(radius, rect.width() / 3.06, rect.height() / 3.06)
    if r <= 0:
        path.addRect(rect)
        return path
    a, b, c, d, e, f, g = 1.52866483, 1.08849296, 0.86840694, 0.63149379, 0.37282383, 0.16905956, 0.07491139
    corners = (
        (rect.right(), rect.top(), -1, 0, 0, 1),
        (rect.right(), rect.bottom(), 0, -1, -1, 0),
        (rect.left(), rect.bottom(), 1, 0, 0, -1),
        (rect.left(), rect.top(), 0, 1, 1, 0),
    )
    for index, (x, y, ix, iy, ox, oy) in enumerate(corners):
        # (ix, iy) points back along the side we come from, (ox, oy) along the one we leave by.
        def at(along: float, out: float) -> QPointF:
            return QPointF(x + (ix * along + ox * out) * r, y + (iy * along + oy * out) * r)

        path.moveTo(at(a, 0)) if index == 0 else path.lineTo(at(a, 0))
        path.cubicTo(at(b, 0), at(c, 0), at(d, g))
        path.cubicTo(at(e, f), at(f, e), at(g, d))
        path.cubicTo(at(0, c), at(0, b), at(0, a))
    path.closeSubpath()
    return path


def shade(color: QColor, factor: float) -> QColor:
    """Lighter above 1, darker below; also works on black."""
    if factor >= 1:
        amount = factor - 1
        return QColor.fromRgbF(*(c + (1 - c) * amount for c in (color.redF(), color.greenF(), color.blueF())))
    return QColor.fromRgbF(color.redF() * factor, color.greenF() * factor, color.blueF() * factor)


def paint_smooth(painter: QPainter, rect: QRectF, image: QImage) -> None:
    """Draw a photo, also much smaller than it is, without jagged edges."""
    height = round(rect.height() * painter.worldTransform().m22() * painter.device().devicePixelRatioF())
    if 0 < height < image.height():
        image = image.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(rect, image)


@lru_cache(maxsize=2)
def _android_wallpaper(version: str) -> QImage | None:
    path = android_wallpaper(version)
    image = QImage(str(path)) if path else QImage()
    return None if image.isNull() else image


def wallpaper(
    p: QPainter, screen: QRectF, radius: float, color: QColor, android: str = "", own: tuple[QImage, float] | None = None
) -> None:
    """What the screen shows: the wallpaper that comes with a version of Android, or soft light in the colours of
    the device, like the window behind it."""
    focus = 0.5
    if own is not None:
        image, focus = own
    else:
        image = _android_wallpaper(android) if android else None
    if image is not None and not screen.isEmpty():
        scale = max(screen.width() / image.width(), screen.height() / image.height())
        whole = QRectF(0, 0, image.width() * scale, image.height() * scale)
        whole.moveCenter(screen.center())
        whole.moveLeft(screen.left() - focus * (whole.width() - screen.width()))
        p.save()
        p.setClipPath(continuous_path(screen, radius))
        paint_smooth(p, whole, image)
        p.restore()
        return
    base = color if color.hslSaturationF() > 0.12 else QColor("#2f6f73")
    hue = base.hslHueF()
    saturation = min(max(base.hslSaturationF(), 0.45), 0.7)

    def tone(shift: float, lightness: float, alpha: float = 1) -> QColor:
        return QColor.fromHslF((hue + shift) % 1, saturation, lightness, alpha)

    p.save()
    p.setClipPath(continuous_path(screen, radius))
    p.fillRect(screen, tone(0, 0.10))
    w, h = screen.width(), screen.height()
    for x, y, size, shift, lightness in (
        (0.05, 0.10, 0.75, 0.0, 0.36),
        (1.00, 0.42, 0.70, 0.09, 0.42),
        (0.15, 1.00, 0.80, -0.10, 0.44),
        (0.95, 0.98, 0.45, 0.02, 0.50),
    ):
        light = QRadialGradient(screen.left() + w * x, screen.top() + h * y, size * max(w, h) * 0.8)
        light.setColorAt(0, tone(shift, lightness))
        light.setColorAt(0.45, tone(shift, lightness * 0.8, 0.55))
        light.setColorAt(1, tone(shift, lightness * 0.6, 0))
        p.fillRect(screen, light)
    p.restore()


class Artist:
    def __init__(self, p: QPainter, shape: DeviceShape, color: QColor, body: QRectF, android: str) -> None:
        self.p = p
        self.shape = shape
        self.color = color
        self.body = body
        self.android = android
        self.mm = body.width() / shape.width_mm
        self.tablet = shape.width_mm > 100

    def rect(self, x: float, y: float, w: float, h: float) -> QRectF:
        """Millimetres from the top left corner of the body."""
        return QRectF(self.body.left() + x * self.mm, self.body.top() + y * self.mm, w * self.mm, h * self.mm)

    @property
    def screen(self) -> QRectF:
        width, height = self.shape.screen_mm
        x, y = (self.shape.width_mm - width) / 2, (self.shape.height_mm - height) / 2
        return self.rect(x, y, width, height)

    # --- shared parts ---

    def buttons(self) -> None:
        p, shape, mm = self.p, self.shape, self.mm
        p.setPen(_NOTHING)
        out = 0.55
        mirrored = self.back_side

        def side(right: bool, y: float, length: float) -> None:
            right = right != mirrored
            x = shape.width_mm - 0.6 if right else -out
            box = self.rect(x, y, out + 0.6, length)
            gradient = QLinearGradient(box.topLeft(), box.bottomLeft())
            edge = shade(self.color, 0.45)
            gradient.setColorAt(0, edge)
            gradient.setColorAt(0.12, shade(self.color, 0.85))
            gradient.setColorAt(0.88, shade(self.color, 0.75))
            gradient.setColorAt(1, edge)
            p.setBrush(gradient)
            p.drawRoundedRect(box, 0.4 * mm, 0.4 * mm)

        def top(from_right: float, length: float) -> None:
            x = from_right if mirrored else shape.width_mm - from_right - length
            p.setBrush(shade(self.color, 0.75))
            p.drawRoundedRect(self.rect(x, -out, length, out + 0.6), 0.4 * mm, 0.4 * mm)

        h = shape.height_mm
        if self.android:
            side(True, h * 0.19, 19)
            side(True, h * 0.345, 10.5)
            return
        if self.tablet:
            top(11, 12)
            side(True, 18, 9)
            side(True, 29, 9)
            return
        if shape.style == HOME_BUTTON:
            side(False, h * 0.125, 4.5)
            side(False, h * 0.19, 7)
            side(False, h * 0.265, 7)
        else:
            side(False, h * 0.175, 5.5)
            side(False, h * 0.245, 10)
            side(False, h * 0.335, 10)
        if shape.power_on_top:
            top(8, 10)
        else:
            side(True, h * (0.22 if shape.style == HOME_BUTTON else 0.255), 10 if shape.style == HOME_BUTTON else 16)

    back_side = False
    #: A picture to show on the screen, and which part of it, from 0 (left) to 1 (right).
    own: tuple[QImage, float] | None = None

    def frame(self) -> None:
        """The metal band, seen edge-on: it catches the light at two opposite corners."""
        p, body = self.p, self.body
        gradient = QLinearGradient(body.topLeft(), body.bottomRight())
        # A black frame would vanish against its own black border.
        base = self.color if self.color.lightnessF() > 0.12 else QColor("#2b2d31")
        for stop, factor in ((0, 1.6), (0.14, 0.95), (0.5, 0.8), (0.86, 0.95), (1, 1.45)):
            gradient.setColorAt(stop, shade(base, factor))
        p.setPen(_NOTHING)
        p.setBrush(gradient)
        p.drawPath(continuous_path(body, self.shape.corner_mm * self.mm))

    # --- front ---

    def front(self) -> None:
        p, shape, mm = self.p, self.shape, self.mm
        self.buttons()
        self.frame()
        home = shape.style == HOME_BUTTON
        rim = 0.75 if not home else 0.5
        glass = self.body.adjusted(rim * mm, rim * mm, -rim * mm, -rim * mm)
        # Phones with a home button had white fronts on the light colours, with a few exceptions.
        white = home and not shape.black_front and self.color.lightnessF() > 0.55
        p.setBrush(QColor("#f4f4f2") if white else QColor("#08090b"))
        p.drawPath(continuous_path(glass, max(shape.corner_mm - rim, 0) * mm))
        self._wallpaper()
        if home:
            self._home_details(white)
        elif shape.cutout_mm:
            self._cutout()
        p.setBrush(QColor("#000000"))
        screen = self.screen
        for left, top, right, bottom in shape.holes_mm:
            hole = QRectF(screen.left() + left * mm, screen.top() + top * mm, (right - left) * mm, (bottom - top) * mm)
            # A cutout is reported from the edge of the display down to the end of the camera.
            size = min(hole.width(), hole.height())
            if hole.height() > hole.width():
                hole = QRectF(hole.left(), hole.bottom() - size, size, size)
            p.drawRoundedRect(hole, size / 2, size / 2)
        self._reflection(glass)

    def _wallpaper(self) -> None:
        wallpaper(self.p, self.screen, self.shape.screen_radius_mm * self.mm, self.color, self.android, self.own)

    def _home_details(self, white: bool) -> None:
        p, body, screen, mm = self.p, self.body, self.screen, self.mm
        center = body.center().x()
        size = 10.9 if not self.tablet else 11.5
        y = (screen.bottom() + body.bottom()) / 2
        p.setPen(QPen(QColor(0, 0, 0, 40) if white else QColor(255, 255, 255, 46), 0.5 * mm))
        p.setBrush(QColor(0, 0, 0, 10) if white else QColor(255, 255, 255, 10))
        p.drawEllipse(QPointF(center, y), size / 2 * mm, size / 2 * mm)
        p.setPen(_NOTHING)
        y = (screen.top() + body.top()) / 2
        ink = QColor("#3a3b3e") if white else QColor("#26282c")
        p.setBrush(ink)
        if not self.tablet:
            p.drawRoundedRect(QRectF(center - 5.2 * mm, y - 0.65 * mm, 10.4 * mm, 1.3 * mm), 0.65 * mm, 0.65 * mm)
            p.drawEllipse(QPointF(center - 9 * mm, y), 1.1 * mm, 1.1 * mm)
        else:
            p.drawEllipse(QPointF(center, y), 1.3 * mm, 1.3 * mm)

    def _cutout(self) -> None:
        p, screen, mm = self.p, self.screen, self.mm
        width, height, top = (value * mm for value in self.shape.cutout_mm)
        center = screen.center().x()
        p.setPen(_NOTHING)
        p.setBrush(QColor("#000000"))
        if self.shape.style == ISLAND:
            box = QRectF(center - width / 2, screen.top() + top, width, height)
            p.drawRoundedRect(box, height / 2, height / 2)
            lens = QPointF(box.right() - height / 2, box.center().y())
            self._lens_glint(lens, height * 0.17)
        elif self.shape.style == NOTCH:
            ear = height * 0.2
            path = QPainterPath(QPointF(center - width / 2 - ear, screen.top() - 1))
            left, right, bottom = center - width / 2, center + width / 2, screen.top() + height
            path.lineTo(left - ear, screen.top())
            path.quadTo(left, screen.top(), left, screen.top() + ear)
            r = height * 0.62
            path.lineTo(left, bottom - r)
            path.quadTo(left, bottom, left + r, bottom)
            path.lineTo(right - r, bottom)
            path.quadTo(right, bottom, right, bottom - r)
            path.lineTo(right, screen.top() + ear)
            path.quadTo(right, screen.top(), right + ear, screen.top())
            path.lineTo(right + ear, screen.top() - 1)
            p.drawPath(path)
            p.setBrush(QColor("#1b1d20"))
            p.drawRoundedRect(
                QRectF(center - 5 * mm, screen.top() + height * 0.3, 10 * mm, 0.9 * mm), 0.4 * mm, 0.4 * mm
            )
            self._lens_glint(QPointF(center + 9.5 * mm, screen.top() + height * 0.42), 1.0 * mm)

    def _lens_glint(self, center: QPointF, radius: float) -> None:
        glow = QRadialGradient(center, radius * 1.6)
        glow.setColorAt(0, QColor("#2a3c63"))
        glow.setColorAt(0.6, QColor("#111a2d"))
        glow.setColorAt(1, QColor(0, 0, 0, 0))
        self.p.setBrush(glow)
        self.p.drawEllipse(center, radius * 1.6, radius * 1.6)

    def _reflection(self, glass: QRectF) -> None:
        p = self.p
        p.save()
        p.setClipPath(continuous_path(glass, max(self.shape.corner_mm - 0.75, 0) * self.mm))
        sheen = QPainterPath()
        sheen.moveTo(glass.left() + glass.width() * 0.62, glass.top())
        sheen.lineTo(glass.right(), glass.top())
        sheen.lineTo(glass.right(), glass.top() + glass.height() * 0.62)
        sheen.closeSubpath()
        light = QLinearGradient(glass.topRight(), glass.center())
        light.setColorAt(0, QColor(255, 255, 255, 34))
        light.setColorAt(1, QColor(255, 255, 255, 6))
        p.fillPath(sheen, light)
        p.restore()

    # --- back ---

    def back(self) -> None:
        p, shape, mm = self.p, self.shape, self.mm
        self.back_side = True
        self.buttons()
        self.frame()
        rim = 0.7
        panel = self.body.adjusted(rim * mm, rim * mm, -rim * mm, -rim * mm)
        gradient = QLinearGradient(panel.topLeft(), panel.bottomRight())
        gradient.setColorAt(0, shade(self.color, 1.16))
        gradient.setColorAt(0.5, self.color)
        gradient.setColorAt(1, shade(self.color, 0.8))
        p.setPen(_NOTHING)
        p.setBrush(gradient)
        p.drawPath(continuous_path(panel, max(shape.corner_mm - rim, 0) * mm))
        layout = getattr(self, f"_cameras_{shape.cameras}", None)
        if layout is not None:
            layout()

    def _plate(self, x: float, y: float, w: float, h: float, r: float) -> None:
        """A raised camera block."""
        p, mm = self.p, self.mm
        shadow = self.rect(x - 0.3, y + 0.3, w + 0.6, h + 0.6)
        p.setBrush(QColor(0, 0, 0, 46))
        p.drawPath(continuous_path(shadow, (r + 0.3) * mm))
        box = self.rect(x, y, w, h)
        fill = QLinearGradient(box.topLeft(), box.bottomRight())
        fill.setColorAt(0, shade(self.color, 1.24))
        fill.setColorAt(1, shade(self.color, 0.92))
        p.setPen(QPen(shade(self.color, 1.4), 0.25 * mm))
        p.setBrush(fill)
        p.drawPath(continuous_path(box, r * mm))
        p.setPen(_NOTHING)

    def _lens(self, x: float, y: float, radius: float) -> None:
        p, mm = self.p, self.mm
        center = QPointF(self.body.left() + x * mm, self.body.top() + y * mm)
        r = radius * mm
        ring = QLinearGradient(center.x() - r, center.y() - r, center.x() + r, center.y() + r)
        ring.setColorAt(0, shade(self.color, 1.6))
        ring.setColorAt(1, shade(self.color, 0.5))
        p.setBrush(ring)
        p.drawEllipse(center, r, r)
        p.setBrush(QColor("#050608"))
        p.drawEllipse(center, r * 0.87, r * 0.87)
        glass = QRadialGradient(QPointF(center.x() - r * 0.2, center.y() - r * 0.25), r * 0.75)
        glass.setColorAt(0, QColor("#39486b"))
        glass.setColorAt(0.35, QColor("#18203a"))
        glass.setColorAt(0.7, QColor("#0a0d16"))
        glass.setColorAt(1, QColor("#050608"))
        p.setBrush(glass)
        p.drawEllipse(center, r * 0.6, r * 0.6)
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawEllipse(QPointF(center.x() - r * 0.24, center.y() - r * 0.28), r * 0.09, r * 0.09)

    def _flash(self, x: float, y: float, radius: float = 2.2) -> None:
        p, mm = self.p, self.mm
        center = QPointF(self.body.left() + x * mm, self.body.top() + y * mm)
        glow = QRadialGradient(center, radius * mm)
        glow.setColorAt(0, QColor("#fff8e0"))
        glow.setColorAt(0.7, QColor("#f0dcae"))
        glow.setColorAt(1, QColor("#b7a57d"))
        p.setBrush(QBrush(glow))
        p.drawEllipse(center, radius * mm, radius * mm)

    def _sensor(self, x: float, y: float, radius: float) -> None:
        self.p.setBrush(QColor("#101216"))
        self.p.drawEllipse(
            QPointF(self.body.left() + x * self.mm, self.body.top() + y * self.mm), radius * self.mm, radius * self.mm
        )

    def _cameras_single(self) -> None:
        if self.tablet:
            self._lens(12, 12, 4.6)
        elif self.shape.style == HOME_BUTTON:
            self._lens(9.2, 8.6, 3.3)
            self._flash(17, 8.6, 1.5)
        else:
            self._lens(13, 13.5, 6.2)
            self._flash(25, 13.5)

    def _cameras_dual_h(self) -> None:
        self._plate(5.5, 5, 21, 9.4, 4.6)
        self._lens(10.4, 9.7, 3.7)
        self._lens(21.6, 9.7, 3.7)
        self._flash(31.5, 9.7, 1.7)

    def _cameras_dual_v(self) -> None:
        self._plate(6, 6, 11, 25, 5.4)
        self._lens(11.5, 11.7, 4.2)
        self._flash(11.5, 18.5, 1.5)
        self._lens(11.5, 25.3, 4.2)

    def _cameras_square_v(self) -> None:
        self._plate(4.6, 4.6, 28.5, 28.5, 7.4)
        self._lens(12.2, 12.2, 5.6)
        self._lens(12.2, 25.5, 5.6)
        self._flash(25.6, 18.8)

    def _cameras_square_d(self) -> None:
        self._plate(4.6, 4.6, 29.5, 29.5, 7.8)
        self._lens(12.6, 12.6, 6.1)
        self._lens(26.1, 26.1, 6.1)
        self._flash(26.1, 12.2)

    def _cameras_triple(self) -> None:
        self._plate(4, 4, 35.5, 36, 9)
        self._lens(13, 13, 7)
        self._lens(13, 31, 7)
        self._lens(30.4, 22, 7)
        self._flash(30.4, 9.4)
        self._sensor(30.4, 34.6, 2.4)

    def _cameras_pill_v(self) -> None:
        self._plate(6, 6, 15, 32, 7.4)
        self._lens(13.5, 14, 6.3)
        self._lens(13.5, 30, 6.3)
        self._flash(28, 22)

    def _cameras_plateau_triple(self) -> None:
        self._plate(3, 4, self.shape.width_mm - 6, 41, 11)
        self._lens(14, 15, 7.6)
        self._lens(14, 34, 7.6)
        self._lens(33, 24.5, 7.6)
        self._flash(self.shape.width_mm - 13, 13)
        self._sensor(self.shape.width_mm - 13, 36, 2.6)

    def _cameras_plateau_single(self) -> None:
        self._plate(4, 4.5, self.shape.width_mm - 8, 21, 10)
        self._lens(15, 15, 7.4)
        self._flash(self.shape.width_mm - 15, 15)


class PhoneFigure(QQuickPaintedItem):
    """The drawing as a Qt Quick item. The body keeps its proportions inside the item."""

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._shape: DeviceShape | None = None
        self._android = False
        self._color = QColor(NEUTRAL)
        self._back = False
        self._photo: Picture | None = None
        self._image = QImage()
        self._own = QImage()
        self._focus = 0.5
        self.setAntialiasing(True)
        self.widthChanged.connect(self._refresh)
        self.heightChanged.connect(self._refresh)

    def _refresh(self) -> None:
        self.changed.emit()
        self.update()

    def _get_shape(self):
        return self._shape

    def _set_shape(self, shape) -> None:
        self._shape = shape if isinstance(shape, DeviceShape) else None
        self._refresh()

    shape = Property("QVariant", _get_shape, _set_shape, notify=changed)

    def _get_android(self) -> str:
        return self._android

    def _set_android(self, value: str) -> None:
        self._android = value
        self._refresh()

    #: The version of Android, or nothing on other systems.
    android = Property(str, _get_android, _set_android, notify=changed)

    def _get_color(self) -> QColor:
        return self._color

    def _set_color(self, value: QColor) -> None:
        self._color = QColor(value) if QColor(value).isValid() else QColor(NEUTRAL)
        self._refresh()

    color = Property(QColor, _get_color, _set_color, notify=changed)

    def _get_back(self) -> bool:
        return self._back

    def _set_back(self, value: bool) -> None:
        self._back = value
        self._refresh()

    back = Property(bool, _get_back, _set_back, notify=changed)

    def _get_photo(self):
        return self._photo

    def _set_photo(self, photo) -> None:
        photo = photo if isinstance(photo, Picture) else None
        if photo == self._photo:
            return
        self._image = QImage(str(photo.path)) if photo else QImage()
        # A file that cannot be read leaves the drawing in place.
        self._photo = photo if not self._image.isNull() else None
        self._refresh()

    #: Shown instead of the drawing of the front.
    photo = Property("QVariant", _get_photo, _set_photo, notify=changed)

    def _set_picture(self, value) -> None:
        self._own = value if isinstance(value, QImage) else QImage()
        self._refresh()

    #: What to show on the screen, instead of what a device like this comes with.
    picture = Property("QVariant", lambda self: self._own, _set_picture, notify=changed)

    def _set_focus(self, value: float) -> None:
        self._focus = min(max(value, 0.0), 1.0)
        self.update()

    #: Which part of a wide picture: from 0, the left, to 1.
    focusX = Property(float, lambda self: self._focus, _set_focus, notify=changed)

    @property
    def _cover(self) -> Picture | None:
        """The photo, unless it leaves no room for the picture on the screen."""
        return self._photo if self._photo and (self._own.isNull() or self._photo.screen) else None

    #: What is behind the text on the screen can be of any colour.
    wallpapered = Property(
        bool, lambda self: bool(self._android or self._cover and not self._cover.screen), notify=changed
    )
    #: The photo shows the back of the phone.
    rear = Property(bool, lambda self: bool(self._cover and self._cover.back), notify=changed)

    def _photo_rect(self) -> QRectF:
        """The photo as tall as the body: it is a little wider, because it shows the buttons."""
        body = self._body()
        width = body.height() * self._image.width() / max(1, self._image.height())
        return QRectF(body.center().x() - width / 2, body.top(), width, body.height())

    def _body(self) -> QRectF:
        if self._shape is None or self.width() <= 0 or self.height() <= 0:
            return QRectF()
        width = self._shape.width_mm + 2 * MARGIN_MM
        height = self._shape.height_mm + 2 * MARGIN_MM
        scale = min(self.width() / width, self.height() / height)
        w, h = self._shape.width_mm * scale, self._shape.height_mm * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _artist(self, painter: QPainter | None) -> Artist | None:
        body = self._body()
        if body.isEmpty():
            return None
        artist = Artist(painter, self._shape, self._color, body, self._android)
        artist.own = None if self._own.isNull() else (self._own, self._focus)
        return artist

    def _body_rect(self) -> QRectF:
        return self._photo_rect() if self._cover else self._body()

    def _screen_rect(self) -> QRectF:
        if self._cover and self._cover.screen:
            body = self._photo_rect()
            x, y, w, h = self._photo.screen
            return QRectF(
                body.x() + x * body.width(), body.y() + y * body.height(), w * body.width(), h * body.height()
            )
        artist = self._artist(None)
        return artist.screen if artist else QRectF()

    def _corner(self) -> float:
        body = self._body()
        return self._shape.corner_mm * body.width() / self._shape.width_mm if self._shape else 0.0

    bodyRect = Property(QRectF, _body_rect, notify=changed)
    screenRect = Property(QRectF, _screen_rect, notify=changed)
    corner = Property(float, _corner, notify=changed)

    def paint(self, painter: QPainter) -> None:
        artist = self._artist(painter)
        if artist is None:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._cover and not self._back:
            self._paint_photo(painter, artist)
        else:
            artist.back() if self._back else artist.front()

    def _paint_photo(self, painter: QPainter, artist: Artist) -> None:
        rect = self._photo_rect()
        if self._photo.screen:
            screen = self._screen_rect()
            wallpaper(painter, screen, 0, self._color, self._android, artist.own)  # the frame covers its corners
        paint_smooth(painter, rect, self._image)


class RoundImage(QQuickPaintedItem):
    """A picture that fills its place, with round corners."""

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._source, self._image, self._radius = "", QImage(), 0.0
        self.setAntialiasing(True)
        self.widthChanged.connect(self.update)
        self.heightChanged.connect(self.update)

    def _set_source(self, value: str) -> None:
        self._source, self._image = value, QImage(QUrl(value).toLocalFile())
        self.changed.emit()
        self.update()

    def _set_radius(self, value: float) -> None:
        self._radius = value
        self.changed.emit()
        self.update()

    #: The address of a file.
    source = Property(str, lambda self: self._source, _set_source, notify=changed)
    radius = Property(float, lambda self: self._radius, _set_radius, notify=changed)

    def paint(self, painter: QPainter) -> None:
        if self._image.isNull():
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(0, 0, self.width(), self.height())
        path = QPainterPath()
        path.addRoundedRect(area, self._radius, self._radius)
        painter.setClipPath(path)
        scale = max(area.width() / self._image.width(), area.height() / self._image.height())
        whole = QRectF(0, 0, self._image.width() * scale, self._image.height() * scale)
        whole.moveCenter(area.center())
        paint_smooth(painter, whole, self._image)
