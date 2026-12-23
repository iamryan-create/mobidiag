"""SDL's side of the controllers, with SDL's own virtual controllers. Needs its library."""

import ctypes
import threading

import pytest

from mobidiag.gaming import controllers, sdl
from mobidiag.gaming.controllers import PadModel
from mobidiag.tools import ToolError

real = pytest.mark.skipif(sdl.library_path() is None, reason="SDL 3 is not installed")


class Touchpad(ctypes.Structure):
    _fields_ = [("fingers", ctypes.c_uint16), ("padding", ctypes.c_uint16 * 3)]


class Sensor(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("rate", ctypes.c_float)]


RUMBLE = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_uint16, ctypes.c_uint16)
ENABLE = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_bool)


class Virtual(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        *((name, ctypes.c_uint16) for name in ("type", "padding", "vendor", "product")),
        *((name, ctypes.c_uint16) for name in ("axes", "buttons", "balls", "hats", "touchpads", "sensors")),
        ("padding2", ctypes.c_uint16 * 2),
        ("button_mask", ctypes.c_uint32),
        ("axis_mask", ctypes.c_uint32),
        ("name", ctypes.c_char_p),
        ("touchpad_list", ctypes.POINTER(Touchpad)),
        ("sensor_list", ctypes.POINTER(Sensor)),
        ("userdata", ctypes.c_void_p),
        ("Update", ctypes.c_void_p),
        ("SetPlayerIndex", ctypes.c_void_p),
        ("Rumble", RUMBLE),
        ("RumbleTriggers", ctypes.c_void_p),
        ("SetLED", ctypes.c_void_p),
        ("SendEffect", ctypes.c_void_p),
        ("SetSensorsEnabled", ENABLE),
        ("Cleanup", ctypes.c_void_p),
    ]


class Player:
    """A controller that is not there, and somebody who plays with it."""

    def __init__(self, vendor: int, product: int, name: str) -> None:
        self.shakes: list[tuple[int, int]] = []
        self._kept = (
            (Touchpad * 2)(Touchpad(1), Touchpad(1)),
            (Sensor * 2)(Sensor(1, 100), Sensor(2, 100)),
            RUMBLE(lambda _, low, high: self.shakes.append((low, high)) or True),
            ENABLE(lambda *_: True),
        )
        touchpads, sensors, rumble, enable = self._kept
        self.description = Virtual(
            ctypes.sizeof(Virtual), 1, 0, vendor, product, 6, 26, 0, 0, 2, 2, (0, 0), (1 << 26) - 1, 0b111111,
            name.encode(), touchpads, sensors, None, None, None, rumble, None, None, None, enable, None,
        )  # fmt: skip

        def attach(library):
            library.dll.SDL_AttachVirtualJoystick.restype = ctypes.c_uint32
            library.dll.SDL_GetGamepadJoystick.restype = ctypes.c_void_p
            library.dll.SDL_GetGamepadJoystick.argtypes = [ctypes.c_void_p]
            return library.dll.SDL_AttachVirtualJoystick(ctypes.byref(self.description))

        self.number = sdl._ask(attach)
        assert self.number

    def pad(self) -> controllers.Pad:
        return next(pad for pad in sdl.find() if pad.event == str(self.number))

    def do(self, function: str, *values) -> None:
        def act(library):
            stick = ctypes.c_void_p(library.dll.SDL_GetGamepadJoystick(library.open[self.number][0]))
            assert getattr(library.dll, function)(stick, *values) & 0xFF

        sdl._ask(act)

    def leave(self) -> None:
        sdl._ask(lambda library: library.dll.SDL_DetachVirtualJoystick(ctypes.c_uint32(self.number)))


@pytest.fixture
def plug():
    players = []

    def connect(vendor, product, name="Test pad"):
        players.append(Player(vendor, product, name))
        return players[-1]

    yield connect
    for player in players:
        player.leave()
    sdl.find()


