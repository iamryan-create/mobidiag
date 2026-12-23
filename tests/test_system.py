import os
import subprocess
import sys
from pathlib import Path

import pytest

from mobidiag import gui, paths, setup, system
from mobidiag.gaming import deck

windows_only = pytest.mark.skipif(not system.WINDOWS, reason="needs Windows")
linux_only = pytest.mark.skipif(system.WINDOWS, reason="needs Linux")


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("IMG_0001.HEIC", "IMG_0001.HEIC"),
        ("10:15?.jpg", "10_15_.jpg"),
        ("a\\..\\b", "a_.._b"),
        ("C:evil", "C_evil"),
        ("ends. .", "ends___"),
        ("nul.txt", "_nul.txt"),
        ("COM1", "_COM1"),
        ("console.log", "console.log"),
    ],
)
def test_names_from_devices_on_windows(name, expected):
    assert system.file_name(name, windows=True) == expected
    assert system.file_name(name, windows=False) == name


def test_windows_names_of_usb_devices():
    assert system.parse_windows_id(r"USB\VID_057E&PID_201D\XAW10012345678") == (0x057E, 0x201D, "XAW10012345678")
    assert system.parse_windows_id(r"USB\VID_057E&PID_2000\6&2A3B&0&2") == (0x057E, 0x2000, "")
    assert system.parse_windows_id(r"USB\VID_18D1&PID_4EE7&MI_01\6&1&0&0001") is None
    assert system.parse_windows_id(r"USB\ROOT_HUB30\4&1&0&0") is None


@pytest.mark.parametrize(
    ("release", "family", "command"),
    [
        ({"ID": "arch"}, "arch", "sudo pacman -S --needed openssh"),
        ({"ID": "cachyos", "ID_LIKE": "arch"}, "arch", "sudo pacman -S --needed openssh"),
        ({"ID": "linuxmint", "ID_LIKE": "ubuntu debian"}, "debian", "sudo apt install openssh-client"),
        ({"ID": "fedora"}, "fedora", "sudo dnf install openssh-clients"),
        ({"ID": "almalinux", "ID_LIKE": "rhel centos fedora"}, "fedora", "sudo dnf install openssh-clients"),
        ({"ID": "opensuse-tumbleweed", "ID_LIKE": "opensuse suse"}, "suse", "sudo zypper install openssh-clients"),
        ({"ID": "void"}, "", "the package ssh"),
    ],
)
def test_distributions(release, family, command):
    assert system.family(release) == family
    assert system.install_command("ssh", release) == command


def test_red_hat_gets_usbmuxd_from_epel():
    alma = {"ID": "almalinux", "ID_LIKE": "rhel centos fedora", "VERSION_ID": "10.1"}
    assert system.install_command("usbmuxd", alma) == "sudo dnf install epel-release && sudo dnf install usbmuxd"
    assert system.install_command("usbmuxd", {**alma, "VERSION_ID": "9.9"}).startswith("no usbmuxd package")
    assert system.install_command("ssh", alma) == "sudo dnf install openssh-clients"
    assert "epel-release-latest-10.noarch" in system.install_command("usbmuxd", {"ID": "rhel", "VERSION_ID": "10.1"})
    assert system.install_command("usbmuxd", {"ID": "fedora", "VERSION_ID": "45"}) == "sudo dnf install usbmuxd"


def test_a_file_is_locked_once(tmp_path):
    with (tmp_path / "x").open("wb") as first, (tmp_path / "x").open("ab") as second:
        assert system.try_lock(first)
        assert not system.try_lock(second)
        first.write(b"still writable")
    with (tmp_path / "x").open("ab") as third:
        assert system.try_lock(third)
    assert (tmp_path / "x").read_bytes() == b"still writable"


def test_the_appimage_is_told_from_another_one(monkeypatch, tmp_path):
    monkeypatch.setenv("APPIMAGE", "/home/me/My Apps/mobidiag.AppImage")
    monkeypatch.setenv("APPDIR", str(tmp_path))
    assert system.appimage() == "" and system.lasting_python() == [sys.executable]
    monkeypatch.setattr(sys, "executable", str(tmp_path / "usr/bin/python3"))
    assert system.lasting_python() == ["/home/me/My Apps/mobidiag.AppImage", "--python"]
    assert system.command() == "'/home/me/My Apps/mobidiag.AppImage'"


