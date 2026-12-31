"""What the interface asks of the devices. The demo replaces this class with invented answers."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import __version__, appledb, core, firmware, keyboards, pictures, ringtones, share, updates, wallpapers
from ..gaming import cards, controllers, deck, network, sdl, switch
from ..gaming.models import Console
from ..models import DeviceReport
from ..system import WINDOWS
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

    def find_update(self) -> updates.Update | None:
        return updates.find_update(__version__)

    # --- tools ---

    def picture(self, report: DeviceReport, color: str) -> pictures.Picture | None:
        return pictures.picture_of(report, color)

    def fetch_console_pictures(self, stop, found) -> None:
        pictures.fetch_console_pictures(list(pictures.console_credits()), stop, found)

    def system_pictures(self, product_type: str, versions: list[str]) -> dict[str, Path]:
        return pictures.system_pictures(product_type, versions)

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

    # --- wallpapers ---

    def set_wallpaper(self, report: DeviceReport, cut: wallpapers.Cut, screen, title: str, place: str) -> str:
        return wallpapers.set_android(report.address, cut, screen, title, place)

    def earlier_wallpaper(self, report: DeviceReport) -> bool:
        return bool(wallpapers.kept(report.address))

    def restore_wallpaper(self, report: DeviceReport) -> str:
        return wallpapers.restore_android(report.address)

    def share_picture(self, picture: Path, title: str) -> share.Share:
        return share.Share(picture, title)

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

    # --- controllers ---

    def controllers(self) -> list[controllers.Pad]:
        return sdl.find() if WINDOWS else controllers.find()

    def unread_controllers(self, pads: list[controllers.Pad]) -> list[controllers.Unread]:
        return sdl.unread(pads) if WINDOWS else controllers.unread(pads)

    def watch_controller(
        self, pad: controllers.Pad, emit: Callable[[controllers.PadState], None], stop: threading.Event
    ) -> None:
        (sdl if WINDOWS else controllers).watch(pad, emit, stop)

    def rumble(self, pad: controllers.Pad, stop: threading.Event) -> None:
        (sdl if WINDOWS else controllers).rumble(pad, stop)

    def release_controllers(self) -> None:
        """Nobody looks at them any more."""
        if WINDOWS:
            sdl.release()

    def controller_test(self, phase: str) -> None:
        """Which part of the test of the sticks is under way: only the demo needs to know."""

    # --- keyboards ---

    def keyboards(self) -> list[keyboards.Keyboard]:
        return keyboards.find()

    # --- consoles ---

    def consoles_mark(self) -> object:
        """Something cheap that changes when a console or a card is connected or removed."""
        return [console.key for console in switch.find()], cards.mounted()

    def consoles_nearby(self, stop: threading.Event) -> list[Console]:
        """On USB, on memory cards, and this very device when it is a handheld."""
        found = switch.find() + cards.find()
        if deck.local():
            found.insert(0, deck.read(lambda: deck.run_local(stop), "local", "local"))
        return found

    def consoles_on_network(self, stop: threading.Event) -> list[Console]:
        return network.discover(stop)

    def read_handheld(self, address: str, user: str, password: str, stop: threading.Event) -> Console:
        return deck.read(lambda: deck.run_ssh(address, user, password, stop), f"ssh:{user}@{address}", "ssh")

    def copy_album(self, folder: Path, progress: media.FileProgress, stop: threading.Event) -> media.CopyResult:
        return switch.copy_album(folder, progress, stop)

    def copy_card(
        self, card: cards.Card, part: cards.Part, folder: Path, progress: media.FileProgress, stop: threading.Event
    ) -> tuple[Path, media.CopyResult]:
        return cards.copy_part(card, part, folder, progress, stop)
