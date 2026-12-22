import datetime

from mobidiag import health
from mobidiag.models import Component, DeviceReport, Status

TODAY = datetime.date(2026, 12, 22)


def checks(**details):
    names = {"boot": "Verified boot", "patch": "Security patch"}
    security = Component("Security", {names[key]: value for key, value in details.items()})
    return [
        (check.name, check.status, check.message)
        for check in health._security_checks(DeviceReport("android", "x", components=[security]), TODAY)
    ]


def test_security_patch_age():
    assert checks(patch="2026-11-05") == [("Security updates", Status.OK, "patch 2026-11-05, 1 month old")]
    assert checks(patch="2025-06-01")[0][1:] == (Status.WARNING, "patch 2025-06-01, 18 months old")


def test_verified_boot():
    assert checks(boot="verified, original system")[0][1] is Status.OK
    assert checks(boot="not verified (bootloader unlocked)")[0][1] is Status.WARNING
    assert checks(boot="verification failed")[0][1] is Status.CRITICAL


def test_nothing_known():
    assert health._security_checks(DeviceReport("ios", "x"), TODAY) == []
