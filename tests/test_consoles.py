import os
import shutil
import socket
import stat
import struct
import threading
import time
from pathlib import Path, PurePosixPath

import pytest

from mobidiag.gaming import cards, copying, deck, models, mtp, network, switch
from mobidiag.models import Status
from mobidiag.net import Cancelled
from mobidiag.system import WINDOWS
from mobidiag.tools import ToolError

linux_only = pytest.mark.skipif(WINDOWS, reason="needs Linux")

NOTHING = lambda *_: None  # noqa: E731


# --- models ---


@pytest.mark.parametrize(
    ("serial", "model"),
    [
        ("XAW10012345678", "switch"),
        ("XKJ70012345678", "switch-2019"),
        ("XJE10012345678", "switch-lite"),
        ("XTW10012345678", "switch-oled"),
        ("HAE10012345678", "switch-2"),
        ("000000000001", ""),
        ("", ""),
    ],
)
def test_a_switch_is_told_by_its_serial(serial, model):
    assert models.switch_from_serial(serial) == model


def test_every_model_belongs_to_a_family():
    assert {m.family for m in models.MODELS.values()} == set(models.FAMILIES)
    assert [m.id for m in models.in_family("ps4")] == ["ps4", "ps4-slim", "ps4-pro"]


# --- network ---

PS5 = (
    b"HTTP/1.1 200 Ok\nhost-id:0011AABBCCDD\nhost-type:PS5\nhost-name:Living room\nhost-request-port:9295\n"
    b"device-discovery-protocol-version:00030010\nsystem-version:11600008\nrunning-app-name:A Game: Part II\n"
    b"running-app-titleid:PPSA00000\n"
)


def test_playstation_answers():
    console = network.parse_playstation(PS5, "192.0.2.7")
    assert (console.family, console.name, console.status, console.active) == ("ps5", "Living room", "On", True)
    assert console.facts == {"System software": "11.60", "Running now": "A Game: Part II", "Address": "192.0.2.7"}
    assert console.key == "ps5:0011AABBCCDD" and console.model == ""
    asleep = network.parse_playstation(
        b"HTTP/1.1 620 Server Standby\nhost-type:PS4\nhost-name:PS4\nsystem-version:12020001\n\0", "192.0.2.8"
    )
    assert (asleep.family, asleep.status, asleep.active) == ("ps4", "Rest mode", False)
    for junk in (b"", b"\0\xff", b"NOTIFY * HTTP/1.1\n"):
        assert network.parse_playstation(junk, "x") is None


def xbox_answer(kind=1, name="Den", identifier="1234"):
    def text(value):
        return struct.pack(">H", len(value)) + value.encode() + b"\0"

    body = struct.pack(">IH", 1, kind) + text(name) + text(identifier) + struct.pack(">IH", 0, 0)
    return struct.pack(">HHH", 0xDD01, len(body), 2) + body


def test_xbox_answers():
    console = network.parse_xbox(xbox_answer(), "192.0.2.9")
    assert (console.family, console.name, console.key) == ("xbox", "Den", "xbox:1234")
    assert network.parse_xbox(xbox_answer(kind=8), "x") is None
    whole = xbox_answer()
    for end in range(len(whole)):
        network.parse_xbox(whole[:end], "x")  # cut short: no answer, no crash
    assert network.XBOX_QUESTION == bytes.fromhex("dd00000a000000000000000800000002")


def test_discovery_over_a_real_socket(monkeypatch):
    servers = {}
    for name in ("ps", "xbox"):
        servers[name] = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        servers[name].bind(("127.0.0.1", 0))
        servers[name].settimeout(5)
    port, other = (servers[n].getsockname()[1] for n in ("ps", "xbox"))
    monkeypatch.setattr(network, "PS5_PORT", port)
    monkeypatch.setattr(network, "_PS_PROTOCOL", {port: "00030010", network.PS4_PORT: "00020020"})
    monkeypatch.setattr(network, "XBOX_PORT", other)
    asked = []

    def answer(name, reply):
        question, address = servers[name].recvfrom(1024)
        asked.append(question)
        servers[name].sendto(reply, address)

    threads = [threading.Thread(target=answer, args=a) for a in (("ps", PS5), ("xbox", xbox_answer()))]
    for thread in threads:
        thread.start()
    found = network.discover(seconds=1.0, targets=["127.0.0.1"])
    for thread in threads:
        thread.join()
    assert [c.family for c in found] == ["ps5", "xbox"]
    assert b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030010\n\0" in asked


