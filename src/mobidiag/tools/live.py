"""Readings that change while you watch: battery, touches, buttons."""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ..android import parse_dumpsys_battery
from ..android_details import parse_battery_sys
from ..ios import power_state
from ..models import Battery, PowerState
from . import ToolError, android_device, run_ios
from .logs import stream_android_lines

INTERVAL = 2.0


def android_battery(dump: str, sysfs: str) -> Battery:
    battery = parse_dumpsys_battery(dump)
    current = parse_battery_sys(sysfs).get("current_now")
    if current is not None:
        # Drivers disagree on the unit (µA or mA) and on the sign, so the sign comes from the state.
        milliamps = abs(current) // 1000 if abs(current) > 20_000 else abs(current)
        battery.current_ma = -milliamps if battery.power is PowerState.ON_BATTERY else milliamps
    return battery


def watch_battery(platform: str, address: str, emit: Callable[[Battery], None], stop: threading.Event) -> None:
    """Read the battery every INTERVAL seconds until ``stop`` is set."""
    if platform == "android":
        from adbutils.errors import AdbError

        device = android_device(address)
        while not stop.is_set():
            try:
                dump = device.shell("dumpsys battery", timeout=10)
                sysfs = device.shell(
                    "printf current_now=; cat /sys/class/power_supply/battery/current_now 2>/dev/null; echo",
                    timeout=10,
                )
            except AdbError as exc:
                raise ToolError(f"The phone stopped answering: {exc}") from exc
            emit(android_battery(dump, sysfs))
            stop.wait(INTERVAL)
        return

    import asyncio

    from pymobiledevice3.services.diagnostics import BatteryInfo, DiagnosticsService

    async def act(lockdown) -> None:
        async with DiagnosticsService(lockdown) as diagnostics:
            while not stop.is_set():
                raw = await diagnostics.get_battery()
                if raw is None:
                    raise ToolError("This iOS version does not report live battery data.")
                info = BatteryInfo.from_ioregistry(raw)
                emit(
                    Battery(
                        level_percent=info.level,
                        charging=info.is_charging,
                        power=power_state(info),
                        temperature_c=info.temperature,
                        voltage_mv=info.voltage,
                        current_ma=info.instant_amperage,
                    )
                )
                until = time.monotonic() + INTERVAL
                while not stop.is_set() and time.monotonic() < until:
                    await asyncio.sleep(0.1)

    run_ios(address, act)


@dataclass
class TouchPanel:
    """The input device that reports touches, and the range of its coordinates."""

    device: str
    width: int
    height: int


def find_touch_panel(getevent: str) -> TouchPanel | None:
    """Read ``getevent -pl``."""
    for block in getevent.split("add device")[1:]:
        path = re.match(r"\s*\d+:\s*(\S+)", block)
        x = re.search(r"ABS_MT_POSITION_X\s*:.*?max (\d+)", block)
        y = re.search(r"ABS_MT_POSITION_Y\s*:.*?max (\d+)", block)
        if path and x and y and int(x[1]) > 0 and int(y[1]) > 0:
            return TouchPanel(path[1], int(x[1]), int(y[1]))
    return None


#: Linux key names worth showing.
BUTTONS = {
    "KEY_VOLUMEUP": "Volume up",
    "KEY_VOLUMEDOWN": "Volume down",
    "KEY_POWER": "Power",
    "KEY_CAMERA": "Camera",
    "KEY_HOMEPAGE": "Home",
    "KEY_BACK": "Back",
    "KEY_APPSELECT": "Recents",
}


def find_buttons(getevent: str) -> list[str]:
    return [name for key, name in BUTTONS.items() if re.search(rf"\b{key}\b", getevent)]


@dataclass
class InputReader:
    """Turn ``getevent -l`` lines into touch positions (0..1) and button presses."""

    panel: TouchPanel | None
    x: float | None = None
    y: float | None = None
    #: Fingers on the glass, by slot.
    fingers: set[int] = field(default_factory=set)
    slot: int = 0

    _LINE = re.compile(r"(?:(/dev/input/\S+):\s+)?EV_(\w+)\s+(\S+)\s+(\S+)")

    def feed(self, line: str) -> tuple[str, object] | None:
        """("touch", (x, y, fingers)), ("button", (name, pressed)) or None."""
        match = self._LINE.search(line)
        if not match:
            return None
        device, kind, code, value = match.groups()
        if kind == "KEY" and code in BUTTONS and value in ("DOWN", "UP"):
            return "button", (BUTTONS[code], value == "DOWN")
        if self.panel is None or (device and device != self.panel.device):
            return None
        if kind == "ABS":
            try:
                number = int(value, 16)
            except ValueError:
                return None
            if code == "ABS_MT_SLOT":
                self.slot = number
            elif code == "ABS_MT_TRACKING_ID":
                if number == 0xFFFFFFFF:
                    self.fingers.discard(self.slot)
                else:
                    self.fingers.add(self.slot)
            elif code == "ABS_MT_POSITION_X":
                self.x = min(1.0, number / self.panel.width)
            elif code == "ABS_MT_POSITION_Y":
                self.y = min(1.0, number / self.panel.height)
        elif kind == "SYN" and code == "SYN_REPORT" and self.x is not None and self.y is not None and self.fingers:
            return "touch", (self.x, self.y, len(self.fingers))
        return None


def watch_input(
    serial: str,
    ready: Callable[[bool, list[str]], None],
    emit: Callable[[str, object], None],
    stop: threading.Event,
) -> None:
    """Follow touches and buttons of an Android phone.

    :param ready: called once with whether a touchscreen was found and the names of the buttons.
    """
    listing = android_device(serial).shell("getevent -pl", timeout=15)
    panel = find_touch_panel(listing)
    buttons = find_buttons(listing)
    if panel is None and not buttons:
        raise ToolError("This phone does not let the computer read its touchscreen and buttons.")
    ready(panel is not None, buttons)
    reader = InputReader(panel)

    def handle(line: str) -> None:
        event = reader.feed(line)
        if event is not None:
            emit(*event)

    stream_android_lines(serial, "getevent -l", handle, stop)