@real
def test_an_xbox_controller(plug):
    player = plug(0x045E, 0x0B12)
    pad = player.pad()
    assert pad.model.family == "xbox" and pad.can_rumble and pad.motion == "sensors"
    assert list(pad.stick_axes) == ["left", "right"] and list(pad.trigger_axes) == ["l2", "r2"]
    assert {"south", "l1", "l2", "start", "home", "up", "p1", "p4", "capture"} <= set(pad.buttons)

    player.do("SDL_SetJoystickVirtualAxis", 0, ctypes.c_int16(32767))
    player.do("SDL_SetJoystickVirtualAxis", 1, ctypes.c_int16(-16384))
    player.do("SDL_SetJoystickVirtualAxis", 5, ctypes.c_int16(32767))
    player.do("SDL_SetJoystickVirtualButton", 0, True)
    player.do("SDL_SetJoystickVirtualButton", 11, True)
    states, stop = [], threading.Event()
    sdl.watch(pad, lambda state: (states.append(state), stop.set()), stop)
    (state,) = states
    assert state.sticks["left"] == (1.0, pytest.approx(-0.5, abs=0.01))
    assert state.triggers["r2"] == 1.0
    assert {"south", "up"} <= state.pressed and "east" not in state.pressed


@real
def test_the_sensors_are_in_degrees_and_g(plug):
    player = plug(0x054C, 0x0CE6)
    pad = player.pad()
    for kind, values in ((1, (0.0, 9.80665, 0.0)), (2, (3.14159265, 0.0, 0.0))):
        player.do("SDL_SendJoystickVirtualSensorData", kind, ctypes.c_uint64(1), (ctypes.c_float * 3)(*values), 3)
    state = sdl._ask(lambda library: library.state(pad))
    assert state.acceleration == pytest.approx((0, 1, 0), abs=1e-3)
    assert state.rotation == pytest.approx((180, 0, 0), abs=1e-2)


@real
def test_the_trackpads_of_the_new_steam_controller(plug):
    player = plug(0x28DE, 0x1302)
    pad = player.pad()
    assert pad.model.figure == "steam-2026" and not pad.starts_as_mouse
    assert {"quick", "lpad", "rpad", "p1", "p2", "p3", "p4"} <= set(pad.buttons)
    half, whole = ctypes.c_float(0.5), ctypes.c_float(1.0)
    player.do("SDL_SetJoystickVirtualTouchpad", 1, 0, True, whole, half, half)
    player.do("SDL_SetJoystickVirtualButton", 17, True)
    state = sdl._ask(lambda library: library.state(pad))
    assert state.trackpads == {"right": (1.0, 0.0)}
    assert state.pressed == {"p1"}


@real
def test_vibration_and_a_pulled_cable(plug):
    player = plug(0x045E, 0x0B12)
    pad = player.pad()
    sdl._ask(lambda library: library.rumble(pad, 1.0, 0.0, 50))
    assert (0xFFFF, 0) in player.shakes
    player.leave()
    with pytest.raises(ToolError, match="disconnected"):
        sdl.watch(pad, lambda state: None, threading.Event())
    assert pad.event not in [other.event for other in sdl.find()]


def test_names_fit_the_drawings():
    """Every button that SDL can name must be one that the pages know."""
    for family in sdl._BACK.values():
        assert set(family.values()) <= set(controllers.ORDER)
    assert set(sdl._PLACES) <= set(controllers.ORDER)


def test_a_steam_controller_that_does_not_answer(monkeypatch):
    monkeypatch.setattr(sdl, "library_path", lambda: "SDL3.dll")
    monkeypatch.setattr(sdl, "usb_devices", lambda: [(0x28DE, 0x1302, ""), (0x28DE, 0x1304, ""), (0x1234, 1, "")])
    direct, receiver = sdl.unread([])
    assert "Close Steam" in direct.reason and "Turn the controller on" in receiver.reason


def test_without_the_library(monkeypatch):
    monkeypatch.setattr(sdl, "library_path", lambda: None)
    (missing,) = sdl.unread([])
    assert isinstance(missing.model, PadModel) and "SDL3.dll" in missing.reason
