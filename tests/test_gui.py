import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from conftest import COMPONENTS, DF, DUMPSYS_BATTERY, GETPROP, MEMINFO  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402

from mobidiag import REPOSITORY_URL, __version__, android, gui, theme  # noqa: E402
from mobidiag.models import DeviceReport, State  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def settings(tmp_path):
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def labels(widget):
    return [w.text() for w in widget.findChildren(QtWidgets.QLabel)]


def test_shows_devices_and_details(app, settings):
    window = gui.MainWindow(settings)
    report = android.build_report(
        "R5CW1234", android.parse_getprop(GETPROP), DUMPSYS_BATTERY, DF, MEMINFO, COMPONENTS
    )
    pending = DeviceReport(platform="ios", serial="abc", state=State.UNPAIRED, notes=["Tap Trust"])
    window.show_reports([report, pending], ["iOS: usbmuxd not reachable"])

    assert window.device_list.count() == 2
    assert window.export_action.isEnabled()
    assert "usbmuxd" in window.problems_label.text()
    shown = labels(window.detail.widget())
    assert "samsung SM-S911B" in shown
    bars = [b.text() for b in window.detail.widget().findChildren(QtWidgets.QProgressBar)]
    assert any("91% used" in t for t in bars)
    assert "Controller: sec_touchscreen" in shown

    window.device_list.setCurrentRow(1)
    shown = labels(window.detail.widget())
    assert "Not paired" in shown
    assert "Tap Trust" in shown


def test_empty_state(app, settings):
    window = gui.MainWindow(settings)
    window.show_reports([], [])
    assert "No devices found" in window.detail.widget().text()
    assert not window.export_action.isEnabled()


def test_version_and_github_link(app, settings):
    window = gui.MainWindow(settings)
    assert __version__ in window.version_label.text()
    assert REPOSITORY_URL in window.version_label.text()
    dialog = gui.SettingsDialog(window, "system")
    assert REPOSITORY_URL in dialog.github_link.text()


def test_theme_is_saved_and_applied(app, settings):
    window = gui.MainWindow(settings)
    assert window.theme == "system"
    dialog = gui.SettingsDialog(window, window.theme)
    dialog.theme_changed.connect(window.set_theme)
    dialog.theme_box.setCurrentIndex(dialog.theme_box.findData("dark"))
    assert settings.value("theme") == "dark"
    assert theme.is_dark()
    assert app.palette().window().color().name() == "#2b2b2b"
    window.set_theme("light")
    assert not theme.is_dark()
    assert gui.MainWindow(settings).theme == "light"


def test_device_figure(app):
    from mobidiag.devicefigure import DeviceFigure
    from mobidiag.models import Battery

    iphone = DeviceFigure(DeviceReport(platform="ios", serial="x", product_type="iPhone13,3", battery=Battery(level_percent=91)))
    assert iphone.shape is not None and not iphone.shape.approximate
    assert abs((iphone.height() - 2 * iphone.MARGIN) / (iphone.width() - 2 * iphone.MARGIN) - 146.7 / 71.5) < 0.03
    assert not iphone.grab().isNull()
    assert "to scale" in iphone.toolTip()

    unknown = DeviceFigure(DeviceReport(platform="android", serial="x"))
    assert unknown.shape is None and unknown.isHidden()