@linux_only
def test_setup_installs_the_rules_and_says_what_is_missing(monkeypatch, tmp_path, capsys):
    target = tmp_path / "etc" / "70-mobidiag.rules"
    monkeypatch.setattr(setup, "has", lambda program: program != "usbmuxd")
    monkeypatch.setattr(setup, "install_command", lambda program: f"get {program}")
    assert setup.main(True, sys.stdout, sys.stderr, target) == 1
    assert not target.exists() and "[--] USB access" in capsys.readouterr().out

    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "udevadm").write_text('#!/bin/sh\necho "$@" >> "$UDEV_LOG"\n')
    (tools / "udevadm").chmod(0o755)
    monkeypatch.setenv("UDEV_LOG", str(tmp_path / "log"))
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    monkeypatch.setattr(setup, "_administrator", lambda: [])
    assert setup.main(False, sys.stdout, sys.stderr, target) == 1
    assert target.read_text(encoding="utf-8") == setup.rules_text()
    assert (tmp_path / "log").read_text(encoding="utf-8").splitlines()[0] == "control --reload"
    assert "[OK] USB access" in (said := capsys.readouterr().out) and "get usbmuxd" in said

    monkeypatch.setattr(setup, "has", lambda program: True)
    assert setup.main(True, sys.stdout, sys.stderr, target) == 0


@linux_only
def test_setup_without_a_way_to_become_administrator(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(setup, "_administrator", lambda: None)
    assert setup.main(False, sys.stdout, sys.stderr, tmp_path / "x.rules") == 1
    assert "could not be installed" in capsys.readouterr().err


@windows_only
def test_windows_folders(monkeypatch):
    for name in ("XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)
    assert paths.cache_dir().parts[-2:] == ("mobidiag", "cache")
    assert paths.data_dir().is_absolute() and paths.pictures_dir().is_absolute()


@windows_only
def test_what_windows_has_connected():
    assert isinstance(system.usb_mark(), frozenset)
    assert all(len(device) == 3 for device in system.usb_devices())
    assert all(isinstance(disk, Path) for disk in system.windows_disks())


@windows_only
def test_ssh_gets_the_password_on_windows(tmp_path):
    program = deck._answer(tmp_path)
    environment = {**os.environ, "MOBIDIAG_ANSWER": 'pà"ss %PATH% ^&'}
    answer = subprocess.run([str(program)], env=environment, capture_output=True, check=True, timeout=30)
    expected = "utf-8" if program.suffix == ".exe" else None
    assert answer.stdout.strip() == environment["MOBIDIAG_ANSWER"].encode(expected or "mbcs")


@linux_only
def test_libraries_are_lent_only_where_they_are_missing(monkeypatch, tmp_path):
    asked = []

    def loads(library):
        asked.append(library)
        return library.startswith(str(tmp_path)) or library in have

    monkeypatch.setattr(system, "_loads", loads)
    have = {*system.SPARE, *system.KEYBOARD}
    assert system.lend_libraries(tmp_path) == []
    have = {*system.SPARE, "libxkbcommon.so.0"} - {"libxcb-cursor.so.0"}
    assert system.lend_libraries(tmp_path) == ["libxcb-cursor.so.0", *system.KEYBOARD]
    asked.clear()
    assert system.lend_libraries(tmp_path / "missing") == [] and asked == []


def test_why_the_window_does_not_open(monkeypatch):
    monkeypatch.setattr(system, "_os_release", lambda: {"ID": "ubuntu"})
    monkeypatch.setattr(gui.platform, "libc_ver", lambda: ("glibc", "2.39"))
    text = "libGL.so.1: cannot open shared object file: No such file or directory"
    assert gui.explain(ImportError(text)).endswith("sudo apt install libgl1 libegl1")
    assert "libdbus-1.so.3" in gui.explain(ImportError(text.replace("libGL.so.1", "libdbus-1.so.3")))
    assert "too old" in gui.explain(ImportError("/lib64/libc.so.6: version `GLIBC_2.34' not found (required by x)"))
    monkeypatch.setattr(gui.platform, "libc_ver", lambda: ("glibc", "2.31"))
    assert "too old" in gui.explain(ImportError(text))
