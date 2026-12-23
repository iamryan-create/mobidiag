"""Update or restore iPhones and iPads from Apple's firmware files (IPSW).

The restore itself is done by ``pymobiledevice3 restore update`` in a process of its own, so that
closing or crashing the window cannot interrupt it. This module picks the file, checks it, starts
that process and follows its log.
"""

from __future__ import annotations

import os
import plistlib
import re
import secrets
import shutil
import subprocess
import threading
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .appledb import Firmware
from .models import DeviceReport, PowerState
from .net import Cancelled, Progress, download
from .paths import data_dir
from .system import SYS_USB, WINDOWS, command, lasting_python, try_lock, usb_devices

#: Below this level the battery could run out during the restore.
MINIMUM_BATTERY = 30


class FirmwareError(RuntimeError):
    """The firmware operation cannot go on; the message is for the user."""


@dataclass
class IpswInfo:
    path: Path
    version: str
    build: str
    product_types: list[str]


@dataclass
class RecoveryDevice:
    """An Apple device in recovery or DFU mode, as the kernel lists it (no USB permission needed)."""

    mode: str  # "Recovery mode" or "DFU mode"
    ecid: int | None
    product_type: str | None
    name: str
    #: Its file below /dev, or None where there is no way to talk to it.
    node: Path | None

    @property
    def accessible(self) -> bool:
        return self.node is not None and os.access(self.node, os.R_OK | os.W_OK)


@dataclass
class Plan:
    """What stands in the way of a restore, and what the user should know first."""

    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def is_32_bit(product_type: str) -> bool:
    match = re.fullmatch(r"(iPhone|iPad|iPod)(\d+),(\d+)", product_type)
    return bool(match) and int(match[2]) < {"iPhone": 6, "iPad": 4, "iPod": 7}[match[1]]


def build_key(build: str) -> tuple[int, str, int, str]:
    """Sort key: 22A3354 comes before 22B83, and 22C152 before 23A5."""
    match = re.fullmatch(r"(\d+)([A-Z])(\d+)([a-z]?)", build)
    return (int(match[1]), match[2], int(match[3]), match[4]) if match else (0, "", 0, "")


def firmware_dir() -> Path:
    return data_dir() / "firmware"


def ipsw_path(firmware: Firmware) -> Path:
    name = firmware.url.rsplit("/", 1)[-1]
    if not re.fullmatch(r"[\w,.\-+()]+\.ipsw", name):
        raise FirmwareError("The firmware list holds an address this program does not trust.")
    return firmware_dir() / name


def download_firmware(
    firmware: Firmware, progress: Progress | None = None, stop: threading.Event | None = None
) -> Path:
    """Download from Apple, continuing where an earlier attempt stopped, and check the digest."""
    host = firmware.url.split("/")[2] if firmware.url.startswith(("https://", "http://")) else ""
    if not host.endswith((".apple.com", ".cdn-apple.com")):
        raise FirmwareError("This firmware is not served by Apple, so it was not downloaded.")
    target = ipsw_path(firmware)
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    missing = firmware.size - (part.stat().st_size if part.exists() else 0)
    free = shutil.disk_usage(target.parent).free
    if firmware.size and free < missing + 1_000_000_000:
        raise FirmwareError(
            f"The download needs {missing / 1e9:.1f} GB and {target.parent} has {free / 1e9:.1f} GB free."
        )
    return download(firmware.url.replace("http://", "https://", 1), target, firmware.checksum, progress, stop)


def read_ipsw(path: Path) -> IpswInfo:
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = plistlib.loads(archive.read("BuildManifest.plist"))
        return IpswInfo(
            path,
            str(manifest["ProductVersion"]),
            str(manifest["ProductBuildVersion"]),
            [str(product) for product in manifest["SupportedProductTypes"]],
        )
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise FirmwareError(f"{path.name} is not a complete iPhone or iPad firmware file.") from exc


#: A restore that loses the device half way leaves it unusable, and nobody has seen this one work there.
WINDOWS_HINT = (
    "On Windows, install it with Apple's own app: open Apple Devices or iTunes, hold Shift, click “Update” or "
    "“Restore” and choose the downloaded file."
)


