"""The drawing of every keyboard, the test of its keys, and finding keyboards on Linux and Windows."""

import re
from pathlib import Path

import pytest

from mobidiag import keyboards, keymap
from mobidiag.gaming import evdev as ev
from mobidiag.system import WINDOWS

KOTLIN = Path(__file__).parent.parent / "android/app/src/main/kotlin/io/github/iamryan_create/mobidiag/Keymap.kt"
KEYS = {*range(1, 89), *range(96, 128)}


@pytest.mark.parametrize("size", keymap.SIZES)
@pytest.mark.parametrize("language", keymap.LANGUAGES)
def test_every_drawing_is_whole(language, size):
    keys = keymap.plan(language, size)
    codes = [key.code for key in keys]
    assert len(set(codes)) == len(codes)
    said = keymap.LANGUAGES[language]
    assert len(said.plain) == len(said.shifted) == len(keymap.TYPING) == 48
    for index, a in enumerate(keys):
        for b in keys[index + 1 :]:
            assert (a.x + a.width <= b.x + 0.01 or b.x + b.width <= a.x + 0.01
                    or a.y + a.height <= b.y + 0.01 or b.y + b.height <= a.y + 0.01), (a, b)  # fmt: skip
    width, _ = keymap.extent(keys)
    assert width == pytest.approx({keymap.FULL: 22.7, keymap.TENKEYLESS: 18.35, keymap.COMPACT: 15}[size])
    assert (keymap.KEY_102ND in codes) is said.iso
    assert all(key.text or key.code == keymap.SPACE for key in keys)


def test_the_number_of_keys_and_their_names():
    assert len(keymap.plan("it")) == 101 and len(keymap.plan("us")) == 100
    drawn = {key.code for size in keymap.SIZES for key in keymap.plan("it", size)}
    assert not drawn & {keymap.SYSRQ, keymap.SCROLLLOCK, keymap.PAUSE, keymap.RIGHTMETA}, "the system keeps them"
    assert keymap.name(39, "it") == "ò" and keymap.name(21, "de") == "Z" and keymap.name(16, "fr") == "A"
    assert keymap.name(76) == "Keypad 5" and keymap.name(183) == "F13" and keymap.name(700) == "Key 700"
    assert keymap.name(87) == "F11" and keymap.name(100) == "Right Alt" and keymap.name(104) == "Page Up"
    assert [keymap.language_of(x) for x in ("it_IT", "en_GB", "en_US", "de_CH", "ja_JP", "")] == [
        "it", "uk", "us", "de", "us", "us"]  # fmt: skip


@pytest.mark.skipif(not KOTLIN.exists(), reason="without the Android application")
def test_the_android_app_prints_the_same_on_its_keys():
    text = KOTLIN.read_text(encoding="utf-8")
    found = {}
    for line in re.findall(r"^        \w\w\((\".*)\),$", text, re.MULTILINE):
        parts = [re.sub(r"\\(.)", r"\1", part) for part in re.findall(r'"((?:[^"\\]|\\.)*)"', line)]
        title, texts = parts[0], "".join(parts[1:])
        found[title] = texts[:48], texts[48:]
    assert found == {said.name: (said.plain, said.shifted) for said in keymap.LANGUAGES.values()}


def test_the_numbers_of_both_systems_meet():
    drawn = {key.code for key in keymap.plan("it")}
    assert {keymap.from_linux(code + 8) for code in drawn} == drawn
    assert keymap.from_linux(0) == keymap.from_linux(8) == 0
    # Every key of the drawing can come from Windows, in the way of old and of new versions of Qt.
    for mark in (0x100, 0xE000):
        sent = {keymap.from_windows(low | high) for low in range(1, 0x80) for high in (0, mark)}
        assert drawn <= sent
        assert keymap.from_windows(0x1C) == keymap.ENTER and keymap.from_windows(0x1C | mark) == keymap.KPENTER
        assert keymap.from_windows(0x45) == keymap.PAUSE and keymap.from_windows(0x45 | mark) == keymap.NUMLOCK
        assert keymap.from_windows(0x37) == keymap.KPASTERISK and keymap.from_windows(0x37 | mark) == keymap.SYSRQ
        assert keymap.from_windows(0x48) == 72 and keymap.from_windows(0x48 | mark) == keymap.UP
    assert keymap.from_windows(0x64) == 183 and keymap.from_windows(0x6E) == 193 and keymap.from_windows(0x76) == 194
    assert keymap.from_windows(0x7F) == 0


