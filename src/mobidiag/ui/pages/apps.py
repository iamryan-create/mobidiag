from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import Property, QUrl, Signal, Slot

from ...tools.apps import App
from ..viewmodel import gb
from . import Page


class AppsPage(Page):
    changed = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._apps: list[App] = []
        self._loading = False
        self._error = ""
        self._query = ""
        self._system = False
        self._loaded_for = ""

    def device_changed(self) -> None:
        self._apps, self._error, self._loaded_for, self._loading = [], "", "", False
        self.changed.emit()

    @Slot()
    def open(self) -> None:
        """The page is on screen: read the list once per device."""
        report = self.report
        if report is not None and self._loaded_for != report.address:
            self.reload()

    @Slot()
    def reload(self) -> None:
        report = self.report
        if report is None or self._loading:
            return
        self._loading, self._error, self._loaded_for = True, "", report.address
        self.changed.emit()

        def done(found: list[App]) -> None:
            if self.still(report):
                self._apps, self._loading = found, False
                self.changed.emit()

        def failed(text: str) -> None:
            if self.still(report):
                self._error, self._loading = text, False
                self.changed.emit()

        self.jobs.start(lambda job: self.services.apps(report), done, failed)

    def _shown(self) -> list[dict]:
        query = self._query.lower().strip()
        return [
            {
                "id": app.id,
                "name": app.name,
                "detail": " · ".join(filter(None, (app.version, app.id if app.id != app.name else ""))),
                "size": gb(app.bytes) if app.bytes else "",
                "system": app.system,
                "initial": (app.name.rsplit(".", 1)[-1] if app.name == app.id else app.name)[:1].upper(),
            }
            for app in self._apps
            if (self._system or not app.system) and (query in app.name.lower() or query in app.id.lower())
        ]

    def _summary(self) -> str:
        own = [app for app in self._apps if not app.system]
        size = sum(app.bytes or 0 for app in own)
        text = f"{len(own)} installed"
        return f"{text}, {gb(size)}" if size else text

    def _set_query(self, value: str) -> None:
        self._query = value
        self.changed.emit()

    def _set_system(self, value: bool) -> None:
        self._system = value
        self.changed.emit()

    items = Property("QVariantList", _shown, notify=changed)
    summary = Property(str, _summary, notify=changed)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    query = Property(str, lambda self: self._query, _set_query, notify=changed)
    showSystem = Property(bool, lambda self: self._system, _set_system, notify=changed)

    @Slot(str, str)
    def uninstall(self, identifier: str, name: str) -> None:
        report = self.report
        if report is None:
            return

        def done(_) -> str:
            self._apps = [app for app in self._apps if app.id != identifier]
            self.changed.emit()
            return f"{name} was uninstalled."

        self.activity.start(
            f"Uninstalling {name}",
            "trash-2",
            lambda job: self.services.uninstall_app(report, identifier),
            done,
            cancellable=False,
        )

    @Slot("QVariantList")
    def install(self, urls: list) -> None:
        report = self.report
        paths = [Path(QUrl(url).toLocalFile()) for url in urls]
        ending = ".apk" if report and report.platform == "android" else ".ipa"
        paths = [path for path in paths if path.suffix.lower() == ending]
        if report is None:
            return
        if not paths:
            self.notice("warning", f"Choose {ending} files for this device.")
            return

        def work(job) -> int:
            for index, path in enumerate(paths):
                if job.stop.is_set():
                    return index
                share = 1 / len(paths)
                job.progressed.emit(index * share if len(paths) > 1 else -1, path.name)
                self.services.install_app(
                    report,
                    path,
                    lambda done, total, first=index: job.progressed.emit(
                        (first + (done / total if total else 0)) / len(paths), paths[first].name
                    ),
                )
            return len(paths)

        def done(count: int) -> str:
            self._loaded_for = ""
            self.reload()
            return f"{paths[0].stem} was installed." if count == 1 else f"{count} apps were installed."

        title = f"Installing {paths[0].name}" if len(paths) == 1 else f"Installing {len(paths)} apps"
        self.activity.start(title, "package-plus", work, done, cancellable=len(paths) > 1)

    @Slot(str)
    def openStore(self, identifier: str) -> None:  # noqa: N802 (called from QML)
        self.backend.openUrl(f"https://play.google.com/store/apps/details?id={quote(identifier)}")
