"""Find keyboards, and judge their keys while somebody presses them.

Only the window that is open and in front is told about the keys, by the system itself. Nothing here reads
the keyboard behind its back, which Linux does not allow either, and no order of keys is kept.
"""

from __future__ import annotations

import ctypes
import re
from dataclasses import dataclass, field
from pathlib import Path

from .gaming import controllers as sysfs
from .system import WINDOWS

DMI = Path("/sys/class/dmi/id")

#: A key that comes back this soon after it was let go did so by itself: no finger is that fast.
BOUNCE = 30

#: Letters, digits, Enter and Space. A mouse with a few keys and a power button lack some of them.
_LETTERS = {*range(2, 12), *range(16, 26), *range(30, 39), *range(44, 51), 28, 57}
_PORTABLE = {"8", "9", "10", "11", "14", "30", "31", "32"}
_GUID = r"\{[0-9a-f-]+\}"


@dataclass(frozen=True)
class Keyboard:
    """A connected keyboard."""

    key: str
    name: str
    link: str
    maker: str = ""
    vendor: int = 0
    product: int = 0
    #: How often in a second it can say what is pressed.
    rate: int = 0
    battery: str = ""
    charging: bool = False


@dataclass
class KeyTest:
    """Which keys have answered so far, and how. Times are in milliseconds."""

    pressed: set[int] = field(default_factory=set)
    tried: set[int] = field(default_factory=set)
    #: How often each key came down twice for one press.
    bounced: dict[int, int] = field(default_factory=dict)
    #: The most keys that were down at once.
    most: int = 0
    _released: dict[int, int] = field(default_factory=dict, repr=False)

    def press(self, code: int, time: int) -> None:
        if code in self.pressed:
            return
        since = time - self._released.get(code, -(1 << 40))
        if 0 <= since < BOUNCE:
            self.bounced[code] = self.bounced.get(code, 0) + 1
        self.pressed.add(code)
        self.tried.add(code)
        self.most = max(self.most, len(self.pressed))

    def release(self, code: int, time: int) -> None:
        # Of some keys, such as Print Screen, only this arrives.
        self.tried.add(code)
        self.pressed.discard(code)
        # Only what was let go just now is needed. Longer times would tell the order of the keys.
        self._released = {old: then for old, then in self._released.items() if 0 <= time - then < BOUNCE}
        self._released[code] = time

    def let_go(self) -> None:
        """The window is no longer in front: what is let go from now on will not be told."""
        self.pressed.clear()
        self._released.clear()


def find() -> list[Keyboard]:
    return _windows() if WINDOWS else linux()


# --- Linux ---


def _above(folder: Path, file: str) -> Path | None:
    """The nearest folder up from ``folder`` that has ``file``."""
    return next((up for up in (folder, *folder.parents) if (up / file).is_file()), None)


def _is_mouse(device: Path) -> bool:
    """Mice for games bring a keyboard along for their extra buttons, but as a mouse they come first."""
    for interface in sorted(device.glob("*:*")):
        if sysfs._read(interface / "bInterfaceClass") == "03":
            return sysfs._read(interface / "bInterfaceProtocol") == "02"
    return False


def _rate(interface: Path) -> int:
    for endpoint in sorted(interface.glob("ep_8*")):
        if match := re.fullmatch(r"(\d+)(us|ms)", sysfs._read(endpoint / "interval")):
            pause = int(match[1]) * (1000 if match[2] == "ms" else 1)
            return 1_000_000 // pause if pause else 0
    return 0


def _battery(hardware: Path) -> tuple[str, bool]:
    for supply in sorted((hardware / "power_supply").glob("*")):
        level = sysfs._read(supply / "capacity")
        word = sysfs._read(supply / "capacity_level")
        text = f"{level}%" if level.isdigit() else word.lower() if word not in ("Unknown", "") else ""
        return text, sysfs._read(supply / "status") == "Charging"
    return "", False


def linux(root: Path = sysfs.SYS_INPUT, dmi: Path = DMI) -> list[Keyboard]:
    found: dict[str, Keyboard] = {}
    for event in sorted(root.glob("event*"), key=sysfs._number):
        folder = event / "device"
        if not sysfs._capabilities(folder, "key") >= _LETTERS:
            continue
        place = folder.resolve()
        # Programs that remap keys make a keyboard of their own. Bluetooth has its place elsewhere under "virtual".
        if "/virtual/input/" in place.as_posix():
            continue
        vendor, product = sysfs._hex(folder / "id" / "vendor"), sysfs._hex(folder / "id" / "product")
        if (vendor, product) in sysfs.MODELS:
            continue  # a controller that types until a game wakes it
        bus = sysfs._read(folder / "id" / "bustype").lstrip("0")
        name = " ".join(sysfs._read(folder / "name").split())
        hardware = (folder / "device").resolve()
        key, maker, rate = f"{vendor:04x}:{product:04x}:{sysfs._read(folder / 'uniq')}", "", 0
        if bus == "3" and (device := _above(hardware, "idVendor")):
            if _is_mouse(device):
                continue
            key = device.name
            maker = sysfs._read(device / "manufacturer")
            interface = _above(hardware, "bInterfaceNumber")
            rate = _rate(interface) if interface else 0
        if key in found:
            continue
        portable = sysfs._read(dmi / "chassis_type") in _PORTABLE
        link = {"5": "Bluetooth", "3": "USB"}.get(bus, "Built in" if portable else "PS/2")
        if bus == "11":
            name = "Built-in keyboard" if portable else "PS/2 keyboard"
        elif bus == "3" and re.search(r"receiver|dongle|2\.4g", name, re.IGNORECASE):
            link = "Wireless receiver"
        battery, charging = _battery(hardware)
        found[key] = Keyboard(key, _short(name, maker), link, maker, vendor, product, rate, battery, charging)
    return list(found.values())


