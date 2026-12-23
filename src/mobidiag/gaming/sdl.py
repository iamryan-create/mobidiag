"""Game controllers through SDL 3, for Windows, which has no equivalent of Linux's input devices.

SDL knows the reports of every controller that ``controllers`` knows, both Steam Controllers included.
Its library comes with the Windows installer. All calls are made from one thread, as SDL asks.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import math
import os
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..system import WINDOWS, usb_devices
from ..tools import ToolError
from .controllers import (
    GENERIC,
    MODELS,
    NINTENDO,
    ORDER,
    PLAYSTATION,
    STEAM,
    VALVE,
    VIRTUAL,
    XBOX,
    Pad,
    PadModel,
    PadState,
    Unread,
    _guess,
)

INIT_GAMEPAD = 0x2000
#: SDL's numbers for the buttons that stand where the names say, on every controller.
_PLACES = (
    "south", "east", "west", "north", "select", "home", "start", "l3", "r3", "l1", "r1",
    "up", "down", "left", "right",
)  # fmt: skip
_MISC1, _RIGHT1, _LEFT1, _RIGHT2, _LEFT2, _TOUCHPAD, _MISC2 = range(15, 22)
#: The buttons on the back have the names that the makers and the Linux drivers give them.
_BACK = {
    XBOX: {_RIGHT1: "p1", _RIGHT2: "p2", _LEFT1: "p3", _LEFT2: "p4", _MISC1: "capture"},
    PLAYSTATION: {_LEFT2: "p1", _RIGHT2: "p2", _LEFT1: "p3", _RIGHT1: "p4"},
    STEAM: {_LEFT1: "p1", _RIGHT1: "p2", _LEFT2: "p3", _RIGHT2: "p4", _MISC1: "quick"},
    NINTENDO: {_MISC1: "capture"},
    GENERIC: {_MISC1: "capture", _RIGHT1: "p1", _RIGHT2: "p2", _LEFT1: "p3", _LEFT2: "p4"},
}
_RAIL = {
    "joycon-left": {_LEFT1: "sl", _LEFT2: "sr"},
    "joycon-right": {_RIGHT2: "sl", _RIGHT1: "sr"},
}
_STICKS = {"left": (0, 1), "right": (2, 3)}
_TRIGGERS = {"l2": 4, "r2": 5}
_ACCEL, _GYRO = 1, 2
_GRAVITY = 9.80665
_WIRELESS = 2
_CHARGING, _CHARGED = 3, 4
HINTS = {
    "SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS": "1",  # SDL has no window here that could be in front
    "SDL_JOYSTICK_THREAD": "1",
    "SDL_JOYSTICK_HIDAPI_STEAM": "1",
    # Each Joy-Con for itself and upright, as they are drawn and as Linux has them.
    "SDL_JOYSTICK_HIDAPI_COMBINE_JOY_CONS": "0",
    "SDL_JOYSTICK_HIDAPI_VERTICAL_JOY_CONS": "1",
    "SDL_NO_SIGNAL_HANDLERS": "1",
}


@dataclass
class SdlPad(Pad):
    """A controller described by names, where the one of Linux works them out from the kernel's codes."""

    names: dict[int, str] = field(default_factory=dict)
    sticks: tuple[str, ...] = ()
    triggers: tuple[str, ...] = ()
    #: Trackpad: its number for SDL, or the axes that stand for it.
    surfaces: dict[str, int | tuple[int, int]] = field(default_factory=dict)

    @property
    def starts_as_mouse(self) -> bool:
        return False  # SDL turns that off by itself

    @property
    def mapping(self) -> dict[int, str]:
        return self.names

    @property
    def buttons(self) -> list[str]:
        have = {*self.names.values(), *self.triggers}
        return [name for name in ORDER if name in have]

    @property
    def has_hat(self) -> bool:
        return False

    @property
    def stick_axes(self) -> dict[str, tuple[int, int]]:
        return {name: _STICKS[name] for name in self.sticks}

    @property
    def trigger_axes(self) -> dict[str, int]:
        return {name: _TRIGGERS[name] for name in self.triggers}

    @property
    def trackpad_axes(self) -> dict[str, Any]:
        return self.surfaces


