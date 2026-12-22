"""Turn raw readings into OK / warning / critical checks.

The thresholds are this tool's own heuristics, not manufacturer specifications.
"""

from __future__ import annotations

import datetime
import re

from .models import Check, DeviceReport, Status

#: Below this share of the design capacity, the battery is reported as worn.
BATTERY_CAPACITY_WARNING = 80.0
#: Battery temperature thresholds, in degrees Celsius.
TEMPERATURE_WARNING = 45.0
TEMPERATURE_CRITICAL = 55.0
#: Share of storage in use.
STORAGE_WARNING = 90.0
STORAGE_CRITICAL = 97.0

#: Android security patches come monthly; older than this many months, known holes stay open.
PATCH_MONTHS_WARNING = 12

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

        capacity = battery.health_percent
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

    checks.extend(_security_checks(report, datetime.date.today()))
    return checks


def _security_checks(report: DeviceReport, today: datetime.date) -> list[Check]:
    details = next((c.details for c in report.components if c.name == "Security"), {})
    checks = []
    boot = details.get("Verified boot", "")
    if boot:
        original = boot.startswith("verified, original")
        status = Status.OK if original else Status.CRITICAL if "failed" in boot else Status.WARNING
        checks.append(Check("System integrity", status, boot))
    patch = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", details.get("Security patch", ""))
    if patch:
        months = (today.year - int(patch[1])) * 12 + today.month - int(patch[2])
        age = "this month" if months <= 0 else "1 month old" if months == 1 else f"{months} months old"
        status = Status.OK if months <= PATCH_MONTHS_WARNING else Status.WARNING
        checks.append(Check("Security updates", status, f"patch {patch[0]}, {age}"))
    return checks
