import pytest
from conftest import DF, DUMPSYS_BATTERY, GETPROP, MEMINFO

from mobidiag import android
from mobidiag.models import PowerState, State, Status


def test_parse_getprop():
    props = android.parse_getprop(GETPROP)
    assert props["ro.product.model"] == "SM-S911B"
    assert props["ro.build.version.sdk"] == "34"


def test_parse_dumpsys_battery():
    battery = android.parse_dumpsys_battery(DUMPSYS_BATTERY)
    assert battery.level_percent == 85
    assert battery.charging is True
    assert battery.power is PowerState.CHARGING
    assert battery.temperature_c == 28.5
    assert battery.voltage_mv == 4231
    assert battery.health == "good"


def test_parse_dumpsys_battery_scale_and_bad_health():
    battery = android.parse_dumpsys_battery("  level: 40\n  scale: 50\n  health: 3\n  status: 3\n")
    assert battery.level_percent == 80
    assert battery.charging is False
    assert battery.power is None  # discharging, and no power source lines
    assert battery.health == "overheat"


def test_parse_df():
    storage = android.parse_df(DF)
    assert storage.total_bytes == 231261176 * 1024
    assert storage.free_bytes == 21261176 * 1024
    assert storage.used_percent == 90.8


def test_parse_df_garbage():
    assert android.parse_df("df: /data: Permission denied") is None


def test_parse_meminfo():
    memory = android.parse_meminfo(MEMINFO)
    assert memory.total_bytes == 7745696 * 1024
    assert memory.available_bytes == 3201024 * 1024


def test_build_report():
    report = android.build_report("R5CW1234", android.parse_getprop(GETPROP), DUMPSYS_BATTERY, DF, MEMINFO)
    assert report.title == "samsung SM-S911B"
    assert report.os_version == "Android 14 (SDK 34)"
    checks = {c.name: c.status for c in report.checks}
    assert checks == {
        "Battery health": Status.OK,
        "Battery temperature": Status.OK,
        "Storage": Status.WARNING,
    }
    assert report.overall is Status.WARNING


def test_parse_components():
    from conftest import COMPONENTS

    components = {c.name: c.details for c in android.parse_components(COMPONENTS)}
    assert components["Display"] == {
        "Resolution": "1080 × 2340 px",
        "Scaled to": "720 × 1560 px",
        "Density": "420 dpi",
    }
    assert components["Touchscreen"] == {"Controller": "sec_touchscreen"}
    assert components["Cameras"] == {"Count": "4"}
    assert components["Fingerprint sensor"] == {"Present": "yes"}
    assert components["NFC"] == {"Present": "yes"}
    assert components["Face unlock"] == {"Present": "no"}


def test_parse_components_tolerates_missing_output():
    assert android.parse_components({}) == []
    assert android.parse_components({"wm_size": "Physical size: 1080x2340\n"})[0].details == {
        "Resolution": "1080 × 2340 px"
    }


@pytest.mark.parametrize(
    ("adb_state", "state", "hint"),
    [
        ("unauthorized", State.UNAUTHORIZED, "Allow USB debugging"),
        ("no", State.ERROR, "adbusers"),
        ("offline", State.OFFLINE, "reconnect the cable"),
        ("recovery", State.OFFLINE, "recovery mode"),
    ],
)
def test_describe_state(adb_state, state, hint):
    got_state, note = android.describe_state(adb_state)
    assert got_state is state
    assert hint in note


XIAOMI_GETPROP = """\
[ro.product.manufacturer]: [Xiaomi]
[ro.product.model]: [2510EPC8BG]
[ro.product.device]: [flourite]
[ro.product.marketname]: [Xiaomi Test Phone]
"""


def test_marketing_name_codename_and_device_name():
    report = android.build_report(
        "abc", android.parse_getprop(XIAOMI_GETPROP), "", "", "", {"device_name": "Telefono di Ryan\n"}
    )
    assert report.title == "Xiaomi Test Phone"  # brand not repeated
    assert report.model_number == "2510EPC8BG"
    assert report.codename == "flourite"
    assert report.name == "Telefono di Ryan"


def test_without_marketing_name_or_device_name():
    props = android.parse_getprop(XIAOMI_GETPROP.replace("[ro.product.marketname]: [Xiaomi Test Phone]\n", ""))
    report = android.build_report("abc", props, "", "", "", {"device_name": "null\n"})
    assert report.title == "Xiaomi 2510EPC8BG"
    assert report.model_number is None
    assert report.codename == "flourite"
    assert report.name is None


@pytest.mark.parametrize(
    ("lines", "power"),
    [
        ("status: 5\n  USB powered: true\n", PowerState.FULL),
        ("status: 4\n  USB powered: true\n", PowerState.NOT_CHARGING),
        ("status: 3\n  AC powered: false\n  USB powered: true\n", PowerState.NOT_CHARGING),
        ("status: 3\n  AC powered: false\n  USB powered: false\n", PowerState.ON_BATTERY),
    ],
)
def test_power_state(lines, power):
    battery = android.parse_dumpsys_battery("  " + lines)
    assert battery.power is power
    assert battery.charging is False
