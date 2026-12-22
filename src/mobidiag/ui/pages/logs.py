from __future__ import annotations

import time
from collections import deque
from pathlib import Path

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, QObject, Qt, QTimer, QUrl, Signal, Slot

from ...ringtones import clean_title
from ...tools.logs import CrashSummary
from . import Page

KEEP = 4000


class LineModel(QAbstractListModel):
    """The last lines that match the filter."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.lines: list[str] = []

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(self.lines)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        return self.lines[index.row()] if role == Qt.ItemDataRole.DisplayRole and index.isValid() else None

    def append(self, lines: list[str]) -> None:
        lines = lines[-KEEP:]
        extra = len(self.lines) + len(lines) - KEEP
        if extra > 0:
            self.beginRemoveRows(QModelIndex(), 0, extra - 1)
            del self.lines[:extra]
            self.endRemoveRows()
        if lines:
            self.beginInsertRows(QModelIndex(), len(self.lines), len(self.lines) + len(lines) - 1)
            self.lines.extend(lines)
            self.endInsertRows()

    def reset(self, lines: list[str]) -> None:
        self.beginResetModel()
        self.lines = lines[-KEEP:]
        self.endResetModel()


class LogsPage(Page):
    changed = Signal()
    crashesChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self.model = LineModel(self)
        self._all: deque[str] = deque(maxlen=50_000)
        self._pending: deque[str] = deque()
        self._query = ""
        self._job = None
        self._crashes: CrashSummary | None = None
        self._crash_state = ""
        # Lines come by the hundred: hand them to the list a few times a second.
        self._timer = QTimer(self, interval=150)
        self._timer.timeout.connect(self._flush)

    def device_changed(self) -> None:
        self.stop()
        self.clear()
        self._crashes, self._crash_state = None, ""
        self.crashesChanged.emit()

    lines = Property(QObject, lambda self: self.model, constant=True)
    running = Property(bool, lambda self: self._job is not None, notify=changed)
    count = Property(int, lambda self: len(self._all), notify=changed)

    def _set_query(self, value: str) -> None:
        self._query = value
        self.model.reset([line for line in self._all if self._matches(line)])
        self.changed.emit()

    def _matches(self, line: str) -> bool:
        return self._query.lower() in line.lower()

    query = Property(str, lambda self: self._query, _set_query, notify=changed)

    @Slot()
    def start(self) -> None:
        report = self.report
        if report is None or self._job is not None:
            return

        def ended(text: str = "") -> None:
            self._job = None
            self._timer.stop()
            self._flush()
            self.changed.emit()
            if text:
                self.notice("warning", text)

        self._job = self.jobs.start(
            # A deque can be filled from the reading thread and emptied here.
            lambda job: self.services.stream_log(report, self._pending.append, job.stop),
            lambda _: ended(),
            ended,
        )
        self._timer.start()
        self.changed.emit()

    @Slot()
    def stop(self) -> None:
        if self._job is not None:
            self._job.stop.set()

    def _flush(self) -> None:
        fresh = [self._pending.popleft() for _ in range(len(self._pending))]
        if fresh:
            self._all.extend(fresh)
            self.model.append([line for line in fresh if self._matches(line)])
            self.changed.emit()

    @Slot()
    def clear(self) -> None:
        self._all.clear()
        self._pending.clear()
        self.model.reset([])
        self.changed.emit()

    @Slot(QUrl)
    def save(self, url: QUrl) -> None:
        path = Path(url.toLocalFile())
        try:
            path.write_text("\n".join(self._all) + "\n", encoding="utf-8")
        except OSError as exc:
            self.notice("critical", f"The log could not be saved: {exc.strerror}.")
            return
        self.notice("ok", f"Saved {len(self._all)} lines to {path.name}.")

    # --- crash reports ---

    @Slot()
    def loadCrashes(self) -> None:  # noqa: N802
        report = self.report
        if report is None or self._crash_state in ("loading", "ready"):
            return
        self._crash_state = "loading"
        self.crashesChanged.emit()

        def finish(summary: CrashSummary | None, state: str) -> None:
            if self.still(report):
                self._crashes, self._crash_state = summary, state
                self.crashesChanged.emit()

        self.jobs.start(
            lambda job: self.services.crash_summary(report),
            lambda summary: finish(summary, "ready"),
            lambda text: finish(None, text),
        )

    def _crash_view(self) -> dict:
        summary = self._crashes
        if summary is None:
            return {}
        return {
            "total": summary.total,
            "names": [{"name": name, "count": count} for name, count in summary.by_name[:8]],
            "panics": summary.panics[:5],
            "panicCount": len(summary.panics),
            "panicText": summary.panic_text,
            "sensors": summary.missing_sensors,
        }

    crashes = Property("QVariantMap", _crash_view, notify=crashesChanged)
    crashState = Property(str, lambda self: self._crash_state, notify=crashesChanged)

    @Slot(QUrl)
    def saveCrashes(self, url: QUrl) -> None:  # noqa: N802
        report = self.report
        if report is None:
            return
        name = f"{clean_title(report.title)} crash reports {time.strftime('%Y-%m-%d %H-%M')}"
        folder = Path(url.toLocalFile()) / name
        self.activity.start(
            "Copying crash reports",
            "file-warning",
            lambda job: self.services.save_crash_reports(report, folder),
            lambda count: f"{count} crash reports are in “{name}”." if count else "There are no crash reports.",
            cancellable=False,
        )
