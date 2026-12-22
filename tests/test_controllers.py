import os
import struct
import threading
import time

import pytest

from mobidiag.gaming import controllers, sticks
from mobidiag.gaming import evdev as ev
from mobidiag.models import Status
from mobidiag.tools import ToolError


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
