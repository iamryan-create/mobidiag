import pytest
from pymobiledevice3.services.diagnostics import BatteryInfo

from mobidiag import ios
from mobidiag.models import PowerState, Status

VALUES = {
    "DeviceName": "iPhone di Test",
    "DeviceClass": "iPhone",
    "ProductType": "iPhone15,2",
    "ProductVersion": "18.2",
    "BuildVersion": "22C152",
    "SerialNumber": "F2LXXXXXXXXX",
    "ModelNumber": "MQ0G3",
    "RegionInfo": "ZD/A",
    "HardwareModel": "D73AP",
    "BasebandVersion": "2.20.03",
}
DISK = {"TotalDataCapacity": 110_000_000_000, "TotalDataAvailable": 40_000_000_000}
IOREG = {
    "CurrentCapacity": 64,
    "IsCharging": False,
    "ExternalConnected": True,
    "Temperature": 3120,
    "Voltage": 3950,
    "CycleCount": 512,
    "DesignCapacity": 3200,
    "BatteryData": {"FullChargeCapacity": 2464},
}


def test_build_report():
    report = ios.build_report("00008120-000A1B2C3D4E5F", VALUES, "iPhone 14 Pro", DISK, BatteryInfo.from_ioregistry(IOREG))
    assert report.serial == "F2LXXXXXXXXX"
    assert report.title == "Apple iPhone 14 Pro"
    assert report.os_version == "iOS 18.2"
    assert report.battery.temperature_c == 31.2
    assert report.battery.capacity_percent == 77.0
    assert report.storage.free_bytes == 40_000_000_000
    checks = {c.name: c.status for c in report.checks}
    assert checks["Battery capacity"] is Status.WARNING
    assert checks["Battery temperature"] is Status.OK
    assert checks["Storage"] is Status.OK


def test_build_report_ipad_without_extras():
    values = dict(VALUES, DeviceClass="iPad", ProductType="iPad13,4")
    report = ios.build_report("udid", values, None, None, None)
    assert report.os_version == "iPadOS 18.2"
    assert report.model == "iPad13,4"
    assert report.checks == []


def test_components():
    raw = dict(IOREG, BatteryData={"Serial": "F8Y1234ABCD"})
    report = ios.build_report("udid", VALUES, "iPhone 14 Pro", None, BatteryInfo.from_ioregistry(raw), raw)
    components = {c.name: c.details for c in report.components}
    assert components["Logic board"] == {
        "Model number": "MQ0G3ZD/A",
        "Unit": "retail unit",
        "Board": "D73AP",
    }
    assert components["Modem"] == {"Firmware": "2.20.03"}
    assert components["Battery"] == {"Serial": "F8Y1234ABCD", "Design capacity": "3200 mAh"}


@pytest.mark.parametrize(
    ("flags", "power"),
    [
        ({"IsCharging": True, "ExternalConnected": True}, PowerState.CHARGING),
        ({"IsCharging": False, "ExternalConnected": True, "FullyCharged": True}, PowerState.FULL),
        ({"IsCharging": False, "ExternalConnected": True, "FullyCharged": False}, PowerState.NOT_CHARGING),
        ({"IsCharging": False, "ExternalConnected": False}, PowerState.ON_BATTERY),
    ],
)
def test_power_state(flags, power):
    assert ios.power_state(BatteryInfo.from_ioregistry(flags)) is power


def test_storage_counts_purgeable_space_apart():
    storage = ios.build_storage(
        {"TotalDataCapacity": 494_000, "TotalDataAvailable": 380_000, "AmountDataAvailable": 190_000, "PhotoUsage": 9}
    )
    assert (storage.free_bytes, storage.purgeable_bytes, storage.usage) == (190_000, 190_000, {"Photos": 9})


def test_storage_without_the_newer_value():
    storage = ios.build_storage({"TotalDataCapacity": 100, "TotalDataAvailable": 40})
    assert (storage.free_bytes, storage.purgeable_bytes) == (40, None)


def test_domains_become_details_and_identifiers_stay_private():
    domains = {
        "find_my": {"IsAssociated": True},
        "itunes": {"ScreenWidth": 1170, "ScreenHeight": 2532, "ScreenScaleFactor": 3.0},
    }
    report = ios.build_report("udid", dict(VALUES, PasswordProtected=True), None, None, None, None, domains)
    components = {c.name: c for c in report.components}
    assert components["Security"].details["Find My"] == "on"
    assert components["Display"].details == {"Resolution": "1170 × 2532 px", "Scale": "3×"}
    assert report.screen_px == (1170, 2532)
    assert components["Identifiers"].private
    assert "Identifiers" not in [c["name"] for c in report.to_dict()["components"]]
