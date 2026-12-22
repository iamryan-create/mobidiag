"""Read Android devices through ADB (adbutils)."""

from __future__ import annotations

import re
import subprocess

from .android_details import (
    DETAIL_COMMANDS,
    add_usage,
    detail_components,
    parse_battery_sys,
    parse_cameras,
    parse_capacity,
    parse_display_details,
    parse_geometry,
)
from .health import evaluate
from .models import BackendUnavailable, Battery, Component, DeviceReport, Memory, PowerState, State, Storage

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
_STATUS_NOT_CHARGING = 4
_STATUS_FULL = 5
_POWER_SOURCES = ("ac powered", "usb powered", "wireless powered", "dock powered")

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
        charging=None if status is None else status == _STATUS_CHARGING,
        power=_power_state(status, values),
        temperature_c=None if temperature is None else temperature / 10,
        voltage_mv=as_int("voltage"),
        health=None if health is None else _HEALTH.get(health, "unknown"),
    )


def _power_state(status: int | None, values: dict[str, str]) -> PowerState | None:
    if status == _STATUS_CHARGING:
        return PowerState.CHARGING
    if status == _STATUS_FULL:
        return PowerState.FULL
    if status == _STATUS_NOT_CHARGING:
        return PowerState.NOT_CHARGING
    plugged = [values[k] == "true" for k in _POWER_SOURCES if k in values]
    if not plugged:
        return None
    return PowerState.NOT_CHARGING if any(plugged) else PowerState.ON_BATTERY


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


#: Optional shell commands, by the key build_report and parse_components read.
EXTRA_COMMANDS = {
    "device_name": "settings get global device_name",
    "wm_size": "wm size",
    "wm_density": "wm density",
    "getevent": "getevent -pl",
    "camera": "dumpsys media.camera",
    "features": "pm list features",
}

#: ``pm list features`` entries reported as components, in display order.
_FEATURES = [
    ("android.hardware.fingerprint", "Fingerprint sensor"),
    ("android.hardware.biometrics.face", "Face unlock"),
    ("android.hardware.nfc", "NFC"),
    ("android.hardware.telephony", "Mobile network"),
]


def parse_wm_size(output: str) -> tuple[str | None, str | None]:
    """Physical and override resolution from ``wm size``, as ``"1080 × 2340"``."""

    def find(label: str) -> str | None:
        match = re.search(rf"{label} size:\s*(\d+)x(\d+)", output)
        return f"{match[1]} × {match[2]}" if match else None

    return find("Physical"), find("Override")


def parse_screen_px(output: str) -> tuple[int, int] | None:
    match = re.search(r"Physical size:\s*(\d+)x(\d+)", output)
    return (int(match[1]), int(match[2])) if match else None


def parse_wm_density(output: str) -> str | None:
    match = re.search(r"Physical density:\s*(\d+)", output)
    return match[1] if match else None


def parse_touchscreen(output: str) -> str | None:
    """Name of the input device that reports multi-touch positions, from ``getevent -pl``."""
    for block in output.split("add device")[1:]:
        if "ABS_MT_POSITION_X" in block:
            match = re.search(r'name:\s*"([^"]*)"', block)
            if match:
                return match[1]
    return None


def parse_camera_count(output: str) -> int | None:
    match = re.search(r"Number of camera devices:\s*(\d+)", output)
    return int(match[1]) if match else None


def parse_features(output: str) -> set[str]:
    features = set()
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("feature:"):
            features.add(line[len("feature:") :].split("=", 1)[0])
    return features


def parse_components(raw: dict[str, str]) -> list[Component]:
    components = []

    physical, override = parse_wm_size(raw.get("wm_size", ""))
    density = parse_wm_density(raw.get("wm_density", ""))
    display: dict[str, str] = {}
    if physical:
        display["Resolution"] = f"{physical} px"
    if override and override != physical:
        display["Scaled to"] = f"{override} px"
    if density:
        display["Density"] = f"{density} dpi"
    display.update(parse_display_details(raw.get("display", "")))
    if display:
        components.append(Component("Display", display))

    touch = parse_touchscreen(raw.get("getevent", ""))
    if touch:
        components.append(Component("Touchscreen", {"Controller": touch}))

    cameras = parse_camera_count(raw.get("camera", ""))
    if cameras is not None:
        components.append(
            Component("Cameras", {"Count": str(cameras), **parse_cameras(raw.get("media_camera", ""))})
        )

    if raw.get("features"):
        features = parse_features(raw["features"])
        for key, name in _FEATURES:
            components.append(Component(name, {"Present": "yes" if key in features else "no"}))
    return components


#: Properties where some makers keep the marketing name ("Redmi Note 13") that
#: ro.product.model lacks ("23129RAA4G"). The first one set wins.
MARKETING_NAME_PROPS = (
    "ro.product.marketname",
    "ro.product.vendor.marketname",
    "ro.product.odm.marketname",
    "ro.config.marketing_name",
    "ro.vendor.oplus.market.name",
    "ro.vivo.market.name",
)


