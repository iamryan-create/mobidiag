"""Find game controllers and read them.

A controller is reported by its kernel driver in a layout the drivers share: sticks on X/Y and
RX/RY, triggers on Z/RZ, buttons named after their position. The exceptions are handled here.
"""

from __future__ import annotations

import errno
import os
import re
import select
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..tools import ToolError
from . import evdev as ev
from . import magnetic

SYS_INPUT = Path("/sys/class/input")
SYS_HID = Path("/sys/bus/hid/devices")
PROC = Path("/proc")
DEV_INPUT = Path("/dev/input")

PLAYSTATION, XBOX, NINTENDO, STEAM, GENERIC = "playstation", "xbox", "nintendo", "steam", "generic"
SONY, MICROSOFT, NINTENDO_ID, VALVE = 0x054C, 0x045E, 0x057E, 0x28DE


@dataclass(frozen=True)
class PadModel:
    name: str
    #: Which drawing to use.
    figure: str
    #: How its buttons are called.
    family: str
    #: How it is connected, when the bus does not tell: a receiver for a wireless controller is on USB.
    link: str = ""


#: From the kernel's hid-ids.h and SDL's list of controllers.
MODELS: dict[tuple[int, int], PadModel] = {
    (SONY, 0x0268): PadModel("DualShock 3", "ds3", PLAYSTATION),
    (SONY, 0x05C4): PadModel("DualShock 4", "ds4", PLAYSTATION),
    (SONY, 0x09CC): PadModel("DualShock 4 (2016)", "ds4-slim", PLAYSTATION),
    (SONY, 0x0BA0): PadModel("DualShock 4", "ds4-slim", PLAYSTATION, "Wireless adaptor"),
    (SONY, 0x0CE6): PadModel("DualSense", "dualsense", PLAYSTATION),
    (SONY, 0x0DF2): PadModel("DualSense Edge", "dualsense-edge", PLAYSTATION),
    (MICROSOFT, 0x028E): PadModel("Xbox 360 Controller", "xbox-360", XBOX),
    (MICROSOFT, 0x028F): PadModel("Xbox 360 Controller", "xbox-360", XBOX),
    (MICROSOFT, 0x02A1): PadModel("Xbox 360 Wireless Controller", "xbox-360", XBOX, "Wireless receiver"),
    (MICROSOFT, 0x0719): PadModel("Xbox 360 Wireless Controller", "xbox-360", XBOX, "Wireless receiver"),
    (MICROSOFT, 0x02D1): PadModel("Xbox One Controller", "xbox-one", XBOX),
    (MICROSOFT, 0x02DD): PadModel("Xbox One Controller (2015)", "xbox-one", XBOX),
    (MICROSOFT, 0x02E0): PadModel("Xbox One S Controller", "xbox-one", XBOX),
    (MICROSOFT, 0x02EA): PadModel("Xbox One S Controller", "xbox-one", XBOX),
    (MICROSOFT, 0x02FD): PadModel("Xbox One S Controller", "xbox-one", XBOX),
    (MICROSOFT, 0x0B20): PadModel("Xbox One S Controller", "xbox-one", XBOX),
    (MICROSOFT, 0x02E3): PadModel("Xbox Elite Controller", "xbox-elite", XBOX),
    (MICROSOFT, 0x0B00): PadModel("Xbox Elite Controller Series 2", "xbox-elite", XBOX),
    (MICROSOFT, 0x0B05): PadModel("Xbox Elite Controller Series 2", "xbox-elite", XBOX),
    (MICROSOFT, 0x0B22): PadModel("Xbox Elite Controller Series 2", "xbox-elite", XBOX),
    (MICROSOFT, 0x0B12): PadModel("Xbox Series X|S Controller", "xbox-series", XBOX),
    (MICROSOFT, 0x0B13): PadModel("Xbox Series X|S Controller", "xbox-series", XBOX),
    (NINTENDO_ID, 0x2006): PadModel("Joy-Con (L)", "joycon-left", NINTENDO),
    (NINTENDO_ID, 0x2007): PadModel("Joy-Con (R)", "joycon-right", NINTENDO),
    (NINTENDO_ID, 0x2008): PadModel("Joy-Con pair", "joycon-pair", NINTENDO),
    (NINTENDO_ID, 0x2067): PadModel("Joy-Con 2 (L)", "joycon2-left", NINTENDO),
    (NINTENDO_ID, 0x2066): PadModel("Joy-Con 2 (R)", "joycon2-right", NINTENDO),
    (NINTENDO_ID, 0x2068): PadModel("Joy-Con 2 pair", "joycon-pair", NINTENDO),
    (NINTENDO_ID, 0x2009): PadModel("Switch Pro Controller", "switch-pro", NINTENDO),
    (NINTENDO_ID, 0x200E): PadModel("Joy-Con Charging Grip", "joycon-pair", NINTENDO),
    (NINTENDO_ID, 0x2069): PadModel("Switch 2 Pro Controller", "switch2-pro", NINTENDO),
    (VALVE, 0x1102): PadModel("Steam Controller (2015)", "steam-2015", STEAM),
    (VALVE, 0x1142): PadModel("Steam Controller (2015)", "steam-2015", STEAM, "Wireless receiver"),
    (VALVE, 0x1205): PadModel("Steam Deck controls", "deck", STEAM, "Built in"),
    (VALVE, 0x1302): PadModel("Steam Controller (2026)", "steam-2026", STEAM),
    (VALVE, 0x1303): PadModel("Steam Controller (2026)", "steam-2026", STEAM),
    (VALVE, 0x1304): PadModel("Steam Controller (2026)", "steam-2026", STEAM, "Puck"),
    (VALVE, 0x1305): PadModel("Steam Controller (2026)", "steam-2026", STEAM, "Steam Machine"),
}
#: Steam's virtual controller repeats a real one.
VIRTUAL = {(VALVE, 0x11FF)}

