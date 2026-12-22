"""Invented devices, to try the interface and take screenshots without a phone (``--demo``)."""

from __future__ import annotations

import datetime
import math
import random
import threading
import time
from pathlib import Path

from ..appledb import Firmware, Jailbreak
from ..health import evaluate
from ..ios_details import build_components, build_storage
from ..models import Battery, Component, DeviceReport, Memory, PowerState, ScreenGeometry, State, Storage
from ..net import Cancelled
from ..ringtones import ALARM, RINGTONE, PhoneTone
from ..tools.apps import App
from ..tools.logs import CrashSummary
from ..tools.media import CopyResult
from .demo_gaming import DemoGaming
from .services import Found, Services

GB = 10**9


def iphone() -> DeviceReport:
    values = {
        "ModelNumber": "MGMN3",
        "RegionInfo": "QL/A",
        "HardwareModel": "D53pAP",
        "CPUArchitecture": "arm64e",
        "ChipID": 0x8101,
        "FirmwareVersion": "iBoot-13822.42.2",
        "BasebandVersion": "6.10.02",
        "BasebandStatus": "BBInfoAvailable",
        "SIMStatus": "kCTSIMSupportSIMStatusReady",
        "ActivationState": "Activated",
        "PasswordProtected": True,
        "TimeZone": "Europe/Rome",
        "UniqueChipID": 0x1A2B3C4D5E6F,
        "InternationalMobileEquipmentIdentity": "350000000000006",
        "WiFiAddress": "02:00:00:00:00:01",
        "SerialNumber": "DEMO12PRO001",
    }
    domains = {
        "itunes": {"ScreenWidth": 1170, "ScreenHeight": 2532, "ScreenScaleFactor": 3.0},
        "find_my": {"IsAssociated": True},
        "chaperone": {"DeviceIsChaperoned": False},
        "backup": {"WillEncrypt": True},
        "international": {"Language": "it", "Locale": "it_IT"},
    }
    raw = {"Serial": "F8YDEMO0001", "DesignCapacity": 2815, "NominalChargeCapacity": 2562, "AppleRawMaxCapacity": 2646}
    report = DeviceReport(
        "ios",
        "DEMO12PRO001",
        manufacturer="Apple",
        model="iPhone 12 Pro",
        product_type="iPhone13,3",
        udid="demo-iphone",
        name="Demo iPhone",
        os_version="iOS 27.2.1",
        build="24B156",
        screen_px=(1170, 2532),
        battery=Battery(
            78,
            True,
            PowerState.CHARGING,
            31.4,
            4182,
            cycle_count=612,
            design_capacity_mah=2815,
            full_charge_capacity_mah=2646,
            nominal_capacity_mah=2562,
            current_ma=1640,
        ),
        storage=build_storage(
            {
                "TotalDataCapacity": 494 * GB,
                "AmountDataAvailable": 171 * GB,
                "TotalDataAvailable": 338 * GB,
                "MobileApplicationUsage": 96 * GB,
                "PhotoUsage": 142 * GB,
            }
        ),
        components=build_components("demo-iphone", values, raw, domains),
    )
    report.checks = evaluate(report)
    return report


