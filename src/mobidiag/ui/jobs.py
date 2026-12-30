"""Work that must not block the window."""

from __future__ import annotations

import sys
import threading
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Property, QObject, Qt, QThread, Signal, Slot

from ..appledb import NetworkError
from ..audio import AudioError
from ..firmware import FirmwareError
from ..net import Cancelled
from ..ringtones import RingtoneError
from ..share import ShareError
from ..tools import ToolError
from ..wallpapers import WallpaperError

#: Errors whose text is written for the user.
EXPECTED = (ToolError, RingtoneError, WallpaperError, ShareError, AudioError, NetworkError, FirmwareError)


class Job(QThread):
    """Runs ``function(job)`` on a thread and hands the result back to the interface's thread."""

    succeeded = Signal(object)
    failed = Signal(str)
    stopped = Signal()
    progressed = Signal(float, str)
    #: Anything the function wants to pass on while it runs.
    emitted = Signal(object)

    def __init__(self, function: Callable[[Job], Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.function = function
        self.stop = threading.Event()

    def run(self) -> None:
        try:
            result = self.function(self)
        except Cancelled:
            self.stopped.emit()
        except EXPECTED as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # a broken reply must not take the window down
            traceback.print_exc(file=sys.stderr)
            self.failed.emit(f"Something unexpected happened ({type(exc).__name__}: {exc}).")
        else:
            self.succeeded.emit(result)


class Jobs(QObject):
    """Keeps jobs alive while they run and waits for them when the window closes."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._running: set[Job] = set()

    def start(
        self,
        function: Callable[[Job], Any],
        done: Callable[[Any], None] | None = None,
        failed: Callable[[str], None] | None = None,
        stopped: Callable[[], None] | None = None,
        progressed: Callable[[float, str], None] | None = None,
        emitted: Callable[[Any], None] | None = None,
    ) -> Job:
        job = Job(function, self)
        for signal, slot in (
            (job.succeeded, done),
            (job.failed, failed),
            (job.stopped, stopped),
            (job.progressed, progressed),
            (job.emitted, emitted),
        ):
            if slot is not None:
                # Queued: the slots touch the interface, so they must run on its thread.
                signal.connect(slot, Qt.ConnectionType.QueuedConnection)
        self._running.add(job)
        job.finished.connect(lambda: self._forget(job), Qt.ConnectionType.QueuedConnection)
        job.start()
        return job

    def _forget(self, job: Job) -> None:
        self._running.discard(job)
        job.deleteLater()

    def stop_all(self, wait_ms: int = 4000) -> bool:
        """Ask every job to stop; tells whether all of them did in time."""
        for job in list(self._running):
            job.stop.set()
        return all([job.wait(wait_ms) for job in list(self._running)])


class Activity(QObject):
    """The one long operation shown at the bottom of the window."""

    changed = Signal()

    def __init__(self, jobs: Jobs, notice: Callable[[str, str], None], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._jobs = jobs
        self._notice = notice
        self._job: Job | None = None
        self._title = self._icon = self._message = ""
        self._progress = -1.0
        self._cancellable = True

    def start(
        self,
        title: str,
        icon: str,
        function: Callable[[Job], Any],
        done: Callable[[Any], str | None],
        cancellable: bool = True,
        failed: Callable[[str], None] | None = None,
        stopped: Callable[[], None] | None = None,
        progressed: Callable[[float, str], None] | None = None,
        emitted: Callable[[Any], None] | None = None,
    ) -> bool:
        """Run a long operation. ``done`` handles the result and returns what to tell the user."""
        if self._job is not None:
            self._notice("warning", f"Wait for “{self._title}” to finish first.")
            return False

        def finish(kind: str, text: str | None) -> None:
            self._job = None
            self.changed.emit()
            if text:
                self._notice(kind, text)

        def on_failed(text: str) -> None:
            finish("critical", text)
            if failed is not None:
                failed(text)

        def on_stopped() -> None:
            finish("neutral", f"Stopped: {title}")
            if stopped is not None:
                stopped()

        def on_progress(progress: float, message: str) -> None:
            self._progress, self._message = progress, message
            if progressed is not None:
                progressed(progress, message)
            self.changed.emit()

        self._title, self._icon, self._message = title, icon, ""
        self._progress, self._cancellable = -1.0, cancellable
        self._job = self._jobs.start(
            function,
            lambda result: finish("ok", done(result)),
            on_failed,
            on_stopped,
            on_progress,
            emitted,
        )
        self.changed.emit()
        return True

    @Slot()
    def cancel(self) -> None:
        if self._job is not None and self._cancellable:
            self._job.stop.set()
            self._message = "Stopping…"
            self.changed.emit()

    def set_cancellable(self, value: bool) -> None:
        self._cancellable = value
        self.changed.emit()

    running = Property(bool, lambda self: self._job is not None, notify=changed)
    title = Property(str, lambda self: self._title, notify=changed)
    icon = Property(str, lambda self: self._icon, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)
    #: 0 to 1, or -1 when it is not known.
    progress = Property(float, lambda self: self._progress, notify=changed)
    cancellable = Property(bool, lambda self: self._cancellable, notify=changed)
