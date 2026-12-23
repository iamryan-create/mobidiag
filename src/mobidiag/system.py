"""What differs between Linux and Windows, and between one Linux distribution and another."""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import IO, Any

WINDOWS = sys.platform == "win32"

if WINDOWS:
    import msvcrt
    from ctypes import wintypes
else:
    import fcntl

SYS_USB = Path("/sys/bus/usb/devices")


# --- files ----------------------------------------------------------------------------------------


def try_lock(file: IO[Any]) -> bool:
    """Take a file for this process alone. It is given back when the file is closed."""
    if WINDOWS:
        # A byte far beyond the end: Windows does not let anybody read the bytes that are locked.
        position = file.tell()
        file.seek(1 << 40)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        finally:
            file.seek(position)
        return True
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


#: Characters and names that Windows does not accept.
_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = re.compile(r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])( *\..*)?", re.IGNORECASE)


def file_name(name: str, windows: bool = WINDOWS) -> str:
    """A name that came from a device, as this system can write it."""
    if not windows:
        return name
    name = _FORBIDDEN.sub("_", name)
    name = re.sub(r"[. ]+$", lambda match: "_" * len(match[0]), name)
    return f"_{name}" if _RESERVED.fullmatch(name) else name


# --- programs -------------------------------------------------------------------------------------


def quiet() -> dict[str, Any]:
    """Arguments for ``subprocess.Popen`` that keep Windows from opening a black window."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


def appimage() -> str:
    """The file this runs from, when it is mobidiag's AppImage and not another one that started it."""
    folder, file = os.environ.get("APPDIR", ""), os.environ.get("APPIMAGE", "")
    return file if folder and file and Path(sys.executable).is_relative_to(folder) else ""


def command() -> str:
    """How to start mobidiag in a terminal."""
    return shlex.quote(appimage() or "mobidiag")


def lasting_python() -> list[str]:
    """The interpreter for work that goes on without this process, whose files an AppImage takes away."""
    return [file, "--python"] if (file := appimage()) else [sys.executable]


def python() -> str:
    """The interpreter to run a module with. Windows has a second one that prints nothing."""
    program = Path(sys.executable)
    if WINDOWS and program.name.lower() == "pythonw.exe" and (other := program.with_name("python.exe")).exists():
        return str(other)
    return sys.executable


def find_libraries() -> None:
    """Where the system has no libusb of its own, use the one from the package ``libusb-package``."""
    try:
        import libusb_package
    except ImportError:
        return
    library = libusb_package.get_library_path()
    if not library:
        return
    folder = str(Path(library).parent)
    if WINDOWS:
        # pyusb and SDL look for it along PATH, and programs started from here inherit it.
        if folder not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = folder + os.pathsep + os.environ.get("PATH", "")
        return
    known = ctypes.util.find_library
    if known("usb-1.0") is None:
        ctypes.util.find_library = lambda name: str(library) if name in ("usb-1.0", "libusb-1.0") else known(name)


#: In the order they need each other. The last two come from one source and only work together.
SPARE = (
    "libgthread-2.0.so.0", "libxcb-util.so.1", "libxcb-shape.so.0", "libxcb-xkb.so.1", "libxcb-render-util.so.0",
    "libxcb-keysyms.so.1", "libxcb-icccm.so.4", "libxcb-image.so.0", "libxcb-cursor.so.0",
)  # fmt: skip
KEYBOARD = ("libxkbcommon.so.0", "libxkbcommon-x11.so.0")


def lend_libraries(folder: Path = Path(sys.prefix) / "lib" / "spare") -> list[str]:
    """Load what Qt needs from the AppImage, but only where the system lacks it.

    The system's own fit its other libraries: older ones beside them make programs crash. Call this
    before Qt is loaded.
    """
    if not folder.is_dir():
        return []
    lent = []
    for names in (*((name,) for name in SPARE), KEYBOARD):
        if not _loads(names[-1]):
            lent += [name for name in names if _loads(str(folder / name))]
    return lent


def _loads(library: str) -> bool:
    try:
        ctypes.CDLL(library, mode=ctypes.RTLD_GLOBAL)
    except OSError:
        return False
    return True


# --- what is connected ----------------------------------------------------------------------------


def _windows_ids() -> list[str]:
    """Names such as ``USB\\VID_057E&PID_201D\\XAW10012345678`` of what is on USB right now."""
    enumerator, present = 0x1, 0x100
    manager = ctypes.WinDLL("cfgmgr32")
    size = wintypes.ULONG()
    if manager.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), "USB", enumerator | present) or not size.value:
        return []
    buffer = ctypes.create_unicode_buffer(size.value)
    if manager.CM_Get_Device_ID_ListW("USB", buffer, size, enumerator | present):
        return []
    return [name for name in buffer[: size.value].split("\0") if name]