_SIGNATURES = {
    # name: result, arguments. p is an SDL_Gamepad*, i an SDL_JoystickID.
    "SDL_SetHint": ("b", "ss"),
    "SDL_Init": ("b", "u"),
    "SDL_GetError": ("s", ""),
    "SDL_GetVersion": ("n", ""),
    "SDL_UpdateGamepads": ("", ""),
    "SDL_GetGamepads": ("p", "N"),
    "SDL_free": ("", "p"),
    "SDL_OpenGamepad": ("p", "u"),
    "SDL_CloseGamepad": ("", "p"),
    "SDL_GamepadConnected": ("b", "p"),
    "SDL_GetGamepadVendorForID": ("h", "u"),
    "SDL_GetGamepadProductForID": ("h", "u"),
    "SDL_GetGamepadName": ("s", "p"),
    "SDL_GetGamepadPath": ("s", "p"),
    "SDL_GetGamepadSerial": ("s", "p"),
    "SDL_GetGamepadFirmwareVersion": ("h", "p"),
    "SDL_GetGamepadConnectionState": ("n", "p"),
    "SDL_GetGamepadPowerInfo": ("n", "pN"),
    "SDL_GetGamepadProperties": ("u", "p"),
    "SDL_GetBooleanProperty": ("b", "usb"),
    "SDL_GamepadHasButton": ("b", "pn"),
    "SDL_GetGamepadButton": ("b", "pn"),
    "SDL_GamepadHasAxis": ("b", "pn"),
    "SDL_GetGamepadAxis": ("w", "pn"),
    "SDL_GetNumGamepadTouchpads": ("n", "p"),
    "SDL_GetGamepadTouchpadFinger": ("b", "pnnBFFF"),
    "SDL_GamepadHasSensor": ("b", "pn"),
    "SDL_SetGamepadSensorEnabled": ("b", "pnb"),
    "SDL_GetGamepadSensorData": ("b", "pnFn"),
    "SDL_RumbleGamepad": ("b", "phhu"),
}
_TYPES = {
    "b": ctypes.c_bool, "s": ctypes.c_char_p, "u": ctypes.c_uint32, "n": ctypes.c_int, "p": ctypes.c_void_p,
    "h": ctypes.c_uint16, "w": ctypes.c_int16, "N": ctypes.POINTER(ctypes.c_int), "B": ctypes.POINTER(ctypes.c_bool),
    "F": ctypes.POINTER(ctypes.c_float), "": None,
}  # fmt: skip


def library_path() -> str | None:
    for place in (os.environ.get("MOBIDIAG_SDL"), Path(sys.executable).with_name("SDL3.dll") if WINDOWS else None):
        if place and Path(place).is_file():
            return str(place)
    return ctypes.util.find_library("SDL3")


