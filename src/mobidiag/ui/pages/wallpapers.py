from __future__ import annotations

import secrets
from pathlib import Path

from PySide6.QtCore import Property, QRect, QSize, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QImage, QImageReader

from ... import share, wallpapers
from ...paths import cache_dir
from ...models import DeviceReport
from ...ringtones import clean_title
from ...shapes import shape_for
from . import Page

#: As tall as the preview on the largest window needs it.
_PREVIEW = 1100


def read(path: Path) -> QImage:
    """A picture, the right way up when it comes from a camera."""
    QImageReader.setAllocationLimit(1200)  # MB: a camera of 200 megapixels needs 800
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    reader.setDecideFormatFromContent(True)
    image = reader.read()
    if image.isNull():
        raise wallpapers.WallpaperError("This picture cannot be read. Use a JPG, PNG or WebP file.")
    return image.convertToFormat(QImage.Format.Format_RGB32)


def cut(image: QImage, width: int, height: int, focus: float, wide: int = 0) -> QImage:
    """The part of a picture that fills a screen.

    :param focus: which part of a wide picture, from 0 (left) to 1 (right).
    :param wide: how much more of it to take along on the right, for a home screen that lets it glide.
    """
    scale = max(width / image.width(), height / image.height())
    part_width, part_height = width / scale, height / scale
    left, top = focus * (image.width() - part_width), (image.height() - part_height) / 2
    taken = min(max(wide, width) / scale, image.width() - left)
    area = QRect(round(left), round(top), max(1, round(taken)), max(1, round(part_height)))
    size = QSize(max(width, round(taken * scale)), height)
    return image.copy(area).scaled(
        size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


class WallpapersPage(Page):
    changed = Signal()  # the catalogue as filtered
    currentChanged = Signal()  # the chosen picture
    focusChanged = Signal()
    phoneChanged = Signal()  # whether there is something to put back
    sharedChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._kind = ""
        self._current: dict = {}
        self._image = QImage()
        self._preview = QImage()
        self._focus = 0.5
        self._preparing = False
        self._loader = None
        self._earlier = False
        self._share: share.Share | None = None
        self._code = ""

    def device_changed(self) -> None:
        self.stopSharing()
        self.look()
        self.currentChanged.emit()

    @Slot()
    def look(self) -> None:
        report = self.report
        self._earlier = report is not None and report.platform == "android" and self.services.earlier_wallpaper(report)
        self.phoneChanged.emit()

    # --- catalogue ---

    def _shown(self) -> list[dict]:
        fits = {
            "": lambda w: True,
            "photo": lambda w: w.kind == "photo",
            "drawing": lambda w: w.kind == "drawing",
            "light": lambda w: not w.dark,
            "dark": lambda w: w.dark,
        }[self._kind]
        return [
            {"name": w.name, "title": w.title, "author": w.author, "small": QUrl.fromLocalFile(str(w.small)).toString()}
            for w in wallpapers.catalog()
            if fits(w)
        ]

    def _set_kind(self, value: str) -> None:
        self._kind = value
        self.changed.emit()

    pictures = Property("QVariantList", _shown, notify=changed)
    kind = Property(str, lambda self: self._kind, _set_kind, notify=changed)

    # --- the chosen picture ---

    def _load(self, info: dict, focus: float, get_path) -> None:
        if self._loader is not None:
            self._loader.stop.set()  # another one was picked before this one arrived
        self.stopSharing()
        self._current, self._image, self._focus, self._preparing = info, QImage(), focus, True
        self.currentChanged.emit()
        self.focusChanged.emit()

        def work(job):
            image = read(get_path(job))
            return image, image.scaledToHeight(_PREVIEW, Qt.TransformationMode.SmoothTransformation)

        def done(result) -> None:
            if self._current is info:
                self._image, self._preview = result
                self._preparing = False
                self.currentChanged.emit()

        def failed(text: str) -> None:
            if self._current is info:
                self._current, self._preview, self._preparing = {}, QImage(), False
                self.currentChanged.emit()
            self.notice("critical", text)

        self._loader = self.jobs.start(work, done, failed)

    @Slot(str)
    def choose(self, name: str) -> None:
        if self._current.get("name") == name:
            return
        wanted = next(w for w in wallpapers.catalog() if w.name == name)
        # The small picture stands in until the whole one is here. It shows the same part, and nothing beside it.
        self._preview = QImage(str(wanted.small))
        info = {
            "name": name,
            "title": wanted.title,
            "credit": f"{wanted.author} · {wanted.source}",
            "licence": wanted.licence,
            "licenceUrl": wallpapers.LICENCES.get(wanted.licence, ""),
        }
        self._load(info, wanted.focus, lambda job: wallpapers.fetch(wanted, stop=job.stop))

    @Slot(QUrl)
    def chooseFile(self, url: QUrl) -> None:  # noqa: N802
        path = Path(url.toLocalFile())
        info = {"name": "", "title": clean_title(path.stem), "credit": path.name, "licence": "", "licenceUrl": ""}
        self._load(info, 0.5, lambda job: path)

    @Slot(float)
    def slide(self, focus: float) -> None:
        self._focus = min(max(focus, 0.0), 1.0)
        self.focusChanged.emit()

    def _room(self) -> float:
        """How much wider than the screen the picture is: 0 when all of it shows."""
        if self._image.isNull():
            return 0.0
        width, height = wallpapers.screen_pixels(self.report)
        return max(0.0, self._image.width() / self._image.height() * height / width - 1)

    current = Property("QVariantMap", lambda self: self._current, notify=currentChanged)
    preview = Property("QVariant", lambda self: self._preview, notify=currentChanged)
    preparing = Property(bool, lambda self: self._preparing, notify=currentChanged)
    ready = Property(bool, lambda self: not self._image.isNull(), notify=currentChanged)
    room = Property(float, _room, notify=currentChanged)
    focusX = Property(float, lambda self: self._focus, notify=focusChanged)

    # --- on the phone ---

    def _cutter(self):
        """Makes the files for a screen, away from the interface's thread."""
        image, focus, (width, height) = self._image, self._focus, wallpapers.screen_pixels(self.report)

        def make(wide: int) -> Path:
            target = cache_dir() / "converted" / f"{secrets.token_hex(6)}.jpg"
            target.parent.mkdir(parents=True, exist_ok=True)
            if not cut(image, width, height, focus, wide).save(str(target), "JPG", 94):
                raise wallpapers.WallpaperError(f"There is no room for the picture in {target.parent}.")
            return target

        return make, (width, height)

    @Slot(str)
    def put(self, place: str) -> None:
        report = self.report
        if report is None or not self.ready:
            return
        make, screen = self._cutter()
        title = self._current["title"]

        def work(job) -> str:
            job.progressed.emit(-1, "Copying to the phone")
            return self.services.set_wallpaper(report, make, screen, title, place)

        def done(text: str) -> str:
            self.look()
            return text

        self.activity.start(f"Setting “{title}”", "image", work, done, cancellable=False)

    @Slot()
    def restore(self) -> None:
        report = self.report
        if report is None:
            return

        def done(text: str) -> str:
            self.look()
            return text

        self.activity.start(
            "Putting the earlier wallpaper back",
            "rotate-ccw",
            lambda job: self.services.restore_wallpaper(report),
            done,
            cancellable=False,
        )

    #: Without a phone the pictures are tried on an ordinary one.
    shape = Property(
        "QVariant",
        lambda self: shape_for(self.report or DeviceReport("android", "", screen_px=wallpapers.USUAL)),
        notify=currentChanged,
    )
    earlier = Property(bool, lambda self: self._earlier, notify=phoneChanged)

    # --- to an iPhone, over the Wi-Fi ---

    @Slot()
    def share(self) -> None:
        if not self.ready:
            return
        self.stopSharing()
        make, (width, _) = self._cutter()
        title = self._current["title"]

        def work(job):
            shared = self.services.share_picture(make(width), title)
            code = share.qr_code(shared.url, cache_dir() / f"code-{secrets.token_hex(4)}.png")
            return shared, code

        def done(result) -> None:
            self.stopSharing()
            self._share, code = result
            self._code = QUrl.fromLocalFile(str(code)).toString()
            self.sharedChanged.emit()

        self.jobs.start(work, done, lambda text: self.notice("critical", text))

    @Slot()
    def stopSharing(self) -> None:  # noqa: N802
        if self._share is None:
            return
        self._share.stop()
        Path(QUrl(self._code).toLocalFile()).unlink(missing_ok=True)
        self._share, self._code = None, ""
        self.sharedChanged.emit()

    code = Property(str, lambda self: self._code, notify=sharedChanged)
    link = Property(str, lambda self: self._share.url if self._share else "", notify=sharedChanged)
