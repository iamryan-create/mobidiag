"""Graphical interface (Qt / PySide6): ``mobidiag-gui``."""

from __future__ import annotations

import json
import signal
import sys
from datetime import datetime

from PySide6.QtCore import QSettings, QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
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

from . import REPOSITORY_URL, __version__, core
from .core import format_gb
from .devicefigure import DeviceFigure
from .models import DeviceReport, State, Status
from .theme import DEFAULT_THEME, THEMES, apply_theme, is_dark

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


#: Progress bar colours. Light theme: light shades under dark text. Dark theme: dark shades under light text.
METER_COLOR = {
    False: {
        None: "#5b9bd5",
        Status.OK: "#66bb6a",
        Status.WARNING: "#ffb74d",
        Status.CRITICAL: "#ef5350",
        Status.UNKNOWN: "#bdbdbd",
    },
    True: {
        None: "#2f6fb3",
        Status.OK: "#2e7d32",
        Status.WARNING: "#a85f00",
        Status.CRITICAL: "#c62828",
        Status.UNKNOWN: "#616161",
    },
}
METER_FRAME = {
    False: "border: 1px solid #9e9e9e; background: #fafafa; color: #202020;",
    True: "border: 1px solid #5a5a5a; background: #3a3a3a; color: #ffffff;",
}


def meter(percent: float, text: str, status: Status | None = None) -> QProgressBar:
    bar = QProgressBar()
    bar.setRange(0, 100)
    bar.setValue(round(percent))
    bar.setFormat(text)
    bar.setTextVisible(True)
    bar.setMinimumHeight(22)
    dark = is_dark()
    bar.setStyleSheet(
        f"QProgressBar {{ {METER_FRAME[dark]} border-radius: 4px; text-align: center; }}"
        f" QProgressBar::chunk {{ background-color: {METER_COLOR[dark][status]}; border-radius: 3px; }}"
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

        heading = QVBoxLayout()
        heading.setSpacing(8)
        title = QLabel(report.title)
        font = title.font()
        font.setPointSizeF(font.pointSizeF() * 1.6)
        font.setBold(True)
        title.setFont(font)
        title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        heading.addWidget(title)

        subtitle = " · ".join(
            p for p in (report.name, report.os_version, report.build and f"build {report.build}") if p
        )
        if subtitle:
            heading.addWidget(QLabel(subtitle))

        status = device_status(report)
        text = STATE_LABEL.get(report.state) or STATUS_LABEL[status]
        badge = QLabel(text)
        badge.setStyleSheet(
            f"background-color: {STATUS_COLOR[status]}; color: white; border-radius: 4px; padding: 4px 10px;"
        )
        row = QHBoxLayout()
        row.addWidget(badge)
        row.addStretch()
        heading.addLayout(row)
        heading.addStretch()

        header = QHBoxLayout()
        header.setSpacing(20)
        figure = DeviceFigure(report)
        if figure.shape is not None:
            header.addWidget(figure, 0, Qt.AlignmentFlag.AlignTop)
        header.addLayout(heading, 1)
        layout.addLayout(header)

        for note in report.notes:
            label = QLabel(note)
            label.setWordWrap(True)
            label.setStyleSheet("background-color: rgba(224, 138, 0, 0.15); border-radius: 4px; padding: 8px;")
            layout.addWidget(label)

        if report.battery is not None:
            layout.addWidget(self._battery_box(report))
        if report.storage is not None or report.memory is not None:
            layout.addWidget(self._space_box(report))
        if report.components:
            layout.addWidget(self._components_box(report))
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
        if battery.power is not None:
            form.addRow("Power", QLabel(battery.power.value))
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

    def _components_box(self, report: DeviceReport) -> QGroupBox:
        box = QGroupBox("Components")
        form = QFormLayout(box)
        for component in report.components:
            label = QLabel(" · ".join(f"{k}: {v}" for k, v in component.details.items()))
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(component.name, label)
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
            ("Model number", report.model_number),
            ("Codename", report.codename),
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


class SettingsDialog(QDialog):
    """Theme choice, and where the project lives."""

    theme_changed = Signal(str)

    def __init__(self, parent: QWidget | None, theme: str) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)

        appearance = QGroupBox("Appearance")
        form = QFormLayout(appearance)
        self.theme_box = QComboBox()
        for value, label in THEMES.items():
            self.theme_box.addItem(label, value)
        self.theme_box.setCurrentIndex(max(self.theme_box.findData(theme), 0))
        self.theme_box.currentIndexChanged.connect(
            lambda _: self.theme_changed.emit(self.theme_box.currentData())
        )
        form.addRow("Theme", self.theme_box)
        layout.addWidget(appearance)

        project = QGroupBox("Project")
        form = QFormLayout(project)
        form.addRow("Version", QLabel(__version__))
        self.github_link = QLabel(f'<a href="{REPOSITORY_URL}">{REPOSITORY_URL.removeprefix("https://")}</a>')
        self.github_link.setOpenExternalLinks(True)
        form.addRow("GitHub", self.github_link)
        issues = QLabel(f'<a href="{REPOSITORY_URL}/issues">Report a problem</a>')
        issues.setOpenExternalLinks(True)
        form.addRow("", issues)
        layout.addWidget(project)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings = settings or QSettings("mobidiag", "mobidiag")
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

        settings_icon = QIcon.fromTheme(
            "preferences-system", style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView)
        )
        self.settings_action = QAction(settings_icon, "Settings", self)
        self.settings_action.setShortcut(QKeySequence.StandardKey.Preferences)
        self.settings_action.triggered.connect(self.open_settings)
        toolbar.addAction(self.settings_action)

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

        self.version_label = QLabel()
        self.version_label.setOpenExternalLinks(True)
        self.version_label.setToolTip("Open the project on GitHub")
        self.statusBar().addPermanentWidget(self.version_label)
        self._update_version_label()

        QApplication.styleHints().colorSchemeChanged.connect(self._system_scheme_changed)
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

    # --- settings ----------------------------------------------------------

    @property
    def theme(self) -> str:
        value = self.settings.value("theme", DEFAULT_THEME)
        return value if value in THEMES else DEFAULT_THEME

    def set_theme(self, name: str) -> None:
        self.settings.setValue("theme", name)
        apply_theme(QApplication.instance(), name)
        self._update_version_label()
        self.show_device(self.device_list.currentRow())  # rebuild meters in the new colours

    def _update_version_label(self) -> None:
        # Rich text keeps the colours it was built with, so rebuild it for the current palette.
        color = QApplication.palette().placeholderText().color().name()
        self.version_label.setText(
            f'<a href="{REPOSITORY_URL}" style="color: {color}; text-decoration: none;">mobidiag {__version__}</a>'
        )

    def _system_scheme_changed(self) -> None:
        if self.theme == "system":
            self.set_theme("system")

    def open_settings(self) -> None:
        dialog = SettingsDialog(self, self.theme)
        dialog.theme_changed.connect(self.set_theme)
        dialog.exec()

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
            "<p>Free software under the GNU GPL, version 3 or later.</p>"
            f'<p><a href="{REPOSITORY_URL}">{REPOSITORY_URL}</a></p>',
        )


def main() -> int:
    # Qt's event loop keeps Python from seeing Ctrl+C: let the default handler end the program.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QApplication(sys.argv)
    app.setApplicationName("mobidiag")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("mobidiag")
    settings = QSettings("mobidiag", "mobidiag")
    apply_theme(app, str(settings.value("theme", DEFAULT_THEME)))
    window = MainWindow(settings)
    window.show()
    window.refresh()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
