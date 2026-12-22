import asyncio
import datetime
import threading

import pytest

from mobidiag.models import PowerState
from mobidiag.net import Cancelled
from mobidiag.tools import ToolError, apps, backup, live, logs, media


def test_android_apps():
    sizes = apps.parse_app_sizes(
        'Package Names: ["a.b","c.d"]\nApp Sizes: [100,5]\nApp Data Sizes: [20,1]\nCache Sizes: [0,0]\n'
    )
    assert sizes == {"a.b": 120, "c.d": 6}
    found = apps.parse_android_packages("package:c.d versionCode:3\n", "package:a.b versionCode:7\n", sizes)
    assert [(a.id, a.version, a.bytes, a.system) for a in found] == [("c.d", "3", 6, False), ("a.b", "7", 120, True)]


def test_ios_apps():
    found = apps.parse_ios_apps(
        {
            "com.x": {"CFBundleDisplayName": "X", "ApplicationType": "User", "StaticDiskUsage": 5, "DynamicDiskUsage": 7},
            "com.apple.y": {"CFBundleName": "Y", "ApplicationType": "System"},
        }
    )
    assert [(a.name, a.bytes, a.system) for a in found] == [("X", 12, False), ("Y", None, True)]


def test_install_errors_are_explained():
    assert "deletes its data" in apps.explain_install_error("Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: x]")
    assert "Failure [STRANGE]" in apps.explain_install_error("Performing\nFailure [STRANGE]")


def test_uninstall_refuses_odd_names():
    with pytest.raises(ToolError):
        apps.uninstall("android", "s", "a.b; reboot")


def test_file_list_skips_thumbnails():
    text = (
        "100 1700000000 /storage/emulated/0/DCIM/Camera/a b.jpg\n"
        "5 1700000001 /storage/emulated/0/DCIM/.thumbnails/1.jpg\n"
        "7 1700000005 /storage/emulated/0/Movies/v.mp4\n"
        "find: permission denied\n"
    )
    names = [file.path.rsplit("/", 1)[1] for file in media.parse_file_list(text)]
    assert names == ["v.mp4", "a b.jpg"]


def test_local_path_stays_inside_the_folder(tmp_path):
    assert media.local_path(tmp_path, "/DCIM/100APPLE/a.HEIC", "/") == tmp_path / "DCIM/100APPLE/a.HEIC"
    with pytest.raises(ToolError):
        media.local_path(tmp_path, "/DCIM/../../x", "/")


class FakeAfc:
    files = {"/DCIM/100APPLE/IMG_1.HEIC": b"a" * 3_000_000, "/DCIM/100APPLE/IMG_2.MOV": b"b" * 10}

    async def walk(self, root):
        yield root, ["100APPLE"], []
        yield "/DCIM/100APPLE", [], ["IMG_1.HEIC", "IMG_2.MOV", ".hidden"]

    async def stat(self, path):
        return {"st_size": len(self.files[path]), "st_mtime": datetime.datetime(2024, 5, 1)}

    async def fopen(self, path):
        self.position = 0
        return path

    async def fread(self, handle, size):
        data = self.files[handle][self.position : self.position + size]
        self.position += size
        return data

    async def fclose(self, handle):
        pass


def test_copy_photos_from_iphone(tmp_path):
    seen = []
    result = asyncio.run(media.copy_from_afc(FakeAfc(), tmp_path, lambda *p: seen.append(p), threading.Event()))
    assert (result.copied, result.bytes, result.failed) == (2, 3_000_010, 0)
    copied = tmp_path / "DCIM/100APPLE/IMG_1.HEIC"
    assert copied.read_bytes() == FakeAfc.files["/DCIM/100APPLE/IMG_1.HEIC"]
    assert datetime.datetime.fromtimestamp(copied.stat().st_mtime).year == 2024
    assert seen[-1] == (2, 2, "")
    again = asyncio.run(media.copy_from_afc(FakeAfc(), tmp_path, lambda *p: None, threading.Event()))
    assert (again.copied, again.skipped) == (0, 2)


def test_copy_photos_can_be_stopped(tmp_path):
    stop = threading.Event()
    with pytest.raises(Cancelled):
        asyncio.run(media.copy_from_afc(FakeAfc(), tmp_path, lambda *p: stop.set(), stop))
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == []


def test_png_from_an_old_terminal():
    png = b"\x89PNG\r\n\x1a\n" + b"data\n"
    assert media._undo_terminal(png.replace(b"\n", b"\r\n")) == png
    assert media._undo_terminal(png) == png


def test_ios_crash_reports():
    summary = logs.parse_ios_reports(
        [
            "/WhatsApp-2026-12-01-101010.ips",
            "/WhatsApp-2026-12-02-101010.000.ips",
            "/Panics/panic-full-2026-11-30-235959.000.ips",
            "/Retired",
        ]
    )
    assert summary.total == 3
    assert summary.by_name[0] == ("WhatsApp", 2)
    assert summary.panics == ["2026-11-30"]


def test_panic_names_the_missing_sensor():
    text = '{"build":"x"}\n{"panicString" : "panic(cpu 0): userspace watchdog timeout\\nMissing sensor(s): Mic1 TG0B\\n"}'
    first, sensors = logs.read_panic(text)
    assert first == "panic(cpu 0): userspace watchdog timeout"
    assert sensors == ["Mic1", "TG0B"]


