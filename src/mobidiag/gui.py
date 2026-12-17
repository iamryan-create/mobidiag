"""Graphical interface (Qt / PySide6): ``mobidiag-gui``."""

from __future__ import annotations

import json
import sys
from datetime import datetime

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QSplitter,
    QStyle,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from . import __version__, core
from .core import format_gb
from .models import DeviceReport, State, Status

STATUS_COLOR = {
    Status.OK: "#2e7d32",
    Status.WARNING: "#e08a00",
    Status.CRITICAL: "#c62828",
    Status.UNKNOWN: "#808080",
}
STATUS_LABEL = {
    Status.OK: "All checks passed",
    Status.WARNING: "Needs attention",
    Status.CRITICAL: "Problem found",
    Status.UNKNOWN: "No checks available",
}
STATE_LABEL = {
    State.UNAUTHORIZED: "Waiting for authorization",
    State.UNPAIRED: "Not paired",
    State.OFFLINE: "Offline",
    State.ERROR: "Could not be read",
}

EMPTY_HELP = (
    "<h3>No devices found</h3>"
    "<p>Connect a device with a USB cable, unlock it and press <b>Refresh</b>.</p>"
    "<p><b>Android:</b> turn on <i>USB debugging</i> in Developer options "
    "and accept the prompt on the phone.</p>"
    "<p><b>iPhone / iPad:</b> tap <i>Trust</i> when the device asks.</p>"
)


def device_status(report: DeviceReport) -> Status:
    if report.state is not State.READY:
        return Status.WARNING
    return report.overall


def status_icon(status: Status, size: int = 14) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(STATUS_COLOR[status]))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(1, 1, size - 2, size - 2)
    painter.end()
    return QIcon(pixmap)


#: Lighter shades for progress bars, so the dark text on them stays readable.
METER_COLOR = {
    None: "#5b9bd5",
    Status.OK: "#66bb6a",
    Status.WARNING: "#ffb74d",
    Status.CRITICAL: "#ef5350",
    Status.UNKNOWN: "#bdbdbd",
}


def meter(percent: float, text: str, status: Status | None = None) -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(round(percent))
    bar.setFormat(text)
    bar.setTextVisible(True)
    bar.setMinimumHeight(22)
    bar.setStyleSheet(
        "QProgressBar { border: 1px solid #9e9e9e; border-radius: 4px; background: #fafafa;"
        " color: #202020; text-align: center; }"
        f" QProgressBar::chunk {{ background-color: {METER_COLOR[status]}; border-radius: 3px; }}"
    )
    return bar


def _check_status(report: DeviceReport, name: str) -> Status | None:
    for check in report.checks:
        if check.name == name:
            return check.status
    return None


class CollectThread(QThread):
    """Reads the devices away from the interface thread: iOS pairing can wait for a tap."""

    done = Signal(object, object)

    def run(self) -> None:
        try:
            reports, problems = core.collect()
        except Exception as exc:  # keep the window alive whatever a backend does
            reports, problems = [], [f"Unexpected error: {exc!r}"]
        self.done.emit(reports, problems)


