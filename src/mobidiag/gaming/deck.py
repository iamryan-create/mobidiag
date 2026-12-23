"""Steam Deck and other handheld PCs: battery, SSD, temperatures and space.

They run Linux, so one read-only script tells everything. It runs over SSH, or right here when
mobidiag itself runs on the handheld.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..health import BATTERY_CAPACITY_WARNING, STORAGE_CRITICAL, STORAGE_WARNING
from ..models import Check, Status, Storage
from ..net import Cancelled
from ..system import WINDOWS, install_command, python, quiet
from ..tools import ToolError
from .models import Console

DMI = Path("/sys/class/dmi/id")
#: From Valve's patches to the kernel: the names of the two boards.
MODELS = {"Jupiter": "deck-lcd", "Galileo": "deck-oled"}
#: Other handhelds, recognised only when mobidiag runs on them.
_HANDHELD = re.compile(r"ROG (Xbox )?Ally|Legion Go|^Claw|AYANEO|GPD Win|ONEXPLAYER|MSI Claw", re.IGNORECASE)

TIMEOUT = 25

#: Lines of "name<tab>value". Everything is read, nothing is changed.
SCRIPT = r"""
export LC_ALL=C
v() { [ -r "$2" ] && printf '%s\t%s\n' "$1" "$(head -c 300 "$2" 2>/dev/null | tr '\n\t' '  ')"; }
v vendor /sys/class/dmi/id/sys_vendor
v product /sys/class/dmi/id/product_name
v bios /sys/class/dmi/id/bios_version
printf 'host\t%s\n' "$(uname -n)"
printf 'kernel\t%s\n' "$(uname -r)"
( . /etc/os-release 2>/dev/null; printf 'system\t%s\n' "$PRETTY_NAME"; printf 'version\t%s\n' "$VERSION_ID"
  printf 'build\t%s\n' "$BUILD_ID" )
for b in /sys/class/power_supply/*; do
  [ "$(cat "$b/type" 2>/dev/null)" = Battery ] || continue
  [ "$(cat "$b/scope" 2>/dev/null)" = Device ] && continue
  for f in status capacity cycle_count voltage_now current_now power_now charge_full charge_full_design \
    energy_full energy_full_design manufacturer model_name temp; do v "battery.$f" "$b/$f"; done
  break
done
for h in /sys/class/hwmon/hwmon*; do
  n=$(cat "$h/name" 2>/dev/null)
  for t in "$h"/temp*_input; do [ -r "$t" ] && v "temp.$n.$(cat "${t%_input}_label" 2>/dev/null)" "$t"; done
  for t in "$h"/fan*_input; do [ -r "$t" ] && v "fan.$n" "$t"; done
done
for d in /sys/block/nvme*n1 /sys/block/mmcblk*; do
  [ -r "$d/size" ] || continue
  n=${d##*/}
  v "disk.$n.sectors" "$d/size"
  v "disk.$n.model" "$d/device/model"
  v "disk.$n.name" "$d/device/name"
done
df -B1 -P -x tmpfs -x devtmpfs -x efivarfs -x overlay 2>/dev/null | tail -n +2 |
  while read -r s t u a p m; do printf 'mount.%s\t%s %s %s\n' "$m" "$t" "$a" "$s"; done
grep -E '^MemTotal' /proc/meminfo | tr -s ' ' | sed 's/^/memory\t/'
if command -v busctl >/dev/null 2>&1; then
  U=org.freedesktop.UDisks2
  for o in $(busctl --list tree $U 2>/dev/null | grep '^/org/freedesktop/UDisks2/drives/.'); do
    w=$(busctl --json=short get-property $U "$o" $U.NVMe.Controller SmartUpdated SmartPowerOnHours \
      SmartCriticalWarning SmartTemperature 2>/dev/null | tr '\n' ' ') || continue
    [ -n "$w" ] || continue
    printf 'smart\t%s\n' "$w"
    w=$(busctl --json=short call $U "$o" $U.NVMe.Controller SmartGetAttributes 'a{sv}' 0 2>/dev/null)
    printf 'wear\t%s\n' "$w"
    break
  done
