import io
import json

import pytest
from conftest import COMPONENTS, DF, DUMPSYS_BATTERY, GETPROP, MEMINFO

from mobidiag import android, cli, core
from mobidiag.models import BackendUnavailable, Component, DeviceReport, State, Storage


@pytest.fixture
def fake_backends(monkeypatch):
    def install(*backends):
        monkeypatch.setattr(core, "_backends", lambda platform: list(backends))

    return install


def android_report():
    return android.build_report(
        "R5CW1234", android.parse_getprop(GETPROP), DUMPSYS_BATTERY, DF, MEMINFO, COMPONENTS
    )


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(argv, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def unavailable():
    raise BackendUnavailable("usbmuxd not reachable")


def test_report_text(fake_backends):
    fake_backends(("Android", lambda: [android_report()]), ("iOS", unavailable))
    code, out, err = run(["report"])
    assert code == cli.EXIT_PROBLEMS  # storage at 91%
    assert "samsung SM-S911B" in out
    assert "[WARN] Storage: 91% used" in out
    assert "Touchscreen          Controller: sec_touchscreen" in out
    assert "iOS: usbmuxd not reachable" in err


def test_report_json_and_file(fake_backends, tmp_path):
    fake_backends(("Android", lambda: [android_report()]))
    target = tmp_path / "r.json"
    code, out, _ = run(["report", "--json", "-o", str(target)])
    data = json.loads(out)
    assert data == json.loads(target.read_text(encoding="utf-8"))
    assert data[0]["battery"]["level_percent"] == 85
    assert data[0]["storage"]["used_percent"] == 90.8
    assert data[0]["overall"] == "warning"
    assert {"name": "Cameras", "details": {"Count": "4"}} in data[0]["components"]


def test_no_devices(fake_backends):
    fake_backends(("Android", lambda: []))
    code, out, err = run([])
    assert code == cli.EXIT_NO_DEVICES
    assert "No devices found" in err


def test_list_and_serial_filter(fake_backends):
    pending = DeviceReport(platform="android", serial="XYZ", state=State.UNAUTHORIZED, notes=["accept"])
    fake_backends(("Android", lambda: [android_report(), pending]))
    code, out, _ = run(["list"])
    assert code == cli.EXIT_OK
    assert "unauthorized" in out
    code, out, _ = run(["report", "--serial", "XYZ"])
    assert "samsung" not in out
    assert "Note        accept" in out


def test_identifiers_are_shown_only_on_request():
    report = DeviceReport("ios", "S", components=[Component("Identifiers", {"IMEI": "123"}, private=True)])
    assert "123" not in cli.format_report(report)
    assert "123" in cli.format_report(report, private=True)


def test_purgeable_space_and_usage():
    report = DeviceReport("ios", "S", storage=Storage(512 * 10**9, 180 * 10**9, 200 * 10**9, {"Photos": 90 * 10**9}))
    text = cli.format_report(report)
    assert "Purgeable   200.0 GB" in text
    assert "Used by     Photos 90.0 GB" in text