class DeviceView(QWidget):
    """Details of one device."""

    def __init__(self, report: DeviceReport) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel(report.title)
        font = title.font()
        font.setPointSizeF(font.pointSizeF() * 1.6)
        font.setBold(True)
        title.setFont(font)
        title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(title)

        subtitle = " · ".join(
            p for p in (report.name, report.os_version, report.build and f"build {report.build}") if p
        )
        if subtitle:
            layout.addWidget(QLabel(subtitle))

        status = device_status(report)
        text = STATE_LABEL.get(report.state) or STATUS_LABEL[status]
        badge = QLabel(text)
        badge.setStyleSheet(
            f"background-color: {STATUS_COLOR[status]}; color: white; border-radius: 4px; padding: 4px 10px;"
        )
        row = QHBoxLayout()
        row.addWidget(badge)
        row.addStretch()
        layout.addLayout(row)

        for note in report.notes:
            label = QLabel(note)
            label.setWordWrap(True)
            label.setStyleSheet("background-color: rgba(224, 138, 0, 0.15); border-radius: 4px; padding: 8px;")
            layout.addWidget(label)

        if report.battery is not None:
            layout.addWidget(self._battery_box(report))
        if report.storage is not None or report.memory is not None:
            layout.addWidget(self._space_box(report))
        if report.checks:
            layout.addWidget(self._checks_box(report))

        layout.addWidget(self._info_box(report))
        layout.addStretch()

    def _battery_box(self, report: DeviceReport) -> QGroupBox:
        battery = report.battery
        assert battery is not None
        box = QGroupBox("Battery")
        form = QFormLayout(box)
        if battery.level_percent is not None:
            form.addRow("Charge", meter(battery.level_percent, f"{battery.level_percent}%"))
        capacity = battery.capacity_percent
        if capacity is not None:
            form.addRow(
                "Capacity",
                meter(
                    min(capacity, 100),
                    f"{capacity:.0f}% of design ({battery.full_charge_capacity_mah} / "
                    f"{battery.design_capacity_mah} mAh)",
                    _check_status(report, "Battery capacity"),
                ),
            )
        if battery.health is not None:
            form.addRow("Health", QLabel(battery.health))
        if battery.cycle_count is not None:
            form.addRow("Charge cycles", QLabel(str(battery.cycle_count)))
        if battery.charging is not None:
            form.addRow("Charging", QLabel("yes" if battery.charging else "no"))
        if battery.temperature_c is not None:
            form.addRow("Temperature", QLabel(f"{battery.temperature_c:.1f} °C"))
        if battery.voltage_mv is not None:
            form.addRow("Voltage", QLabel(f"{battery.voltage_mv} mV"))
        return box

    def _space_box(self, report: DeviceReport) -> QGroupBox:
        box = QGroupBox("Storage and memory")
        form = QFormLayout(box)
        if report.storage is not None:
            s = report.storage
            form.addRow(
                "Storage",
                meter(
                    s.used_percent,
                    f"{s.used_percent:.0f}% used · {format_gb(s.free_bytes)} free of {format_gb(s.total_bytes)}",
                    _check_status(report, "Storage"),
                ),
            )
        if report.memory is not None:
            m = report.memory
            used = 100 - m.available_bytes * 100 / m.total_bytes if m.total_bytes else 0
            form.addRow(
                "Memory",
                meter(used, f"{used:.0f}% used · {format_gb(m.available_bytes)} available of {format_gb(m.total_bytes)}"),
            )
        return box

    def _checks_box(self, report: DeviceReport) -> QGroupBox:
        box = QGroupBox("Checks")
        form = QFormLayout(box)
        for check in report.checks:
            label = QLabel(f"<span style='color:{STATUS_COLOR[check.status]}'>●</span> {check.message}")
            form.addRow(check.name, label)
        return box

    def _info_box(self, report: DeviceReport) -> QGroupBox:
        box = QGroupBox("Device")
        form = QFormLayout(box)
        rows = [
            ("Platform", "Android" if report.platform == "android" else "iOS / iPadOS"),
            ("Manufacturer", report.manufacturer),
            ("Model", report.model),
            ("Name", report.name),
            ("System", report.os_version),
            ("Build", report.build),
            ("Serial", report.serial),
        ]
        for name, value in rows:
            if value:
                label = QLabel(value)
                label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                form.addRow(name, label)
        return box


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("mobidiag")
        self.resize(980, 680)
        self.reports: list[DeviceReport] = []
        self._thread: CollectThread | None = None

        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        toolbar.setIconSize(QSize(18, 18))
        self.addToolBar(toolbar)

        style = self.style()
        self.refresh_action = QAction(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload), "Refresh", self)
        self.refresh_action.setShortcut(QKeySequence.StandardKey.Refresh)
        self.refresh_action.triggered.connect(self.refresh)
        toolbar.addAction(self.refresh_action)

        self.export_action = QAction(
            style.standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton), "Export JSON…", self
        )
        self.export_action.setShortcut(QKeySequence.StandardKey.Save)
        self.export_action.triggered.connect(self.export_json)
        self.export_action.setEnabled(False)
        toolbar.addAction(self.export_action)

        about = QAction(style.standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation), "About", self)
        about.triggered.connect(self.show_about)
        toolbar.addAction(about)

        self.device_list = QListWidget()
        self.device_list.setIconSize(QSize(14, 14))
        self.device_list.setMinimumWidth(240)
        self.device_list.currentRowChanged.connect(self.show_device)

        self.problems_label = QLabel()
        self.problems_label.setWordWrap(True)
        self.problems_label.setStyleSheet("color: palette(placeholder-text); font-size: small;")

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self.device_list)
        left_layout.addWidget(self.problems_label)

        self.detail = QScrollArea()
        self.detail.setWidgetResizable(True)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.detail)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 720])
        self.setCentralWidget(splitter)

        self._show_message("<p>Press <b>Refresh</b> to read the connected devices.</p>")

    # --- reading devices -------------------------------------------------

    def refresh(self) -> None:
        if self._thread is not None:
            return
        self.refresh_action.setEnabled(False)
        self.statusBar().showMessage("Reading devices… (an iPhone may ask you to tap Trust)")
        self._thread = CollectThread(self)
        self._thread.done.connect(self.show_reports)
        self._thread.finished.connect(self._thread_finished)
        self._thread.start()

    def _thread_finished(self) -> None:
        if self._thread is not None:
            self._thread.deleteLater()
        self._thread = None
        self.refresh_action.setEnabled(True)

    def show_reports(self, reports: list[DeviceReport], problems: list[str]) -> None:
        previous = self.current_serial()
        self.reports = reports
        self.device_list.blockSignals(True)
        self.device_list.clear()
        for report in reports:
            platform = "Android" if report.platform == "android" else "iOS"
            item = QListWidgetItem(status_icon(device_status(report)), f"{report.title}\n{platform} · {report.serial}")
            item.setToolTip(STATE_LABEL.get(report.state) or STATUS_LABEL[device_status(report)])
            self.device_list.addItem(item)
        self.device_list.blockSignals(False)

        self.problems_label.setText("\n".join(problems))
        self.problems_label.setVisible(bool(problems))
        self.export_action.setEnabled(bool(reports))
        count = f"{len(reports)} device{'s' if len(reports) != 1 else ''}"
        self.statusBar().showMessage(f"{count} · updated {datetime.now():%H:%M:%S}")

        if not reports:
            self._show_message(EMPTY_HELP)
            return
        serials = [r.serial for r in reports]
        self.device_list.setCurrentRow(serials.index(previous) if previous in serials else 0)
        self.show_device(self.device_list.currentRow())

    def current_serial(self) -> str | None:
        row = self.device_list.currentRow()
        return self.reports[row].serial if 0 <= row < len(self.reports) else None

    def show_device(self, row: int) -> None:
        if 0 <= row < len(self.reports):
            self.detail.setWidget(DeviceView(self.reports[row]))

    def _show_message(self, html: str) -> None:
        label = QLabel(html)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMargin(40)
        self.detail.setWidget(label)

    # --- actions -----------------------------------------------------------

    def export_json(self) -> None:
        default = f"mobidiag-{datetime.now():%Y%m%d-%H%M%S}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Export report", default, "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump([r.to_dict() for r in self.reports], fh, indent=2, ensure_ascii=False)
        except OSError as exc:
            QMessageBox.critical(self, "Export failed", str(exc))
            return
        self.statusBar().showMessage(f"Report saved to {path}")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "About mobidiag",
            f"<h3>mobidiag {__version__}</h3>"
            "<p>Diagnose Android and iOS devices connected over USB.</p>"
            "<p>Free software under the GNU GPL, version 3 or later.</p>",
        )


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("mobidiag")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("mobidiag")
    window = MainWindow()
    window.show()
    window.refresh()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