# --- cards ---


def sfo(fields: dict) -> bytes:
    keys, values, index = b"", b"", b""
    for name, value in sorted(fields.items()):
        raw = struct.pack("<I", value) if isinstance(value, int) else value.encode() + b"\0"
        kind = 0x0404 if isinstance(value, int) else 0x0204
        index += struct.pack("<HHIII", len(keys), kind, len(raw), len(raw) + 4, len(values))
        keys += name.encode() + b"\0"
        values += raw + bytes(4)
    start = 20 + len(index)
    return struct.pack("<4s4I", b"\0PSF", 0x101, start, start + len(keys), len(fields)) + index + keys + values


def put(path: Path, data: bytes = b"x" * 10) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def mounts(tmp_path, *lines) -> Path:
    table = tmp_path / "mounts"
    table.write_text("".join(f"{line}\n" for line in lines))
    return table


def as_mounted(path: Path, kind="vfat") -> str:
    return f"/dev/sdb1 {str(path).replace(' ', chr(92) + '040')} {kind} rw 0 0"


def test_a_psp_and_its_saves(tmp_path):
    root = tmp_path / "MY PSP"
    folder = root / "PSP" / "SAVEDATA"
    put(folder / "ULES00001DATA" / "PARAM.SFO", sfo({"TITLE": "Racer™", "SAVEDATA_TITLE": "Slot 1", "CATEGORY": "MS"}))
    put(folder / "ULES00001DATA" / "ICON0.PNG")
    put(folder / "BROKEN" / "PARAM.SFO", b"\0PSF" + b"\xff" * 30)
    put(root / "PICTURE" / "a.jpg")
    table = mounts(tmp_path, as_mounted(root), "/dev/sda1 / ext4 rw 0 0", as_mounted(tmp_path / "gone"))
    (console,) = cards.find(table)
    card = console.contents
    assert (console.family, console.link, console.key) == ("psp", "card", f"psp:{root}")
    assert {(s.title, s.detail) for s in card.saves} == {("Racer™", "Slot 1"), ("BROKEN", "")}
    assert [p.id for p in card.parts] == ["saves", "photos"]
    assert card.total > card.free > 0

    out = tmp_path / "out"
    saves, photos = card.parts
    where, result = cards.copy_part(card, saves, out, NOTHING, threading.Event(), now=0)
    assert result.copied == 3 and where.name.startswith("Saved games 19")
    assert (where / "PSP" / "SAVEDATA" / "ULES00001DATA" / "ICON0.PNG").read_bytes() == b"x" * 10
    assert cards.copy_part(card, photos, out, NOTHING, threading.Event())[1].copied == 1
    assert cards.copy_part(card, photos, out, NOTHING, threading.Event())[1].skipped == 1
    shutil.rmtree(root)
    with pytest.raises(ToolError, match="no longer connected"):
        cards.copy_part(card, photos, out, NOTHING, threading.Event())


def test_a_3ds_card(tmp_path):
    root = tmp_path / "SD"
    title = root / "Nintendo 3DS" / "aa" / "bb" / "title" / "00040000" / "00030800"
    put(title / "data" / "00000001.sav")
    put(title / "content" / "00000000.app", b"x" * 5000)
    put(root / "Nintendo 3DS" / "aa" / "bb" / "extdata" / "0" / "1" / "2")
    put(root / "3ds" / "Checkpoint" / "saves" / "Game" / "main")
    put(root / "DCIM" / "100NIN03" / "HNI_0001.JPG")
    (console,) = cards.find(mounts(tmp_path, as_mounted(root)))
    assert console.family == "3ds"
    assert [(p.id, p.files, p.bytes) for p in console.contents.parts] == [
        ("saves", 2, 20),
        ("exports", 1, 10),
        ("photos", 1, 10),
    ]
    assert "same console" in console.contents.parts[0].note


def test_a_switch_card_and_an_ordinary_one(tmp_path):
    put(tmp_path / "card" / "Nintendo" / "Album" / "2026" / "01" / "02" / "a.jpg")
    put(tmp_path / "usb" / "Nintendo" / "notes.txt")
    table = mounts(tmp_path, as_mounted(tmp_path / "card", "exfat"), as_mounted(tmp_path / "usb"))
    (console,) = cards.find(table)
    assert console.family == "switch" and [p.id for p in console.contents.parts] == ["photos"]


