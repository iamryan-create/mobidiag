from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from ...paths import pictures_dir
from ...ringtones import clean_title
from ...tools.backup import last_backup
from ...tools.media import CopyResult
from ..viewmodel import gb
from . import Page


class CopiesPage(Page):
    """Photos and whole backups, from the phone to this computer."""

    changed = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._result = ""

    def device_changed(self) -> None:
        self._result = ""
        self.changed.emit()

    def _photos(self) -> Path:
        report = self.report
        base = Path(str(self.backend.settings.value("photosFolder", "")) or pictures_dir())
        return base / clean_title((report.name or report.title) if report else "Phone")

    def _backups(self) -> Path:
        return Path(str(self.backend.settings.value("backupFolder", "")) or Path.home() / "Phone backups")

    def _last(self) -> str:
        report = self.report
        if report is None or report.platform != "ios":
            return ""
        date = last_backup(self._backups(), report.address)
        return date.astimezone().strftime("%Y-%m-%d %H:%M") if date else ""

    def _encrypted(self) -> bool:
        report = self.report
        details = [c.details for c in report.components if c.name == "Security"] if report else []
        return any(value == "yes" for d in details for label, value in d.items() if "backup" in label.lower())

    photosFolder = Property(str, lambda self: str(self._photos()), notify=changed)
    backupFolder = Property(str, lambda self: str(self._backups()), notify=changed)
    result = Property(str, lambda self: self._result, notify=changed)
    lastBackup = Property(str, _last, notify=changed)
    encrypted = Property(bool, _encrypted, notify=changed)

    @Slot(str, QUrl)
    def setFolder(self, what: str, url: QUrl) -> None:  # noqa: N802
        self.backend.settings.setValue(f"{what}Folder", url.toLocalFile())
        self.changed.emit()

    @Slot(str)
    def openFolder(self, what: str) -> None:  # noqa: N802
        folder = self._backups() if what == "backup" else self._photos()
        while not folder.is_dir() and folder != folder.parent:
            folder = folder.parent
        self.backend.openUrl(QUrl.fromLocalFile(str(folder)).toString())

    @Slot()
    def copyPhotos(self) -> None:  # noqa: N802
        report, folder = self.report, self._photos()
        if report is None:
            return

        def work(job) -> CopyResult:
            job.progressed.emit(-1, "Looking for photos and videos")

            def progress(done: int, total: int, name: str) -> None:
                job.progressed.emit(done / total if total else 1, f"{done} of {total}  {name}")

            folder.mkdir(parents=True, exist_ok=True)
            return self.services.copy_photos(report, folder, progress, job.stop)

        def done(result: CopyResult) -> str:
            parts = [f"{result.copied} copied ({gb(result.bytes)})" if result.copied else "Nothing new to copy"]
            if result.skipped:
                parts.append(f"{result.skipped} already there")
            if result.failed:
                parts.append(f"{result.failed} could not be read")
            self._result = ", ".join(parts)
            self.changed.emit()
            return f"Photos and videos: {self._result}."

        self.activity.start("Copying photos and videos", "images", work, done)

    @Slot()
    def backUp(self) -> None:  # noqa: N802
        report, folder = self.report, self._backups()
        if report is None or report.platform != "ios":
            return

        def work(job) -> Path:
            job.progressed.emit(-1, "Unlock the device; enter its passcode if it asks")

            def progress(share: float) -> None:
                job.progressed.emit(share if share > 0 else -1, "Copying" if share > 0 else "Preparing")

            return self.services.backup(report, folder, progress, job.stop)

        def done(_: Path) -> str:
            self.changed.emit()
            return "The backup is complete."

        self.activity.start(f"Backing up {report.name or report.title}", "archive", work, done)
