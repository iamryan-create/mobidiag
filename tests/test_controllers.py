import math
import os
import struct
import threading
import time

import pytest

from mobidiag.gaming import controllers, magnetic, sticks
from mobidiag.gaming import evdev as ev
from mobidiag.models import Status
from mobidiag.system import WINDOWS
from mobidiag.tools import ToolError

pytestmark = pytest.mark.skipif(WINDOWS, reason="reads Linux's input devices; Windows has test_sdl")


def bitmap(bits) -> str:
    """As the kernel writes it: 64-bit words, the highest first."""
    words = [0] * (max(bits, default=0) // 64 + 1)
    for bit in bits:
        words[bit // 64] |= 1 << bit % 64
    return " ".join(f"{word:x}" for word in reversed(words))


DUALSENSE_KEYS = {*range(ev.BTN_SOUTH, ev.BTN_C), *range(ev.BTN_NORTH, ev.BTN_WEST + 1),
                  *range(ev.BTN_TL, ev.BTN_THUMBR + 1)}  # fmt: skip
SIX = {ev.ABS_X, ev.ABS_Y, ev.ABS_Z, ev.ABS_RX, ev.ABS_RY, ev.ABS_RZ}
HAT = {ev.ABS_HAT0X, ev.ABS_HAT0Y}


def add(root, number, name, vendor=0, product=0, keys=(), axes=(), hid="", driver="", bus="0003", props=(), ff=()):
    """An input device below a HID device, as in /sys."""
    hardware = root / "devices" / (hid or f"hid{number}")
    hardware.mkdir(parents=True, exist_ok=True)
    if driver:
        (root / "drivers" / driver).mkdir(parents=True, exist_ok=True)
        if not (hardware / "driver").exists():
            (hardware / "driver").symlink_to(root / "drivers" / driver)
    node = hardware / "input" / f"input{number}"
    for folder in ("id", "capabilities"):
        (node / folder).mkdir(parents=True)
    (node / "device").symlink_to(hardware)
    (node / "name").write_text(name + "\n")
    (node / "uniq").write_text("a0:b1:c2:d3:e4:f5\n")
    (node / "properties").write_text(bitmap(props) + "\n")
    for key, value in (("vendor", f"{vendor:04x}"), ("product", f"{product:04x}"), ("bustype", bus)):
        (node / "id" / key).write_text(value + "\n")
    for key, bits in (("key", keys), ("abs", axes), ("ff", ff)):
        (node / "capabilities" / key).write_text(bitmap(bits) + "\n")
    event = root / "class" / f"event{number}"
    event.mkdir(parents=True)
    (event / "device").symlink_to(node)
    return hardware


@pytest.fixture
def system(tmp_path):
    hid = add(tmp_path, 7, "DualSense Wireless Controller", 0x054C, 0x0CE6, DUALSENSE_KEYS, SIX | HAT, "ds",
              "playstation", "0005", ff={ev.FF_RUMBLE})  # fmt: skip
    add(tmp_path, 8, "DualSense Motion Sensors", 0x054C, 0x0CE6, (), SIX, "ds", props={ev.INPUT_PROP_ACCELEROMETER})
    add(tmp_path, 9, "DualSense Touchpad", 0x054C, 0x0CE6, {0x110, 0x145, 0x14A}, {ev.ABS_X, ev.ABS_Y}, "ds")
    add(tmp_path, 2, "AT keyboard", 1, 1, range(1, 120))
    battery = hid / "power_supply" / "ps-controller-battery-a0"
    battery.mkdir(parents=True)
    (battery / "capacity").write_text("45\n")
    (battery / "status").write_text("Charging\n")
    (hid / "firmware_version").write_text("0x0110002a\n")
    return tmp_path


def test_a_controller_is_found_among_other_devices(system):
    (pad,) = controllers.find(system / "class")
    assert pad.model.name == "DualSense"
    assert pad.model.figure == "dualsense"
    assert (pad.battery, pad.charging, pad.wireless, pad.can_rumble) == (45, True, True, True)
    assert (pad.event, pad.motion, pad.firmware) == ("event7", "event8", "0x0110002a")
    assert pad.stick_axes == {"left": (ev.ABS_X, ev.ABS_Y), "right": (ev.ABS_RX, ev.ABS_RY)}
    assert pad.trigger_axes == {"l2": ev.ABS_Z, "r2": ev.ABS_RZ}
    assert pad.mapping[ev.BTN_WEST] == "west" and pad.label("west") == "Square"
    assert "up" in pad.buttons and pad.buttons[0] == "south"


def test_xbox_letters_are_put_in_their_place(tmp_path):
    add(tmp_path, 1, "Xbox Wireless Controller", 0x045E, 0x0B12, DUALSENSE_KEYS | {ev.KEY_RECORD}, SIX | HAT,
        driver="xpad")  # fmt: skip
    (pad,) = controllers.find(tmp_path / "class")
    # xpad sends BTN_X, the same code as BTN_NORTH, for the button on the left.
    assert pad.label(pad.mapping[ev.BTN_NORTH]) == "X"
    assert pad.label(pad.mapping[ev.BTN_WEST]) == "Y"
    assert pad.model.figure == "xbox-series"


def test_xbox_over_bluetooth_has_its_right_stick_elsewhere(tmp_path):
    axes = {ev.ABS_X, ev.ABS_Y, ev.ABS_Z, ev.ABS_RZ, ev.ABS_GAS, ev.ABS_BRAKE} | HAT
    add(tmp_path, 1, "Xbox Wireless Controller", 0x045E, 0x0B13, DUALSENSE_KEYS, axes, bus="0005")
    (pad,) = controllers.find(tmp_path / "class")
    assert pad.stick_axes["right"] == (ev.ABS_Z, ev.ABS_RZ)
    assert pad.trigger_axes == {"l2": ev.ABS_BRAKE, "r2": ev.ABS_GAS}


def test_the_two_joycons(tmp_path):
    left = {ev.BTN_TL, ev.BTN_TL2, ev.BTN_TR, ev.BTN_TR2, ev.BTN_SELECT, ev.BTN_THUMBL, ev.BTN_Z,
            *range(ev.BTN_DPAD_UP, ev.BTN_DPAD_RIGHT + 1)}  # fmt: skip
    right = {ev.BTN_SOUTH, ev.BTN_EAST, ev.BTN_NORTH, ev.BTN_WEST, ev.BTN_TR, ev.BTN_TR2, ev.BTN_TL, ev.BTN_TL2,
             ev.BTN_START, ev.BTN_MODE, ev.BTN_THUMBR}  # fmt: skip
    add(tmp_path, 1, "Joy-Con (L)", 0x057E, 0x2006, left, {ev.ABS_X, ev.ABS_Y}, driver="nintendo")
    add(tmp_path, 3, "Joy-Con (R)", 0x057E, 0x2007, right, {ev.ABS_RX, ev.ABS_RY}, driver="nintendo")
    a, b = controllers.find(tmp_path / "class")
    assert set(a.stick_axes) == {"left"} and set(b.stick_axes) == {"right"}
    assert a.buttons == ["up", "down", "left", "right", "l1", "l2", "l3", "select", "capture", "sl", "sr"]
    assert "sl" in b.buttons and "l1" not in b.buttons and b.label("east") == "A" and b.label("north") == "X"


def test_unknown_and_virtual_controllers(tmp_path):
    add(tmp_path, 1, "Microsoft X-Box 360 pad 0", 0x28DE, 0x11FF, DUALSENSE_KEYS, SIX)
    add(tmp_path, 2, "Generic   X-Box pad", 0x1234, 0x0001, DUALSENSE_KEYS, SIX, driver="xpad")
    add(tmp_path, 3, "USB Gamepad", 0x0079, 0x0011, range(0x120, 0x12A), {ev.ABS_X, ev.ABS_Y})
    first, second = controllers.find(tmp_path / "class")
    assert (first.model.name, first.model.family) == ("Generic X-Box pad", "xbox")
    assert (second.model.name, second.model.family) == ("USB Gamepad", "generic")


VALVE = 0x28DE
DPAD = set(range(ev.BTN_DPAD_UP, ev.BTN_DPAD_RIGHT + 1))
TRACKPADS = {ev.ABS_HAT0X, ev.ABS_HAT0Y}
STEAM_2015_KEYS = DUALSENSE_KEYS | DPAD | {ev.BTN_THUMB, ev.BTN_THUMB2}
STEAM_2015_AXES = {ev.ABS_X, ev.ABS_Y, ev.ABS_RX, ev.ABS_RY, ev.ABS_HAT2X, ev.ABS_HAT2Y} | TRACKPADS
STEAM_2026_KEYS = STEAM_2015_KEYS | {ev.BTN_BASE, ev.BTN_GRIPL, ev.BTN_GRIPR, ev.BTN_GRIPL2, ev.BTN_GRIPR2}
STEAM_2026_AXES = STEAM_2015_AXES | {ev.ABS_HAT1X, ev.ABS_HAT1Y}


@pytest.mark.parametrize("grips", [{ev.BTN_GEAR_DOWN, ev.BTN_GEAR_UP}, {ev.BTN_GRIPL, ev.BTN_GRIPR}])
def test_the_first_steam_controller(tmp_path, grips):
    """Before and after Linux 6.17, which renamed the buttons on the back."""
    add(tmp_path, 1, "Wireless Steam Controller", VALVE, 0x1142, STEAM_2015_KEYS | grips, STEAM_2015_AXES,
        driver="hid-steam")  # fmt: skip
    (pad,) = controllers.find(tmp_path / "class")
    assert (pad.model.name, pad.link, pad.sensor) == ("Steam Controller (2015)", "Wireless receiver", "")
    # The right trackpad comes in on the axes of a right stick, which it does not have.
    assert set(pad.stick_axes) == {"left"}
    assert pad.trackpad_axes == {"left": (ev.ABS_HAT0X, ev.ABS_HAT0Y), "right": (ev.ABS_RX, ev.ABS_RY)}
    assert pad.trigger_axes == {"l2": ev.ABS_HAT2Y, "r2": ev.ABS_HAT2X}
    assert pad.mapping[ev.BTN_THUMBR] == "rpad" and "r3" not in pad.buttons
    assert {"p1", "p2", "ltouch", "rtouch"} <= set(pad.buttons) and "p3" not in pad.buttons
    assert pad.label("p1") == "Left grip" and pad.label("select") == "Back"
    assert not pad.starts_as_mouse


@pytest.mark.parametrize("product, link", [(0x1302, "USB"), (0x1304, "Puck"), (0x1305, "Steam Machine")])
def test_the_second_steam_controller(tmp_path, product, link):
    add(tmp_path, 1, "Steam Controller", VALVE, product, STEAM_2026_KEYS, STEAM_2026_AXES, driver="hid-steam",
        ff={ev.FF_RUMBLE})  # fmt: skip
    (pad,) = controllers.find(tmp_path / "class")
    assert (pad.model.figure, pad.link, pad.sensor) == ("steam-2026", link, magnetic.TMR)
    assert set(pad.stick_axes) == {"left", "right"} and set(pad.trackpad_axes) == {"left", "right"}
    assert {"p1", "p2", "p3", "p4", "quick", "lpad", "rpad", "l3", "r3"} <= set(pad.buttons)
    assert [pad.label(b) for b in ("p1", "p2", "p3", "p4")] == ["L4", "R4", "L5", "R5"]
    assert pad.label(pad.mapping[ev.BTN_NORTH]) == "X" and pad.label(pad.mapping[ev.BTN_WEST]) == "Y"
    assert pad.starts_as_mouse and pad.can_rumble


def test_the_back_buttons_of_a_deck_on_an_older_system(tmp_path):
    keys = STEAM_2015_KEYS | {ev.BTN_BASE, *range(ev.BTN_TRIGGER_HAPPY1, ev.BTN_TRIGGER_HAPPY1 + 4)}
    add(tmp_path, 1, "Steam Deck", VALVE, 0x1205, keys, STEAM_2026_AXES, driver="hid-steam")
    (pad,) = controllers.find(tmp_path / "class")
    assert {"p1", "p2", "p3", "p4"} <= set(pad.buttons) and pad.link == "Built in"


def hid(root, name, driver=""):
    device = root / "hid" / name
    device.mkdir(parents=True)
    if driver:
        (root / "drivers" / driver).mkdir(parents=True, exist_ok=True)
        (device / "driver").symlink_to(root / "drivers" / driver)


def why(tmp_path, pads=(), steam=False):
    process = tmp_path / "proc" / "77"
    process.mkdir(parents=True, exist_ok=True)
    (process / "comm").write_text("steam\n" if steam else "steamwebhelper\n")
    return controllers.unread(list(pads), tmp_path / "hid", tmp_path / "proc", "7.2.4-arch1")


def test_steam_keeps_its_controller(tmp_path):
    hid(tmp_path, "0003:28DE:1102.0001", "hid-steam")
    hid(tmp_path, "0003:28DE:1102.0002", "hid-generic")
    hid(tmp_path, "0003:046D:C52B.0003", "logitech")
    (one,) = why(tmp_path, steam=True)
    assert one.model.figure == "steam-2015" and "Close Steam" in one.reason
    assert "Reconnect" in why(tmp_path)[0].reason


def test_a_controller_without_a_driver_says_so(tmp_path):
    hid(tmp_path, "0003:28DE:1302.0001", "hid-generic")
    (one,) = why(tmp_path)
    assert "7.2.4-arch1" in one.reason and "Linux 7.3" in one.reason


def test_an_empty_receiver_and_one_in_use(tmp_path):
    hid(tmp_path, "0003:28DE:1142.0001", "hid-steam")
    assert "Turn the controller on" in why(tmp_path)[0].reason
    add(tmp_path, 1, "Wireless Steam Controller", VALVE, 0x1142, STEAM_2015_KEYS, STEAM_2015_AXES)
    assert why(tmp_path, controllers.find(tmp_path / "class")) == []
    assert controllers.unread([], tmp_path / "nowhere", tmp_path / "proc") == []


def test_magnetic_sticks_are_known_by_model():
    assert magnetic.sensor(0x3537, 0x1010) == magnetic.HALL  # GameSir G7 SE
    assert magnetic.sensor(0x2DC8, 0x310B) == magnetic.TMR  # 8BitDo Ultimate 2 Wireless
    assert magnetic.sensor(0x054C, 0x0CE6) == ""
    assert set(magnetic.MAGNETIC.values()) <= set(magnetic.NAMES)


class FakeDevice(ev.InputDevice):
    """Events come through a pipe; the answers to the kernel's requests are given."""

    axes: dict = {}
    keys: set = set()

    def __init__(self, path, writable=False):
        self.path = path
        self.fd, self.feed = os.pipe2(os.O_NONBLOCK)
        self.opened[path.name] = self

    def __exit__(self, *_):
        os.close(self.fd)
        os.close(self.feed)

    def axis(self, code):
        return self.axes[self.path.name][code]

    def pressed(self):
        return set(self.keys)

    def send(self, *events):
        os.write(self.feed, b"".join(ev.EVENT.pack(0, 0, *event) for event in events))


def run_watch(pad, device_class, act, monkeypatch):
    monkeypatch.setattr(controllers.ev, "InputDevice", device_class)
    stop, states = threading.Event(), []
    thread = threading.Thread(target=controllers.watch, args=(pad, states.append, stop), kwargs={"period": 0.01})
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not states and time.monotonic() < deadline:
            time.sleep(0.005)
        act(device_class.opened, states)
    finally:
        stop.set()
        thread.join(5)
    return states


def test_what_the_player_does_is_passed_on(system, monkeypatch):
    (pad,) = controllers.find(system / "class")
    byte, hat = ev.Axis(128, 0, 255), ev.Axis(0, -1, 1)

    class Device(FakeDevice):
        opened = {}
        axes = {
            "event7": {**dict.fromkeys(SIX, byte), ev.ABS_Z: ev.Axis(0, 0, 255), **dict.fromkeys(HAT, hat)},
            "event8": {**dict.fromkeys(SIX, ev.Axis(0, -32768, 32767, resolution=8192))},
        }
        keys = {ev.BTN_TL}

    def act(opened, states):
        opened["event7"].send(
            (ev.EV_KEY, ev.BTN_SOUTH, 1), (ev.EV_KEY, ev.BTN_TL, 0), (ev.EV_ABS, ev.ABS_X, 0),
            (ev.EV_ABS, ev.ABS_Z, 255), (ev.EV_ABS, ev.ABS_HAT0Y, -1), (0, 0, 0),
        )  # fmt: skip
        opened["event8"].send((ev.EV_ABS, ev.ABS_Z, 8192))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not (states[-1].acceleration or (0, 0, 0))[2]:
            time.sleep(0.005)
        time.sleep(0.05)

    states = run_watch(pad, Device, act, monkeypatch)
    assert states[0].pressed == {"l1"}
    last = states[-1]
    assert last.pressed == {"south", "up"}
    assert last.sticks["left"][0] == -1 and abs(last.sticks["left"][1]) < 0.01
    assert last.triggers["l2"] == 1
    assert last.acceleration == (0, 0, 1)


@pytest.mark.parametrize("product, turned", [(0x1102, False), (0x1302, True)])
def test_a_finger_on_a_trackpad_is_no_arrow(tmp_path, monkeypatch, product, turned):
    add(tmp_path, 1, "Steam Controller", VALVE, product, STEAM_2026_KEYS, STEAM_2026_AXES, driver="hid-steam")
    (pad,) = controllers.find(tmp_path / "class")

    class Device(FakeDevice):
        opened = {}
        axes = {"event1": {code: ev.Axis(0, -32767, 32767) for code in STEAM_2026_AXES}}

    def slide(opened, states):
        opened["event1"].send((ev.EV_ABS, ev.ABS_HAT0X, 16384), (ev.EV_ABS, ev.ABS_HAT0Y, -32767), (0, 0, 0))
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not states[-1].trackpads:
            time.sleep(0.005)

    states = run_watch(pad, Device, slide, monkeypatch)
    assert states[0].trackpads == {} and states[-1].pressed == frozenset()
    x, y = states[-1].trackpads["left"]
    # The driver counts upwards on the newer controllers.
    assert x == pytest.approx(0.5, abs=0.01) and y == pytest.approx(1 if turned else -1)


def test_a_full_queue_makes_it_ask_again(system, monkeypatch):
    (pad,) = controllers.find(system / "class")
    pad.motion = ""

    class Device(FakeDevice):
        opened = {}
        axes = {"event7": {c: ev.Axis(0, 0, 255) if c in SIX else ev.Axis(0, -1, 1) for c in SIX | HAT}}

    def act(opened, states):
        Device.keys = {ev.BTN_START}
        opened["event7"].send((0, ev.SYN_DROPPED, 0))
        time.sleep(0.1)

    assert run_watch(pad, Device, act, monkeypatch)[-1].pressed == {"start"}


def test_errors_are_explained(system, tmp_path):
    (pad,) = controllers.find(system / "class")
    with pytest.raises(ToolError, match="disconnected"):
        controllers.watch(pad, print, threading.Event(), dev=tmp_path / "none")
    with pytest.raises(ToolError, match="vibration"):
        controllers.rumble(pad, threading.Event(), dev=tmp_path / "none")
    assert not controllers.readable(pad, tmp_path / "none")


def test_the_vibration_request(monkeypatch, tmp_path):
    sent = []

    def ioctl(fd, request, data):
        sent.append((request, bytes(data)))
        struct.pack_into("h", data, 2, 3)

    monkeypatch.setattr(ev.fcntl, "ioctl", ioctl)
    node = tmp_path / "event0"
    node.touch()
    with ev.InputDevice(node, writable=True) as device:
        assert device.rumble(1.0, 0.5, 600) == 3
    request, effect = sent[0]
    assert request == 0x40304580 and len(effect) == 48  # EVIOCSFF on 64-bit Linux
    assert struct.unpack_from("<HhH", effect) == (0x50, -1, 0)
    assert struct.unpack_from("<HH", effect, 10) == (600, 0)
    assert struct.unpack_from("<HH", effect, 16) == (0xFFFF, 0x7FFF)
    assert ev.EVENT.unpack(node.read_bytes()) == (0, 0, ev.EV_FF, 3, 1)


# --- the sticks ---


def rest(x, y, jitter=0.004):
    measured = sticks.Rest()
    for i in range(100):
        measured.add(x + (jitter if i % 2 else -jitter), y)
    return measured


@pytest.mark.parametrize(
    ("x", "y", "status", "words"),
    [
        (0.01, 0.0, Status.OK, "No drift"),
        (-0.08, 0.0, Status.WARNING, "drifts slightly"),
        (0.0, -0.2, Status.CRITICAL, "It drifts"),
        (0.9, 0.0, Status.UNKNOWN, "held"),
    ],
)
def test_drift(x, y, status, words):
    verdict = rest(x, y).verdict()
    assert verdict.status is status and words in verdict.title


def test_drift_names_the_side_and_a_dead_zone_that_hides_it():
    measured = rest(-0.08, 0.0, 0.002)
    assert measured.direction() == "to the left"
    assert "8%, to the left" in measured.verdict().detail
    assert measured.dead_zone == pytest.approx(0.11)
    assert rest(0.0, -0.2).direction() == "upwards"
    assert "20%, upwards" in rest(0.0, -0.2, 0).verdict().detail


def circle(reach):
    import math

    measured = sticks.Range()
    for degree in range(0, 360, 2):
        angle = math.radians(degree)
        r = reach(degree)
        measured.add(r * math.cos(angle), r * math.sin(angle))
    return measured


def test_the_edge():
    assert circle(lambda d: 1.0).verdict().status is Status.OK
    assert circle(lambda d: 0.85 if 80 < d < 130 else 1.0).verdict().status is Status.WARNING
    assert circle(lambda d: 0.77 if 80 < d < 130 else 1.0).verdict().status is Status.CRITICAL
    half = circle(lambda d: 1.0 if d < 260 else 0.0)
    assert half.verdict().title == "Not all round" and not half.complete
    assert circle(lambda d: 1.0 if d < 90 else 0.0).verdict().status is Status.UNKNOWN


def test_magnetic_sticks_do_not_wear():
    rest = sticks.Rest([(0.09, 0.0)] * 3)
    assert rest.verdict().title == "It drifts slightly" and "calibrate" not in rest.verdict().detail
    verdict = rest.verdict("Hall effect")
    assert verdict.status is Status.WARNING and verdict.title == "It rests a little off centre"
    assert "Hall effect sensors do not wear: calibrate" in verdict.detail
    assert "no contacts that wear" in sticks.Rest([(0.01, 0.0)]).verdict("TMR").detail


def test_a_quick_finger_leaves_no_gaps():
    surface = sticks.Surface()
    surface.add(-1, -1)
    surface.add(1, -1)
    assert surface.touched == set(range(sticks.CELLS))
    surface.lift()
    surface.add(1, 1)
    assert surface.touched == {*range(sticks.CELLS), sticks.CELLS**2 - 1}
    assert surface.coverage == 9 / 64


def test_a_round_trackpad_has_no_corners():
    surface = sticks.Surface(round=True)
    assert 0 not in surface.cells and len(surface.cells) < 64
    for step in range(400):  # as far out as a finger gets on a round one
        angle, r = step / 400 * 2 * 3.14159, 1 - (step % 5) / 5
        surface.lift()
        surface.add(r * math.cos(angle), r * math.sin(angle))
    assert surface.coverage > 0.9
