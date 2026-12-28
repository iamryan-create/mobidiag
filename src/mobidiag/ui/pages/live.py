from __future__ import annotations

from PySide6.QtCore import Property, QTimer, Signal, Slot

from . import Page

COLUMNS, ROWS = 9, 18
#: Screens report a finger up to 240 times a second. The window follows it 60 times, and misses no cell.
FRAME_MS = 16


class LivePage(Page):
    """The test of the touchscreen and of the buttons."""

    testChanged = Signal()
    buttonsChanged = Signal()
    coverageChanged = Signal()
    #: A cell of the screen that answered for the first time.
    cellTouched = Signal(int)
    #: Where the finger is.
    touched = Signal(float, float, int)

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._test_job = None
        self._has_touch = False
        self._cells: set[int] = set()
        self._buttons: dict[str, bool] = {}
        self._down = ""
        self._finger: tuple[float, float, int] | None = None
        self._frame = QTimer(self, singleShot=True, interval=FRAME_MS)
        self._frame.timeout.connect(self._show_finger)

    def device_changed(self) -> None:
        self.stopTest()

    def _show_finger(self) -> None:
        if self._finger is not None:
            self.touched.emit(*self._finger)
            self._finger = None
            self.coverageChanged.emit()

    @Slot()
    def startTest(self) -> None:  # noqa: N802
        report = self.report
        if report is None or self._test_job is not None:
            return
        self._cells, self._buttons, self._down, self._has_touch, self._finger = set(), {}, "", False, None

        def on_event(event: tuple) -> None:
            kind, value = event
            if kind == "touch":
                x, y, _ = self._finger = value
                cell = min(int(y * ROWS), ROWS - 1) * COLUMNS + min(int(x * COLUMNS), COLUMNS - 1)
                if cell not in self._cells:
                    self._cells.add(cell)
                    self.cellTouched.emit(cell)
                if not self._frame.isActive():
                    self._frame.start()
            elif kind == "button":
                name, pressed = value
                self._down = name if pressed else ""
                self._buttons[name] = pressed or self._buttons.get(name, False)
                self.buttonsChanged.emit()
            elif kind == "ready":
                self._has_touch, names = value
                self._buttons = dict.fromkeys(names, False)
                self.buttonsChanged.emit()
                self.testChanged.emit()

        def ended(text: str = "") -> None:
            self._test_job = None
            self.testChanged.emit()
            if text:
                self.notice("warning", text)

        def work(job) -> None:
            self.services.watch_input(
                report,
                lambda touch, buttons: job.emitted.emit(("ready", (touch, buttons))),
                lambda kind, value: job.emitted.emit((kind, value)),
                job.stop,
            )

        self._test_job = self.jobs.start(work, lambda _: ended(), ended, emitted=on_event)
        self.testChanged.emit()
        self.buttonsChanged.emit()
        self.coverageChanged.emit()

    @Slot()
    def stopTest(self) -> None:  # noqa: N802
        if self._test_job is not None:
            self._test_job.stop.set()

    testing = Property(bool, lambda self: self._test_job is not None, notify=testChanged)
    hasTouch = Property(bool, lambda self: self._has_touch, notify=testChanged)
    cells = Property("QVariantList", lambda self: sorted(self._cells), notify=testChanged)
    columns = Property(int, lambda self: COLUMNS, constant=True)
    rows = Property(int, lambda self: ROWS, constant=True)
    coverage = Property(float, lambda self: len(self._cells) / (COLUMNS * ROWS), notify=coverageChanged)
    buttons = Property(
        "QVariantList",
        lambda self: [
            {"name": name, "pressed": pressed, "down": name == self._down} for name, pressed in self._buttons.items()
        ],
        notify=buttonsChanged,
    )
