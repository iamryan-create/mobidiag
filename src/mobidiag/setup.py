"""``mobidiag setup``: what Linux needs so that this user can reach devices over USB.

One file of udev rules does for every distribution what each packages under another name, and asks for
no group and no new login. iPhones also need the service usbmuxd, which only a package can bring.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from importlib.resources import files
from pathlib import Path
from typing import TextIO

from .system import WINDOWS, install_command

RULES = Path("/etc/udev/rules.d/70-mobidiag.rules")
#: Where the package of a distribution puts the same file.
PACKAGED = Path("/usr/lib/udev/rules.d/70-mobidiag.rules")
_SBIN = os.pathsep.join(("/usr/sbin", "/usr/local/sbin", "/sbin"))


def rules_text() -> str:
    return (files(__package__) / "data" / "70-mobidiag.rules").read_text(encoding="utf-8")


def rules_installed(target: Path = RULES) -> bool:
    try:
        return target.read_text(encoding="utf-8") == rules_text()
    except OSError:
        return False


def has(program: str) -> bool:
    """Also where only the administrator looks: some distributions keep usbmuxd there."""
    return shutil.which(program) is not None or shutil.which(program, path=_SBIN) is not None


def install_script(source: str, target: Path = RULES) -> list[str]:
    """What runs as administrator. The rules are copied from a file, never put together in a shell."""
    script = (
        'install -D -m 644 "$1" "$2" && udevadm control --reload && udevadm trigger --action=add --subsystem-match=usb'
    )
    return ["sh", "-c", script, "mobidiag-setup", source, str(target)]


def _administrator() -> list[str] | None:
    if os.geteuid() == 0:
        return []
    return next(([program] for program in ("sudo", "doas", "pkexec") if shutil.which(program)), None)


def install_rules(run: Callable[[list[str]], int] = subprocess.call, target: Path = RULES) -> bool:
    become = _administrator()
    if become is None:
        return False
    with tempfile.NamedTemporaryFile("w", suffix=".rules", encoding="utf-8") as file:
        file.write(rules_text())
        file.flush()
        return run([*become, *install_script(file.name, target)]) == 0


def main(check: bool, out: TextIO, err: TextIO, target: Path = RULES) -> int:
    """0 when everything is in place."""
    if WINDOWS:
        print("Nothing to set up on Windows. For iPhones, install “Apple Devices” from the Microsoft Store.", file=out)
        return 0
    ready = rules_installed(target) or rules_installed(PACKAGED)
    if not ready and not check:
        print(f"Installing {target}: this asks for your password.", file=out, flush=True)
        ready = install_rules(target=target)
        if not ready and rules_installed(target):
            ready = True
            print("They are installed, but take effect only after a restart.", file=err)
        elif not ready:
            print("The rules could not be installed.", file=err)
    print(f"[{'OK' if ready else '--'}] USB access for this user", file=out)
    missing = []
    for program, reason in (("usbmuxd", "iPhone and iPad"), ("ssh", "Steam Deck over the network")):
        found = has(program)
        print(f"[{'OK' if found else '--'}] {program} ({reason})", file=out)
        if not found:
            missing.append(install_command(program))
    if missing:
        print("\nTo add what is missing:\n" + "\n".join(f"  {command}" for command in missing), file=out)
    if ready and not check:
        print("\nReconnect the devices that were already plugged in.", file=out)
    return 0 if ready and not missing else 1
