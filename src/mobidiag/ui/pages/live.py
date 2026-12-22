from __future__ import annotations

import time

from PySide6.QtCore import Property, Signal, Slot

from ...models import Battery
from . import Page

#: Readings kept: ten minutes at one every two seconds.
KEEP = 300
COLUMNS, ROWS = 9, 18


class LivePage(Page):
    batteryChanged = Signal()
    testChanged = Signal()
    touched = Signal(float, float, int)

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._samples: list[dict] = []
        self._started = 0.0
        self._battery_job = None
        self._battery_error = ""
        self._test_job = None
        self._has_touch = False
        self._cells: set[int] = set()
        self._buttons: dict[str, bool] = {}
        self._down = ""

    def device_changed(self) -> None:
        self.stopBattery()
        self.stopTest()
        self._samples, self._battery_error = [], ""
        self.batteryChanged.emit()

    # --- battery ---

    @Slot()
    def startBattery(self) -> None:  # noqa: N802
        report = self.report
        if report is None or self._battery_job is not None:
            return
        self._battery_error = ""
        self._samples = []
        self._started = time.monotonic()

        def ended(text: str = "") -> None:
            self._battery_job = None
            self._battery_error = text
            self.batteryChanged.emit()

        self._battery_job = self.jobs.start(
            lambda job: self.services.watch_battery(report, job.emitted.emit, job.stop),
            lambda _: ended(),
            ended,
            emitted=self._on_battery,
        )
        self.batteryChanged.emit()

    @Slot()
    def stopBattery(self) -> None:  # noqa: N802
        if self._battery_job is not None:
            self._battery_job.stop.set()

    def _on_battery(self, battery: Battery) -> None:
        self._samples.append(
            {
                "seconds": time.monotonic() - self._started,
                "watts": battery.power_w,
                "level": battery.level_percent,
                "temperature": battery.temperature_c,
                "voltage": battery.voltage_mv / 1000 if battery.voltage_mv else None,
                "current": battery.current_ma,
                "power": battery.power.value if battery.power else "",
            }
        )
        del self._samples[:-KEEP]
        self.batteryChanged.emit()

    samples = Property("QVariantList", lambda self: self._samples, notify=batteryChanged)
    watching = Property(bool, lambda self: self._battery_job is not None, notify=batteryChanged)
    batteryError = Property(str, lambda self: self._battery_error, notify=batteryChanged)

    # --- touchscreen and buttons ---

    @Slot()
    def startTest(self) -> None:  # noqa: N802
        report = self.report
        if report is None or self._test_job is not None:
            return
        self._cells, self._buttons, self._down, self._has_touch = set(), {}, "", False

        def on_event(event: tuple) -> None:
            kind, value = event
            if kind == "ready":
                self._has_touch, names = value
                self._buttons = dict.fromkeys(names, False)
            elif kind == "touch":
                x, y, fingers = value
                column, row = min(int(x * COLUMNS), COLUMNS - 1), min(int(y * ROWS), ROWS - 1)
                self.touched.emit(x, y, fingers)
                if row * COLUMNS + column in self._cells:
                    return
                self._cells.add(row * COLUMNS + column)
            elif kind == "button":
                name, pressed = value
                self._down = name if pressed else ""
                if pressed:
                    self._buttons[name] = True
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

    @Slot()
    def stopTest(self) -> None:  # noqa: N802
        if self._test_job is not None:
            self._test_job.stop.set()

    testing = Property(bool, lambda self: self._test_job is not None, notify=testChanged)
    hasTouch = Property(bool, lambda self: self._has_touch, notify=testChanged)
    cells = Property("QVariantList", lambda self: sorted(self._cells), notify=testChanged)
    columns = Property(int, lambda self: COLUMNS, constant=True)
    rows = Property(int, lambda self: ROWS, constant=True)
    coverage = Property(float, lambda self: len(self._cells) / (COLUMNS * ROWS), notify=testChanged)
    buttons = Property(
        "QVariantList",
        lambda self: [
            {"name": name, "pressed": pressed, "down": name == self._down} for name, pressed in self._buttons.items()
        ],
        notify=testChanged,
    )
