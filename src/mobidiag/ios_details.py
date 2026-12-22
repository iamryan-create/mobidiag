"""Turn raw lockdown and IORegistry values into the detailed part of an iOS report.

Apple does not document these values. Names and meanings follow what libimobiledevice,
pymobiledevice3 and people comparing them with the Settings app have worked out.
"""

from __future__ import annotations

from typing import Any

from .models import Component, Storage

#: Lockdown domains read besides the default one, by the key used here.
DOMAINS = {
    "international": "com.apple.international",
    "itunes": "com.apple.mobile.iTunes",
    "find_my": "com.apple.fmip",
    "chaperone": "com.apple.mobile.chaperone",
    "backup": "com.apple.mobile.backup",
    "developer": "com.apple.security.mac.amfi",
}

#: First letter of the model number, as sold.
_UNIT_KINDS = {
    "M": "retail unit",
    "F": "refurbished by Apple",
    "N": "replacement from Apple service",
    "P": "personalised (engraved)",
    "3": "demo unit",
}

_USAGE_LABELS = {
    "MobileApplicationUsage": "Apps",
    "PhotoUsage": "Photos",
    "CameraUsage": "Camera",
    "MediaCacheUsage": "Media cache",
    "CloudPhotosUsage": "iCloud photos",
}


def build_storage(disk_usage: dict[str, Any] | None) -> Storage | None:
    """Space on the data volume.

    ``TotalDataAvailable`` counts space iOS could clear by itself (caches, photos also in iCloud)
    as free; ``AmountDataAvailable`` is what is free right now, and what Settings › General ›
    About is based on. The difference is kept as purgeable.
    """
    if not disk_usage:
        return None
    total = disk_usage.get("TotalDataCapacity") or disk_usage.get("TotalDiskCapacity")
    with_purgeable = disk_usage.get("TotalDataAvailable")
    free = disk_usage.get("AmountDataAvailable")
    if free is None:
        free = with_purgeable
    if not total or free is None:
        return None
    purgeable = None
    if with_purgeable is not None and with_purgeable > free:
        purgeable = int(with_purgeable) - int(free)
    usage = {
        label: int(disk_usage[key]) for key, label in _USAGE_LABELS.items() if int(disk_usage.get(key) or 0) > 0
    }
    return Storage(total_bytes=int(total), free_bytes=int(free), purgeable_bytes=purgeable, usage=usage)


def battery_value(battery_raw: dict[str, Any], key: str) -> Any:
    """A battery property: iOS versions differ on whether it sits in ``BatteryData``."""
    value = battery_raw.get(key)
    return (battery_raw.get("BatteryData") or {}).get(key) if value is None else value


def _yes_no(value: Any) -> str:
    return "yes" if value else "no"


def _logic_board(values: dict[str, Any]) -> dict[str, str]:
    details = {}
    number = str(values.get("ModelNumber") or "")
    if number:
        details["Model number"] = f"{number}{values.get('RegionInfo') or ''}"
        if number[0] in _UNIT_KINDS:
            details["Unit"] = _UNIT_KINDS[number[0]]
    if values.get("HardwareModel"):
        details["Board"] = str(values["HardwareModel"])
    if values.get("CPUArchitecture"):
        details["Architecture"] = str(values["CPUArchitecture"])
    if values.get("ChipID"):
        details["Chip ID"] = f"0x{int(values['ChipID']):04X}"
    if values.get("FirmwareVersion"):
        details["Boot firmware"] = str(values["FirmwareVersion"])
    return details


def _battery(battery_raw: dict[str, Any]) -> dict[str, str]:
    details = {}
    serial = battery_value(battery_raw, "Serial")
    if serial:
        details["Serial"] = str(serial)
    for key, label in (
        ("DesignCapacity", "Design capacity"),
        ("NominalChargeCapacity", "Nominal capacity"),
        ("AppleRawMaxCapacity", "Raw full charge"),
        ("AppleRawCurrentCapacity", "Raw charge now"),
    ):
        value = battery_value(battery_raw, key)
        if isinstance(value, int) and value > 100:  # 100 stands for a percentage on some versions
            details[label] = f"{value} mAh"
    adapter = battery_raw.get("AdapterDetails")
    if battery_raw.get("ExternalConnected") and isinstance(adapter, dict):
        if adapter.get("Watts"):
            details["Power source"] = f"{adapter['Watts']} W"
        elif adapter.get("Description"):
            details["Power source"] = str(adapter["Description"])
    return details


