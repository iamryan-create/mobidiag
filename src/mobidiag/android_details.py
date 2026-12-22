"""Parsers for the detailed part of an Android report.

Each function takes the text a shell command prints and returns plain values, so everything here
can be tested without a phone. The formats follow the ``toString`` and ``dump`` methods of the
Android Open Source Project; a maker that prints something else just gets fewer details.
"""

from __future__ import annotations

import re

from .models import Component, ScreenGeometry, Storage

#: Optional shell commands, by the key the parsers read.
DETAIL_COMMANDS = {
    "display": "dumpsys display | grep -m1 'DisplayDeviceInfo{'",
    "sensors": "dumpsys sensorservice | grep -E 'type: *(android|com|org)[.]'",
    "diskstats": "dumpsys diskstats | grep -E '^(App|Photos|Videos|Audio|Downloads|System|Other)[A-Za-z ]*Size:'",
    "capacity": "dumpsys batterystats | grep -m4 -i 'battery capacity:'",
    "thermal": "dumpsys thermalservice | grep 'Temperature{'",
    "cpu_freq": "cat /sys/devices/system/cpu/cpu[0-9]*/cpufreq/cpuinfo_max_freq",
    "gles": "dumpsys SurfaceFlinger | grep -m1 'GLES:'",
    "kernel": "uname -r",
    "uptime": "cat /proc/uptime",
    "su": "which su",
    "wifi": "cmd wifi status",
    "battery_sys": (
        "for f in cycle_count charge_full charge_full_design current_now; do "
        'printf "%s=" $f; cat /sys/class/power_supply/battery/$f; echo; done'
    ),
    "developer": "settings get global development_settings_enabled",
    "apps_user": "pm list packages -3",
    "apps_all": "pm list packages",
    "media_camera": "dumpsys media.camera | grep -E 'Camera HAL device|lens.facing|info.pixelArraySize|\\[(BACK|FRONT|EXTERNAL) *\\]|\\[[0-9]+ [0-9]+ *\\]'",
}

_HDR_TYPES = {1: "Dolby Vision", 2: "HDR10", 3: "HLG", 4: "HDR10+"}
_RECT = re.compile(r"Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)")

#: android.os.Temperature types worth showing.
_TEMPERATURES = {0: "CPU", 1: "GPU", 2: "Battery", 3: "Surface", 4: "USB port", 9: "Neural unit"}


def parse_geometry(output: str) -> ScreenGeometry | None:
    """The panel from ``DisplayDeviceInfo``: size, real density, corner radius, camera holes."""
    size = re.search(r'uniqueId="[^"]*", (\d+) x (\d+)', output)
    if not size:
        return None
    width, height = int(size[1]), int(size[2])
    if width > height:  # a landscape panel would need its cutouts turned too
        return None
    dpi = re.search(r"density \d+, ([\d.]+) x ([\d.]+) dpi", output)
    radii = [int(r) for r in re.findall(r"RoundedCorner\{position=\w+, radius=(\d+)", output)]
    cutouts = []
    bounds = re.search(r"Bounds=\[(.*?)\]", output)
    if bounds:
        for left, top, right, bottom in _RECT.findall(bounds[1]):
            rect = (int(left), int(top), int(right), int(bottom))
            if rect[2] > rect[0] and rect[3] > rect[1]:
                cutouts.append(rect)
    return ScreenGeometry(
        width_px=width,
        height_px=height,
        xdpi=float(dpi[1]) if dpi else None,
        ydpi=float(dpi[2]) if dpi else None,
        corner_radius_px=max(radii, default=0),
        cutouts=cutouts,
    )


def parse_display_details(output: str) -> dict[str, str]:
    details = {}
    rates = sorted({round(float(fps)) for fps in re.findall(r"\bfps=([\d.]+)", output)})
    if rates:
        details["Refresh rate"] = " / ".join(str(rate) for rate in rates) + " Hz"
    hdr = re.search(r"mSupportedHdrTypes=\[([\d, ]*)\]", output)
    if hdr:
        names = [_HDR_TYPES[int(n)] for n in re.findall(r"\d+", hdr[1]) if int(n) in _HDR_TYPES]
        details["HDR"] = ", ".join(names) or "no"
    geometry = parse_geometry(output)
    if geometry and geometry.xdpi and geometry.ydpi:
        inches = ((geometry.width_px / geometry.xdpi) ** 2 + (geometry.height_px / geometry.ydpi) ** 2) ** 0.5
        if 1 < inches < 20:
            details["Diagonal"] = f"{inches:.2f}″"
            details["Pixels per inch"] = f"{geometry.xdpi:.0f}"
    return details


def parse_sensors(output: str) -> list[tuple[str, str, str]]:
    """(type, name, vendor) for each sensor, one per type: the first is the default one."""
    found: dict[str, tuple[str, str, str]] = {}
    for line in output.splitlines():
        match = re.match(r"\s*0x[0-9a-f]+\)\s*(.*?)\s*\|\s*(.*?)\s*\|.*?type:\s*(\S+?)\(\d+\)", line, re.IGNORECASE)
        if match and match[3].startswith("android.sensor."):
            kind = match[3][len("android.sensor.") :].replace("_", " ")
            found.setdefault(kind, (kind, match[1], match[2]))
    return list(found.values())


