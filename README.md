# mobidiag

Diagnose Android phones and iPhones/iPads connected to a Linux PC over USB.

For every device it reads model, OS version, battery (level, temperature, voltage, health;
on iOS also charge cycles and remaining capacity), storage, memory and hardware components,
and flags anything that looks wrong. It has a graphical interface and a command line.

![mobidiag window, with sample data](docs/screenshot.png)

Status: early version (0.2).

## Requirements

- Linux and Python 3.10 or later.
- **iPhone / iPad:** the `usbmuxd` service. iPods other than the iPod touch are not supported:
  they do not run iOS.
- **Android:** `adb` itself ships with the `adbutils` package. To use the phone without root
  you need udev rules for Android devices.

| Distribution | Command |
|---|---|
| Arch | `sudo pacman -S --needed python usbmuxd android-udev` then `sudo usermod -aG adbusers $USER` and log in again |
| Debian / Ubuntu | `sudo apt install python3-venv usbmuxd android-sdk-platform-tools-common` |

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
- **iPhone / iPad:** unlock the device, connect the cable and tap *Trust* on the
  *Trust this computer?* prompt. mobidiag waits up to 30 seconds for it.
  If pairing fails with "does not recognize this computer's pairing record", reset the trust
  settings on the device (*Settings → General → Reset → Reset Location & Privacy*), reconnect it
  and run `.venv/bin/pymobiledevice3 lockdown pair`.

## Graphical interface

```bash
.venv/bin/mobidiag-gui
```

Connect a device and press **Refresh** (F5). **Export JSON** (Ctrl+S) saves the full report.
**Settings** switches between light, dark and system theme, and links to this repository.
The version is shown in the bottom-right corner of the window.

## Command line

```bash
mobidiag                        # full report of every connected device
mobidiag list                   # just the connected devices and their state
mobidiag report --platform ios  # only iOS devices (or: android)
mobidiag report --serial R5CW1234
mobidiag report --json          # machine-readable output
mobidiag report -o report.json  # text on screen, JSON to a file
```

Run the commands as `.venv/bin/mobidiag …`, or activate the virtualenv first.

Exit codes: `0` all good, `1` at least one warning, critical check or unreadable device,
`2` no devices found.

## Checks

The thresholds are this tool's own heuristics, not manufacturer specifications.
They are defined in `src/mobidiag/health.py`.

| Check | Warning | Critical |
|---|---|---|
| Battery capacity (iOS) | below 80% of design capacity | — |
| Battery health (Android) | — | overheat, dead, over voltage, failure, cold |
| Battery temperature | 45 °C or more | 55 °C or more |
| Storage used | 90% or more | 97% or more |

Sizes are in decimal gigabytes (1 GB = 10⁹ bytes).

## Components

What the device reports about its hardware. This is information, not a verdict on whether
a part is original: neither Android nor iOS offers a way to check that from a computer, and
mobidiag does not guess.

| Platform | Components |
|---|---|
| Android | display resolution and density, touchscreen controller, number of cameras, fingerprint sensor, face unlock, NFC, mobile network |
| iOS | model number and logic board, boot firmware, modem firmware, battery serial number (when the battery reports it) |

## Development

```bash
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

The tests use recorded command outputs, so they need no device.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE). mobidiag uses
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0-or-later) and
[adbutils](https://github.com/openatx/adbutils) (MIT).