class Library:
    """SDL and the controllers it has open. Use it from its own thread only."""

    def __init__(self, path: str) -> None:
        self.dll = ctypes.CDLL(path)
        for name, (result, arguments) in _SIGNATURES.items():
            function = getattr(self.dll, name)
            function.restype, function.argtypes = _TYPES[result], [_TYPES[a] for a in arguments]
        for name, value in HINTS.items():
            self.dll.SDL_SetHint(name.encode(), value.encode())
        if not self.dll.SDL_Init(INIT_GAMEPAD):
            raise ToolError(f"Controllers cannot be read: {self.text(self.dll.SDL_GetError())}")
        version = self.dll.SDL_GetVersion()
        self.version = f"SDL {version // 1000000}.{version // 1000 % 1000}.{version % 1000}"
        #: By SDL's number, which is never used twice.
        self.open: dict[int, tuple[int, SdlPad]] = {}

    @staticmethod
    def text(value: bytes | None) -> str:
        return (value or b"").decode("utf-8", errors="replace").strip()

    def close(self) -> None:
        for handle, _ in self.open.values():
            self.dll.SDL_CloseGamepad(handle)
        self.open = {}

    def find(self) -> list[SdlPad]:
        self.dll.SDL_UpdateGamepads()
        count = ctypes.c_int()
        numbers = self.dll.SDL_GetGamepads(ctypes.byref(count))
        found = list(ctypes.cast(numbers, ctypes.POINTER(ctypes.c_uint32))[: count.value]) if numbers else []
        self.dll.SDL_free(numbers)
        for number in [n for n in self.open if n not in found]:
            self.dll.SDL_CloseGamepad(self.open.pop(number)[0])
        for number in found:
            identity = self.dll.SDL_GetGamepadVendorForID(number), self.dll.SDL_GetGamepadProductForID(number)
            if number in self.open or identity in VIRTUAL:
                continue
            if handle := self.dll.SDL_OpenGamepad(number):
                self.open[number] = handle, self._describe(number, handle, *identity)
        for handle, pad in self.open.values():
            self._battery(handle, pad)
        return [pad for _, pad in self.open.values()]

    def _describe(self, number: int, handle: int, vendor: int, product: int) -> SdlPad:
        name = self.text(self.dll.SDL_GetGamepadName(handle))
        model = MODELS.get((vendor, product)) or _guess(name, "")
        have = [n for n in range(26) if self.dll.SDL_GamepadHasButton(handle, n)]
        extra = _RAIL.get(model.figure, {}) | _BACK[model.family]
        if model.figure == "steam-2026":
            extra = extra | {_TOUCHPAD: "lpad", _MISC2: "rpad"}  # as SDL maps them
        names = {n: extra.get(n) or _PLACES[n] for n in have if n in extra or n < len(_PLACES)}
        first_steam = model.figure == "steam-2015"
        if first_steam:  # its right trackpad stands for the stick it does not have
            names = {n: "rpad" if name == "r3" else name for n, name in names.items()}
        if model.figure == "steam-2026":
            surfaces: dict[str, int | tuple[int, int]] = {"left": 0, "right": 1}
            if self.dll.SDL_GetNumGamepadTouchpads(handle) < 2:
                surfaces = {}
        else:
            surfaces = {"right": _STICKS["right"]} if first_steam else {}
        motion = all([self.dll.SDL_GamepadHasSensor(handle, kind) for kind in (_GYRO, _ACCEL)]) and all(
            [self.dll.SDL_SetGamepadSensorEnabled(handle, kind, True) for kind in (_GYRO, _ACCEL)]
        )
        firmware = self.dll.SDL_GetGamepadFirmwareVersion(handle)
        properties = self.dll.SDL_GetGamepadProperties(handle)
        return SdlPad(
            str(number),
            vendor,
            product,
            model,
            unique=self.text(self.dll.SDL_GetGamepadSerial(handle)) or self.text(self.dll.SDL_GetGamepadPath(handle)),
            driver=self.version,
            wireless=self.dll.SDL_GetGamepadConnectionState(handle) == _WIRELESS,
            can_rumble=self.dll.SDL_GetBooleanProperty(properties, b"SDL.joystick.cap.rumble", False),
            firmware=f"0x{firmware:04x}" if firmware else "",
            motion="sensors" if motion else "",
            names=names,
            sticks=tuple(
                name
                for name, axes in _STICKS.items()
                if all(self.dll.SDL_GamepadHasAxis(handle, axis) for axis in axes)
                and (name, first_steam) != ("right", True)
            ),
            triggers=tuple(name for name, axis in _TRIGGERS.items() if self.dll.SDL_GamepadHasAxis(handle, axis)),
            surfaces=surfaces,
        )

    def _battery(self, handle: int, pad: SdlPad) -> None:
        percent = ctypes.c_int(-1)
        state = self.dll.SDL_GetGamepadPowerInfo(handle, ctypes.byref(percent))
        pad.battery = percent.value if percent.value >= 0 else None
        pad.charging = state in (_CHARGING, _CHARGED) and pad.battery is not None and pad.battery < 100

    def _handle(self, pad: Pad) -> int:
        handle, _ = self.open.get(int(pad.event), (0, None))
        if not handle or not self.dll.SDL_GamepadConnected(handle):
            raise ToolError("The controller was disconnected.")
        return handle

    def state(self, pad: SdlPad) -> PadState:
        self.dll.SDL_UpdateGamepads()
        handle = self._handle(pad)
        axis = self.dll.SDL_GetGamepadAxis

        def pair(axes: tuple[int, int]) -> tuple[float, float]:
            x, y = (min(1.0, max(-1.0, axis(handle, a) / 32767)) for a in axes)
            return x, y

        state = PadState(
            {name: pair(axes) for name, axes in pad.stick_axes.items()},
            {name: max(0.0, axis(handle, a) / 32767) for name, a in pad.trigger_axes.items()},
            frozenset(name for number, name in pad.names.items() if self.dll.SDL_GetGamepadButton(handle, number)),
        )
        for name, place in pad.surfaces.items():
            if isinstance(place, tuple):
                point = pair(place)
                if point != (0.0, 0.0):
                    state.trackpads[name] = point
            elif (finger := self._finger(handle, place)) is not None:
                state.trackpads[name] = finger
        if pad.motion:
            state.rotation = self._sensor(handle, _GYRO, 180 / math.pi)
            state.acceleration = self._sensor(handle, _ACCEL, 1 / _GRAVITY)
        return state

    def _finger(self, handle: int, touchpad: int) -> tuple[float, float] | None:
        down, x, y, pressure = ctypes.c_bool(), ctypes.c_float(), ctypes.c_float(), ctypes.c_float()
        answered = self.dll.SDL_GetGamepadTouchpadFinger(
            handle, touchpad, 0, ctypes.byref(down), ctypes.byref(x), ctypes.byref(y), ctypes.byref(pressure)
        )
        return (x.value * 2 - 1, y.value * 2 - 1) if answered and down.value else None

    def _sensor(self, handle: int, kind: int, scale: float) -> tuple[float, float, float] | None:
        values = (ctypes.c_float * 3)()
        if not self.dll.SDL_GetGamepadSensorData(handle, kind, values, 3):
            return None
        x, y, z = (value * scale for value in values)
        return x, y, z

    def rumble(self, pad: Pad, strong: float, weak: float, milliseconds: int) -> None:
        if not self.dll.SDL_RumbleGamepad(self._handle(pad), int(strong * 0xFFFF), int(weak * 0xFFFF), milliseconds):
            raise ToolError(f"The controller does not accept vibration: {self.text(self.dll.SDL_GetError())}.")