LABELS = {
    PLAYSTATION: {
        "south": "Cross", "east": "Circle", "west": "Square", "north": "Triangle", "l1": "L1", "r1": "R1",
        "l2": "L2", "r2": "R2", "select": "Create / Share", "start": "Options", "home": "PS", "l3": "L3", "r3": "R3",
        "p1": "Fn left", "p2": "Fn right", "p3": "Back left", "p4": "Back right",
    },
    XBOX: {
        "south": "A", "east": "B", "west": "X", "north": "Y", "l1": "LB", "r1": "RB", "l2": "LT", "r2": "RT",
        "select": "View", "start": "Menu", "home": "Xbox", "l3": "Left stick", "r3": "Right stick",
        "capture": "Share", "p1": "Paddle 1", "p2": "Paddle 2", "p3": "Paddle 3", "p4": "Paddle 4",
    },
    NINTENDO: {
        "south": "B", "east": "A", "west": "Y", "north": "X", "l1": "L", "r1": "R", "l2": "ZL", "r2": "ZR",
        "select": "Minus", "start": "Plus", "home": "Home", "l3": "Left stick", "r3": "Right stick",
        "capture": "Capture", "sl": "SL", "sr": "SR",
    },
}  # fmt: skip
LABELS[STEAM] = LABELS[XBOX] | {
    "home": "Steam", "l1": "L1", "r1": "R1", "l2": "L2", "r2": "R2", "l3": "L3", "r3": "R3", "p1": "L4", "p2": "R4",
    "p3": "L5", "p4": "R5", "quick": "Quick access", "lpad": "Left trackpad click", "rpad": "Right trackpad click",
    "ltouch": "Left trackpad touch", "rtouch": "Right trackpad touch",
}  # fmt: skip
#: The first Steam Controller has other names for some of them.
_STEAM_2015 = {"select": "Back", "start": "Start", "l3": "Stick click", "p1": "Left grip", "p2": "Right grip"}
LABELS[GENERIC] = {
    "south": "Button 1", "east": "Button 2", "west": "Button 3", "north": "Button 4", "l1": "L1", "r1": "R1",
    "l2": "L2", "r2": "R2", "select": "Select", "start": "Start", "home": "Home", "l3": "L3", "r3": "R3",
}  # fmt: skip
_COMMON = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "capture": "Capture"}
ORDER = [
    "south", "east", "west", "north", "up", "down", "left", "right", "l1", "r1", "l2", "r2", "l3", "r3",
    "select", "start", "home", "capture", "quick", "sl", "sr", "p1", "p2", "p3", "p4",
    "lpad", "rpad", "ltouch", "rtouch",
]  # fmt: skip

