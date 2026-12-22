"""Turn raw readings into OK / warning / critical checks.

The thresholds are this tool's own heuristics, not manufacturer specifications.
"""

from __future__ import annotations

from .models import Check, DeviceReport, Status

#: Below this share of the design capacity, the battery is reported as worn.
BATTERY_CAPACITY_WARNING = 80.0
#: Battery temperature thresholds, in degrees Celsius.
TEMPERATURE_WARNING = 45.0
TEMPERATURE_CRITICAL = 55.0
#: Share of storage in use.
STORAGE_WARNING = 90.0
STORAGE_CRITICAL = 97.0

_ANDROID_BAD_HEALTH = {"overheat", "dead", "over voltage", "unspecified failure", "cold"}


def evaluate(report: DeviceReport) -> list[Check]:
    checks: list[Check] = []
    battery = report.battery
    if battery is not None:
        if battery.health is not None:
            if battery.health == "good":
                checks.append(Check("Battery health", Status.OK, "good"))
            elif battery.health in _ANDROID_BAD_HEALTH:
                checks.append(Check("Battery health", Status.CRITICAL, battery.health))
            else:
                checks.append(Check("Battery health", Status.UNKNOWN, battery.health))

        capacity = battery.capacity_percent
        if capacity is not None:
            status = Status.OK if capacity >= BATTERY_CAPACITY_WARNING else Status.WARNING
            estimate = " (phone's own estimate)" if battery.capacity_estimated else ""
            message = f"{capacity:.0f}% of design capacity{estimate}"
            if battery.cycle_count is not None:
                message += f", {battery.cycle_count} cycles"
            checks.append(Check("Battery capacity", status, message))

        if battery.temperature_c is not None:
            temp = battery.temperature_c
            if temp >= TEMPERATURE_CRITICAL:
                status = Status.CRITICAL
            elif temp >= TEMPERATURE_WARNING:
                status = Status.WARNING
            else:
                status = Status.OK
            checks.append(Check("Battery temperature", status, f"{temp:.1f} °C"))

    if report.storage is not None:
        used = report.storage.used_percent
        if used >= STORAGE_CRITICAL:
            status = Status.CRITICAL
        elif used >= STORAGE_WARNING:
            status = Status.WARNING
        else:
            status = Status.OK
        checks.append(Check("Storage", status, f"{used:.0f}% used"))

    return checks
