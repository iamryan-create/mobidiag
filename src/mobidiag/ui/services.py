"""What the interface asks of the devices. The demo replaces this class with invented answers."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import appledb, core, firmware, ringtones
from ..models import Battery, DeviceReport
from ..tools import apps, backup, live, logs, media, power


@dataclass
class Found:
    """Everything connected at one moment."""

    reports: list[DeviceReport] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    recovery: list[firmware.RecoveryDevice] = field(default_factory=list)


class Services:
    demo = False

    def collect(self) -> Found:
        reports, problems = core.collect()
        return Found(reports, problems, firmware.recovery_devices())

    # --- tools ---

    def power(self, report: DeviceReport, action: str) -> None:
        power.power(report.platform, report.address, action)

    def screenshot(self, report: DeviceReport) -> bytes:
        return media.screenshot(report.platform, report.address)

    def copy_photos(
        self, report: DeviceReport, folder: Path, progress: media.FileProgress, stop: threading.Event
    ) -> media.CopyResult:
        return media.copy_photos(report.platform, report.address, folder, progress, stop)

    def backup(
        self, report: DeviceReport, folder: Path, progress: Callable[[float], None], stop: threading.Event
    ) -> Path:
        return backup.backup_ios(report.address, folder, progress, stop)

    def apps(self, report: DeviceReport) -> list[apps.App]:
        return apps.list_apps(report.platform, report.address)

    def install_app(self, report: DeviceReport, path: Path, progress: Callable[[int, int], None]) -> None:
        apps.install(report.platform, report.address, path, progress)

    def uninstall_app(self, report: DeviceReport, identifier: str) -> None:
        apps.uninstall(report.platform, report.address, identifier)

    def stream_log(self, report: DeviceReport, emit: Callable[[str], None], stop: threading.Event) -> None:
        logs.stream_log(report.platform, report.address, emit, stop)

    def crash_summary(self, report: DeviceReport) -> logs.CrashSummary:
        return logs.crash_summary(report.platform, report.address)

    def save_crash_reports(self, report: DeviceReport, folder: Path) -> int:
        return logs.save_crash_reports(report.platform, report.address, folder)

    def watch_battery(self, report: DeviceReport, emit: Callable[[Battery], None], stop: threading.Event) -> None:
        live.watch_battery(report.platform, report.address, emit, stop)

    def watch_input(
        self,
        report: DeviceReport,
        ready: Callable[[bool, list[str]], None],
        emit: Callable[[str, object], None],
        stop: threading.Event,
    ) -> None:
        live.watch_input(report.address, ready, emit, stop)

    # --- ringtones ---

    def phone_tones(self, report: DeviceReport) -> list[ringtones.PhoneTone]:
        if report.platform == "android":
            return ringtones.list_android(report.address)
        return ringtones.list_ios(report.address)

    def install_tone(
        self, report: DeviceReport, path: Path, title: str, kind: str, seconds: float, default: bool, restart: bool
    ) -> str:
        if report.platform == "android":
            return ringtones.install_android(report.address, path, title, kind, default)
        return ringtones.install_ios(report.address, path, title, seconds, restart)

    def remove_tone(self, report: DeviceReport, key: str) -> None:
        if report.platform == "android":
            ringtones.remove_android(report.address, key)
        else:
            ringtones.remove_ios(report.address, key)

    # --- firmware ---

    def firmwares(self, product_type: str) -> tuple[list[appledb.Firmware], bool]:
        return appledb.firmwares(product_type)

    def jailbreaks(self, product_type: str, build: str) -> list[appledb.Jailbreak]:
        return appledb.jailbreaks(product_type, build)

    def download_firmware(
        self, wanted: appledb.Firmware, progress: Callable[[int, int], None], stop: threading.Event
    ) -> Path:
        return firmware.download_firmware(wanted, progress, stop)

    def restore(
        self,
        path: Path,
        ecid: int,
        erase: bool,
        step: Callable[[str, int], None],
        line: Callable[[str], None],
        stop: threading.Event,
    ) -> None:
        firmware.follow_restore(firmware.start_restore(path, ecid, erase), step, line, stop)

    def exit_recovery(self, ecid: int | None) -> None:
        firmware.exit_recovery(ecid)
