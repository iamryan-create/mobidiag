"""Read iPhones and iPads through usbmuxd (pymobiledevice3)."""

from __future__ import annotations

import asyncio
from typing import Any

from .health import evaluate
from .models import BackendUnavailable, Battery, Component, DeviceReport, PowerState, State, Storage

#: Seconds to wait for the user to tap "Trust" on the device.
PAIR_TIMEOUT = 30


def power_state(battery_info: Any) -> PowerState | None:
    if battery_info.is_charging:
        return PowerState.CHARGING
    if battery_info.external_connected:
        return PowerState.FULL if battery_info.fully_charged else PowerState.NOT_CHARGING
    if battery_info.external_connected is False:
        return PowerState.ON_BATTERY
    return None


def build_components(values: dict[str, Any], battery_raw: dict[str, Any] | None) -> list[Component]:
    components = []
    model: dict[str, str] = {}
    if values.get("ModelNumber"):
        model["Model number"] = f"{values['ModelNumber']}{values.get('RegionInfo') or ''}"
    if values.get("HardwareModel"):
        model["Board"] = str(values["HardwareModel"])
    if values.get("FirmwareVersion"):
        model["Boot firmware"] = str(values["FirmwareVersion"])
    if model:
        components.append(Component("Logic board", model))
    if values.get("BasebandVersion"):
        components.append(Component("Modem", {"Firmware": str(values["BasebandVersion"])}))
    if battery_raw:
        serial = battery_raw.get("Serial") or (battery_raw.get("BatteryData") or {}).get("Serial")
        if serial:
            components.append(Component("Battery", {"Serial": str(serial)}))
    return components


def build_report(
    udid: str,
    values: dict[str, Any],
    display_name: str | None,
    disk_usage: dict[str, Any] | None,
    battery_info: Any | None,
    battery_raw: dict[str, Any] | None = None,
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
            power=power_state(battery_info),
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
        product_type=values.get("ProductType"),
        name=values.get("DeviceName"),
        os_version=f"{'iPadOS' if device_class == 'iPad' else 'iOS'} {version}" if version else None,
        build=values.get("BuildVersion"),
        battery=battery,
        storage=storage,
        components=build_components(values, battery_raw),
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
    from pymobiledevice3.services.diagnostics import BatteryInfo, DiagnosticsService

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
                battery_raw = await diagnostics.get_battery()
            battery_info = None if battery_raw is None else BatteryInfo.from_ioregistry(battery_raw)
        except (PyMobileDevice3Exception, OSError) as exc:
            battery_raw = battery_info = None
            notes.append(f"Battery not available: {exc!r}")
        else:
            if battery_info is None:
                notes.append("Battery data not reported by this device (common on old iOS versions).")
        report = build_report(udid, values, lockdown.display_name, disk_usage, battery_info, battery_raw)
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
