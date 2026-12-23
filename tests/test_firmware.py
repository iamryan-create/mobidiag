import plistlib
import subprocess
import sys
import threading
import zipfile

import pytest

from mobidiag import firmware
from mobidiag.appledb import Firmware
from mobidiag.models import Battery, DeviceReport, PowerState
from mobidiag.net import Cancelled
from mobidiag.system import WINDOWS

linux_only = pytest.mark.skipif(WINDOWS, reason="needs Linux")

APPLE = "https://updates.cdn-apple.com/x/iPhone13,2,iPhone13,3_27.3.1_24C101_Restore.ipsw"


def report(**changes):
    values = {"product_type": "iPhone13,3", "build": "24B156", "battery": Battery(80, power=PowerState.CHARGING)}
    return DeviceReport("ios", "S", **{**values, **changes})


def ipsw(tmp_path, build="24C101", products=("iPhone13,2", "iPhone13,3")):
    path = tmp_path / "x.ipsw"
    manifest = {"ProductVersion": "27.3.1", "ProductBuildVersion": build, "SupportedProductTypes": list(products)}
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("BuildManifest.plist", plistlib.dumps(manifest))
    return firmware.read_ipsw(path)


def test_a_normal_update_has_no_problems(tmp_path, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", False)
    plan = firmware.plan_restore(report(), ipsw(tmp_path), signed=True, erase=False)
    assert plan.problems == []
    assert any("backup" in warning for warning in plan.warnings)


@pytest.mark.parametrize(
    ("changes", "file", "signed", "erase", "problem"),
    [
        ({"product_type": "iPhone14,2"}, {}, True, False, "This firmware is for"),
        ({}, {}, False, False, "no longer signs"),
        ({"build": "24D10"}, {}, True, False, "older than what is installed"),
        ({"battery": Battery(12)}, {}, True, False, "battery is at 12%"),
        ({"product_type": "iPhone3,1"}, {"products": ["iPhone3,1"]}, True, True, "32-bit"),
    ],
)
def test_problems(tmp_path, changes, file, signed, erase, problem):
    plan = firmware.plan_restore(report(**changes), ipsw(tmp_path, **file), signed, erase)
    assert any(problem in text for text in plan.problems)


def test_going_back_is_possible_with_an_erase(tmp_path, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", False)
    plan = firmware.plan_restore(report(build="24D10"), ipsw(tmp_path), signed=True, erase=True)
    assert plan.problems == []
    assert any("Everything on the device is deleted" in warning for warning in plan.warnings)


def test_a_broken_file(tmp_path):
    (tmp_path / "x.ipsw").write_bytes(b"PK")
    with pytest.raises(firmware.FirmwareError, match="not a complete"):
        firmware.read_ipsw(tmp_path / "x.ipsw")


def test_only_apple_is_downloaded_from(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    for url in ("https://example.com/a.ipsw", "https://apple.com.example.org/a.ipsw", "ftp://x.apple.com/a.ipsw"):
        with pytest.raises(firmware.FirmwareError, match="not served by Apple"):
            firmware.download_firmware(Firmware("1", "1A1", url, True))
    with pytest.raises(firmware.FirmwareError, match="GB free"):
        firmware.download_firmware(Firmware("1", "1A1", APPLE, True, size=10**16))


def test_the_command_erases_only_when_asked(tmp_path):
    assert "--erase" not in firmware.restore_command(tmp_path, 1, False)
    assert firmware.restore_command(tmp_path, 0xAB, True)[-1] == "--erase"
    assert "0xab" in firmware.restore_command(tmp_path, 0xAB, True)


def job(tmp_path, script):
    log = tmp_path / "log"
    with log.open("wb") as output:
        return firmware.RestoreJob(subprocess.Popen([sys.executable, "-uc", script], stdout=output), log)


def test_follow_reports_steps_and_the_reason_of_a_failure(tmp_path):
    steps = []
    script = (
        "print('connected device');print('sending filesystem now...');"
        "print('RestoreFailedError: status 14');raise SystemExit(1)"
    )
    with pytest.raises(firmware.FirmwareError, match="status 14"):
        firmware.follow_restore(
            job(tmp_path, script), lambda *step: steps.append(step), lambda line: None, threading.Event()
        )
    assert steps == [("Preparing", 2), ("Sending the system", 32)]


def test_cancelling_works_only_before_the_device_is_touched(tmp_path):
    stop = threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        firmware.follow_restore(
            job(tmp_path, "import time;time.sleep(30)"), lambda *_: None, lambda _: None, stop
        )
    seen = []
    script = "import time;print('Sending iBSS',flush=True);time.sleep(1.5);print('done')"
    process = job(tmp_path, script)
    late = threading.Event()
    firmware.follow_restore(process, lambda *step: late.set(), seen.append, late)
    assert seen == ["Sending iBSS", "done"]


def test_windows_leaves_restores_to_apple(tmp_path, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", True)
    serial = "CPID:8930_CPRV:20_CPFM:03_SCEP:01_BDID:00_ECID:00000123456789AB_IBFL:1B_SRNM:[X]"
    monkeypatch.setattr(firmware, "usb_devices", lambda: [(0x05AC, 0x1281, serial), (0x05AC, 0x12A8, "x")])
    plan = firmware.plan_restore(report(), ipsw(tmp_path), signed=True, erase=False)
    assert "Apple Devices or iTunes" in plan.problems[0]
    with pytest.raises(firmware.FirmwareError, match="Apple Devices"):
        firmware.start_restore(tmp_path / "a.ipsw", 1, False)
    (device,) = firmware.recovery_devices()
    assert (device.mode, device.product_type, device.ecid) == ("Recovery mode", "iPhone3,1", 0x123456789AB)
    assert not device.accessible


@linux_only
def test_recovery_devices_from_sysfs(tmp_path):
    values = {
        "1-2": {"idVendor": "05ac", "idProduct": "1281", "busnum": "1", "devnum": "7"},
        "1-3": {"idVendor": "05ac", "idProduct": "12a8", "busnum": "1", "devnum": "8"},
        "usb1": {"idVendor": "1d6b", "idProduct": "0002"},
    }
    values["1-2"]["serial"] = "CPID:8930 CPRV:20 CPFM:03 SCEP:01 BDID:00 ECID:00000123456789AB IBFL:1B SRNM:[X]"
    for folder, content in values.items():
        (tmp_path / folder).mkdir()
        for name, value in content.items():
            (tmp_path / folder / name).write_text(value + "\n")
    (device,) = firmware.recovery_devices(tmp_path)
    assert (device.mode, device.product_type, device.ecid) == ("Recovery mode", "iPhone3,1", 0x123456789AB)
    assert str(device.node) == "/dev/bus/usb/001/007"


@linux_only
def test_a_second_restore_waits_for_the_first(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(firmware, "restore_command", lambda *_: ["sleep", "30"])
    first = firmware.start_restore(tmp_path / "a.ipsw", 1, False)
    try:
        with pytest.raises(firmware.FirmwareError, match="still running"):
            firmware.start_restore(tmp_path / "a.ipsw", 2, False)
    finally:
        first.process.kill()
        first.process.wait()
    again = firmware.start_restore(tmp_path / "a.ipsw", 2, False)
    again.process.kill()
    again.process.wait()
