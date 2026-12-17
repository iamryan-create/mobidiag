"""Read iPhones and iPads through usbmuxd (pymobiledevice3)."""

from __future__ import annotations

import asyncio
from typing import Any

from .health import evaluate
from .models import BackendUnavailable, Battery, DeviceReport, State, Storage

#: Seconds to wait for the user to tap "Trust" on the device.
PAIR_TIMEOUT = 30


def build_report(
    udid: str,
    values: dict[str, Any],
    display_name: str | None,
    disk_usage: dict[str, Any] | None,
    battery_info: Any | None,
) -> DeviceReport:
    """Build a report from lockdown values, ``com.apple.disk_usage`` and a pymobiledevice3 ``BatteryInfo``."""
    version = values.get("ProductVersion")
    storage = None
    if disk_usage:
        total = disk_usage.get("TotalDataCapacity") or disk_usage.get("TotalDiskCapacity")
        free = disk_usage.get("TotalDataAvailable") or disk_usage.get("AmountDataAvailable")
        if total and free is not None:
            storage = Storage(total_bytes=int(total), free_bytes=int(free))

    battery = None
    if battery_info is not None:
        battery = Battery(
            level_percent=battery_info.level,
            charging=battery_info.is_charging,
            temperature_c=battery_info.temperature,
            voltage_mv=battery_info.voltage,
            cycle_count=battery_info.cycle_count,
            design_capacity_mah=battery_info.design_capacity,
            full_charge_capacity_mah=battery_info.full_charge_capacity,
        )

    device_class = values.get("DeviceClass")
    report = DeviceReport(
        platform="ios",
        serial=values.get("SerialNumber") or udid,
        manufacturer="Apple",
        model=display_name or values.get("ProductType"),
        name=values.get("DeviceName"),
        os_version=f"{'iPadOS' if device_class == 'iPad' else 'iOS'} {version}" if version else None,
        build=values.get("BuildVersion"),
        battery=battery,
        storage=storage,
    )
    report.checks = evaluate(report)
    return report


async def _collect_device(udid: str) -> DeviceReport:
    from pymobiledevice3.exceptions import (
        PairingDialogResponsePendingError,
        PairingError,
        PasswordRequiredError,
        PyMobileDevice3Exception,
        UserDeniedPairingError,
    )
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.diagnostics import DiagnosticsService

    def failed(state: State, note: str) -> DeviceReport:
        return DeviceReport(platform="ios", serial=udid, manufacturer="Apple", state=state, notes=[note])

    try:
        lockdown = await create_using_usbmux(serial=udid, pair_timeout=PAIR_TIMEOUT)
    except PasswordRequiredError:
        return failed(State.UNPAIRED, "Unlock the device with its passcode and run again.")
    except UserDeniedPairingError:
        return failed(State.UNPAIRED, "Pairing was refused on the device. Reconnect it and tap 'Trust'.")
    except PairingDialogResponsePendingError:
        return failed(State.UNPAIRED, "Tap 'Trust' on the device, then run again.")
    except PairingError as exc:
        return failed(State.UNPAIRED, f"Pairing failed: {exc}")
    except (PyMobileDevice3Exception, OSError) as exc:  # OSError covers TLS and socket failures
        return failed(State.ERROR, f"Could not connect: {exc!r}")

    notes = []
    async with lockdown:
        values = dict(lockdown.all_values)
        try:
            disk_usage = await lockdown.get_value(domain="com.apple.disk_usage")
        except (PyMobileDevice3Exception, OSError) as exc:
            disk_usage = None
            notes.append(f"Storage not available: {exc!r}")
        try:
            async with DiagnosticsService(lockdown) as diagnostics:
                battery_info = await diagnostics.get_battery_info()
        except (PyMobileDevice3Exception, OSError) as exc:
            battery_info = None
            notes.append(f"Battery not available: {exc!r}")
        else:
            if battery_info is None:
                notes.append("Battery data not reported by this device (common on old iOS versions).")
        report = build_report(udid, values, lockdown.display_name, disk_usage, battery_info)
    report.notes.extend(notes)
    return report


async def _collect_all() -> list[DeviceReport]:
    from pymobiledevice3.exceptions import ConnectionFailedToUsbmuxdError
    from pymobiledevice3.usbmux import list_devices

    try:
        devices = await list_devices()
    except (ConnectionFailedToUsbmuxdError, OSError) as exc:
        raise BackendUnavailable(f"usbmuxd not reachable ({exc!r}). Is the usbmuxd service installed?") from exc

    # A device on USB and Wi-Fi at once is listed twice: keep one entry, preferring USB.
    by_udid: dict[str, Any] = {}
    for device in devices:
        known = by_udid.get(device.serial)
        if known is None or (device.is_usb and not known.is_usb):
            by_udid[device.serial] = device
    return [await _collect_device(udid) for udid in by_udid]


def collect() -> list[DeviceReport]:
    """Read every iOS device that usbmuxd sees."""
    return asyncio.run(_collect_all())