def plan_restore(report: DeviceReport, ipsw: IpswInfo, signed: bool | None, erase: bool) -> Plan:
    """Check a restore before it starts.

    :param signed: whether Apple still signs the build; None when it could not be looked up.
    """
    plan = Plan()
    if WINDOWS:
        plan.problems.append(WINDOWS_HINT)
    product = report.product_type or ""
    if product not in ipsw.product_types:
        plan.problems.append(
            f"This firmware is for {', '.join(ipsw.product_types[:4])}, and the device is {product or 'unknown'}."
        )
    if is_32_bit(product):
        plan.problems.append("Devices with a 32-bit chip (iPhone 5c and earlier) cannot be restored from here.")
    if signed is False:
        plan.problems.append(f"Apple no longer signs version {ipsw.version}, so the device would refuse it.")
    if signed is None:
        plan.warnings.append("It could not be checked whether Apple still signs this version. If not, it will fail.")
    if not erase and report.build and build_key(ipsw.build) < build_key(report.build):
        plan.problems.append(
            f"Version {ipsw.version} is older than what is installed. Going back works only with “Erase everything”."
        )
    battery = report.battery
    if battery and battery.level_percent is not None and battery.level_percent < MINIMUM_BATTERY:
        plan.problems.append(
            f"The battery is at {battery.level_percent}%. Charge it to at least {MINIMUM_BATTERY}% first."
        )
    elif battery and battery.power is PowerState.ON_BATTERY:
        plan.warnings.append("The device is not charging. Use a port that charges it.")
    if erase:
        plan.warnings.append(
            "Everything on the device is deleted: back up what you want to keep. Turn off Find My first, or "
            "Activation Lock will ask for the password of the Apple Account it is signed in to."
        )
    else:
        plan.warnings.append("Make a backup first. A failed update can leave the device in need of a full erase.")
    return plan


# --- Devices in recovery mode ---------------------------------------------------------------------

_BOOT_MODES = {
    0x1280: "Recovery mode",
    0x1281: "Recovery mode",
    0x1282: "Recovery mode",
    0x1283: "Recovery mode",
    0x1227: "DFU mode",
}


def recovery_devices(root: Path = SYS_USB) -> list[RecoveryDevice]:
    if WINDOWS and root is SYS_USB:
        return [
            _boot_device(_BOOT_MODES[product], serial, None)
            for vendor, product, serial in usb_devices()
            if vendor == 0x05AC and product in _BOOT_MODES
        ]

    def read(folder: Path, name: str) -> str:
        try:
            return (folder / name).read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""

    found = []
    for folder in sorted(root.iterdir()) if root.is_dir() else []:
        if read(folder, "idVendor") != "05ac":
            continue
        mode = _BOOT_MODES.get(int(read(folder, "idProduct") or "0", 16))
        if mode is None:
            continue
        node = Path("/dev/bus/usb") / read(folder, "busnum").zfill(3) / read(folder, "devnum").zfill(3)
        found.append(_boot_device(mode, read(folder, "serial"), node))
    return found


def _boot_device(mode: str, serial: str, node: Path | None) -> RecoveryDevice:
    # Windows writes the spaces between the fields as underscores.
    fields = dict(re.findall(r"([A-Z]+):\[?([0-9A-Fa-f]+)", serial.replace("_", " ")))
    product, name = _boot_product(fields)
    return RecoveryDevice(mode, int(fields["ECID"], 16) if "ECID" in fields else None, product, name, node)


def _boot_product(fields: dict[str, str]) -> tuple[str | None, str]:
    from pymobiledevice3.irecv_devices import IRECV_DEVICES

    if "CPID" in fields and "BDID" in fields:
        chip, board = int(fields["CPID"], 16), int(fields["BDID"], 16)
        for device in IRECV_DEVICES:
            if (device.chip_id, device.board_id) == (chip, board):
                return device.product_type, device.display_name
    return None, "Apple device"


RECOVERY_HINT = (
    (
        "On Windows, use Apple Devices or iTunes for a device in recovery mode. To leave it, hold the side button and "
        "volume down (Home on older ones) until the Apple logo appears."
    )
    if WINDOWS
    else (
        f"This user may not talk to a device in recovery mode yet. Run “{command()} setup” once in a terminal, then "
        "reconnect the device."
    )
)


def exit_recovery(ecid: int | None) -> None:
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    from pymobiledevice3.irecv import IRecv

    try:
        device = IRecv(ecid=ecid, timeout=3)
        device.set_autoboot(True)
        device.reboot()
    except (PyMobileDevice3Exception, OSError) as exc:
        raise FirmwareError(f"The device did not accept the command. {RECOVERY_HINT}") from exc


