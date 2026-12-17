"""Read Android devices through ADB (adbutils)."""

from __future__ import annotations

import re
import subprocess

from .health import evaluate
from .models import BackendUnavailable, Battery, DeviceReport, Memory, State, Storage

# android.os.BatteryManager constants
_HEALTH = {
    1: "unknown",
    2: "good",
    3: "overheat",
    4: "dead",
    5: "over voltage",
    6: "unspecified failure",
    7: "cold",
}
_STATUS_CHARGING = 2
_STATUS_FULL = 5

_GETPROP_LINE = re.compile(r"^\[(?P<key>[^\]]+)\]: \[(?P<value>.*)\]$")


def parse_getprop(output: str) -> dict[str, str]:
    props = {}
    for line in output.splitlines():
        match = _GETPROP_LINE.match(line.strip())
        if match:
            props[match["key"]] = match["value"]
    return props


def parse_dumpsys_battery(output: str) -> Battery:
    values: dict[str, str] = {}
    for line in output.splitlines():
        key, sep, value = line.strip().partition(":")
        if sep:
            values[key.strip().lower()] = value.strip()

    def as_int(key: str) -> int | None:
        try:
            return int(values[key])
        except (KeyError, ValueError):
            return None

    level, scale = as_int("level"), as_int("scale")
    level_percent = None
    if level is not None:
        level_percent = round(level * 100 / scale) if scale else level

    status = as_int("status")
    temperature = as_int("temperature")  # tenths of a degree Celsius
    health = as_int("health")
    return Battery(
        level_percent=level_percent,
        charging=None if status is None else status in (_STATUS_CHARGING, _STATUS_FULL),
        temperature_c=None if temperature is None else temperature / 10,
        voltage_mv=as_int("voltage"),
        health=None if health is None else _HEALTH.get(health, "unknown"),
    )


def parse_df(output: str) -> Storage | None:
    """Parse ``df -k <path>``: the last line ends with size, used, available, use%, mount point."""
    lines = [line for line in output.strip().splitlines() if line.strip()]
    if len(lines) < 2:
        return None
    fields = lines[-1].split()
    if len(fields) < 5:
        return None
    try:
        total_kb = int(fields[-5])
        available_kb = int(fields[-3])
    except ValueError:
        return None
    return Storage(total_bytes=total_kb * 1024, free_bytes=available_kb * 1024)


def parse_meminfo(output: str) -> Memory | None:
    values = {}
    for line in output.splitlines():
        key, sep, rest = line.partition(":")
        if sep and rest.split():
            try:
                values[key.strip()] = int(rest.split()[0])  # kB
            except ValueError:
                pass
    if "MemTotal" not in values or "MemAvailable" not in values:
        return None
    return Memory(total_bytes=values["MemTotal"] * 1024, available_bytes=values["MemAvailable"] * 1024)


def build_report(serial: str, props: dict[str, str], battery: str, df: str, meminfo: str) -> DeviceReport:
    sdk = props.get("ro.build.version.sdk")
    release = props.get("ro.build.version.release")
    os_version = f"Android {release}" if release else None
    if os_version and sdk:
        os_version += f" (SDK {sdk})"
    report = DeviceReport(
        platform="android",
        serial=serial,
        manufacturer=props.get("ro.product.manufacturer") or None,
        model=props.get("ro.product.model") or None,
        name=props.get("ro.product.device") or None,
        os_version=os_version,
        build=props.get("ro.build.display.id") or None,
        battery=parse_dumpsys_battery(battery),
        storage=parse_df(df),
        memory=parse_meminfo(meminfo),
    )
    report.checks = evaluate(report)
    return report


def collect() -> list[DeviceReport]:
    """Read every Android device that ADB sees."""
    from adbutils import adb
    from adbutils.errors import AdbError

    try:
        infos = adb.list()
    except (AdbError, OSError, subprocess.SubprocessError) as exc:
        raise BackendUnavailable(f"ADB server not reachable: {exc}") from exc

    reports = []
    for info in infos:
        if info.state == "unauthorized":
            reports.append(
                DeviceReport(
                    platform="android",
                    serial=info.serial,
                    state=State.UNAUTHORIZED,
                    notes=["Unlock the phone and accept the 'Allow USB debugging' prompt."],
                )
            )
            continue
        if info.state != "device":
            reports.append(
                DeviceReport(
                    platform="android",
                    serial=info.serial,
                    state=State.OFFLINE,
                    notes=[f"ADB reports the device as '{info.state}'. Reconnect the cable and retry."],
                )
            )
            continue

        device = adb.device(serial=info.serial)
        try:
            report = build_report(
                info.serial,
                parse_getprop(device.shell("getprop")),
                device.shell("dumpsys battery"),
                device.shell("df -k /data"),
                device.shell("cat /proc/meminfo"),
            )
        except AdbError as exc:
            report = DeviceReport(
                platform="android", serial=info.serial, state=State.ERROR, notes=[f"ADB error: {exc}"]
            )
        reports.append(report)
    return reports
