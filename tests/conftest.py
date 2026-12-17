GETPROP = """\
[ro.build.display.id]: [UP1A.231005.007]
[ro.build.version.release]: [14]
[ro.build.version.sdk]: [34]
[ro.product.device]: [dm1q]
[ro.product.manufacturer]: [samsung]
[ro.product.model]: [SM-S911B]
"""

DUMPSYS_BATTERY = """\
Current Battery Service state:
  AC powered: false
  USB powered: true
  Wireless powered: false
  Max charging current: 500000
  Max charging voltage: 5000000
  Charge counter: 3012000
  status: 2
  health: 2
  present: true
  level: 85
  scale: 100
  voltage: 4231
  temperature: 285
  technology: Li-ion
"""

DF = """\
Filesystem        1K-blocks     Used Available Use% Mounted on
/dev/block/dm-48  231261176 210000000  21261176  91% /data
"""

MEMINFO = """\
MemTotal:        7745696 kB
MemFree:          212340 kB
MemAvailable:    3201024 kB
Buffers:            2048 kB
"""

WM_SIZE = "Physical size: 1080x2340\nOverride size: 720x1560\n"
WM_DENSITY = "Physical density: 420\n"
GETEVENT = """\
add device 1: /dev/input/event3
  name:     "gpio-keys"
  events:
    KEY (0001): KEY_VOLUMEUP KEY_VOLUMEDOWN
add device 2: /dev/input/event2
  name:     "sec_touchscreen"
  events:
    ABS (0003): ABS_MT_SLOT : value 0, min 0, max 9, fuzz 0, flat 0, resolution 0
                ABS_MT_POSITION_X : value 0, min 0, max 4095, fuzz 0, flat 0, resolution 0
"""
CAMERA = "== Service global info: ==\n\nNumber of camera devices: 4\nNumber of normal camera devices: 3\n"
FEATURES = "feature:android.hardware.camera\nfeature:android.hardware.fingerprint\nfeature:android.hardware.nfc=1\nfeature:android.hardware.telephony\n"
COMPONENTS = {
    "wm_size": WM_SIZE,
    "wm_density": WM_DENSITY,
    "getevent": GETEVENT,
    "camera": CAMERA,
    "features": FEATURES,
}
