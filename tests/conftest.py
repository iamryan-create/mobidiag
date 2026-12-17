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