def test_a_key_that_comes_back_too_soon_bounces():
    test = keyboards.KeyTest()
    test.press(30, 1000)
    test.press(30, 1005)  # the same press, told twice
    test.release(30, 1060)
    test.press(30, 1160)  # a quick finger
    test.release(30, 1200)
    assert not test.bounced
    test.press(30, 1200 + keyboards.BOUNCE - 1)
    assert test.bounced == {30: 1}
    test.press(31, 1300)
    test.press(32, 1310)
    assert test.most == 3
    test.let_go()
    assert not test.pressed and test.tried == {30, 31, 32}
    test.press(31, 2000)
    test.release(31, 2050)
    test.release(keymap.SYSRQ, 2400)
    assert list(test._released) == [keymap.SYSRQ], "older times would tell the order of the keys"
    assert keymap.SYSRQ in test.tried, "of Print Screen only the end is told"


# --- Linux ---


def bitmap(bits) -> str:
    words = [0] * (max(bits, default=0) // 64 + 1)
    for bit in bits:
        words[bit // 64] |= 1 << bit % 64
    return " ".join(f"{word:x}" for word in reversed(words))


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")


def add(root, number, name, place, bus, vendor=0, product=0, keys=KEYS, unique=""):
    """An input device where ``place`` says, as in /sys."""
    node = root / "devices" / place / "input" / f"input{number}"
    for file, text in {"name": name, "uniq": unique, "id/vendor": f"{vendor:04x}", "id/product": f"{product:04x}",
                       "id/bustype": bus, "capabilities/key": bitmap(keys)}.items():  # fmt: skip
        write(node / file, text)
    (node / "device").symlink_to(root / "devices" / place)
    event = root / "class" / f"event{number}"
    event.mkdir(parents=True)
    (event / "device").symlink_to(node)


def usb(root, port, vendor, maker, protocols, interval="1ms"):
    device = root / "devices" / port
    write(device / "idVendor", f"{vendor:04x}")
    write(device / "manufacturer", maker)
    for number, protocol in enumerate(protocols):
        part = device / f"{port}:1.{number}"
        for file, text in {"bInterfaceNumber": f"{number:02}", "bInterfaceClass": "03",
                           "bInterfaceProtocol": protocol, f"ep_8{number + 1}/interval": interval}.items():  # fmt: skip
            write(part / file, text)
    return port


@pytest.mark.skipif(WINDOWS, reason="Linux's input devices")
def test_keyboards_among_what_else_has_keys(tmp_path):
    write(tmp_path / "dmi/chassis_type", "10")
    add(tmp_path, 0, "Power Button", "acpi/power", "0019", keys={116})
    add(tmp_path, 1, "AT Translated Set 2 keyboard", "i8042/serio0", "0011", 1, 1)
    usb(tmp_path, "1-2", 0x3434, "Keychron", ("01", "00"))
    add(tmp_path, 2, "Keychron Keychron K2", "1-2/1-2:1.0/0003:3434:0220.0001", "0003", 0x3434, 0x0220)
    add(tmp_path, 3, "Keychron Keychron K2 Keyboard", "1-2/1-2:1.1/0003:3434:0220.0002", "0003", 0x3434, 0x0220)
    usb(tmp_path, "1-3", 0x1532, "Razer", ("02", "01"), "125us")
    add(tmp_path, 4, "Razer Basilisk", "1-3/1-3:1.1/0003:1532:0099.0003", "0003", 0x1532, 0x0099)
    usb(tmp_path, "1-4", 0x046D, "Logitech", ("01",), "8ms")
    add(tmp_path, 5, "Logitech USB Receiver", "1-4/1-4:1.0/0003:046D:C548.0004", "0003", 0x046D, 0xC548)
    # Bluetooth LE comes from a program too, but it is a real one. A remapper is not.
    add(tmp_path, 10, "MX Keys", "virtual/misc/uhid/0005:046D:B35B.0005", "0005", 0x046D, 0xB35B, unique="c1:d2")
    write(tmp_path / "devices/virtual/misc/uhid/0005:046D:B35B.0005/power_supply/hid-c1-battery/capacity", "55")
    write(tmp_path / "devices/virtual/misc/uhid/0005:046D:B35B.0005/power_supply/hid-c1-battery/status", "Charging")
    add(tmp_path, 11, "keyd virtual keyboard", "virtual", "0003", 0x0FAC, 0x0ADE)
    add(tmp_path, 12, "Steam Controller", "x/y", "0003", 0x28DE, 0x1102)

    found = {k.name: k for k in keyboards.linux(tmp_path / "class", tmp_path / "dmi")}
    assert list(found) == ["Built-in keyboard", "Keychron K2", "Logitech USB Receiver", "MX Keys"]
    keychron, mx = found["Keychron K2"], found["MX Keys"]
    assert (keychron.link, keychron.maker, keychron.rate) == ("USB", "Keychron", 1000)
    assert (mx.link, mx.battery, mx.charging, mx.rate) == ("Bluetooth", "55%", True, 0)
    assert found["Logitech USB Receiver"].link == "Wireless receiver" and found["Logitech USB Receiver"].rate == 125
    assert found["Built-in keyboard"].link == "Built in"
    write(tmp_path / "dmi/chassis_type", "3")
    assert keyboards.linux(tmp_path / "class", tmp_path / "dmi")[0].name == "PS/2 keyboard"
    assert ev.parse_bitmap(bitmap(KEYS)) == KEYS


# --- Windows ---

GUID = "#{884b96c3-56ef-11d1-bc8c-00a0c91405dd}"


def test_keyboards_on_windows():
    names = {"c31c": "USB Keyboard", "0099": "Basilisk", "c548": "USB  Receiver"}
    found = keyboards.choose_windows(
        [
            r"\\?\ACPI#MSFT0001#4&2f&0" + GUID,
            r"\\?\HID#VID_046D&PID_C31C&MI_00#8&1&0&0000" + GUID,
            r"\\?\HID#VID_046D&PID_C31C&MI_01&Col02#8&2&0&0001" + GUID,
            r"\\?\HID#VID_1532&PID_0099&MI_01&Col01#8&3&0&0000" + GUID,
            r"\\?\HID#VID_046D&PID_C548&MI_00#8&4&0&0000" + GUID,
            r"\\?\HID#{00001812-0000-1000-8000-00805f9b34fb}_Dev_VID&02046d_PID&b35b_REV&0011_c1d2#9&1&0&0000" + GUID,
            r"\\?\HID#{00001124-0000-1000-8000-00805f9b34fb}_VID&000204e8_PID&7021&Col01#8&5&0&0000" + GUID,
            r"\\?\Root#RDP_KBD#0000" + GUID,
            r"\\?\HID#VID_28DE&PID_1102&MI_00#8&6&0&0000" + GUID,
        ],
        [r"\\?\HID#VID_1532&PID_0099&MI_00#7&3&0&0000#{378de44c}", r"\\?\HID#VID_046D&PID_C548&MI_01#7&4#{378de44c}"],
        lambda path: next((name for product, name in names.items() if product in path.lower()), ""),
    )
    assert sorted((k.name, k.link, f"{k.vendor:04x}:{k.product:04x}") for k in found) == [
        ("Bluetooth keyboard", "Bluetooth", "046d:b35b"),
        ("Bluetooth keyboard", "Bluetooth", "04e8:7021"),
        ("Built-in keyboard", "Built in", "0000:0000"),
        ("USB Keyboard", "USB", "046d:c31c"),
        ("USB Receiver", "Wireless receiver", "046d:c548"),
    ]


@pytest.mark.skipif(not WINDOWS, reason="asks Windows itself")
def test_windows_answers():
    assert isinstance(keyboards.find(), list)