_BUTTONS = {
    ev.BTN_SOUTH: "south", ev.BTN_EAST: "east", ev.BTN_NORTH: "north", ev.BTN_WEST: "west",
    ev.BTN_TL: "l1", ev.BTN_TR: "r1", ev.BTN_TL2: "l2", ev.BTN_TR2: "r2", ev.BTN_SELECT: "select",
    ev.BTN_START: "start", ev.BTN_MODE: "home", ev.BTN_THUMBL: "l3", ev.BTN_THUMBR: "r3",
    ev.BTN_DPAD_UP: "up", ev.BTN_DPAD_DOWN: "down", ev.BTN_DPAD_LEFT: "left", ev.BTN_DPAD_RIGHT: "right",
    ev.BTN_Z: "capture", ev.KEY_RECORD: "capture",
    **{ev.BTN_TRIGGER_HAPPY1 + i: f"p{i + 1}" for i in range(4)},
    # Linux 6.17 gave the buttons on the back codes of their own.
    ev.BTN_GRIPL: "p1", ev.BTN_GRIPR: "p2", ev.BTN_GRIPL2: "p3", ev.BTN_GRIPR2: "p4",
}  # fmt: skip
#: What the hid-steam driver sends besides. On the first Steam Controller the right trackpad takes the
#: place of the right stick, click included, and there is a code for touching each trackpad.
_STEAM_BUTTONS = {ev.BTN_THUMB: "lpad", ev.BTN_THUMB2: "rpad", ev.BTN_BASE: "quick"}
_STEAM_2015_BUTTONS = {
    ev.BTN_THUMB: "ltouch", ev.BTN_THUMB2: "rtouch", ev.BTN_THUMBR: "rpad", ev.BTN_GEAR_DOWN: "p1",
    ev.BTN_GEAR_UP: "p2",
}  # fmt: skip


@dataclass
class Pad:
    """A connected controller."""

    event: str  # "event7"
    vendor: int
    product: int
    model: PadModel
    unique: str = ""
    driver: str = ""
    wireless: bool = False
    keys: set[int] = field(default_factory=set)
    axes: set[int] = field(default_factory=set)
    can_rumble: bool = False
    #: Charge in percent, or the driver's word for it ("High", "Low") when it has no figure.
    battery: int | None = None
    battery_word: str = ""
    charging: bool = False
    firmware: str = ""
    #: The event device of its motion sensors.
    motion: str = ""

    @property
    def sensor(self) -> str:
        """How its sticks measure: magnetic.HALL, magnetic.TMR or nothing when that is not known."""
        return magnetic.sensor(self.vendor, self.product)

    @property
    def link(self) -> str:
        return self.model.link or ("Bluetooth" if self.wireless else "USB")

    @property
    def starts_as_mouse(self) -> bool:
        """It moves the pointer until its Menu button is held: the driver sends nothing before that."""
        return self.model.figure in ("deck", "steam-2026")

    @property
    def _first_steam(self) -> bool:
        return self.model.figure == "steam-2015"

    @property
    def key(self) -> str:
        return f"{self.vendor:04x}:{self.product:04x}:{self.unique or self.event}"

    @property
    def mapping(self) -> dict[int, str]:
        names = {code: name for code, name in _BUTTONS.items() if code in self.keys}
        # These drivers send the letters printed on the buttons, X and Y, where the kernel's own
        # names for the same codes mean "north" and "west".
        if self.driver == "xpad" or self.model.family in (XBOX, STEAM):
            for code, name in ((ev.BTN_NORTH, "west"), (ev.BTN_WEST, "north")):
                if code in names:
                    names[code] = name
        if self.model.family == STEAM:
            extra = _STEAM_2015_BUTTONS if self._first_steam else _STEAM_BUTTONS
            names |= {code: name for code, name in extra.items() if code in self.keys}
        # The buttons on the rail of a Joy-Con take the codes of the shoulder it does not have.
        if self.model.figure == "joycon-left":
            names |= {c: n for c, n in ((ev.BTN_TR, "sl"), (ev.BTN_TR2, "sr")) if c in names}
        elif self.model.figure == "joycon-right":
            names |= {c: n for c, n in ((ev.BTN_TL, "sl"), (ev.BTN_TL2, "sr")) if c in names}
        return names

    @property
    def buttons(self) -> list[str]:
        """The buttons it has, in the order they are listed."""
        names = set(self.mapping.values())
        if self.has_hat:
            names |= {"up", "down", "left", "right"}
        if self.trigger_axes:
            names |= {"l2", "r2"}
        return [name for name in ORDER if name in names]

    @property
    def has_hat(self) -> bool:
        """The D-pad is reported as a pair of axes. The same axes are a trackpad on Valve's controllers."""
        return ev.ABS_HAT0X in self.axes and self.model.family != STEAM

    def label(self, button: str) -> str:
        if self._first_steam and button in _STEAM_2015:
            return _STEAM_2015[button]
        return LABELS[self.model.family].get(button) or _COMMON.get(button) or button.upper()

    @property
    def stick_axes(self) -> dict[str, tuple[int, int]]:
        sticks = {}
        if {ev.ABS_X, ev.ABS_Y} <= self.axes:
            sticks["left"] = (ev.ABS_X, ev.ABS_Y)
        if self._first_steam:
            return sticks
        if {ev.ABS_RX, ev.ABS_RY} <= self.axes:
            sticks["right"] = (ev.ABS_RX, ev.ABS_RY)
        elif {ev.ABS_Z, ev.ABS_RZ} <= self.axes:
            sticks["right"] = (ev.ABS_Z, ev.ABS_RZ)  # Xbox controllers over Bluetooth, and older ones
        return sticks

    @property
    def trackpad_axes(self) -> dict[str, tuple[int, int]]:
        if self.model.family != STEAM or ev.ABS_HAT0X not in self.axes:
            return {}
        right = (ev.ABS_RX, ev.ABS_RY) if self._first_steam else (ev.ABS_HAT1X, ev.ABS_HAT1Y)
        return {"left": (ev.ABS_HAT0X, ev.ABS_HAT0Y), "right": right}

    @property
    def trigger_axes(self) -> dict[str, int]:
        if self.model.family == STEAM and {ev.ABS_HAT2X, ev.ABS_HAT2Y} <= self.axes:
            return {"l2": ev.ABS_HAT2Y, "r2": ev.ABS_HAT2X}
        if {ev.ABS_GAS, ev.ABS_BRAKE} <= self.axes:
            return {"l2": ev.ABS_BRAKE, "r2": ev.ABS_GAS}
        if {ev.ABS_Z, ev.ABS_RZ, ev.ABS_RX, ev.ABS_RY} <= self.axes:
            return {"l2": ev.ABS_Z, "r2": ev.ABS_RZ}
        return {}