# --- Running the restore --------------------------------------------------------------------------

#: Text found in the restore log, the step to show and how far along that is, in percent. Only a
#: rough guide: the time each step takes depends on the device.
STAGES = (
    ("connected device", "Preparing", 2),
    ("Requesting SHSH blobs", "Asking Apple to sign the firmware", 6),
    ("Sending iBSS", "Restarting into recovery mode", 10),
    ("Sending iBEC", "Restarting into recovery mode", 12),
    ("Sending RestoreRamDisk", "Loading the installer", 16),
    ("Sending RestoreKernelCache", "Loading the installer", 20),
    ("connecting to ASR", "Sending the system", 26),
    ("validating the filesystem", "Sending the system", 28),
    ("sending filesystem now", "Sending the system", 32),
    ("Sending KernelCache", "Installing", 72),
    ("About to send NORData", "Installing the boot firmware", 78),
    ("About to send BasebandData", "Installing the modem firmware", 86),
    ("About to send FDR Trust data", "Checking the parts", 90),
)
#: Up to here nothing has been sent to the device, so the restore can still be cancelled.
SAFE_TO_STOP = 2

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@dataclass
class RestoreJob:
    process: subprocess.Popen
    log: Path


def restore_command(path: Path, ecid: int, erase: bool) -> list[str]:
    program = [*lasting_python(), "-m", "pymobiledevice3"]
    options = ["restore", "update", "--ecid", hex(ecid), "--ipsw", str(path)]
    return [*program, *options, "--erase"] if erase else [*program, *options]


def start_restore(path: Path, ecid: int, erase: bool) -> RestoreJob:
    """Start the restore in its own session, with everything it prints going to a file."""
    if WINDOWS:
        raise FirmwareError(WINDOWS_HINT)
    folder = data_dir() / "restore-logs"
    temporary = data_dir() / "tmp"
    for needed in (folder, temporary):
        needed.mkdir(parents=True, exist_ok=True)
    log = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}.log"
    # The restore inherits this lock and holds it as long as it runs, even without a window.
    lock = (data_dir() / "restore.lock").open("w")
    if not try_lock(lock):
        lock.close()
        raise FirmwareError("Another installation is still running. Wait until it ends.")
    # /tmp is kept in memory on many distributions, and firmware parts are large.
    environment = {
        **os.environ,
        "TMPDIR": str(temporary),
        "PYTHONUNBUFFERED": "1",
        "NO_COLOR": "1",
        "COLUMNS": "200",
    }
    with lock, log.open("wb") as output:
        process = subprocess.Popen(
            restore_command(path, ecid, erase),
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            env=environment,
            start_new_session=True,
            pass_fds=(lock.fileno(),),
        )
    return RestoreJob(process, log)


def stage_of(line: str) -> tuple[str, int] | None:
    return next(((step, percent) for text, step, percent in STAGES if text in line), None)


def follow_restore(
    job: RestoreJob, emit: Callable[[str, int], None], line: Callable[[str], None], stop: threading.Event
) -> None:
    """Report steps and log lines until the restore ends.

    ``stop`` is honoured only while nothing has been sent to the device: stopping later would leave
    it without a working system.
    """
    reached = 0
    tail: list[str] = []
    with job.log.open(encoding="utf-8", errors="replace") as log:
        while True:
            running = job.process.poll() is None
            for text in log.read().splitlines():
                text = _ANSI.sub("", text).rstrip()
                if not text:
                    continue
                tail = [*tail[-30:], text]
                line(text)
                stage = stage_of(text)
                if stage and stage[1] > reached:
                    reached = stage[1]
                    emit(*stage)
            if not running:
                break
            if stop.is_set() and reached <= SAFE_TO_STOP:
                job.process.terminate()
                job.process.wait()
                raise Cancelled
            time.sleep(0.4)
    if job.process.returncode != 0:
        fallback = tail[-1] if tail else ""
        reason = next((text for text in reversed(tail) if re.search(r"rror|ailed|refus", text)), fallback)
        raise FirmwareError(f"The restore did not finish. {reason[:300]} The full log is in {job.log}.")


def saved_firmwares() -> list[tuple[Path, int]]:
    folder = firmware_dir()
    return [(path, path.stat().st_size) for path in sorted(folder.glob("*.ipsw"))] if folder.is_dir() else []