def marketing_name(props: dict[str, str]) -> str | None:
    for key in MARKETING_NAME_PROPS:
        value = props.get(key, "").strip()
        if value:
            return value
    return None


def parse_device_name(output: str) -> str | None:
    """``settings get global device_name`` prints ``null`` when the owner never set one."""
    name = output.strip()
    return None if name in ("", "null") else name


def add_capacity(battery: Battery, raw: dict[str, str]) -> None:
    """Fill in what sysfs and batterystats know about wear, when the phone lets the shell read it."""
    sysfs = parse_battery_sys(raw.get("battery_sys", ""))
    if sysfs.get("cycle_count", 0) > 0:
        battery.cycle_count = sysfs["cycle_count"]
    # Linux reports microampere-hours here; a few drivers use milliampere-hours.
    full, design = sysfs.get("charge_full", 0), sysfs.get("charge_full_design", 0)
    if full > 0 and design > 0:
        scale = 1000 if design > 100_000 else 1
        battery.full_charge_capacity_mah = full // scale
        battery.design_capacity_mah = design // scale
    else:
        design_mah, learned = parse_capacity(raw.get("capacity", ""))
        if design_mah and learned:
            battery.design_capacity_mah = design_mah
            battery.full_charge_capacity_mah = learned
            battery.capacity_estimated = True


def build_report(
    serial: str,
    props: dict[str, str],
    battery: str,
    df: str,
    meminfo: str,
    extra: dict[str, str] | None = None,
) -> DeviceReport:
    sdk = props.get("ro.build.version.sdk")
    release = props.get("ro.build.version.release")
    os_version = f"Android {release}" if release else None
    if os_version and sdk:
        os_version += f" (SDK {sdk})"
    extra = extra or {}
    market = marketing_name(props)
    code = props.get("ro.product.model")
    report = DeviceReport(
        platform="android",
        serial=serial,
        manufacturer=props.get("ro.product.manufacturer") or None,
        model=market or code or None,
        model_number=code if market and code and code != market else None,
        codename=props.get("ro.product.device") or None,
        name=parse_device_name(extra.get("device_name", "")),
        screen_px=parse_screen_px(extra.get("wm_size", "")),
        screen=parse_geometry(extra.get("display", "")),
        os_version=os_version,
        build=props.get("ro.build.display.id") or None,
        battery=parse_dumpsys_battery(battery),
        storage=parse_df(df),
        memory=parse_meminfo(meminfo),
        components=parse_components(extra) + detail_components(props, extra),
    )
    if report.battery is not None:
        add_capacity(report.battery, extra)
    add_usage(report.storage, extra)
    report.checks = evaluate(report)
    return report


def describe_state(adb_state: str) -> tuple[State, str]:
    """Explain an ADB device state other than ``device``.

    adbutils keeps only the first word of the state, so ``no permissions (...)`` arrives as ``no``.
    """
    if adb_state == "unauthorized":
        return State.UNAUTHORIZED, "Unlock the phone and accept the 'Allow USB debugging' prompt."
    if adb_state in ("no", "no permissions"):
        return State.ERROR, (
            "This computer has no permission to use the phone over USB. Install the udev rules for "
            "Android devices (see README), add your user to their group (adbusers on Arch), "
            "log out and back in, then reconnect the phone."
        )
    if adb_state in ("recovery", "sideload", "bootloader", "rescue"):
        return State.OFFLINE, f"The phone is in {adb_state} mode. Start Android normally and retry."
    return State.OFFLINE, f"ADB reports the device as '{adb_state}'. Unlock the phone, reconnect the cable and retry."


def _shell_or_empty(device, command: str) -> str:
    """Run a command whose output is optional: some devices or Android versions refuse it."""
    from adbutils.errors import AdbError

    try:
        return device.shell(command, timeout=10)
    except AdbError:
        return ""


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
        if info.state != "device":
            state, note = describe_state(info.state)
            reports.append(DeviceReport(platform="android", serial=info.serial, state=state, notes=[note]))
            continue

        device = adb.device(serial=info.serial)
        try:
            report = build_report(
                info.serial,
                parse_getprop(device.shell("getprop")),
                device.shell("dumpsys battery"),
                device.shell("df -k /data"),
                device.shell("cat /proc/meminfo"),
                {key: _shell_or_empty(device, cmd) for key, cmd in {**EXTRA_COMMANDS, **DETAIL_COMMANDS}.items()},
            )
        except AdbError as exc:
            report = DeviceReport(
                platform="android", serial=info.serial, state=State.ERROR, notes=[f"ADB error: {exc}"]
            )
        reports.append(report)
    return reports