def parse_diskstats(output: str) -> dict[str, int]:
    """Bytes per kind of content, from the summary ``dumpsys diskstats`` prints."""
    labels = {
        "App Size": "Apps",
        "App Data Size": "App data",
        "App Cache Size": "App cache",
        "Photos Size": "Photos",
        "Videos Size": "Videos",
        "Audio Size": "Audio",
        "Downloads Size": "Downloads",
        "System Size": "System",
        "Other Size": "Other",
    }
    usage = {}
    for line in output.splitlines():
        key, _, value = line.partition(":")
        if key.strip() in labels and value.strip().isdigit() and int(value) > 0:
            usage[labels[key.strip()]] = int(value)
    return usage


def parse_capacity(output: str) -> tuple[int | None, int | None]:
    """(design, last learned) battery capacity in mAh, from ``dumpsys batterystats``."""

    def find(label: str) -> int | None:
        match = re.search(rf"{label} battery capacity:\s*([\d.]+)\s*mAh", output, re.IGNORECASE)
        return round(float(match[1])) if match and float(match[1]) > 0 else None

    return find("Estimated"), find("Last learned")


def parse_battery_sys(output: str) -> dict[str, int]:
    """``name=value`` lines read from sysfs; most phones refuse some of them."""
    values = {}
    for name, value in re.findall(r"^(\w+)=(-?\d+)\s*$", output, re.MULTILINE):
        values[name] = int(value)
    return values


def parse_temperatures(output: str) -> dict[str, str]:
    """The hottest reading of each kind."""
    hottest: dict[str, float] = {}
    for value, kind in re.findall(r"Temperature\{mValue=([-\d.]+), mType=(-?\d+)", output):
        label = _TEMPERATURES.get(int(kind))
        if label and 0 < float(value) < 150:
            hottest[label] = max(float(value), hottest.get(label, 0))
    return {label: f"{value:.1f} °C" for label, value in hottest.items()}


def parse_cpu(output: str) -> dict[str, str]:
    """Core count and clusters from the maximum frequency of each core, in kHz."""
    speeds = [int(line) for line in output.split() if line.isdigit()]
    if not speeds:
        return {}
    clusters = [f"{speeds.count(khz)} × {khz / 1e6:.2f} GHz" for khz in sorted(set(speeds), reverse=True)]
    return {"Cores": str(len(speeds)), "Clusters": " + ".join(clusters)}


def parse_gpu(output: str) -> str | None:
    match = re.search(r"GLES:\s*(.+)", output)
    if not match:
        return None
    parts = [part.strip() for part in match[1].split(",")]
    return " ".join(parts[:2]) if len(parts) >= 2 else parts[0]


def parse_uptime(output: str) -> str | None:
    match = re.match(r"\s*(\d+)", output)
    if not match:
        return None
    minutes = int(match[1]) // 60
    days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60
    if days:
        return f"{days} d {hours} h"
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def parse_wifi(output: str) -> dict[str, str]:
    """Signal and speed only: the network's name says where the owner lives."""
    details = {}
    if "Wifi is disabled" in output:
        return {"State": "off"}
    if "Wifi is enabled" in output:
        details["State"] = "on, connected" if "Wifi is connected" in output else "on, not connected"
    signal = re.search(r"RSSI:\s*(-\d+)", output)
    if signal and int(signal[1]) > -127:
        details["Signal"] = f"{signal[1]} dBm"
    speed = re.search(r"Link speed:\s*(\d+)\s*Mbps", output)
    if speed:
        details["Link speed"] = f"{speed[1]} Mbps"
    frequency = re.search(r"Frequency:\s*(\d+)\s*MHz", output)
    if frequency:
        mhz = int(frequency[1])
        details["Band"] = "2.4 GHz" if mhz < 3000 else "5 GHz" if mhz < 5925 else "6 GHz"
    return details


def parse_cameras(output: str) -> dict[str, str]:
    """Direction and sensor size of each camera, from the static characteristics."""
    cameras: list[dict[str, str]] = []
    expect = None
    for line in output.splitlines():
        if "Camera HAL device" in line:
            cameras.append({})
            expect = None
        elif not cameras:
            continue
        elif "lens.facing" in line:
            expect = "facing"
        elif "info.pixelArraySize" in line:
            expect = "size"
        elif expect == "facing" and (match := re.search(r"\[(BACK|FRONT|EXTERNAL)", line)):
            cameras[-1].setdefault("facing", match[1].capitalize())
            expect = None
        elif expect == "size" and (match := re.search(r"\[(\d+) (\d+)", line)):
            cameras[-1].setdefault("size", f"{int(match[1]) * int(match[2]) / 1e6:.1f} MP")
            expect = None
    details: dict[str, str] = {}
    for camera in cameras:
        if "facing" in camera and "size" in camera:
            label = camera["facing"]
            details[label] = f"{details[label]}, {camera['size']}" if label in details else camera["size"]
    return details