def test_damaged_tables_are_refused():
    good = sfo({"TITLE": "A", "PARENTAL_LEVEL": 3})
    assert cards.parse_sfo(good) == {"TITLE": "A", "PARENTAL_LEVEL": 3}
    for end in range(len(good)):
        try:
            cards.parse_sfo(good[:end])
        except ValueError:
            pass


def test_copies_stay_inside_and_replace_nothing(tmp_path):
    def item(name, data):
        return copying.Item(PurePosixPath(name), len(data), lambda p: p.write_bytes(data) and None, 1000.0)

    for name in ("../a", "/etc/a", "a/../../b", ""):
        with pytest.raises(ToolError):
            copying.inside(tmp_path, PurePosixPath(name))
    stop = threading.Event()
    assert copying.copy([item("a/b.jpg", b"123")], tmp_path, NOTHING, stop).copied == 1
    assert copying.copy([item("a/b.jpg", b"12345")], tmp_path, NOTHING, stop).copied == 1
    assert copying.copy([item("a/b.jpg", b"12345")], tmp_path, NOTHING, stop).skipped == 1
    assert (tmp_path / "a" / "b.jpg").read_bytes() == b"123"
    assert (tmp_path / "a" / "b (2).jpg").read_bytes() == b"12345"
    assert (tmp_path / "a" / "b.jpg").stat().st_mtime == 1000
    short = copying.Item(PurePosixPath("c"), 9, lambda p: p.write_bytes(b"1") and None)
    assert copying.copy([short], tmp_path, NOTHING, stop).failed == 1
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a"]
    with pytest.raises(ToolError, match="not enough room"):
        copying.copy([copying.Item(PurePosixPath("d"), 1 << 60, NOTHING)], tmp_path, NOTHING, stop)
    stop.set()
    with pytest.raises(Cancelled):
        copying.copy([item("e", b"1")], tmp_path, NOTHING, stop)


# --- a Switch over USB ---


def text(value: str) -> bytes:
    return bytes([len(value) + 1]) + (value + "\0").encode("utf-16-le") if value else b"\0"


class FakeSwitch:
    """Answers like a console, packet by packet, ending a block that fills its last packet with an empty one."""

    def __init__(self, files, packet=512, split_header=False):
        self.packet, self.split = packet, split_header
        self.packets, self.log = [], []
        self.tree = {mtp.ROOT: [1], 1: [2, 3]}
        self.objects = {
            1: ("Some Game", 0, True),
            2: ("a.jpg", len(files[0]), False),
            3: ("b.mp4", len(files[1]), False),
        }
        self.data = {2: files[0], 3: files[1]}

    def write(self, data):
        size, kind, code, number = struct.unpack_from("<IHHI", data)
        assert size == len(data) and kind == mtp.COMMAND
        arguments = struct.unpack_from(f"<{(size - 12) // 4}I", data, 12)
        self.log.append((code, number, arguments))
        body = self.answer(code, arguments)
        if body is not None:
            self.queue(struct.pack("<IHHI", 12 + len(body), mtp.DATA, code, number), body)
        self.queue(struct.pack("<IHHI", 12, mtp.RESPONSE, mtp.OK, number), b"")

    def queue(self, header, body):
        blocks = [header, body] if self.split and body else [header + body]
        for block in blocks:
            for start in range(0, len(block), self.packet):
                self.packets.append(block[start : start + self.packet])
        if body and len(blocks[-1]) % self.packet == 0:
            self.packets.append(b"")

    def answer(self, code, arguments):
        if code == mtp.GET_DEVICE_INFO:
            lists = b"".join(struct.pack("<I2H", 2, 1, 2) for _ in range(5))
            return (
                struct.pack("<HIH", 100, 6, 100)
                + text("")
                + b"\0\0"
                + lists
                + b"".join(map(text, ("Nintendo", "Nintendo Switch", "1.0", "XTW10012345678")))
            )
        if code == mtp.GET_STORAGE_IDS:
            return struct.pack("<3I", 2, 0x10001, 0x20000)
        if code == mtp.GET_STORAGE_INFO:
            return struct.pack("<HHHQQI", 3, 2, 1, 64 * 10**9, 10**9, 0) + text("Album") + text("")
        if code == mtp.GET_OBJECT_HANDLES:
            handles = self.tree[arguments[2]]
            return struct.pack(f"<{len(handles) + 1}I", len(handles), *handles)
        if code == mtp.GET_OBJECT_INFO:
            name, size, folder = self.objects[arguments[0]]
            fixed = struct.pack("<IHHI", 0x10001, mtp.FOLDER if folder else 0x3801, 0, size)
            return fixed + bytes(26) + bytes(14) + text(name) + text("20260102T030405") + text("")
        if code == mtp.GET_OBJECT:
            return self.data[arguments[0]]
        return None

    def read(self, size):
        assert size % self.packet == 0
        out = b""
        while len(out) < size:
            assert self.packets, "the console has nothing more to say"
            packet = self.packets.pop(0)
            out += packet
            if len(packet) < self.packet:
                break
        return out


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("length", [0, 1, 500, 512, 1012, 1024, 300_000, (1 << 18) + 500])
def test_the_album_is_copied_whatever_the_size(tmp_path, length, split):
    files = (os.urandom(length), os.urandom(700))
    console = FakeSwitch(files, split_header=split)
    session = mtp.Session(console)
    info = session.device_info()
    assert (info.model, info.serial) == ("Nintendo Switch", "XTW10012345678")
    ((storage, details),) = session.storages()
    assert storage == 0x10001 and details.name == "Album"
    items = switch._items(session, threading.Event(), NOTHING)
    assert [str(i.relative) for i in items] == ["Some Game/a.jpg", "Some Game/b.mp4"]
    result = copying.copy(items, tmp_path, NOTHING, threading.Event())
    assert (result.copied, result.failed) == (2, 0)
    assert (tmp_path / "Some Game" / "a.jpg").read_bytes() == files[0]
    assert (tmp_path / "Some Game" / "b.mp4").read_bytes() == files[1]
    assert time.localtime((tmp_path / "Some Game" / "b.mp4").stat().st_mtime)[:6] == (2026, 1, 2, 3, 4, 5)
    session.close()
    assert not console.packets
    assert [number for _, number, _ in console.log] == list(range(len(console.log)))