_thread: ThreadPoolExecutor | None = None
_library: Library | None = None
_start = threading.Lock()


def _ask(question: Callable[[Library], Any]) -> Any:
    """Run something on SDL's thread and wait for the answer."""
    global _thread

    def answer() -> Any:
        global _library
        if _library is None:
            path = library_path()
            if path is None:
                raise FileNotFoundError("SDL3")
            _library = Library(path)
        return question(_library)

    with _start:
        if _thread is None:
            _thread = ThreadPoolExecutor(1, thread_name_prefix="sdl")
    return _thread.submit(answer).result()


def find() -> list[Pad]:
    try:
        return _ask(Library.find)
    except OSError:
        return []  # ``unread`` says why


def release() -> None:
    """Give the controllers back, so that a Steam Controller works as a mouse again."""
    if _library is not None:
        _ask(Library.close)


def unread(pads: list[Pad]) -> list[Unread]:
    if library_path() is None:
        reason = "SDL3.dll is missing. Install mobidiag with its Windows installer: it brings what controllers need."
        return [Unread(PadModel("Game controllers", "generic", GENERIC), reason)]
    here = {(pad.vendor, pad.product) for pad in pads}
    found = []
    for vendor, product, _ in usb_devices():
        model = MODELS.get((vendor, product))
        if vendor != VALVE or model is None or (vendor, product) in here:
            continue
        reason = (
            "The receiver is connected, but no controller answers. Turn the controller on with its Steam button."
            if model.link
            else "It is connected but does not answer. Close Steam completely (Steam menu, Exit), then reconnect it."
        )
        found.append(Unread(model, reason))
    return list(dict.fromkeys(found))


def watch(pad: Pad, emit: Callable[[PadState], None], stop: threading.Event, period: float = 1 / 60) -> None:
    while not stop.is_set():
        due = time.monotonic() + period
        emit(_ask(lambda library: library.state(pad)))
        stop.wait(max(0.0, due - time.monotonic()))


def rumble(pad: Pad, stop: threading.Event) -> None:
    """The strong motor, then the weak one, so that each can be told apart."""
    for strong, weak in ((1.0, 0.0), (0.0, 1.0)):
        _ask(lambda library, s=strong, w=weak: library.rumble(pad, s, w, 600))
        if stop.wait(0.9):
            return
