from mobidiag import android_details as d
from mobidiag.models import Storage

DISPLAY = (
    '    DisplayDeviceInfo{"Built-in Screen": uniqueId="local:4630946757838140033", 1220 x 2712, modeId 1, '
    "supportedModes [{id=1, width=1220, height=2712, fps=120.00001, vsync=120.00001}, "
    "{id=2, width=1220, height=2712, fps=60.0, vsync=60.0}], "
    "HdrCapabilities HdrCapabilities{mSupportedHdrTypes=[1, 2, 3, 4], mMaxLuminance=1000.0}, "
    "density 520, 446.4 x 446.9 dpi, appVsyncOff 1000000, touch INTERNAL, "
    "cutout DisplayCutout{insets=Rect(0, 110 - 0, 0) waterfall=Insets{left=0, top=0, right=0, bottom=0} "
    "boundingRect={Bounds=[Rect(0, 0 - 0, 0), Rect(572, 40 - 648, 110), Rect(0, 0 - 0, 0), Rect(0, 0 - 0, 0)]} "
    "cutoutPathParserInfo={}}, "
    "RoundedCorners{[RoundedCorner{position=TopLeft, radius=140, center=Point(140, 140)}]}}"
)


def test_geometry():
    geometry = d.parse_geometry(DISPLAY)
    assert (geometry.width_px, geometry.height_px) == (1220, 2712)
    assert geometry.corner_radius_px == 140
    assert geometry.cutouts == [(572, 40, 648, 110)]
    assert d.parse_geometry("nothing here") is None


def test_display_details():
    details = d.parse_display_details(DISPLAY)
    assert details["Refresh rate"] == "60 / 120 Hz"
    assert details["HDR"] == "Dolby Vision, HDR10, HLG, HDR10+"
    assert details["Diagonal"] == "6.66″"


def test_storage_usage():
    storage = Storage(1000, 500)
    d.add_usage(storage, {"diskstats": "App Size: 120\nPhotos Size: 30\nAudio Size: 0\nCache Free: x\n"})
    assert storage.usage == {"Apps": 120, "Photos": 30}


def test_capacity():
    text = "  Estimated battery capacity: 6500 mAh\n  Last learned battery capacity: 6402 mAh\n"
    assert d.parse_capacity(text) == (6500, 6402)
    assert d.parse_capacity("") == (None, None)


def test_cpu_clusters():
    assert d.parse_cpu("2000000\n" * 6 + "3250000\n3250000\n") == {
        "Cores": "8",
        "Clusters": "2 × 3.25 GHz + 6 × 2.00 GHz",
    }


def test_temperatures_keep_the_hottest():
    text = (
        "Temperature{mValue=41.2, mType=0, mName=cpu0, mStatus=0}\n"
        "Temperature{mValue=44.0, mType=0, mName=cpu1, mStatus=0}\n"
        "Temperature{mValue=NaN, mType=3, mName=skin, mStatus=0}\n"
    )
    assert d.parse_temperatures(text) == {"CPU": "44.0 °C"}


def test_wifi_leaves_the_network_name_out():
    text = 'Wifi is enabled\nWifi is connected to "Casa Rossi"\nWifiInfo: SSID: "Casa Rossi", RSSI: -52, Link speed: 864Mbps, Frequency: 5180MHz\n'
    details = d.parse_wifi(text)
    assert details == {"State": "on, connected", "Signal": "-52 dBm", "Link speed": "864 Mbps", "Band": "5 GHz"}


def test_security():
    props = {"ro.boot.flash.locked": "0", "ro.boot.verifiedbootstate": "orange", "ro.crypto.state": "encrypted"}
    details = d.security_details(props, {"su": "", "developer": "1"})
    assert details["Bootloader"] == "unlocked"
    assert details["Root (su in PATH)"] == "not found"
    assert details["Developer options"] == "on"


def test_uptime():
    assert d.parse_uptime("93784.12 1234.5") == "1 d 2 h"
    assert d.parse_uptime("605.0 1.0") == "10 min"