def test_dropbox():
    text = (
        "2026-12-01 10:00:00 data_app_crash (text, 1200 bytes)\n"
        "2026-12-01 11:00:00 data_app_anr (compressed text, 9 bytes)\n"
        "2026-12-02 11:00:00 data_app_crash (text, 9 bytes)\n"
        "2026-12-02 11:00:00 storage_trim (text, 9 bytes)\n"
    )
    assert logs.parse_dropbox(text).by_name == [("App crash", 2), ("App not responding", 1)]


DUMP = "Current Battery Service state:\n  USB powered: {}\n  status: {}\n  level: 80\n  scale: 100\n  voltage: 4200\n  temperature: 301\n"


def test_live_current_takes_its_sign_from_the_state():
    charging = live.android_battery(DUMP.format("true", 2), "current_now=-1500000\n")
    assert (charging.power, charging.current_ma) == (PowerState.CHARGING, 1500)
    used = live.android_battery(DUMP.format("false", 3), "current_now=450\n")
    assert (used.power, used.current_ma) == (PowerState.ON_BATTERY, -450)


GETEVENT = """add device 1: /dev/input/event3
  name:     "touch"
  events:
    ABS (0003): ABS_MT_SLOT           : value 0, min 0, max 9, fuzz 0, flat 0, resolution 0
                ABS_MT_POSITION_X     : value 0, min 0, max 1000, fuzz 0, flat 0, resolution 0
                ABS_MT_POSITION_Y     : value 0, min 0, max 2000, fuzz 0, flat 0, resolution 0
add device 2: /dev/input/event0
  name:     "gpio-keys"
  events:
    KEY (0001): KEY_VOLUMEUP          KEY_POWER
"""


def test_touches_and_buttons():
    panel = live.find_touch_panel(GETEVENT)
    assert (panel.device, panel.width, panel.height) == ("/dev/input/event3", 1000, 2000)
    assert live.find_buttons(GETEVENT) == ["Volume up", "Power"]
    reader = live.InputReader(panel)
    lines = [
        "/dev/input/event3: EV_ABS       ABS_MT_TRACKING_ID   0000000a",
        "/dev/input/event3: EV_ABS       ABS_MT_POSITION_X    000001f4",
        "/dev/input/event3: EV_ABS       ABS_MT_POSITION_Y    000001f4",
        "/dev/input/event3: EV_SYN       SYN_REPORT           00000000",
        "/dev/input/event0: EV_KEY       KEY_VOLUMEUP         DOWN",
        "/dev/input/event3: EV_ABS       ABS_MT_TRACKING_ID   ffffffff",
        "/dev/input/event3: EV_SYN       SYN_REPORT           00000000",
    ]
    events = [event for event in map(reader.feed, lines) if event]
    assert events == [("touch", (0.5, 0.25, 1)), ("button", ("Volume up", True))]


# --- backup ---


class FakeBackup:
    """Stands in for the backup service of pymobiledevice3."""

    error: Exception | None = None

    def __init__(self, lockdown):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def backup(self, full, folder, report):
        import asyncio

        assert full is False
        report(0)
        if self.error is not None:
            raise self.error
        for percent in (40.0, 100.0, None):
            report(percent)
            await asyncio.sleep(0)
        if self.wait:
            await asyncio.sleep(30)

    wait = False


@pytest.fixture
def fake_backup(monkeypatch):
    import asyncio

    from pymobiledevice3.services import mobilebackup2

    monkeypatch.setattr(mobilebackup2, "Mobilebackup2Service", FakeBackup)
    monkeypatch.setattr(backup, "run_ios", lambda udid, act: asyncio.run(act(None)))
    return monkeypatch


def test_backup_reports_progress_and_its_place(fake_backup, tmp_path):
    seen = []
    assert backup.backup_ios("udid", tmp_path / "b", seen.append, threading.Event()) == tmp_path / "b" / "udid"
    assert seen == [0, 0.4, 1]


def test_backup_can_be_stopped(fake_backup, tmp_path):
    fake_backup.setattr(FakeBackup, "wait", True)
    stop = threading.Event()
    with pytest.raises(Cancelled):
        backup.backup_ios("udid", tmp_path, lambda done: stop.set(), stop)


def test_backup_without_room_says_so(fake_backup, tmp_path):
    from pymobiledevice3.exceptions import NotEnoughDiskSpaceError

    fake_backup.setattr(FakeBackup, "error", NotEnoughDiskSpaceError("long technical text"))
    with pytest.raises(ToolError, match="enough free space"):
        backup.backup_ios("udid", tmp_path, lambda done: None, threading.Event())


def test_only_a_finished_backup_has_a_date(tmp_path):
    import plistlib

    assert backup.last_backup(tmp_path, "udid") is None
    place = tmp_path / "udid"
    place.mkdir()
    date = datetime.datetime(2026, 12, 20, 10, 30)
    status = {"BackupState": "new", "SnapshotState": "finished", "Date": date}
    (place / "Status.plist").write_bytes(plistlib.dumps(status))
    (place / "Manifest.plist").touch()  # how an interrupted first backup is left
    assert backup.last_backup(tmp_path, "udid") is None
    (place / "Manifest.plist").write_bytes(b"x")
    (place / "Manifest.db").write_bytes(b"x")
    assert backup.last_backup(tmp_path, "udid") == date.replace(tzinfo=datetime.timezone.utc)
    (place / "Status.plist").write_bytes(b"broken")
    assert backup.last_backup(tmp_path, "udid") is None