def _short(name: str, maker: str) -> str:
    """The kernel puts the maker in front, also when the name has it already."""
    if maker and name.lower().startswith(f"{maker} {maker}".lower()):
        name = name[len(maker) + 1 :]
    return name or "Keyboard"


# --- Windows ---


def parse_windows(path: str) -> tuple[int, int, int, str] | None:
    r"""Vendor, product, part of the device and connection, of a name such as
    ``\\?\HID#VID_046D&PID_C31C&MI_00#7&2a…``. Nothing for a keyboard that only exists in software."""
    path = path.lower()
    if match := re.match(r"\\\\\?\\hid#vid_([0-9a-f]{4})&pid_([0-9a-f]{4})(?:&mi_([0-9a-f]{2}))?", path):
        return int(match[1], 16), int(match[2], 16), int(match[3] or "0", 16), "USB"
    # The digits before the maker say who gave out its number.
    if match := re.match(rf"\\\\\?\\hid#{_GUID}(?:_dev)?_vid&\w*?([0-9a-f]{{4}})_pid&([0-9a-f]{{4}})", path):
        return int(match[1], 16), int(match[2], 16), 0, "Bluetooth"
    if path.startswith("\\\\?\\acpi#"):
        return 0, 0, 0, "Built in"
    return None


def choose_windows(keyboards: list[str], mice: list[str], name_of=lambda path: "") -> list[Keyboard]:
    first_mouse: dict[tuple[int, int], int] = {}
    for path in mice:
        if parsed := parse_windows(path):
            vendor, product, part, _ = parsed
            first_mouse[vendor, product] = min(part, first_mouse.get((vendor, product), 99))
    found: dict[str, Keyboard] = {}
    for path in sorted(keyboards, key=str.lower):
        parsed = parse_windows(path)
        if parsed is None:
            continue
        vendor, product, part, link = parsed
        if (vendor, product) in sysfs.MODELS or first_mouse.get((vendor, product), 99) < part:
            continue
        key = f"{vendor:04x}:{product:04x}:{link}"
        if key not in found:
            name = " ".join(name_of(path).split())
            if link == "USB" and re.search(r"receiver|dongle|2\.4g", name, re.IGNORECASE):
                link = "Wireless receiver"
            usual = {"Built in": "Built-in keyboard", "Bluetooth": "Bluetooth keyboard"}.get(link, "USB keyboard")
            found[key] = Keyboard(key, name or usual, link, "", vendor, product)
    return list(found.values())


def _windows() -> list[Keyboard]:
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("device", wintypes.HANDLE), ("kind", wintypes.DWORD)]

    user, kernel, hid = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.WinDLL("hid")
    user.GetRawInputDeviceInfoW.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p]
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                   wintypes.DWORD, wintypes.HANDLE]  # fmt: skip
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    hid.HidD_GetProductString.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.ULONG]
    hid.HidD_GetProductString.restype = wintypes.BOOLEAN

    count = wintypes.UINT()
    user.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(Entry))
    entries = (Entry * (count.value + 4))()  # a few more, should one be connected right now
    count.value = len(entries)
    got = ctypes.c_int(user.GetRawInputDeviceList(entries, ctypes.byref(count), ctypes.sizeof(Entry))).value
    paths: dict[int, list[str]] = {0: [], 1: [], 2: []}
    for entry in entries[: max(got, 0)]:
        size = wintypes.UINT()
        device_name = 0x20000007
        user.GetRawInputDeviceInfoW(entry.device, device_name, None, ctypes.byref(size))
        text = ctypes.create_unicode_buffer(size.value + 1)
        if ctypes.c_int(user.GetRawInputDeviceInfoW(entry.device, device_name, text, ctypes.byref(size))).value > 0:
            paths.setdefault(entry.kind, []).append(text.value)

    def product_name(path: str) -> str:
        """Asked without the right to read the keys, which Windows would not give."""
        shared, existing = 0x3, 3
        handle = kernel.CreateFileW(path, 0, shared, None, existing, 0, None)
        if handle in (None, wintypes.HANDLE(-1).value):
            return ""
        text = ctypes.create_unicode_buffer(127)
        try:
            return text.value if hid.HidD_GetProductString(handle, text, ctypes.sizeof(text)) else ""
        finally:
            kernel.CloseHandle(handle)

    mouse, keyboard = 0, 1
    return choose_windows(paths[keyboard], paths[mouse], product_name)
