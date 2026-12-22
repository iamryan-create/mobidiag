# mobidiag

Check and manage Android phones and iPhones, iPads and iPods touch from a Linux PC, over USB.
Game controllers and consoles too.

![mobidiag window with demo data](docs/screenshot.webp)

Made by [TheOneThatExists](https://github.com/iamryan-create).

## Tested on

| Device | What was tried |
|---|---|
| Android 17 | reading the phone |
| iPhone 12 Pro | reading the phone |

Everything else is so far tested only with simulated devices: firmware, backups, ringtones, apps, the live tests,
controllers and consoles. Read [Before you change anything](#before-you-change-anything), and please
[report](https://github.com/iamryan-create/mobidiag/issues) what works and what does not.

## What it does

| Page | Android | iPhone, iPad, iPod touch |
|---|---|---|
| **Overview** | photo of the Pixels, for the others an outline from the display's own geometry; battery, storage by kind, memory | photo in the colour of yours, or an outline to scale; battery, storage by kind |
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
| ![Controllers page](docs/controllers.webp) | ![Consoles page](docs/consoles.webp) |

### Controllers

Drawn by model, with every button, trigger and stick moving as you press it. The page measures how far
the sticks drift and whether they reach the edge all the way round, checks buttons and triggers one by
one, makes the controller vibrate, and shows battery and motion sensors where Linux gives them.

DualSense and DualSense Edge, DualShock 4 and 3, Xbox 360, One, Series and Elite, Switch Pro, Joy-Con, the
Switch 2 ones and both Steam Controllers are recognised; any other gamepad that Linux knows gets a neutral
drawing. USB or Bluetooth.

**Hall effect and TMR sticks** read a magnet and have no contact that wears out, which is what makes ordinary sticks
drift. mobidiag says so for the models whose maker states it, and you can say it yourself for the others. It still
measures them: a magnetic stick can be badly calibrated or damaged.

**Steam Controller.** Close Steam first: while it runs, it keeps the controller for itself. The 2015 one works by cable
or with its receiver. The 2026 one needs Linux 7.3 or later, and starts as a mouse: hold the Menu button for half a
second to make it a controller. The trackpads are shown too.

A photo of your own is shown instead of a drawing when `~/.local/share/mobidiag/controllers` has both the picture, such
as `steam-2026.png`, and a `steam-2026.json` that tells where its buttons are, in pixels of the photo: `controls` and
`trackpads` as `[x, y, width, height, radius, angle]` from their centre, `sticks` as `[x, y, radius]`, `shoulders` like
the controls, and `lift`, the room above the photo.

### Consoles

| Console | What it does | How it connects |
|---|---|---|
| PlayStation 5, PlayStation 4 | name, on or rest mode, version of the system, game that is running | local network, with Remote Play enabled on the console |
| Xbox One, Xbox Series | name and whether it is on | local network; some consoles do not answer |
| Switch, Switch 2 | copy of screenshots and videos | USB, with *Copy to PC via USB Connection* open on the console; or its microSD card |
| 3DS, 2DS | list and copy of saves, copy of photos, space | the SD card in a reader |
| PSP | list and copy of saves, photos, videos and music, space | USB, or the memory card in a reader |
| Steam Deck | battery capacity and cycles, SSD health, temperatures, space | SSH |

PlayStation 5, Slim, Digital and Pro, PlayStation 4, Slim and Pro, every Xbox since the One, every Switch, 3DS and
PSP, and the LCD and OLED Steam Deck are shown in a photo, or in a drawing until the photo is there. The Switch and
the Steam Deck tell which one they are; for the others the model is chosen once from the pictures, because they do
not say it. A photo of your own is shown instead when it is in `~/.local/share/mobidiag/consoles` with the name of the
model, such as `ps5-slim.png` (the names are in [models.py](src/mobidiag/gaming/models.py)).

A Switch, a PlayStation 4 or 5 and an Xbox do not offer their saves to a computer, so mobidiag cannot copy them.
Saves copied from a 3DS card are encrypted and work only on the console they came from. mobidiag does not install
games or modified firmware on consoles.

## Requirements

- Linux and Python 3.10 or later.
- A graphics driver with OpenGL for the glass. Without one the window uses plain panels.
- **iPhone / iPad:** the `usbmuxd` service. iPods other than the iPod touch are not supported:
  they do not run iOS.
- **Android:** `adb` itself ships with the `adbutils` package. To use the phone without root
  you need udev rules for Android devices.
- **Controllers** need nothing more on most desktops, except the 2026 Steam Controller: Linux 7.3 or later. If mobidiag says that it may not read one, install
  the udev rules for game devices (Arch: `game-devices-udev`, from the AUR).
- **Switch:** the udev rules that come with `libmtp`. **Steam Deck:** the `ssh` command.
- To hear the ringtones: `pw-play`, `paplay`, `aplay`, `ffplay` or `mpv`. Most desktops have one.

| Distribution | Command |
|---|---|
| Arch | `sudo pacman -S --needed python usbmuxd libirecovery android-udev libmtp openssh` then `sudo usermod -aG adbusers $USER` and log in again |
| Debian / Ubuntu | `sudo apt install python3-venv usbmuxd android-sdk-platform-tools-common libmtp-runtime openssh-client` |

`libirecovery` is only for iPhones in recovery mode: it brings the udev rules for them.
If an `adb` server is already running on your system, mobidiag uses that one.

## Install

```bash
git clone https://github.com/iamryan-create/mobidiag.git
cd mobidiag
python3 -m venv .venv
.venv/bin/pip install -e .
```

To update it later, run `git pull` and then the last command again: a new version can need new packages.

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

- **Steam Deck:** in Desktop Mode open Konsole, choose a password with `passwd`, then start SSH with
  `sudo systemctl start sshd` (it stops at the next restart). Give its address on the Consoles page.

## Graphical interface

```bash
.venv/bin/mobidiag-gui
```

Devices appear by themselves when you connect them. `mobidiag-gui --demo` shows invented devices:
nothing it does reaches a real phone.

Ctrl+1 to Ctrl+9 open the pages, F5 reads the devices again, Ctrl+, opens the settings: light, dark
or system theme, one of three backgrounds, and glass, movement and photos on or off.

The window colour follows the phone. iOS does not tell which colour a phone is, so pick it once
under the picture; Android phones have no public list of colours and get a neutral one.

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
- **Consoles** are only read. Copies never replace a file you already have, and nothing is deleted from a
  console or a card. mobidiag keeps the address of a Steam Deck but not its password.
- **Backups** can be put back with Finder, iTunes or `pymobiledevice3 backup2 restore`.

What leaves your computer: with photos on, [AppleDB](https://appledb.dev) is asked for the picture of your
iPhone, so it sees the model, and the first time you open the Consoles page the photos of all consoles that are not
in the package come from [Wikimedia Commons](https://commons.wikimedia.org); the Firmware page asks [ipsw.me](https://ipsw.me) and AppleDB about the model
and its versions, and Apple's servers for the firmware; the Ringtones
page downloads the sound you choose from GitHub. The Consoles page asks the local network which consoles
are there. Nothing else is sent, and there are no statistics.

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
| Stick at rest | 6% of the travel or more off centre | 13% or more |
| Edge of a stick | less than 92% in some direction | less than 80% |
| Processor of a Steam Deck | 90 °C or more | 100 °C or more |

The limits for sticks are in `src/mobidiag/gaming/sticks.py`, those for the Steam Deck in `deck.py` next to it.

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
| `scripts/build_phone_art.py` | the Pixel frames, from the source code of Android Studio |
| `scripts/build_ringtone_catalog.py` | the catalogue of sounds, with sizes and checksums |

## License and credits

Made by [TheOneThatExists](https://github.com/iamryan-create).

GPL-3.0-or-later, see [LICENSE](LICENSE). mobidiag uses
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0-or-later),
[adbutils](https://github.com/openatx/adbutils) (MIT), [PySide6](https://doc.qt.io/qtforpython-6/)
(LGPL-3.0), [PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause),
[PyUSB](https://github.com/pyusb/pyusb) (BSD-3-Clause) and [ifaddr](https://github.com/ifaddr/ifaddr) (MIT).

- Jailbreak data and device colours: [AppleDB](https://github.com/littlebyteorg/appledb) (MIT).
- Photos of Apple devices and the pictures of iOS versions belong to Apple. They are not part of this project:
  mobidiag downloads the ones it shows from AppleDB and keeps them in its cache.
- Photos of consoles: Wikimedia Commons, many of them by [Evan Amos](https://commons.wikimedia.org/wiki/User:Evan-Amos)
  and in the public domain. Author and licence are below each photo and in
  [credits.json](src/mobidiag/art/consoles/credits.json). Those in the package were made smaller and trimmed, and the Kinect was
  taken out of the one of the Xbox One.
- Pixel frames: [Android Studio](https://github.com/JetBrains/android), Android Open Source Project (Apache-2.0).
- Icons: [Lucide](https://lucide.dev) (ISC). Typeface:
  [Instrument Sans](https://github.com/Instrument/instrument-sans) (SIL Open Font License 1.1).
- Sounds, downloaded only when you choose them: Android Open Source Project (Apache-2.0),
  Ubuntu Touch (CC BY-SA 3.0, CC BY 4.0, CC BY 3.0, CC0), KDE Plasma Mobile (CC BY 4.0, CC BY-SA 4.0,
  CC0) and [akx/Notifications](https://github.com/akx/Notifications) (CC0). The Ringtones page shows
  the author and licence of each.

The drawings of phones, consoles and controllers are the project's own and carry no logos; the screenshots here show
those. Apple, iPhone,
Android, Pixel, PlayStation, Xbox, Nintendo Switch, Steam and the other names belong to their owners, who have no
part in this project.