def xiaomi() -> DeviceReport:
    # Two months old whatever the date, so that the pictures do not age.
    patch = (datetime.date.today().replace(day=1) - datetime.timedelta(days=40)).replace(day=1)
    report = DeviceReport(
        "android",
        "demo-android",
        manufacturer="Xiaomi",
        model="Xiaomi demo phone",
        model_number="2510EPC8BG",
        codename="flourite",
        os_version="Android 16 (SDK 36)",
        build="OS3.0.4.0",
        screen_px=(1220, 2712),
        screen=ScreenGeometry(1220, 2712, 446.4, 446.9, 140, [(572, 40, 648, 110)]),
        battery=Battery(
            46,
            False,
            PowerState.ON_BATTERY,
            29.8,
            3870,
            "good",
            design_capacity_mah=6500,
            full_charge_capacity_mah=6370,
            current_ma=-412,
            capacity_estimated=True,
        ),
        storage=Storage(
            256 * GB,
            61 * GB,
            usage={
                "Apps": 41 * GB,
                "App data": 38 * GB,
                "App cache": 6 * GB,
                "Photos": 47 * GB,
                "Videos": 29 * GB,
                "Audio": 4 * GB,
                "System": 21 * GB,
                "Other": 9 * GB,
            },
        ),
        memory=Memory(12 * GB, int(5.2 * GB)),
        components=[
            Component(
                "Display",
                {"Resolution": "1220x2712 px", "Refresh rate": "60 / 120 Hz", "HDR": "HDR10, HLG", "Diagonal": "6.66″"},
            ),
            Component("Touchscreen", {"Controller": "goodix_ts"}),
            Component("Cameras", {"Count": "3", "Back": "50.3 MP, 8.0 MP", "Front": "20.2 MP"}),
            Component("Fingerprint", {"Present": "yes"}),
            Component("NFC", {"Present": "yes"}),
            Component("Infrared", {"Present": "no"}),
            Component("Processor", {"Cores": "8", "Clusters": "1 × 3.20 GHz + 3 × 3.00 GHz + 4 × 1.80 GHz"}),
            Component(
                "Security",
                {
                    "Security patch": patch.isoformat(),
                    "Bootloader": "locked",
                    "Verified boot": "verified, original system",
                    "Storage encryption": "on",
                },
            ),
            Component("Temperatures", {"CPU": "38.2 °C", "Battery": "29.8 °C", "Surface": "31.0 °C"}),
            Component("Sensors", {"Accelerometer": "lsm6dsv (STMicro)", "Gyroscope": "lsm6dsv (STMicro)"}),
        ],
    )
    report.checks = evaluate(report)
    return report


def waiting() -> DeviceReport:
    return DeviceReport(
        "android",
        "0123456789ABCDEF",
        state=State.UNAUTHORIZED,
        notes=["Unlock the phone and accept the 'Allow USB debugging' prompt."],
    )


def _pause(seconds: float, stop: threading.Event) -> None:
    if stop.wait(seconds):
        raise Cancelled


