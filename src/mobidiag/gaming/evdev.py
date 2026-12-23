"""The little of Linux's input device interface that controllers need, without a dependency."""

from __future__ import annotations

import array
import os
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: only the names and numbers below are used there
    fcntl = None  # type: ignore[assignment]

EV_KEY, EV_ABS, EV_FF = 0x01, 0x03, 0x15
SYN_DROPPED = 3

ABS_X, ABS_Y, ABS_Z, ABS_RX, ABS_RY, ABS_RZ = range(6)
ABS_GAS, ABS_BRAKE = 0x09, 0x0A
ABS_HAT0X, ABS_HAT0Y, ABS_HAT1X, ABS_HAT1Y, ABS_HAT2X, ABS_HAT2Y = range(0x10, 0x16)

BTN_JOYSTICK, BTN_THUMB, BTN_THUMB2 = 0x120, 0x121, 0x122
BTN_BASE = 0x126
BTN_SOUTH, BTN_EAST, BTN_C, BTN_NORTH, BTN_WEST, BTN_Z = range(0x130, 0x136)
BTN_TL, BTN_TR, BTN_TL2, BTN_TR2 = range(0x136, 0x13A)
BTN_SELECT, BTN_START, BTN_MODE, BTN_THUMBL, BTN_THUMBR = range(0x13A, 0x13F)
BTN_GEAR_DOWN, BTN_GEAR_UP = 0x150, 0x151
BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT = range(0x220, 0x224)
BTN_GRIPL, BTN_GRIPR, BTN_GRIPL2, BTN_GRIPR2 = range(0x224, 0x228)
BTN_TRIGGER_HAPPY1 = 0x2C0
KEY_RECORD = 167

INPUT_PROP_ACCELEROMETER = 6
FF_RUMBLE = 0x50

EVENT = struct.Struct("llHHi")
#: struct ff_effect: type, id, direction, trigger (2), replay (2), and strong and weak motor in a
#: union that starts at byte 16.
_EFFECT = struct.Struct("HhHHHHH2xHH")
_EFFECT_SIZE = 48 if struct.calcsize("P") == 8 else 44


def _ioc(direction: int, number: int, size: int) -> int:
    return direction << 30 | size << 16 | ord("E") << 8 | number


_WRITE, _READ = 1, 2


@dataclass(frozen=True)
class Axis:
    value: int
    minimum: int
    maximum: int
    fuzz: int = 0
    flat: int = 0
    resolution: int = 0

    def centered(self, value: int) -> float:
        """-1 to 1, with 0 half way between the ends."""
        span = self.maximum - self.minimum
        return (2 * (value - self.minimum) / span - 1) if span > 0 else 0.0

    def share(self, value: int) -> float:
        """0 to 1."""
        span = self.maximum - self.minimum
        return (value - self.minimum) / span if span > 0 else 0.0


def parse_bitmap(text: str, word_bits: int = 8 * struct.calcsize("l")) -> set[int]:
    """The bits set in a capability file of sysfs: hexadecimal words, the highest first."""
    bits: set[int] = set()
    for index, word in enumerate(reversed(text.split())):
        value = int(word, 16)
        bits.update(index * word_bits + bit for bit in range(word_bits) if value >> bit & 1)
    return bits


class InputDevice:
    """An open ``/dev/input/event*``."""

    def __init__(self, path: Path, writable: bool = False) -> None:
        self.path = path
        self.fd = os.open(path, (os.O_RDWR if writable else os.O_RDONLY) | os.O_NONBLOCK | os.O_CLOEXEC)

    def __enter__(self) -> InputDevice:
        return self

    def __exit__(self, *_: object) -> None:
        os.close(self.fd)

    def fileno(self) -> int:
        return self.fd

    def axis(self, code: int) -> Axis:
        buffer = array.array("i", [0] * 6)
        fcntl.ioctl(self.fd, _ioc(_READ, 0x40 + code, 24), buffer)
        return Axis(*buffer)

    def pressed(self) -> set[int]:
        """The keys held down right now."""
        size = 96  # KEY_MAX is 0x2ff
        buffer = array.array("B", bytes(size))
        fcntl.ioctl(self.fd, _ioc(_READ, 0x18, size), buffer)
        return {index * 8 + bit for index, byte in enumerate(buffer) for bit in range(8) if byte >> bit & 1}

    def events(self) -> Iterator[tuple[int, int, int]]:
        """What has arrived since the last call: type, code and value."""
        while True:
            try:
                data = os.read(self.fd, EVENT.size * 64)
            except BlockingIOError:
                return
            for _, _, kind, code, value in EVENT.iter_unpack(data[: len(data) - len(data) % EVENT.size]):
                yield kind, code, value
            if len(data) < EVENT.size * 64:
                return

    def rumble(self, strong: float, weak: float, milliseconds: int) -> int:
        """Start the motors and return the effect's number. It ends by itself or when the file is closed."""
        effect = bytearray(_EFFECT_SIZE)
        _EFFECT.pack_into(effect, 0, FF_RUMBLE, -1, 0, 0, 0, milliseconds, 0, int(strong * 0xFFFF), int(weak * 0xFFFF))
        fcntl.ioctl(self.fd, _ioc(_WRITE, 0x80, _EFFECT_SIZE), effect)
        number = struct.unpack_from("h", effect, 2)[0]
        os.write(self.fd, EVENT.pack(0, 0, EV_FF, number, 1))
        return number