@dataclass
class PadState:
    sticks: dict[str, tuple[float, float]] = field(default_factory=dict)
    triggers: dict[str, float] = field(default_factory=dict)
    pressed: frozenset[str] = frozenset()
    #: Where the finger is on each trackpad that is touched, from -1 to 1. Down is positive.
    trackpads: dict[str, tuple[float, float]] = field(default_factory=dict)
    #: Rotation in degrees a second and acceleration in g, when the motion sensors can be read.
    rotation: tuple[float, float, float] | None = None
    acceleration: tuple[float, float, float] | None = None


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _hex(path: Path) -> int:
    try:
        return int(_read(path) or "0", 16)
    except ValueError:
        return 0


def _capabilities(folder: Path, kind: str) -> set[int]:
    try:
        return ev.parse_bitmap(_read(folder / "capabilities" / kind))
    except ValueError:
        return set()


def _number(event: Path) -> int:
    return int(event.name[5:]) if event.name[5:].isdigit() else 0


def find(root: Path = SYS_INPUT) -> list[Pad]:
    """Every controller the kernel knows, whether or not this user may read it."""
    pads: list[tuple[Pad, Path]] = []
    motion: dict[Path, str] = {}
    for event in sorted(root.glob("event*"), key=_number):
        folder = event / "device"
        hardware = (folder / "device").resolve()
        properties = ev.parse_bitmap(_read(folder / "properties") or "0")
        if ev.INPUT_PROP_ACCELEROMETER in properties:
            motion[hardware] = event.name
            continue
        keys, axes = _capabilities(folder, "key"), _capabilities(folder, "abs")
        # Gamepads have a south button. Half a Joy-Con pair has no face buttons but a stick button.
        if not ({ev.BTN_SOUTH, ev.BTN_THUMBL, ev.BTN_JOYSTICK} & keys and {ev.ABS_X, ev.ABS_RX} & axes):
            continue
        vendor, product = _hex(folder / "id" / "vendor"), _hex(folder / "id" / "product")
        if (vendor, product) in VIRTUAL:
            continue
        driver = (hardware / "driver").resolve().name if (hardware / "driver").exists() else ""
        name = _read(folder / "name")
        pad = Pad(
            event.name,
            vendor,
            product,
            MODELS.get((vendor, product)) or _guess(name, driver),
            unique=_read(folder / "uniq"),
            driver=driver,
            wireless=_read(folder / "id" / "bustype") in ("0005", "5"),
            keys=keys,
            axes=axes,
            can_rumble=ev.FF_RUMBLE in _capabilities(folder, "ff"),
            firmware=_read(hardware / "firmware_version"),
        )
        _battery(pad, hardware)
        pads.append((pad, hardware))
    for pad, hardware in pads:
        pad.motion = motion.get(hardware, "")
    return [pad for pad, _ in pads]