def parse_windows_id(name: str) -> tuple[int, int, str] | None:
    """Vendor, product and serial number. The parts of one device (``&MI_01``) are left out."""
    match = re.fullmatch(r"USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})\\(.+)", name, re.IGNORECASE)
    if match is None:
        return None
    # Without a serial number Windows makes up something with an ampersand.
    return int(match[1], 16), int(match[2], 16), "" if "&" in match[3] else match[3]


def usb_devices() -> list[tuple[int, int, str]]:
    """Vendor, product and serial number of what Windows sees on USB. Linux has more to say: see sysfs."""
    return [found for name in _windows_ids() if (found := parse_windows_id(name))] if WINDOWS else []


def usb_mark() -> frozenset[str]:
    """Something cheap that changes when a device is connected or removed."""
    try:
        return frozenset(_windows_ids() if WINDOWS else os.listdir(SYS_USB))
    except OSError:
        return frozenset()


def windows_disks() -> list[Path]:
    """Drives with a memory card's file system."""
    if not WINDOWS:
        return []
    kernel = ctypes.WinDLL("kernel32")
    kernel.SetErrorMode(1)  # an empty card reader is not worth a message box
    letters = kernel.GetLogicalDrives()
    found = []
    for number in range(26):
        root = f"{chr(65 + number)}:\\"
        if not letters >> number & 1 or kernel.GetDriveTypeW(root) not in (2, 3):  # removable, fixed
            continue
        system = ctypes.create_unicode_buffer(64)
        if kernel.GetVolumeInformationW(root, None, 0, None, None, None, system, 64) and "FAT" in system.value.upper():
            found.append(Path(root))
    return found


# --- distributions --------------------------------------------------------------------------------


def _os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    pairs = (line.partition("=") for line in lines if "=" in line and not line.startswith("#"))
    return {name.strip(): value.strip().strip("\"'") for name, _, value in pairs}


#: How each family installs packages. Every other distribution names the one it comes from in ID_LIKE.
INSTALL = {
    "arch": "sudo pacman -S --needed",
    "debian": "sudo apt install",
    "fedora": "sudo dnf install",
    "suse": "sudo zypper install",
}
#: The package with a program or a service, where it is not called the same.
PACKAGES = {
    "usbmuxd": {},
    "OpenGL": {
        "arch": "libglvnd mesa",
        "debian": "libgl1 libegl1",
        "fedora": "mesa-libGL mesa-libEGL",
        "suse": "Mesa-libGL1 Mesa-libEGL1",
    },
    "ssh": {"arch": "openssh", "debian": "openssh-client", "fedora": "openssh-clients", "suse": "openssh-clients"},
}


#: Red Hat's family has these only in Fedora's extra repository, and there not for version 9.
IN_EPEL = {"usbmuxd"}


def _epel(release: dict[str, str]) -> str:
    """The package that adds EPEL, or nothing where it does not apply."""
    name, major = release.get("ID", ""), release.get("VERSION_ID", "").split(".")[0]
    if name == "rhel":
        return f"https://dl.fedoraproject.org/pub/epel/epel-release-latest-{major}.noarch.rpm"
    if name == "ol":
        return f"oracle-epel-release-el{major}"
    return "epel-release" if name == "centos" or "rhel" in release.get("ID_LIKE", "").split() else ""


def family(release: dict[str, str] | None = None) -> str:
    """ "arch", "debian", "fedora", "suse", or nothing for the others."""
    release = _os_release() if release is None else release
    for name in [release.get("ID", ""), *release.get("ID_LIKE", "").split()]:
        name = {"ubuntu": "debian", "rhel": "fedora", "centos": "fedora"}.get(name, name)
        if name.startswith(("opensuse", "suse", "sles")):
            return "suse"
        if name in INSTALL:
            return name
    return ""


def install_command(program: str, release: dict[str, str] | None = None) -> str:
    """What to type to install something here, such as "sudo pacman -S --needed usbmuxd"."""
    release = _os_release() if release is None else release
    kind = family(release)
    package = PACKAGES[program].get(kind, program)
    if not kind:
        return f"the package {package}"
    if program in IN_EPEL and _epel(release) and release.get("VERSION_ID", "").split(".")[0] == "9":
        return f"no {program} package exists for version 9 of this distribution, which only matters for iPhones"
    first = f"{INSTALL[kind]} {epel} && " if program in IN_EPEL and (epel := _epel(release)) else ""
    return f"{first}{INSTALL[kind]} {package}"
