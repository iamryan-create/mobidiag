"""Invented controllers and consoles for ``--demo``."""

from __future__ import annotations

import math
import threading
import time
from pathlib import Path

from ..gaming import cards, deck
from ..gaming import evdev as ev
from ..gaming.controllers import MICROSOFT, MODELS, NINTENDO_ID, SONY, VALVE, Pad, PadState, Unread
from ..gaming.models import Console
from ..keyboards import Keyboard
from ..net import Cancelled
from ..tools import ToolError
from ..tools.media import CopyResult

_KEYS = {ev.BTN_SOUTH, ev.BTN_EAST, ev.BTN_NORTH, ev.BTN_WEST, *range(ev.BTN_TL, ev.BTN_THUMBR + 1)}
_AXES = {*range(6), ev.ABS_HAT0X, ev.ABS_HAT0Y}

STEAM_DECK = """vendor\tValve
product\tGalileo
bios\tF7G0110
host\tsteamdeck
kernel\t6.11.11-valve19
system\tSteamOS
version\t3.7.13
battery.status\tDischarging
battery.capacity\t63
battery.cycle_count\t211
battery.voltage_now\t7700000
battery.current_now\t1180000
battery.charge_full\t5980000
battery.charge_full_design\t6470000
temp.nvme.Composite\t44850
temp.amdgpu.edge\t58000
temp.steamdeck_hwmon.Battery Temp\t31000
fan.steamdeck_hwmon\t2470
disk.nvme0n1.sectors\t1000215216
disk.nvme0n1.model\tDemo 512GB
mount./home\t480000000000 39000000000 /dev/nvme0n1p8
memory\tMemTotal: 14900000 kB
smart\t{"data":1} {"data":1893} {"data":[]} {"data":318}
wear\t{"data":[{"percent_used":{"data":4},"media_errors":{"data":0},"total_data_written":{"data":21400000000000}}]}
end\tok
"""


def _pause(seconds: float, stop: threading.Event) -> None:
    if stop.wait(seconds):
        raise Cancelled