class DemoServices(DemoGaming, Services):
    demo = True
    #: Tests set this to 0 to run without waiting.
    pace = 1.0

    def __init__(self) -> None:
        self.tones = [
            PhoneTone("AAAA.m4r", "Morning run", RINGTONE, 28),
            PhoneTone("BBBB.m4r", "Kitchen timer", ALARM, 11),
        ]

    def collect(self) -> Found:
        time.sleep(0.4 * self.pace)
        return Found([iphone(), xiaomi(), waiting()])

    def power(self, report, action) -> None:
        time.sleep(1.2 * self.pace)

    def screenshot(self, report) -> bytes:
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QColor, QImage

        image = QImage(390, 844, QImage.Format.Format_RGB32)
        image.fill(QColor("#2f6f73"))
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        return bytes(buffer.data())

    def copy_photos(self, report, folder: Path, progress, stop) -> CopyResult:
        for index in range(140):
            progress(index, 140, f"IMG_{4000 + index}.HEIC")
            _pause(0.05 * self.pace, stop)
        return CopyResult(copied=128, skipped=12, bytes=int(1.9 * GB))

    def backup(self, report, folder: Path, progress, stop) -> Path:
        for step in range(101):
            progress(step / 100)
            _pause(0.06 * self.pace, stop)
        return folder / report.address

    def apps(self, report) -> list[App]:
        names = ("Maps", "Camera notes", "Train times", "Recipes", "Podcasts", "Chess", "Weather", "Bank", "Scanner")
        made = [
            App(
                f"org.example.{name.lower().replace(' ', '')}", name, f"{3 + i}.{i}", (9 - i) * 310_000_000 + 12_000_000
            )
            for i, name in enumerate(names)
        ]
        return [*made, App("org.example.system.dialer", "Dialer", "16", 41_000_000, True)]

    def install_app(self, report, path, progress) -> None:
        for percent in range(0, 101, 5):
            progress(percent, 100)
            time.sleep(0.05 * self.pace)

    def uninstall_app(self, report, identifier) -> None:
        time.sleep(0.8 * self.pace)

    def stream_log(self, report, emit, stop) -> None:
        random_ = random.Random(7)
        sources = ("SpringBoard", "backboardd", "wifid", "locationd", "powerd", "mediaserverd")
        texts = ("Display brightness changed", "Scan finished, 6 networks", "Assertion released", "Low power mode off")
        while not stop.wait(0.2 * self.pace + 0.001):
            now = time.strftime("%b %d %H:%M:%S")
            source = random_.choice(sources)
            emit(f"{now} iPhone {source}[{random_.randint(40, 900)}] <Notice>: {random_.choice(texts)}")

    def crash_summary(self, report) -> CrashSummary:
        time.sleep(0.5 * self.pace)
        if report.platform == "android":
            return CrashSummary(9, [("App crash", 6), ("App not responding", 3)])
        return CrashSummary(
            23,
            [("Podcasts", 11), ("JetsamEvent", 9), ("panic-full", 3)],
            ["2026-12-18", "2026-12-11", "2026-12-02"],
            "panic(cpu 1): userspace watchdog timeout: no successful checkins from thermalmonitord",
            ["mic1"],
        )

    def save_crash_reports(self, report, folder) -> int:
        time.sleep(0.8 * self.pace)
        return 23

    def watch_battery(self, report, emit, stop) -> None:
        step = 0
        sign = 1 if report.battery.power is PowerState.CHARGING else -1
        while True:
            wave = math.sin(step / 6) * 260 + math.sin(step / 2.3) * 90
            emit(
                Battery(
                    report.battery.level_percent + sign * step // 90,
                    power=report.battery.power,
                    temperature_c=round(report.battery.temperature_c + math.sin(step / 20), 1),
                    voltage_mv=report.battery.voltage_mv + int(wave / 40),
                    current_ma=int(report.battery.current_ma + wave * (1 if sign > 0 else 0.5)),
                )
            )
            step += 1
            if stop.wait(0.35 * self.pace + 0.001):
                return

    def watch_input(self, report, ready, emit, stop) -> None:
        ready(True, ["Volume up", "Volume down", "Power"])
        step = 0
        while not stop.wait(0.02 * self.pace + 0.001):
            step += 1
            y = (step / 40) % 18
            x = (step % 40) / 40
            emit("touch", (x if int(y) % 2 == 0 else 1 - x, min(y / 18 + 0.02, 0.99), 1))
            if step % 120 == 60:
                emit("button", ("Volume up", True))
            if step % 120 == 90:
                emit("button", ("Volume up", False))

    def phone_tones(self, report) -> list[PhoneTone]:
        return list(self.tones)

    def install_tone(self, report, path, title, kind, seconds, default, restart) -> str:
        time.sleep(1.0 * self.pace)
        self.tones.append(PhoneTone(f"{title}.m4r", title, kind, seconds or None))
        return f"“{title}” is on the demo phone."

    def remove_tone(self, report, key) -> None:
        time.sleep(0.5 * self.pace)
        self.tones = [tone for tone in self.tones if tone.key != key]

    def firmwares(self, product_type):
        url = "https://updates.cdn-apple.com/demo/iPhone13,2,iPhone13,3_{}_{}_Restore.ipsw"
        rows = (
            ("27.3.1", "24C101", True, "2026-12-21"),
            ("27.3", "24C69", True, "2026-12-14"),
            ("27.2.1", "24B156", False, "2026-11-09"),
            ("27.2", "24B119", False, "2026-10-26"),
        )
        return [
            Firmware(version, build, url.format(version, build), signed, day, 11_636_040_544)
            for version, build, signed, day in rows
        ], True

    def jailbreaks(self, product_type, build) -> list[Jailbreak]:
        return []

    def download_firmware(self, wanted, progress, stop) -> Path:
        import plistlib
        import tempfile
        import zipfile

        for step in range(101):
            progress(int(wanted.size * step / 100), wanted.size)
            _pause(0.06 * self.pace, stop)
        path = Path(tempfile.mkdtemp(prefix="mobidiag-demo-")) / wanted.url.rsplit("/", 1)[-1]
        manifest = {
            "ProductVersion": wanted.version,
            "ProductBuildVersion": wanted.build,
            "SupportedProductTypes": ["iPhone13,2", "iPhone13,3"],
        }
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("BuildManifest.plist", plistlib.dumps(manifest))
        return path

    def restore(self, path, ecid, erase, step, line, stop) -> None:
        from ..firmware import STAGES

        for text, name, percent in STAGES:
            line(f"demo: {text}")
            step(name, percent)
            time.sleep(0.8 * self.pace)
            if stop.is_set() and percent <= 2:
                raise Cancelled

    def exit_recovery(self, ecid) -> None:
        time.sleep(0.5 * self.pace)