@dataclass(frozen=True)
class Unread:
    """A controller that is connected but gives no input device, and why."""

    model: PadModel
    reason: str


def _steam_runs(proc: Path) -> bool:
    return any(_read(path) == "steam" for path in proc.glob("[0-9]*/comm"))


def unread(pads: list[Pad], hid: Path = SYS_HID, proc: Path = PROC, release: str = "") -> list[Unread]:
    """Valve's controllers that Linux sees but cannot read now: Steam holds them, or no driver knows them."""
    seen: dict[PadModel, str] = {}
    for device in sorted(hid.glob("*:28DE:*")):
        try:
            product = int(device.name.split(":")[2].split(".")[0], 16)
        except (IndexError, ValueError):
            continue
        model = MODELS.get((VALVE, product))
        if model is None or any(pad.vendor == VALVE and pad.product == product for pad in pads):
            continue
        driver = (device / "driver").resolve().name if (device / "driver").exists() else ""
        # Any of its interfaces may be the one the driver took.
        seen[model] = "hid-steam" if "hid-steam" in (driver, seen.get(model)) else driver
    if not seen:
        return []
    steam = _steam_runs(proc)
    found = []
    for model, driver in seen.items():
        if steam:
            reason = (
                "Steam is running and keeps the controller for itself. Close Steam completely (Steam menu, Exit) "
                "to test it here."
            )
        elif driver != "hid-steam" and model.figure == "steam-2026":
            reason = (
                f"This system runs Linux {release or os.uname().release}: the driver for the 2026 Steam Controller "
                "comes with Linux 7.3. Update the system, or test the controller in Steam's settings."
            )
        elif driver != "hid-steam":
            reason = "Its driver is not loaded. Run “sudo modprobe hid-steam”, then reconnect the controller."
        elif model.link:
            reason = (
                "The receiver is connected, but no controller answers. Turn the controller on with its Steam button."
            )
        else:
            reason = "The driver gives no access to it. Reconnect the controller."
        found.append(Unread(model, reason))
    return found


def _guess(name: str, driver: str) -> PadModel:
    """A controller of another maker: name it as it calls itself."""
    clean = " ".join(name.split()) or "Game controller"
    if driver == "xpad" or re.search(r"\bx-?(box|input)\b", clean, re.IGNORECASE):
        return PadModel(clean, "xbox-one", XBOX)
    return PadModel(clean, "generic", GENERIC)


def _battery(pad: Pad, hardware: Path) -> None:
    for supply in sorted((hardware / "power_supply").glob("*")):
        level = _read(supply / "capacity")
        pad.battery = int(level) if level.isdigit() else None
        word = _read(supply / "capacity_level")
        pad.battery_word = word if word not in ("Unknown", "") else ""
        pad.charging = _read(supply / "status") == "Charging"
        return


def readable(pad: Pad, dev: Path = DEV_INPUT) -> bool:
    try:
        with ev.InputDevice(dev / pad.event):
            return True
    except OSError:
        return False


#: Where motion sensors count from, for the drivers that do not say.
_GYRO, _ACCEL = (ev.ABS_RX, ev.ABS_RY, ev.ABS_RZ), (ev.ABS_X, ev.ABS_Y, ev.ABS_Z)


class _Motion:
    def __init__(self, device: ev.InputDevice) -> None:
        self.device = device
        self.axes = {code: device.axis(code) for code in (*_ACCEL, *_GYRO)}
        self.values = {code: axis.value for code, axis in self.axes.items()}

    def update(self) -> bool:
        changed = False
        for kind, code, value in self.device.events():
            if kind == ev.EV_ABS and code in self.values:
                self.values[code] = value
                changed = True
        return changed

    def vector(self, codes: tuple[int, int, int]) -> tuple[float, float, float]:
        return tuple(self.values[c] / (self.axes[c].resolution or 1) for c in codes)  # type: ignore[return-value]


