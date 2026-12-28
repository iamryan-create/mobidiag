"""What happens on the screen and the buttons of a phone while you watch."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from . import ToolError, android_device
from .logs import stream_android_lines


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
#: Phones name these even when they have no such button: they are shown once somebody presses one.
_DOUBTFUL = ("KEY_CAMERA", "KEY_HOMEPAGE", "KEY_BACK", "KEY_APPSELECT")


def find_buttons(getevent: str) -> list[str]:
    """The buttons that the phone surely has."""
    return [
        name for key, name in BUTTONS.items() if key not in _DOUBTFUL and re.search(rf"\b{key}\b", getevent)
    ]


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
