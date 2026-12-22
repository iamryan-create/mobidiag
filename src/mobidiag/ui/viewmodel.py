"""Turns a report into the plain values the QML pages show. No Qt here."""

from __future__ import annotations

from typing import Any

from ..models import Battery, Component, DeviceReport, PowerState, State, Status, Storage

_STATE_TITLES = {
    State.UNAUTHORIZED: "Waiting for your permission",
    State.UNPAIRED: "Waiting for your trust",
    State.OFFLINE: "Not ready",
    State.ERROR: "Could not be read",
}

SECTION_ICONS = {
    "Display": "smartphone",
    "Touchscreen": "pointer",
    "Cameras": "camera",
    "Battery": "battery",
    "Processor": "cpu",
    "Logic board": "circuit-board",
    "Modem": "radio-tower",
    "Cellular": "signal",
    "Wi-Fi": "wifi",
    "Security": "shield-check",
    "Software": "layers",
    "Temperatures": "thermometer",
    "Sensors": "compass",
    "Identifiers": "fingerprint",
    "Language and region": "globe",
    "Built in": "list-checks",
}

#: Storage kinds shown apart, and what the device's own labels are folded into.
_STORAGE_GROUPS = {
    "Apps": "Apps",
    "App data": "Apps",
    "App cache": "Apps",
    "Photos": "Photos",
    "Camera": "Photos",
    "iCloud photos": "Photos",
    "Videos": "Videos",
    "System": "System",
}
_STORAGE_ORDER = ("Apps", "Photos", "Videos", "System", "Other")


def gb(size: int | float) -> str:
    """Decimal units, as phone makers count them."""
    if size >= 1e12:
        return f"{size / 1e12:.2f} TB"
    if size >= 1e9:
        return f"{size / 1e9:.1f} GB" if size < 1e11 else f"{size / 1e9:.0f} GB"
    if size >= 1e6:
        return f"{size / 1e6:.0f} MB"
    return f"{size / 1e3:.0f} KB"


def duration(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def battery_view(battery: Battery | None) -> dict[str, Any] | None:
    if battery is None:
        return None
    facts = []

    def add(label: str, value: Any, text: str) -> None:
        if value is not None:
            facts.append({"label": label, "value": text})

    if battery.nominal_percent is not None:
        add("Raw reading", battery.capacity_percent, f"{battery.capacity_percent or 0:.0f}%")
    add("Charge cycles", battery.cycle_count, f"{battery.cycle_count}")
    add("Temperature", battery.temperature_c, f"{battery.temperature_c or 0:.1f} °C")
    add("Voltage", battery.voltage_mv, f"{(battery.voltage_mv or 0) / 1000:.2f} V")
    if battery.full_charge_capacity_mah and battery.design_capacity_mah:
        add("Full charge", 1, f"{battery.full_charge_capacity_mah} of {battery.design_capacity_mah} mAh")
    elif battery.design_capacity_mah:
        add("Design capacity", 1, f"{battery.design_capacity_mah} mAh")
    if battery.health:
        add("Health", 1, battery.health)
    return {
        "level": -1 if battery.level_percent is None else battery.level_percent,
        "power": battery.power.value if battery.power else "",
        "charging": battery.power is PowerState.CHARGING,
        "plugged": battery.power not in (None, PowerState.ON_BATTERY),
        "capacity": -1 if battery.health_percent is None else battery.health_percent,
        "estimated": battery.capacity_estimated,
        "watts": battery.power_w or 0,
        "facts": facts,
    }


def storage_view(storage: Storage | None) -> dict[str, Any] | None:
    if storage is None:
        return None
    used = storage.total_bytes - storage.free_bytes
    groups = dict.fromkeys(_STORAGE_ORDER, 0)
    for label, size in storage.usage.items():
        groups[_STORAGE_GROUPS.get(label, "Other")] += size
    known = sum(groups.values())
    if known and known <= used:
        groups["Other"] += used - known
    elif not known or known > used * 1.05:
        # Nothing told, or a sum that cannot be right (some counts overlap): show one block.
        groups = {"Used": used}
    segments = [
        {
            "label": label,
            "text": gb(size),
            "share": size / storage.total_bytes,
            # The colour belongs to the kind, whatever else is shown.
            "slot": _STORAGE_ORDER.index(label) if label in _STORAGE_ORDER else 0,
        }
        for label, size in groups.items()
        if size > 0
    ]
    return {
        "total": gb(storage.total_bytes),
        "free": gb(storage.free_bytes),
        "used": gb(used),
        "percent": storage.used_percent,
        "purgeable": gb(storage.purgeable_bytes) if storage.purgeable_bytes else "",
        "segments": segments,
    }


def section_view(component: Component) -> dict[str, Any]:
    return {
        "name": component.name,
        "icon": SECTION_ICONS.get(component.name, "cpu"),
        "private": component.private,
        "rows": [{"label": label, "value": value} for label, value in component.details.items()],
    }


def sections(components: list[Component]) -> list[dict[str, Any]]:
    """One section per part, with the parts that are only there or not gathered in one."""
    present = {c.name: c.details["Present"] for c in components if list(c.details) == ["Present"]}
    views = [section_view(c) for c in components if c.name not in present]
    if present:
        views.append(section_view(Component("Built in", present)))
    return views


def device_view(report: DeviceReport) -> dict[str, Any]:
    ready = report.state is State.READY
    android = report.platform == "android"
    memory = report.memory
    codes = [code for code in (report.model_number, report.codename, report.product_type) if code]
    screen = next((c.details for c in report.components if c.name == "Display"), {})
    facts = [
        ("System", report.os_version),
        ("Build", report.build),
        ("Model", " · ".join(codes)),
        ("Serial", report.serial),
    ]
    if screen.get("Resolution"):
        facts.insert(2, ("Display", " · ".join(filter(None, (screen["Resolution"], screen.get("Diagonal"))))))
    problems = sum(check.status in (Status.WARNING, Status.CRITICAL) for check in report.checks)
    verdict = ""
    if ready and report.checks:
        verdict = (
            "Everything looks fine"
            if not problems
            else "1 thing to look at"
            if problems == 1
            else f"{problems} things to look at"
        )
    return {
        "key": f"{report.platform}:{report.address}",
        "platform": report.platform,
        "title": report.title,
        "name": report.name or "",
        "os": report.os_version or "",
        "ready": ready,
        "stateTitle": _STATE_TITLES.get(report.state, ""),
        "notes": report.notes,
        "status": report.overall.value,
        "verdict": verdict,
        "facts": [{"label": label, "value": value} for label, value in facts if value],
        "battery": battery_view(report.battery),
        "storage": storage_view(report.storage),
        "memory": {
            "total": gb(memory.total_bytes),
            "available": gb(memory.available_bytes),
            "percent": 100 - memory.available_bytes * 100 / memory.total_bytes,
        }
        if memory and memory.total_bytes
        else None,
        "checks": [{"name": c.name, "message": c.message, "status": c.status.value} for c in report.checks],
        "sections": sections(report.components),
        "can": {
            "touchTest": ready and android,
            "bootloader": ready and android,
            "firmware": not android,
            "tools": ready,
        },
    }