def watch(
    pad: Pad,
    emit: Callable[[PadState], None],
    stop: threading.Event,
    dev: Path = DEV_INPUT,
    period: float = 1 / 60,
) -> None:
    """Pass on the state of a controller, at an even pace, until ``stop`` is set or it goes away."""
    try:
        device = ev.InputDevice(dev / pad.event)
    except PermissionError as exc:
        raise ToolError(
            "This user may not read the controller. Reconnect it; if that does not help, install the udev "
            "rules for controllers (on Arch: game-devices-udev, from the AUR)."
        ) from exc
    except OSError as exc:
        raise ToolError("The controller was disconnected.") from exc
    with device:
        sensors = None
        if pad.motion:
            try:
                sensors = ev.InputDevice(dev / pad.motion)
            except OSError:
                sensors = None  # most systems keep them for the administrator
        try:
            _loop(pad, device, _Motion(sensors) if sensors else None, emit, stop, period)
        except OSError as exc:
            if exc.errno != errno.ENODEV:
                raise ToolError(f"The controller could not be read: {exc.strerror}.") from exc
            raise ToolError("The controller was disconnected.") from exc
        finally:
            if sensors is not None:
                sensors.__exit__()


def _loop(
    pad: Pad,
    device: ev.InputDevice,
    motion: _Motion | None,
    emit: Callable[[PadState], None],
    stop: threading.Event,
    period: float,
) -> None:
    axes = {code: device.axis(code) for code in pad.axes if code <= ev.ABS_HAT2Y}
    values = {code: axis.value for code, axis in axes.items()}
    pressed = device.pressed()
    mapping, sticks, triggers, trackpads = pad.mapping, pad.stick_axes, pad.trigger_axes, pad.trackpad_axes
    # The driver turns this axis round for the first Steam Controller only.
    down = -1.0 if pad.starts_as_mouse else 1.0
    files = [device, *([motion.device] if motion else [])]
    while not stop.is_set():
        due = time.monotonic() + period
        state = PadState(
            {name: (axes[x].centered(values[x]), axes[y].centered(values[y])) for name, (x, y) in sticks.items()},
            {name: axes[code].share(values[code]) for name, code in triggers.items()},
            _pressed(mapping, pressed, values if pad.has_hat else {}),
            {
                name: (axes[x].centered(values[x]), down * axes[y].centered(values[y]))
                for name, (x, y) in trackpads.items()
                if values[x] or values[y]  # both are 0 while nothing touches it
            },
        )
        if motion:
            state.rotation, state.acceleration = motion.vector(_GYRO), motion.vector(_ACCEL)
        emit(state)
        while (left := due - time.monotonic()) > 0 and not stop.is_set():
            ready, _, _ = select.select(files, [], [], left)
            if device in ready:
                for kind, code, value in device.events():
                    if kind == ev.EV_KEY:
                        (pressed.add if value else pressed.discard)(code)
                    elif kind == ev.EV_ABS and code in values:
                        values[code] = value
                    elif kind == 0 and code == ev.SYN_DROPPED:
                        # The queue ran over: ask for everything again.
                        pressed = device.pressed()
                        values = {c: device.axis(c).value for c in axes}
            if motion and motion.device in ready:
                motion.update()


def _pressed(mapping: dict[int, str], pressed: set[int], values: dict[int, int]) -> frozenset[str]:
    names = {mapping[code] for code in pressed if code in mapping}
    x, y = values.get(ev.ABS_HAT0X, 0), values.get(ev.ABS_HAT0Y, 0)
    names |= {name for name, on in (("left", x < 0), ("right", x > 0), ("up", y < 0), ("down", y > 0)) if on}
    return frozenset(names)


def rumble(pad: Pad, stop: threading.Event, dev: Path = DEV_INPUT) -> None:
    """The strong motor, then the weak one, so that each can be told apart."""
    try:
        with ev.InputDevice(dev / pad.event, writable=True) as device:
            for strong, weak in ((1.0, 0.0), (0.0, 1.0)):
                device.rumble(strong, weak, 600)
                if stop.wait(0.9):
                    return
    except OSError as exc:
        raise ToolError(f"The controller does not accept vibration: {exc.strerror}.") from exc
