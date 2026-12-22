# mobidiag

Check and manage Android phones and iPhones, iPads and iPods touch from a Linux PC, over USB.

![mobidiag window with demo data](docs/screenshot.webp)

Status: in development (0.3). Reading a device is the part tried on real phones. Firmware, backups,
ringtones, apps and the live tests are new and so far tested only with simulated devices: read
[Before you change anything](#before-you-change-anything).

## What it does

| Page | Android | iPhone, iPad, iPod touch |
|---|---|---|
| **Overview** | outline drawn from the display's own geometry, battery, storage by kind, memory | outline to scale with the real colours of the model, battery, storage by kind |
| **Diagnosis** | checks, live charging power, touchscreen and button test, hardware details | checks, live charging power, hardware details |
| **Apps** | list with sizes, install APK, uninstall | list with sizes, install IPA (signed for the device), uninstall |
| **Backup** | copy photos and videos | copy photos and videos, full backup in Apple's format |
| **Ringtones** | install and set ringtones, message sounds and alarms | install ringtones |
| **Firmware** | restart into the bootloader or recovery | versions Apple signs, update or erase with an IPSW file, leave recovery mode, list of compatible jailbreaks |
| **Logs** | live log, crash summary | live log, crash reports, reading of kernel panics |

Restart, shut down, screenshot (iOS up to 16) and export of the report are always at hand.

| | |
|---|---|
| ![Ringtones page](docs/ringtones.webp) | ![Diagnosis page](docs/diagnosis.webp) |

## Requirements

- Linux and Python 3.10 or later.
- A graphics driver with OpenGL for the glass. Without one the window uses plain panels.
- **iPhone / iPad:** the `usbmuxd` service. iPods other than the iPod touch are not supported:
  they do not run iOS.
- **Android:** `adb` itself ships with the `adbutils` package. To use the phone without root
  you need udev rules for Android devices.
- To hear the ringtones: `pw-play`, `paplay`, `aplay`, `ffplay` or `mpv`. Most desktops have one.

| Distribution | Command |
|---|---|
| Arch | `sudo pacman -S --needed python usbmuxd libirecovery android-udev` then `sudo usermod -aG adbusers $USER` and log in again |
| Debian / Ubuntu | `sudo apt install python3-venv usbmuxd android-sdk-platform-tools-common` |

`libirecovery` is only for iPhones in recovery mode: it brings the udev rules for them.
If an `adb` server is already running on your system, mobidiag uses that one.

## Install

```bash
git clone https://github.com/iamryan-create/mobidiag.git
cd mobidiag
python3 -m venv .venv
.venv/bin/pip install -e .
```

To add mobidiag to your application menu:

```bash
scripts/install-desktop-entry.sh
```

## Prepare the device

- **Android:** enable *Developer options* (tap *Build number* seven times in *About phone*),
  turn on *USB debugging*, connect the cable and accept the *Allow USB debugging* prompt.
  Xiaomi phones also need *Install via USB* to install apps.
- **iPhone / iPad:** unlock the device, connect the cable and tap *Trust* on the
  *Trust this computer?* prompt. mobidiag waits up to 30 seconds for it.
  If pairing fails with "does not recognize this computer's pairing record", reset the trust
  settings on the device (*Settings → General → Reset → Reset Location & Privacy*), reconnect it
  and run `.venv/bin/pymobiledevice3 lockdown pair`.

## Graphical interface

```bash
.venv/bin/mobidiag-gui
```

Devices appear by themselves when you connect them. `mobidiag-gui --demo` shows invented devices:
nothing it does reaches a real phone.

Ctrl+1 to Ctrl+7 open the pages, F5 reads the devices again, Ctrl+, opens the settings: light, dark
or system theme, glass and movement on or off.

The window colour follows the phone. iOS does not tell which colour a phone is, so pick it once
under the drawing; Android phones have no public list of colours and get a neutral one.

## Before you change anything

- **Firmware.** An *update* keeps the data, an *erase* deletes everything and asks you to type
  `ERASE`. Make a backup first in both cases. mobidiag checks the file, the model, the battery and
  whether Apple still signs the version before it starts, and does not let you stop once the device
  is being written. Phones older than the iPhone 5s are not supported for this.
- **Jailbreaks** are listed for the exact model and build, with links to their own guides.
  mobidiag does not download or run them.
- **Android firmware** is not flashed: each maker has its own files and tools.
- **Ringtones on iPhone** are added to the list iTunes uses. mobidiag keeps a copy of the list
  before each change. The iPhone shows the new tone after a restart.
- **Backups** can be put back with Finder, iTunes or `pymobiledevice3 backup2 restore`.

What leaves your computer: the Firmware page asks [ipsw.me](https://ipsw.me) and
[AppleDB](https://appledb.dev) about the model, and Apple's servers for the firmware; the Ringtones
page downloads the sound you choose from GitHub. Nothing else is sent, and there are no statistics.

## Command line

```bash
mobidiag                        # full report of every connected device
mobidiag list                   # just the connected devices and their state
mobidiag report --platform ios  # only iOS devices (or: android)
mobidiag report --serial R5CW1234
mobidiag report --json          # machine-readable output
mobidiag report -o report.json  # text on screen, JSON to a file
mobidiag report --identifiers   # include IMEI, addresses and other private identifiers
```

Run the commands as `.venv/bin/mobidiag …`, or activate the virtualenv first.

Exit codes: `0` all good, `1` at least one warning, critical check or unreadable device,
`2` no devices found.

## Checks

The thresholds are this tool's own heuristics, not manufacturer specifications.
They are defined in `src/mobidiag/health.py`.

| Check | Warning | Critical |
|---|---|---|
| Battery capacity | below 80% of design capacity | — |
| Battery health (Android) | — | overheat, dead, over voltage, failure, cold |
| Battery temperature | 45 °C or more | 55 °C or more |
| Storage used | 90% or more | 97% or more |
| Security updates (Android) | patch more than a year old | — |
| System integrity (Android) | modified system or unlocked bootloader | failed verification |

Sizes are in decimal gigabytes (1 GB = 10⁹ bytes).

What the device says about its parts is information, not a verdict on whether a part is original:
neither Android nor iOS offers a way to check that from a computer, and mobidiag does not guess.

## Development

```bash
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

The tests use recorded command outputs and invented devices, so they need no phone.

| Script | What it makes |
|---|---|
| `scripts/build_shaders.sh` | the compiled shaders, after a change to a `.frag` file |
| `scripts/build_apple_devices.py` | names, chips and colours of Apple devices, from AppleDB |
| `scripts/build_ringtone_catalog.py` | the catalogue of sounds, with sizes and checksums |

## License and credits

GPL-3.0-or-later, see [LICENSE](LICENSE). mobidiag uses
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0-or-later),
[adbutils](https://github.com/openatx/adbutils) (MIT), [PySide6](https://doc.qt.io/qtforpython-6/)
(LGPL-3.0) and [PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause).

- Jailbreak data and device colours: [AppleDB](https://github.com/littlebyteorg/appledb) (MIT).
- Icons: [Lucide](https://lucide.dev) (ISC). Typeface:
  [Instrument Sans](https://github.com/Instrument/instrument-sans) (SIL Open Font License 1.1).
- Sounds, downloaded only when you choose them: Android Open Source Project (Apache-2.0),
  Ubuntu Touch (CC BY-SA 3.0, CC BY 4.0, CC BY 3.0, CC0), KDE Plasma Mobile (CC BY 4.0, CC BY-SA 4.0,
  CC0) and [akx/Notifications](https://github.com/akx/Notifications) (CC0). The Ringtones page shows
  the author and licence of each.

Apple, iPhone, Android and the other names belong to their owners, who have no part in this project.
