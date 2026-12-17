import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from conftest import DF, DUMPSYS_BATTERY, GETPROP, MEMINFO  # noqa: E402

from mobidiag import android, gui  # noqa: E402
from mobidiag.models import DeviceReport, State  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def labels(widget):
    return [w.text() for w in widget.findChildren(QtWidgets.QLabel)]


def test_shows_devices_and_details(app):
    window = gui.MainWindow()
    report = android.build_report("R5CW1234", android.parse_getprop(GETPROP), DUMPSYS_BATTERY, DF, MEMINFO)
    pending = DeviceReport(platform="ios", serial="abc", state=State.UNPAIRED, notes=["Tap Trust"])
    window.show_reports([report, pending], ["iOS: usbmuxd not reachable"])

    assert window.device_list.count() == 2
    assert window.export_action.isEnabled()
    assert "usbmuxd" in window.problems_label.text()
    shown = labels(window.detail.widget())
    assert "samsung SM-S911B" in shown
    bars = [b.text() for b in window.detail.widget().findChildren(QtWidgets.QProgressBar)]
    assert any("91% used" in t for t in bars)

    window.device_list.setCurrentRow(1)
    shown = labels(window.detail.widget())
    assert "Not paired" in shown
    assert "Tap Trust" in shown


def test_empty_state(app):
    window = gui.MainWindow()
    window.show_reports([], [])
    assert "No devices found" in window.detail.widget().text()
    assert not window.export_action.isEnabled()