fi
printf 'end\tok\n'
"""


@dataclass
class HandheldReport:
    model: str = "handheld"
    title: str = ""
    level: int | None = None
    power: str = ""
    capacity_percent: float | None = None
    storage: Storage | None = None
    checks: list[Check] = field(default_factory=list)
    #: Title and rows of each table.
    tables: list[tuple[str, dict[str, str]]] = field(default_factory=list)


def is_handheld(product: str) -> bool:
    return product in MODELS or bool(_HANDHELD.search(product))


def local(dmi: Path = DMI) -> bool:
    try:
        return is_handheld((dmi / "product_name").read_text().strip())
    except OSError:
        return False


# --- running the script ---


def valid_address(address: str) -> bool:
    """A name or an IP address, with nothing that ssh would take for an option."""
    return bool(re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.:-]*[A-Za-z0-9])?", address)) and len(address) < 254


def run_local(stop: threading.Event) -> str:
    return _run(["sh"], None, stop)


def run_ssh(address: str, user: str, password: str, stop: threading.Event) -> str:
    """The password goes to ssh through its own question, never on the command line or on disk."""
    if not valid_address(address):
        raise ToolError("That is not a valid address. Write the handheld's IP address or its name.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", user):
        raise ToolError("That is not a valid user name. On a Steam Deck it is deck.")
    # Ask once whether a new computer is the right one: ssh remembers its key and refuses another.
    options = ["-T", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new", "-o", "LogLevel=ERROR"]
    if not password:
        return _run(["ssh", *options, "-o", "BatchMode=yes", "-l", user, "--", address, "sh"], None, stop)
    with tempfile.TemporaryDirectory(prefix="mobidiag-") as folder:
        answer = _answer(Path(folder))
        environment = os.environ | {
            "SSH_ASKPASS": str(answer),
            "SSH_ASKPASS_REQUIRE": "force",
            "DISPLAY": os.environ.get("DISPLAY") or ":0",  # older versions ask only when there is one
            "MOBIDIAG_ANSWER": password,
        }
        return _run(
            ["ssh", *options, "-o", "NumberOfPasswordPrompts=1", "-l", user, "--", address, "sh"], environment, stop
        )


def _answer(folder: Path) -> Path:
    """The program that ssh asks for the password. It holds none: it passes on what is in the environment."""
    if WINDOWS:
        ready = Path(sys.executable).with_name("mobidiag-answer.exe")  # comes with the installer
        if ready.exists():
            return ready
        answer = folder / "answer.cmd"
        answer.write_text(f'@"{python()}" -I -c "import os; print(os.environ[\'MOBIDIAG_ANSWER\'])"\n')
        return answer
    answer = folder / "answer"
    answer.write_text("#!/bin/sh\nprintf '%s\\n' \"$MOBIDIAG_ANSWER\"\n")
    answer.chmod(0o700)
    return answer


def _run(command: list[str], environment: dict[str, str] | None, stop: threading.Event) -> str:
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
            start_new_session=not WINDOWS,  # without a terminal, ssh asks through the program above
            **quiet(),
        )
    except FileNotFoundError as exc:
        if WINDOWS:
            raise ToolError("The ssh program is missing: add “OpenSSH Client” in Settings › System.") from exc
        raise ToolError(f"The ssh program is missing: {install_command('ssh')}") from exc
    done: list[tuple[bytes, bytes]] = []
    worker = threading.Thread(target=lambda: done.append(process.communicate(SCRIPT.encode())), daemon=True)
    worker.start()
    waited = 0.0
    while worker.is_alive() and waited < TIMEOUT and not stop.is_set():
        worker.join(0.1)
        waited += 0.1
    if worker.is_alive():
        process.kill()
        worker.join(5)
        if stop.is_set():
            raise Cancelled
        raise ToolError("The handheld took too long to answer.")
    output, errors = (data.decode("utf-8", errors="replace") for data in done[0])
    if process.returncode == 255 or "\nend\tok" not in output:
        raise ToolError(_explain(errors))
    return output


def _explain(errors: str) -> str:
    text = errors.lower()
    if "permission denied" in text:
        return "The handheld refused the user name or the password."
    if "host key verification failed" in text or "identification has changed" in text:
        return (
            "This is not the device that answered at this address before. If you reinstalled it, remove the old key "
            "with ssh-keygen -R followed by the address."
        )
    if "connection refused" in text:
        return "The device answers but SSH is off. On a Steam Deck, turn it on as described below."
    if "could not resolve" in text:
        return "No device has that name on this network. Try its IP address."
    if "timed out" in text or "no route" in text or "unreachable" in text:
        return "Nothing answers at that address. Check that the handheld is awake and on the same network."
    lines = [line.strip() for line in errors.splitlines() if line.strip()]
    return f"The handheld could not be read: {lines[-1][:200]}" if lines else "The handheld could not be read."


# --- understanding the answer ---


def parse(output: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in output.splitlines():
        name, tab, value = line.partition("\t")
        if tab:
            values.setdefault(name.strip(), value.strip())
    return values


def _number(text: str | None) -> float | None:
    try:
        return float(text) if text else None
    except ValueError:
        return None


def build(values: dict[str, str]) -> HandheldReport:
    product = values.get("product", "")
    report = HandheldReport(MODELS.get(product, "handheld"))
    names = {"deck-lcd": "Steam Deck LCD", "deck-oled": "Steam Deck OLED"}
    report.title = names.get(report.model) or product or "Linux computer"
    _battery(report, values)
    _temperatures(report, values)
    _disks(report, values)
    system = {
        "System": values.get("system", ""),
        "Version": " ".join(v for v in (values.get("version", ""), values.get("build", "")) if v),
        "Kernel": values.get("kernel", ""),
        "BIOS": values.get("bios", ""),
        "Board": product,
    }
    if match := re.search(r"(\d+)", values.get("memory", "")):
        system["Memory"] = f"{int(match[1]) * 1024 / 1e9:.1f} GB usable"
    report.tables.append(("System", {name: value for name, value in system.items() if value}))
    return report


def _battery(report: HandheldReport, values: dict[str, str]) -> None:
    def read(name: str) -> float | None:
        return _number(values.get(f"battery.{name}"))

    if not any(name.startswith("battery.") for name in values):
        return
    level, status = read("capacity"), values.get("battery.status", "")
    report.level = int(level) if level is not None else None
    report.power = {"Not charging": "plugged in, not charging", "Full": "full"}.get(status, status.lower())
    details: dict[str, str] = {}
    if report.level is not None:
        details["Charge"] = f"{report.level}%" + (f", {report.power}" if report.power else "")
    # Charge is in µAh and energy in µWh, whichever the battery counts in.
    for kind, unit, scale in (("charge", "mAh", 1e3), ("energy", "Wh", 1e6)):
        full, design = read(f"{kind}_full"), read(f"{kind}_full_design")
        if full and design:
            share = report.capacity_percent = 100 * full / design
            shown = (f"{x / scale:.0f}" if unit == "mAh" else f"{x / scale:.1f}" for x in (full, design))
            details["Full charge"] = f"{next(shown)} of {next(shown)} {unit}"
            cycles = read("cycle_count")
            message = f"{share:.0f}% of design capacity" + (f", {cycles:.0f} cycles" if cycles else "")
            good = share >= BATTERY_CAPACITY_WARNING
            report.checks.append(Check("Battery capacity", Status.OK if good else Status.WARNING, message))
            break
    if cycles := read("cycle_count"):
        details["Charge cycles"] = f"{cycles:.0f}"
    if volts := read("voltage_now"):
        details["Voltage"] = f"{volts / 1e6:.2f} V"
    watts = read("power_now")
    if watts is None and volts and read("current_now") is not None:
        watts = volts * (read("current_now") or 0) / 1e6
    if watts:
        details["Charging with" if status == "Charging" else "Using"] = f"{abs(watts) / 1e6:.1f} W"
    maker = " ".join(v for v in (values.get("battery.manufacturer"), values.get("battery.model_name")) if v)
    if maker:
        details["Battery"] = maker
    report.tables.append(("Battery", details))


#: Sensor of the kernel: what it measures and from which temperature it deserves a word.
_SENSORS = {
    "amdgpu": ("Processor and graphics", 90, 100),
    "k10temp": ("Processor", 90, 100),
    "nvme": ("SSD", 70, 80),
    "steamdeck_hwmon": ("Battery", 50, 60),
    "steamdeck": ("Battery", 50, 60),
}


def _temperatures(report: HandheldReport, values: dict[str, str]) -> None:
    details: dict[str, str] = {}
    worst, seen = Status.OK, []
    for name, text in values.items():
        value = _number(text)
        if name.startswith("temp.") and value:
            chip = name.split(".")[1]
            if chip not in _SENSORS:
                continue
            title, warning, critical = _SENSORS[chip]
            celsius = value / 1000
            if title in details or not 0 < celsius < 130:
                continue
            details[title] = f"{celsius:.0f} °C"
            status = Status.CRITICAL if celsius >= critical else Status.WARNING if celsius >= warning else Status.OK
            if status is not Status.OK:
                seen.append(f"{title.lower() if title != 'SSD' else title} at {celsius:.0f} °C")
                worst = Status.CRITICAL if Status.CRITICAL in (status, worst) else Status.WARNING
        elif name.startswith("fan.") and value is not None:
            details.setdefault("Fan", f"{value:.0f} rpm" if value else "stopped")
    if any("°C" in value for value in details.values()):
        report.checks.append(Check("Temperatures", worst, ", ".join(seen) or "normal"))
    if details:
        report.tables.append(("Temperatures", details))


def _disks(report: HandheldReport, values: dict[str, str]) -> None:
    details: dict[str, str] = {}
    for name, text in values.items():
        if match := re.fullmatch(r"disk\.(nvme\w+|mmcblk\d+)\.sectors", name):
            size = (_number(text) or 0) * 512
            if not size:
                continue
            model = values.get(f"disk.{match[1]}.model") or values.get(f"disk.{match[1]}.name") or ""
            # The cheapest Steam Deck has soldered eMMC memory, which counts as a card here.
            kind = "SSD" if match[1].startswith("nvme") else "Card or eMMC"
            details.setdefault(kind, f"{size / 1e9:.0f} GB" + (f", {model}" if model else ""))
    # SteamOS keeps games and files in /home; elsewhere it may be part of the root.
    home = values.get("mount./home") or values.get("mount./var/home") or values.get("mount./")
    if home and len(parts := home.split()) >= 2:
        total, free = _number(parts[0]), _number(parts[1])
        if total and free is not None:
            report.storage = Storage(int(total), int(free))
            used = report.storage.used_percent
            status = Status.CRITICAL if used >= STORAGE_CRITICAL else Status.WARNING
            status = status if used >= STORAGE_WARNING else Status.OK
            report.checks.append(Check("Space for games", status, f"{used:.0f}% used"))
            details["Free"] = f"{free / 1e9:.0f} of {total / 1e9:.0f} GB"
    for name, text in values.items():
        if name.startswith("mount./run/media/") and len(parts := text.split()) >= 2:
            total, free = _number(parts[0]), _number(parts[1])
            if total and free is not None:
                details[f"Card “{name.rsplit('/', 1)[-1]}”"] = f"{free / 1e9:.0f} of {total / 1e9:.0f} GB free"
    _smart(report, values, details)
    if details:
        report.tables.append(("Storage", details))


def _json(text: str) -> list:
    """busctl prints one JSON object after another."""
    decoder, found, position = json.JSONDecoder(), [], 0
    while position < len(text):
        try:
            value, end = decoder.raw_decode(text, position)
        except ValueError:
            break
        found.append(value.get("data") if isinstance(value, dict) else value)
        position = end
        while position < len(text) and text[position].isspace():
            position += 1
    return found


def _smart(report: HandheldReport, values: dict[str, str], details: dict[str, str]) -> None:
    smart = _json(values.get("smart", ""))
    if len(smart) != 4 or not smart[0]:  # never collected
        return
    _, hours, warnings, _ = smart
    wear: dict = {}
    reply = _json(values.get("wear", ""))
    if reply and isinstance(reply[0], list) and reply[0] and isinstance(reply[0][0], dict):
        wear = {name: item.get("data") for name, item in reply[0][0].items() if isinstance(item, dict)}
    used, errors = wear.get("percent_used"), wear.get("media_errors")
    if isinstance(used, int):
        details["SSD wear"] = f"{used}% of its rated life used"
    if isinstance(written := wear.get("total_data_written"), int):
        details["Written to the SSD"] = f"{written / 1e12:.1f} TB"
    if isinstance(hours, int):
        details["SSD power-on time"] = f"{hours} hours"
    if isinstance(errors, int):
        details["SSD data errors"] = str(errors)
    if warnings:
        words = {"spare": "spare space running out", "degraded": "reliability degraded", "readonly": "read-only"}
        text = ", ".join(words.get(str(w), str(w).replace("_", " ")) for w in warnings)
        report.checks.append(Check("SSD health", Status.CRITICAL, f"the SSD itself reports: {text}"))
    elif isinstance(used, int) and used >= 90:
        report.checks.append(Check("SSD health", Status.WARNING, f"{used}% of its rated life used"))
    elif errors:
        report.checks.append(Check("SSD health", Status.WARNING, f"{errors} data errors"))
    else:
        life = f", {used}% of its rated life used" if isinstance(used, int) else ""
        report.checks.append(Check("SSD health", Status.OK, f"no warnings{life}"))


def read(run: Callable[[], str], key: str, link: str) -> Console:
    values = parse(run())
    report = build(values)
    deck = report.model in MODELS.values()
    return Console(
        key,
        "deck" if deck else "handheld",
        link,
        name=values.get("host", ""),
        model=report.model,
        status="On",
        contents=report,
        hint="" if deck else report.title,
    )
