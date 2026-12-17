from pymobiledevice3.services.diagnostics import BatteryInfo

from mobidiag import ios
from mobidiag.models import Status

VALUES = {
    "DeviceName": "iPhone di Test",
    "DeviceClass": "iPhone",
    "ProductType": "iPhone15,2",
    "ProductVersion": "18.2",
    "BuildVersion": "22C152",
    "SerialNumber": "F2LXXXXXXXXX",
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