def test_refusals_are_errors():
    class Refuses(FakeSwitch):
        def write(self, data):
            self.queue(struct.pack("<IHHI", 12, mtp.RESPONSE, 0x2019, 0), b"")

    with pytest.raises(mtp.MtpError, match="0x2019"):
        mtp.Session(Refuses((b"", b"")))


def usb_device(root, name, vendor, product, serial=""):
    for key, value in (("idVendor", vendor), ("idProduct", product), ("serial", serial)):
        if value:
            put(root / name / key, value.encode() + b"\n")


def test_switches_on_usb(tmp_path):
    usb_device(tmp_path, "1-1", "057e", "2000")
    usb_device(tmp_path, "1-2", "057e", "201d", "XTW10012345678")
    usb_device(tmp_path, "1-3", "057e", "2061")
    usb_device(tmp_path, "1-4", "057e", "2009", "a controller")
    usb_device(tmp_path, "1-5", "18d1", "4ee2")
    closed, oled, second = switch.find(tmp_path)
    assert closed.contents is None and "Copy to PC" in closed.hint and closed.model == ""
    assert (oled.contents, oled.model) == ("album", "switch-oled")
    assert (second.family, second.model) == ("switch2", "switch-2")


@linux_only
def test_the_album_opened_by_the_desktop(tmp_path, monkeypatch):
    put(tmp_path / "gvfs" / "mtp:host=Nintendo_Nintendo_Switch_1" / "Album" / "Game" / "a.jpg")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    out = tmp_path / "out"
    assert switch.copy_album(out, NOTHING, threading.Event()).copied == 1
    assert (out / "Album" / "Game" / "a.jpg").is_file()


# --- Steam Deck ---

DECK = """vendor\tValve
product\tGalileo
bios\tF7G0110
host\tsteamdeck
kernel\t6.11.11-valve
system\tSteamOS
version\t3.7.13
build\t20250101.1
battery.status\tDischarging
battery.capacity\t63
battery.cycle_count\t211
battery.voltage_now\t7700000
battery.current_now\t1000000
battery.charge_full\t5040000
battery.charge_full_design\t6470000
temp.nvme.Composite\t71850
temp.nvme.Sensor 1\t60000
temp.amdgpu.edge\t48000
temp.acpitz.\t1000
temp.steamdeck_hwmon.Battery Temp\t31000
fan.steamdeck_hwmon\t0
disk.nvme0n1.sectors\t1000215216
disk.nvme0n1.model\tKINGSTON OM3PDP3512B-A01
mount./\t5368709120 1000000000 /dev/nvme0n1p5
mount./home\t480000000000 24000000000 /dev/nvme0n1p8
mount./run/media/deck/SD\t512000000000 100000000000 /dev/mmcblk0p1
memory\tMemTotal: 15000000 kB
smart\t{"type":"t","data":1766400000} {"type":"t","data":1234} {"type":"as","data":[]} {"type":"q","data":344}
wear\t{"type":"a{sv}","data":[{"percent_used":{"type":"y","data":4},"media_errors":{"type":"t","data":0},"total_data_written":{"type":"t","data":21000000000000}}]}
end\tok
"""  # noqa: E501