def security_details(props: dict[str, str], raw: dict[str, str]) -> dict[str, str]:
    details = {}
    if props.get("ro.build.version.security_patch"):
        details["Security patch"] = props["ro.build.version.security_patch"]
    locked = props.get("ro.boot.flash.locked") or props.get("ro.boot.vbmeta.device_state")
    if locked:
        details["Bootloader"] = "locked" if locked in ("1", "locked") else "unlocked"
    boot = props.get("ro.boot.verifiedbootstate")
    if boot:
        meaning = {
            "green": "verified, original system",
            "yellow": "verified with a custom key",
            "orange": "not verified (bootloader unlocked)",
            "red": "verification failed",
        }
        details["Verified boot"] = meaning.get(boot, boot)
    if props.get("ro.crypto.state"):
        details["Storage encryption"] = "on" if props["ro.crypto.state"] == "encrypted" else "off"
    if "su" in raw:
        details["Root (su in PATH)"] = "found" if raw["su"].strip().startswith("/") else "not found"
    if props.get("ro.boot.warranty_bit") in ("0", "1") and props.get("ro.product.manufacturer") == "samsung":
        details["Knox warranty bit"] = "intact" if props["ro.boot.warranty_bit"] == "0" else "tripped"
    if raw.get("developer", "").strip() in ("0", "1"):
        details["Developer options"] = "on" if raw["developer"].strip() == "1" else "off"
    return details


def software_details(props: dict[str, str], raw: dict[str, str]) -> dict[str, str]:
    details = {}
    skin = props.get("ro.mi.os.version.name") or props.get("ro.miui.ui.version.name")
    if skin:
        details["Skin"] = f"HyperOS {skin[2:]}" if skin.startswith("OS") else f"MIUI {skin}"
    elif props.get("ro.build.version.oneui", "").isdigit():
        number = int(props["ro.build.version.oneui"])
        details["Skin"] = f"One UI {number // 10000}.{number // 100 % 100}"
    if props.get("ro.product.first_api_level"):
        details["Shipped with SDK"] = props["ro.product.first_api_level"]
    if props.get("ro.build.type"):
        details["Build type"] = props["ro.build.type"]
    if raw.get("kernel", "").strip():
        details["Kernel"] = raw["kernel"].strip().splitlines()[0]
    uptime = parse_uptime(raw.get("uptime", ""))
    if uptime:
        details["Running for"] = uptime
    total = raw.get("apps_all", "").count("package:")
    if total:
        details["Apps"] = f"{raw.get('apps_user', '').count('package:')} installed, {total} with the system's"
    return details


def cellular_details(props: dict[str, str]) -> dict[str, str]:
    details = {}
    operators = [name for name in props.get("gsm.sim.operator.alpha", "").split(",") if name]
    states = [state for state in props.get("gsm.sim.state", "").split(",") if state]
    if states:
        details["SIM"] = ", ".join(state.replace("_", " ").lower() for state in states)
    if operators:
        details["Operator"] = ", ".join(operators)
    network = [kind for kind in props.get("gsm.network.type", "").split(",") if kind and kind != "Unknown"]
    if network:
        details["Network"] = ", ".join(network)
    baseband = props.get("gsm.version.baseband", "").split(",")[0]
    if baseband:
        details["Modem firmware"] = baseband
    return details


def detail_components(props: dict[str, str], raw: dict[str, str]) -> list[Component]:
    """Everything beyond the basic parts, in display order."""
    components = []

    def add(name: str, details: dict[str, str]) -> None:
        if details:
            components.append(Component(name, details))

    chip = " ".join(filter(None, (props.get("ro.soc.manufacturer"), props.get("ro.soc.model"))))
    processor = {"Chip": chip} if chip else {}
    if props.get("ro.board.platform"):
        processor["Platform"] = props["ro.board.platform"]
    processor.update(parse_cpu(raw.get("cpu_freq", "")))
    if props.get("ro.product.cpu.abi"):
        processor["Architecture"] = props["ro.product.cpu.abi"]
    gpu = parse_gpu(raw.get("gles", ""))
    if gpu:
        processor["Graphics"] = gpu
    add("Processor", processor)
    add("Security", security_details(props, raw))
    add("Software", software_details(props, raw))
    add("Cellular", cellular_details(props))
    add("Wi-Fi", parse_wifi(raw.get("wifi", "")))
    add("Temperatures", parse_temperatures(raw.get("thermal", "")))
    sensors = parse_sensors(raw.get("sensors", ""))
    add("Sensors", {kind.capitalize(): f"{name} ({vendor})" if vendor else name for kind, name, vendor in sensors})
    return components


def add_usage(storage: Storage | None, raw: dict[str, str]) -> None:
    if storage is not None:
        storage.usage = parse_diskstats(raw.get("diskstats", ""))