def _cellular(values: dict[str, Any]) -> dict[str, str]:
    details = {}
    if values.get("SIMStatus"):
        status = str(values["SIMStatus"]).removeprefix("kCTSIMSupportSIMStatus")
        details["SIM"] = {"Ready": "ready", "NotInserted": "not inserted", "PINLocked": "PIN locked"}.get(
            status, status
        )
    carriers = [
        str(info["CFBundleIdentifier"]).rsplit(".", 1)[-1]
        for info in values.get("CarrierBundleInfoArray") or []
        if isinstance(info, dict) and info.get("CFBundleIdentifier")
    ]
    if carriers:
        details["Carrier settings"] = ", ".join(carriers)
    if values.get("BasebandStatus"):
        details["Modem"] = "working" if values["BasebandStatus"] == "BBInfoAvailable" else str(values["BasebandStatus"])
    return details


def _security(values: dict[str, Any], domains: dict[str, dict[str, Any]]) -> dict[str, str]:
    details = {}
    if values.get("ActivationState"):
        details["Activation"] = {
            "Activated": "activated",
            "Unactivated": "not activated",
            "FactoryActivated": "factory activated",
        }.get(values["ActivationState"], str(values["ActivationState"]))
    if "PasswordProtected" in values:
        details["Passcode"] = "set" if values["PasswordProtected"] else "not set"
    if "IsAssociated" in domains.get("find_my", {}):
        details["Find My"] = "on" if domains["find_my"]["IsAssociated"] else "off"
    if "DeviceIsChaperoned" in domains.get("chaperone", {}):
        details["Managed by an organisation"] = _yes_no(domains["chaperone"]["DeviceIsChaperoned"])
    if "DeveloperModeStatus" in domains.get("developer", {}):
        details["Developer mode"] = "on" if domains["developer"]["DeveloperModeStatus"] else "off"
    if "WillEncrypt" in domains.get("backup", {}):
        details["Encrypted backups"] = _yes_no(domains["backup"]["WillEncrypt"])
    return details


def _identifiers(udid: str, values: dict[str, Any]) -> dict[str, str]:
    details = {"UDID": udid}
    if values.get("UniqueChipID"):
        details["ECID"] = f"0x{int(values['UniqueChipID']):X}"
    for key, label in (
        ("SerialNumber", "Serial"),
        ("InternationalMobileEquipmentIdentity", "IMEI"),
        ("InternationalMobileEquipmentIdentity2", "IMEI 2"),
        ("PhoneNumber", "Phone number"),
        ("WiFiAddress", "Wi-Fi address"),
        ("BluetoothAddress", "Bluetooth address"),
        ("MLBSerialNumber", "Logic board serial"),
    ):
        if values.get(key):
            details[label] = str(values[key])
    return details


def build_components(
    udid: str,
    values: dict[str, Any],
    battery_raw: dict[str, Any] | None,
    domains: dict[str, dict[str, Any]] | None = None,
) -> list[Component]:
    domains = domains or {}
    components = []

    def add(name: str, details: dict[str, str], private: bool = False) -> None:
        if details:
            components.append(Component(name, details, private))

    itunes = domains.get("itunes", {})
    if itunes.get("ScreenWidth") and itunes.get("ScreenHeight"):
        display = {"Resolution": f"{itunes['ScreenWidth']} × {itunes['ScreenHeight']} px"}
        if itunes.get("ScreenScaleFactor"):
            display["Scale"] = f"{float(itunes['ScreenScaleFactor']):g}×"
        add("Display", display)
    add("Logic board", _logic_board(values))
    if values.get("BasebandVersion"):
        add("Modem", {"Firmware": str(values["BasebandVersion"])})
    if battery_raw:
        add("Battery", _battery(battery_raw))
    add("Cellular", _cellular(values))
    add("Security", _security(values, domains))
    region = {}
    if domains.get("international", {}).get("Language"):
        region["Language"] = str(domains["international"]["Language"])
    if domains.get("international", {}).get("Locale"):
        region["Region"] = str(domains["international"]["Locale"])
    if values.get("TimeZone"):
        region["Time zone"] = str(values["TimeZone"])
    add("Language and region", region)
    add("Identifiers", _identifiers(udid, values), private=True)
    return components


def screen_px(domains: dict[str, dict[str, Any]] | None) -> tuple[int, int] | None:
    itunes = (domains or {}).get("itunes", {})
    try:
        width, height = int(itunes["ScreenWidth"]), int(itunes["ScreenHeight"])
    except (KeyError, TypeError, ValueError):
        return None
    return (min(width, height), max(width, height)) if width > 0 and height > 0 else None