def test_a_steam_deck_is_understood():
    report = deck.build(deck.parse(DECK))
    tables = dict(report.tables)
    assert (report.model, report.title, report.level) == ("deck-oled", "Steam Deck OLED", 63)
    assert report.capacity_percent == pytest.approx(77.9, abs=0.1)
    assert tables["Battery"]["Full charge"] == "5040 of 6470 mAh"
    assert tables["Battery"]["Using"] == "7.7 W"
    assert tables["Temperatures"] == {
        "SSD": "72 °C", "Processor and graphics": "48 °C", "Battery": "31 °C", "Fan": "stopped"
    }  # fmt: skip
    assert tables["Storage"]["SSD"] == "512 GB, KINGSTON OM3PDP3512B-A01"
    assert tables["Storage"]["Card “SD”"] == "100 of 512 GB free"
    assert tables["Storage"]["Written to the SSD"] == "21.0 TB"
    assert {c.name: c.status for c in report.checks} == {
        "Battery capacity": Status.WARNING,
        "Temperatures": Status.WARNING,
        "Space for games": Status.WARNING,
        "SSD health": Status.OK,
    }


def test_a_failing_disk_and_a_bare_computer():
    broken = DECK.replace('"as","data":[]', '"as","data":["degraded","spare"]')
    check = next(c for c in deck.build(deck.parse(broken)).checks if c.name == "SSD health")
    assert check.status is Status.CRITICAL and "reliability degraded" in check.message
    bare = deck.build(deck.parse("product\tSomething\nend\tok\n"))
    assert (bare.model, bare.title, bare.checks) == ("handheld", "Something", [])
    assert deck.build(deck.parse("smart\tnonsense\nwear\t{\nbattery.capacity\tx\n")).checks == []


@linux_only
def test_the_script_runs_here():
    console = deck.read(lambda: deck.run_local(threading.Event()), "local", "local")
    assert console.name == os.uname().nodename and console.contents.tables


def fake_ssh(tmp_path, monkeypatch, body):
    program = put(tmp_path / "bin" / "ssh", b"#!/bin/sh\n" + body.encode())
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{program.parent}:{os.environ['PATH']}")


@linux_only
def test_the_password_is_not_on_the_command_line(tmp_path, monkeypatch):
    fake_ssh(
        tmp_path,
        monkeypatch,
        f'echo "$@" >{tmp_path}/args; "$SSH_ASKPASS" >{tmp_path}/typed; for last; do :; done; $last',
    )
    output = deck.run_ssh("192.0.2.1", "deck", "se'cr$et", threading.Event())
    assert "\nend\tok" in output
    assert (tmp_path / "typed").read_text(encoding="utf-8") == "se'cr$et\n"
    arguments = (tmp_path / "args").read_text(encoding="utf-8")
    assert "cr$et" not in arguments and arguments.endswith("-l deck -- 192.0.2.1 sh\n")


@linux_only
@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("deck@x: Permission denied (publickey,password).", "refused"),
        ("ssh: connect to host x port 22: Connection refused", "SSH is off"),
        ("ssh: connect to host x port 22: No route to host", "Nothing answers"),
        ("Host key verification failed.", "ssh-keygen"),
        ("something else", "something else"),
    ],
)
def test_ssh_errors_are_explained(tmp_path, monkeypatch, said, expected):
    fake_ssh(tmp_path, monkeypatch, f'echo "{said}" >&2; exit 255')
    with pytest.raises(ToolError, match=expected):
        deck.run_ssh("x", "deck", "", threading.Event())


@pytest.mark.parametrize("address", ["-oProxyCommand=x", "a b", "", "x;y", "a/b", "$(x)"])
def test_odd_addresses_never_reach_ssh(address):
    with pytest.raises(ToolError, match="address"):
        deck.run_ssh(address, "deck", "", threading.Event())


@linux_only
def test_a_silent_handheld_can_be_given_up(tmp_path, monkeypatch):
    fake_ssh(tmp_path, monkeypatch, "sleep 30")
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    started = time.monotonic()
    with pytest.raises(Cancelled):
        deck.run_ssh("x", "deck", "", stop)
    assert time.monotonic() - started < 8
