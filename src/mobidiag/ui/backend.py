"""The object the QML interface talks to."""

from __future__ import annotations

import json
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QSettings, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QImage

from .. import AUTHOR, AUTHOR_URL, REPOSITORY_URL, __version__
from ..firmware import RECOVERY_HINT
from ..models import DeviceReport, State
from ..paths import pictures_dir
from ..pictures import Picture
from ..ringtones import clean_title
from ..shapes import colors_for, shape_for
from ..system import usb_mark
from ..tools import power
from ..updates import Update
from .figure import NEUTRAL
from .jobs import Activity, Jobs
from .pages.apps import AppsPage
from .pages.consoles import ConsolesPage
from .pages.controllers import ControllersPage
from .pages.copies import CopiesPage
from .pages.firmware import FirmwarePage
from .pages.keyboards import KeyboardsPage
from .pages.live import LivePage
from .pages.logs import LogsPage
from .pages.ringtones import RingtonesPage
from .pages.wallpapers import WallpapersPage
from .services import Found, Services
from .viewmodel import device_view

_POWER_TITLES = {
    power.RESTART: ("Restarting", "rotate-cw", "The device is restarting."),
    power.SHUTDOWN: ("Shutting down", "power", "The device is shutting down."),
    power.RECOVERY: ("Starting recovery mode", "life-buoy", "The device is starting in recovery mode."),
    power.BOOTLOADER: ("Starting the bootloader", "terminal", "The phone is starting its bootloader."),
}


#: The colours of the interface: name, shade on black and shade on white. Both can be read there.
#: "mono" is white on black and black on white, "phone" follows the selected phone and has none of its own.
ACCENTS = {
    "mono": ("Black and white", "#ffffff", "#000000"),
    "phone": ("Phone", "", ""),
    "teal": ("Teal", "#4fd8cf", "#0f766e"),
    "red": ("Red", "#ff5252", "#c62828"),
    "orange": ("Orange", "#ff9233", "#b04a08"),
    "yellow": ("Yellow", "#ffd23f", "#7d5a00"),
    "green": ("Green", "#3ddc84", "#0f7a3d"),
    "blue": ("Blue", "#5aa9ff", "#1d5fd1"),
    "purple": ("Purple", "#b388ff", "#6d3fd1"),
    "pink": ("Pink", "#ff6fb5", "#b8256e"),
}


class Preferences(QObject):
    changed = Signal()

    def __init__(self, settings: QSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        hints = QGuiApplication.styleHints()
        hints.colorSchemeChanged.connect(lambda _: self.changed.emit())
        self._apply()

    def _get_theme(self) -> str:
        value = str(self._settings.value("theme", "system"))
        return value if value in ("system", "light", "dark") else "system"

    def _set_theme(self, value: str) -> None:
        self._settings.setValue("theme", value)
        self._apply()
        self.changed.emit()

    def _apply(self) -> None:
        # File dialogs and the window frame follow this too.
        schemes = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}
        QGuiApplication.styleHints().setColorScheme(schemes.get(self._get_theme(), Qt.ColorScheme.Unknown))

    def _dark(self) -> bool:
        theme = self._get_theme()
        if theme == "system":
            return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light
        return theme == "dark"

    def _get_accent(self) -> str:
        value = str(self._settings.value("accent", "mono"))
        return value if value in ACCENTS else "mono"

    def _set_accent(self, value: str) -> None:
        self._settings.setValue("accent", value)
        self.changed.emit()

    def _shade(self, value: str) -> str:
        _, black, white = ACCENTS[value]
        return black if self._dark() else white

    def _accents(self) -> list[dict[str, str]]:
        return [{"value": value, "text": ACCENTS[value][0], "color": self._shade(value)} for value in ACCENTS]

    def _flag(self, name: str, default: bool) -> bool:
        return str(self._settings.value(name, default)).lower() == "true"

    def _set_flag(self, name: str, value: bool) -> None:
        self._settings.setValue(name, value)
        self.changed.emit()

    theme = Property(str, _get_theme, _set_theme, notify=changed)
    dark = Property(bool, _dark, notify=changed)
    accent = Property(str, _get_accent, _set_accent, notify=changed)
    #: Empty when it follows the phone.
    accentColor = Property(str, lambda self: self._shade(self._get_accent()), notify=changed)
    accents = Property("QVariantList", _accents, notify=changed)
    glass = Property(
        bool, lambda self: self._flag("glass", True), lambda self, v: self._set_flag("glass", v), notify=changed
    )
    photos = Property(
        bool, lambda self: self._flag("photos", True), lambda self, v: self._set_flag("photos", v), notify=changed
    )
    motion = Property(
        bool, lambda self: self._flag("motion", True), lambda self, v: self._set_flag("motion", v), notify=changed
    )