class DemoGaming:
    pace = 1.0
    _phase = ""

    def controllers(self) -> list[Pad]:
        return [
            Pad("demo1", SONY, 0x0CE6, MODELS[SONY, 0x0CE6], "02:00:00:00:00:11", "playstation", True, set(_KEYS),
                set(_AXES), True, 74, "Normal", False, "0x0110002a", "demo1m"),
            Pad("demo2", MICROSOFT, 0x0B12, MODELS[MICROSOFT, 0x0B12], "02:00:00:00:00:12", "xpad", False,
                _KEYS | {ev.KEY_RECORD}, set(_AXES), True),
            Pad("demo3", NINTENDO_ID, 0x2006, MODELS[NINTENDO_ID, 0x2006], "02:00:00:00:00:13", "nintendo", True,
                {ev.BTN_TL, ev.BTN_TL2, ev.BTN_TR, ev.BTN_TR2, ev.BTN_SELECT, ev.BTN_THUMBL, ev.BTN_Z,
                 *range(ev.BTN_DPAD_UP, ev.BTN_DPAD_RIGHT + 1)}, {ev.ABS_X, ev.ABS_Y}, True, None, "High"),
            Pad("demo4", VALVE, 0x1304, MODELS[VALVE, 0x1304], "02:00:00:00:00:14", "hid-steam", False,
                {*_KEYS, ev.BTN_THUMB, ev.BTN_THUMB2, ev.BTN_BASE, *range(ev.BTN_DPAD_UP, ev.BTN_GRIPR2 + 1)},
                {ev.ABS_X, ev.ABS_Y, ev.ABS_RX, ev.ABS_RY, *range(ev.ABS_HAT0X, ev.ABS_HAT2Y + 1)}, True, 88, "",
                False, "", "demo4m"),
        ]  # fmt: skip

    def unread_controllers(self, pads: list[Pad]) -> list[Unread]:
        return []

    def release_controllers(self) -> None:
        pass

    def controller_test(self, phase: str) -> None:
        self._phase = phase

    def watch_controller(self, pad: Pad, emit, stop: threading.Event) -> None:
        """The left stick rests a little to one side; every button is pressed in turn."""
        started = time.monotonic()
        names = pad.buttons
        while not stop.wait(1 / 60 if self.pace else 0.001):
            now = (time.monotonic() - started) / (self.pace or 0.05)
            sticks = {}
            for index, name in enumerate(pad.stick_axes):
                drift = (-0.082, 0.021) if name == "left" and not pad.sensor else (0.008, -0.004)
                x, y = (d + 0.004 * math.sin(now * (31 + 7 * i)) for i, d in enumerate(drift))
                if self._phase == "range":
                    angle = now * (2.6 if index == 0 else -2.2)
                    edge = 1.0 if name == "left" else 1.0 - 0.13 * max(0.0, math.cos(angle - 0.9)) ** 6
                    x, y = edge * math.cos(angle), edge * math.sin(angle)
                sticks[name] = (x, y)
            pull = max(0.0, math.sin(now * 1.3))
            triggers = {"l2": pull, "r2": max(0.0, math.sin(now * 1.3 + math.pi)) * 0.97} if pad.trigger_axes else {}
            step = now / 0.45
            held = names[int(step) % len(names)] if step % 1 < 0.6 and not self._phase else ""
            state = PadState(sticks, triggers, frozenset({held} - {"", *triggers}))
            for index, name in enumerate(pad.trackpad_axes):  # a finger that goes over it line by line
                line = now * 0.5 + index * 0.35
                across = 1 - abs(line % 2 - 1) * 2
                state.trackpads[name] = (0.95 * across, -0.95 + 1.9 * (line / 8 % 1))
            if pad.motion:
                state.rotation = (0.4 * math.sin(now * 5), 0.3 * math.cos(now * 4), 0.1)
                state.acceleration = (0.01, 0.99, 0.06)
            emit(state)

    def rumble(self, pad: Pad, stop: threading.Event) -> None:
        _pause(1.6 * self.pace, stop)

    # --- keyboards ---

    def keyboards(self) -> list[Keyboard]:
        return [
            Keyboard("demo1", "Northwind K87", "USB", "Northwind", 0x1209, 0x0087, 1000),
            Keyboard("demo2", "Travel Keyboard", "Bluetooth", "", 0x1209, 0x0088, 0, "81%"),
        ]

    # --- consoles ---

    def consoles_mark(self) -> object:
        return None

    def consoles_nearby(self, stop: threading.Event) -> list[Console]:
        _pause(0.5 * self.pace, stop)
        now = time.time()
        card = cards.Card(
            Path("/run/media/demo/PSP"),
            32_000_000_000,
            11_400_000_000,
            [
                cards.Part("saves", "Saved games", "save", files=61, bytes=48_000_000, dated=True,
                           note="Copy a folder back to PSP/SAVEDATA to restore a save."),
                cards.Part("photos", "Photos", "images", files=124, bytes=86_000_000),
                cards.Part("videos", "Videos", "play", files=9, bytes=2_300_000_000),
            ],
            [
                cards.Save("Night Racer", "Career, 64% complete", 1_480_000, now),
                cards.Save("Tower of Rain", "Chapter 7, level 42", 520_000, now),
                cards.Save("Puzzle Garden", "Player 1", 96_000, now),
            ],
        )  # fmt: skip
        return [
            Console("switch:demo", "switch", "usb", model="switch-oled", status="Album open", contents="album",
                    private={"Serial number": "XTA00000000000"}),
            Console("psp:demo", "psp", "card", status="Connected", contents=card),
        ]  # fmt: skip

    def consoles_on_network(self, stop: threading.Event) -> list[Console]:
        _pause(1.6 * self.pace, stop)
        return [
            Console("ps5:demo", "ps5", "network", "Living room", status="On",
                    facts={"System software": "12.20", "Running now": "Demo Game", "Address": "192.0.2.20"}),
            Console("ps4:demo", "ps4", "network", "Bedroom PS4", status="Rest mode", active=False,
                    facts={"System software": "12.50", "Address": "192.0.2.21"}),
            Console("xbox:demo", "xbox", "network", "Xbox", status="On", facts={"Address": "192.0.2.22"}),
        ]  # fmt: skip

    def read_handheld(self, address: str, user: str, password: str, stop: threading.Event) -> Console:
        _pause(1.2 * self.pace, stop)
        if address == "refuse":
            raise ToolError("The handheld refused the user name or the password.")
        return deck.read(lambda: STEAM_DECK, f"ssh:{user}@{address}", "ssh")

    def _copy(self, count: int, name: str, progress, stop: threading.Event) -> CopyResult:
        for index in range(count):
            progress(index, count, name.format(index + 1))
            _pause(0.04 * self.pace, stop)
        return CopyResult(copied=count - 7, skipped=7, bytes=count * 740_000)

    def copy_album(self, folder: Path, progress, stop: threading.Event) -> CopyResult:
        return self._copy(96, "2026121014{:02}00-demo.jpg", progress, stop)

    def copy_card(self, card, part, folder: Path, progress, stop: threading.Event) -> tuple[Path, CopyResult]:
        return folder, self._copy(part.files, "file {}", progress, stop)