class Updates(QObject):
    """Whether there is a newer version. Nothing is asked until the user does."""

    changed = Signal()

    def __init__(self, backend: Backend) -> None:
        super().__init__(backend)
        self._backend = backend
        self._checking, self._current, self._url = False, False, ""
        self._text = "Check for updates"

    def _set(self, text: str, checking: bool = False, current: bool = False, url: str = "") -> None:
        self._text, self._checking, self._current, self._url = text, checking, current, url
        self.changed.emit()

    @Slot()
    def check(self) -> None:
        if self._checking:
            return
        self._set("Checking…", checking=True)

        def done(update: Update | None) -> None:
            if update is None:
                self._set("Up to date", current=True)
            else:
                self._set(f"Get {update.name}", url=update.url)

        def failed(text: str) -> None:
            self._set("Check for updates")
            self._backend.notice.emit("warning", text)

        self._backend.jobs.start(lambda job: self._backend.services.find_update(), done, failed)

    text = Property(str, lambda self: self._text, notify=changed)
    checking = Property(bool, lambda self: self._checking, notify=changed)
    current = Property(bool, lambda self: self._current, notify=changed)
    #: The page of the new version, once there is one.
    url = Property(str, lambda self: self._url, notify=changed)


class Backend(QObject):
    devicesChanged = Signal()
    loadingChanged = Signal()
    colorChanged = Signal()
    #: kind ("ok", "neutral", "warning", "critical") and text of a message to show for a moment.
    notice = Signal(str, str)

    def __init__(self, services: Services | None = None, settings: QSettings | None = None) -> None:
        super().__init__()
        self.services = services or Services()
        self.settings = settings or QSettings("mobidiag", "mobidiag")
        self.jobs = Jobs(self)
        self.activity_ = Activity(self.jobs, self.notice.emit, self)
        self._preferences = Preferences(self.settings, self)
        self._updates = Updates(self)
        self._found = Found()
        self._views: list[dict] = []
        self._selected = ""
        self._loading = False
        self._loaded = False
        self._again = False
        self._pages = {
            "apps": AppsPage(self),
            "copies": CopiesPage(self),
            "ringtones": RingtonesPage(self),
            "wallpapers": WallpapersPage(self),
            "firmware": FirmwarePage(self),
            "logs": LogsPage(self),
            "live": LivePage(self),
            "controllers": ControllersPage(self),
            "consoles": ConsolesPage(self),
            "keyboards": KeyboardsPage(self),
        }
        self._last_ready = ""
        self._photos: dict[tuple[str, str], Picture | None] = {}
        self._photos_asked: set[tuple[str, str]] = set()
        self._preferences.changed.connect(self._photos_switched)

        self._later = QTimer(self, singleShot=True, interval=1500)
        self._later.timeout.connect(self.refresh)
        # Notice cables being plugged and pulled, and permissions being granted on the phone.
        self._usb = usb_mark()
        self._watch = QTimer(self, interval=1500)
        self._watch.timeout.connect(self._check_usb)
        self._ticks = 0

    # --- devices ---

    def _check_usb(self) -> None:
        now = usb_mark()
        self._ticks += 1
        waiting = any(r.state in (State.UNAUTHORIZED, State.OFFLINE) for r in self._found.reports)
        if now != self._usb:
            self._usb = now
            self.refresh_later()
        elif waiting and self._ticks % 3 == 0:
            self.refresh()

    @Slot()
    def start(self) -> None:
        self.refresh()
        self._watch.start()

    def refresh_later(self) -> None:
        self._later.start()

    @Slot()
    def refresh(self) -> None:
        if self._pages["firmware"].restoring:
            return  # talking to the device now could disturb the restore
        if self._loading:
            self._again = True
            return
        self._loading = True
        self.loadingChanged.emit()
        self.jobs.start(lambda job: self.services.collect(), self._show, self._collect_failed)

    def _collect_failed(self, text: str) -> None:
        self._show(Found(problems=[text]))

    def _show(self, found: Found) -> None:
        self._found = found
        self._views = [device_view(report) for report in found.reports]
        keys = [view["key"] for view in self._views]
        if self._selected not in keys:
            self._selected = keys[0] if keys else ""
        self._loading, self._loaded = False, True
        self._photos_asked.clear()  # what could not be downloaded is worth another try
        self._devices_updated()
        self.loadingChanged.emit()
        if self._again:
            self._again = False
            self.refresh()

    def _devices_updated(self) -> None:
        report = self.ready_report()
        now = report.address if report else ""
        recovery = self.recovery_device()
        if report is None and recovery is not None:
            now = f"recovery:{recovery.ecid}"
        changed = now != self._last_ready
        self._last_ready = now
        if changed:
            # Before the signal: the open page answers it by loading what it shows.
            for page in self._pages.values():
                page.device_changed()
        self.devicesChanged.emit()
        self.colorChanged.emit()

    def _report(self) -> DeviceReport | None:
        for view, report in zip(self._views, self._found.reports):
            if view["key"] == self._selected:
                return report
        return None

    def ready_report(self) -> DeviceReport | None:
        report = self._report()
        return report if report is not None and report.state is State.READY else None

    def recovery_device(self):
        return self._found.recovery[0] if self._found.recovery else None

    def _get_selected(self) -> str:
        return self._selected

    def _set_selected(self, key: str) -> None:
        if key != self._selected:
            self._selected = key
            self._devices_updated()

    def _device(self) -> dict:
        return next((view for view in self._views if view["key"] == self._selected), {})

    def _device_list(self) -> list[dict]:
        entries = []
        for view, report in zip(self._views, self._found.reports):
            battery = view["battery"] or {}
            entries.append(
                {
                    "key": view["key"],
                    "title": view["name"] or view["title"],
                    "detail": view["title"] if view["name"] else view["os"],
                    "ready": view["ready"],
                    "stateTitle": view["stateTitle"],
                    "level": battery.get("level", -1),
                    "charging": battery.get("charging", False),
                    "platform": view["platform"],
                    "shape": shape_for(report),
                    "color": self._color_of(report),
                    "photo": self._photo_of(report),
                }
            )
        return entries

    devices = Property("QVariantList", _device_list, notify=colorChanged)
    device = Property("QVariantMap", _device, notify=devicesChanged)
    selected = Property(str, _get_selected, _set_selected, notify=devicesChanged)
    loading = Property(bool, lambda self: self._loading, notify=loadingChanged)
    loaded = Property(bool, lambda self: self._loaded, notify=loadingChanged)
    problems = Property("QStringList", lambda self: self._found.problems, notify=devicesChanged)
    recovery = Property(
        "QVariantMap",
        lambda self: (
            {"name": d.name, "mode": d.mode, "accessible": d.accessible, "hint": RECOVERY_HINT}
            if (d := self.recovery_device())
            else {}
        ),
        notify=devicesChanged,
    )

    # --- the figure ---

    def _color_of(self, report: DeviceReport) -> QColor:
        colors = colors_for(report)
        chosen = str(self.settings.value(f"colors/{report.address}", ""))
        if chosen and QColor.isValidColorName(chosen):
            return QColor(chosen)
        if not colors:
            return QColor(NEUTRAL)
        # Not known until the user picks: show the darkest, the least likely to look wrong.
        return min((QColor(value) for _, value in colors), key=lambda color: color.lightnessF())

    def _shape(self):
        report = self._report()
        return shape_for(report) if report else None

    def _shape_note(self) -> str:
        report, shape = self._report(), self._shape()
        if report is None or shape is None:
            return ""
        if self._photo_of(report) and shape.approximate:
            return ""
        if not shape.approximate:
            return f"To scale: {shape.height_mm:g} × {shape.width_mm:g} × {shape.depth_mm:g} mm"
        return "Built from the display it reports" if report.platform == "android" else "Similar to a known model"

    @Slot(str)
    def pickColor(self, value: str) -> None:  # noqa: N802
        report = self._report()
        if report is not None:
            self.settings.setValue(f"colors/{report.address}", value)
            self.colorChanged.emit()

    def _photo_of(self, report: DeviceReport) -> Picture | None:
        """The photo of this model in its colour, once it is there. The drawing is shown until then."""
        if not self._preferences.photos or report.state is not State.READY:
            return None
        color = self._color_of(report).name()
        key = (report.product_type or report.model or "", color)
        if key in self._photos or key in self._photos_asked:
            return self._photos.get(key)
        self._photos_asked.add(key)

        def got(picture: Picture | None) -> None:
            self._photos[key] = picture
            if picture is not None:
                self.colorChanged.emit()

        self.jobs.start(lambda job: self.services.picture(report, color), got, lambda text: None)
        return None

    def _photos_switched(self) -> None:
        self.colorChanged.emit()

    shape = Property("QVariant", _shape, notify=devicesChanged)
    shapeNote = Property(str, _shape_note, notify=colorChanged)
    bodyColor = Property(
        QColor, lambda self: self._color_of(r) if (r := self._report()) else QColor(NEUTRAL), notify=colorChanged
    )
    photo = Property("QVariant", lambda self: self._photo_of(r) if (r := self._report()) else None, notify=colorChanged)
    photoCredit = Property(
        str,
        lambda self: p.credit if (r := self._report()) and (p := self._photo_of(r)) else "",
        notify=colorChanged,
    )
    colors = Property(
        "QVariantList",
        lambda self: [{"name": name, "value": value} for name, value in colors_for(r)] if (r := self._report()) else [],
        notify=devicesChanged,
    )

    # --- actions ---

    @Slot(str)
    def power(self, action: str) -> None:
        report = self.ready_report()
        if report is None or action not in _POWER_TITLES:
            return
        title, icon, message = _POWER_TITLES[action]

        def done(_) -> str:
            self.refresh_later()
            return message

        self.activity_.start(title, icon, lambda job: self.services.power(report, action), done, cancellable=False)

    @Slot()
    def screenshot(self) -> None:
        report = self.ready_report()
        if report is None:
            return

        def work(job) -> Path:
            image = QImage.fromData(self.services.screenshot(report))
            if image.isNull():
                from ..tools import ToolError

                raise ToolError("The device sent a picture that could not be read.")
            folder = pictures_dir() / "Screenshots"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{clean_title(report.title)} {time.strftime('%Y-%m-%d %H-%M-%S')}.png"
            image.save(str(path))
            return path

        self.activity_.start(
            "Taking a screenshot", "camera", work, lambda path: f"Saved to {path.parent.name}/{path.name}", False
        )

    @Slot(QUrl)
    def exportReport(self, url: QUrl) -> None:  # noqa: N802
        report = self._report()
        if report is None:
            return
        path = Path(url.toLocalFile())
        try:
            path.write_text(json.dumps([report.to_dict()], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except OSError as exc:
            self.notice.emit("critical", f"The report could not be saved: {exc.strerror}.")
            return
        self.notice.emit("ok", f"Report saved to {path.name}, without the private identifiers.")

    @Slot(result=str)
    def reportName(self) -> str:  # noqa: N802
        report = self._report()
        return f"{clean_title(report.title)} {time.strftime('%Y-%m-%d')}.json" if report else "report.json"

    @Slot(str)
    def copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.notice.emit("neutral", "Copied")

    @Slot(str)
    def openUrl(self, url: str) -> None:  # noqa: N802
        if url.startswith(("https://", "http://", "file://")):
            QDesktopServices.openUrl(QUrl(url))

    def close(self) -> bool:
        """Stop everything; False when something could not be stopped, such as a firmware restore."""
        self._watch.stop()
        self._pages["ringtones"].stop()
        self._pages["wallpapers"].stopSharing()
        return self.jobs.stop_all()

    updates = Property(QObject, lambda self: self._updates, constant=True)
    version = Property(str, lambda self: __version__, constant=True)
    repositoryUrl = Property(str, lambda self: REPOSITORY_URL, constant=True)
    author = Property(str, lambda self: AUTHOR, constant=True)
    authorUrl = Property(str, lambda self: AUTHOR_URL, constant=True)
    demo = Property(bool, lambda self: self.services.demo, constant=True)
    prefs = Property(QObject, lambda self: self._preferences, constant=True)
    activity = Property(QObject, lambda self: self.activity_, constant=True)
    apps = Property(QObject, lambda self: self._pages["apps"], constant=True)
    copies = Property(QObject, lambda self: self._pages["copies"], constant=True)
    ringtones = Property(QObject, lambda self: self._pages["ringtones"], constant=True)
    wallpapers = Property(QObject, lambda self: self._pages["wallpapers"], constant=True)
    firmware = Property(QObject, lambda self: self._pages["firmware"], constant=True)
    logs = Property(QObject, lambda self: self._pages["logs"], constant=True)
    live = Property(QObject, lambda self: self._pages["live"], constant=True)
    controllers = Property(QObject, lambda self: self._pages["controllers"], constant=True)
    consoles = Property(QObject, lambda self: self._pages["consoles"], constant=True)
    keyboards = Property(QObject, lambda self: self._pages["keyboards"], constant=True)
