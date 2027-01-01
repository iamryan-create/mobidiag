# mobidiag

Check and manage Android phones and iPhones, iPads and iPods touch from a Linux or Windows PC, over USB.
Game controllers, consoles and keyboards too.

![mobidiag window with demo data](docs/screenshot.webp)

**[See the website](https://iamryan-create.github.io/mobidiag/)**, with screenshots and downloads.

Made by [TheOneThatExists](https://github.com/iamryan-create).

mobidiag for Android is on Orion Store:

<a href="https://rookieenough.github.io/Orion-Data/app/?id=mobidiag"><img src="docs/orion-badge.webp" alt="Get it on Orion Store" height="52"></a>

## New in 2.0

- **Wallpapers, since 2.0.2:** 48 free photos and drawings, or a picture of yours, set on an Android phone at once and sent
  to an iPhone with a QR code.
- **Android support has arrived:** [mobidiag for Android](android/README.md) checks the phone it runs on, without a
  computer. Get `mobidiag-android-v1.1.0.apk` from
  [its release](https://github.com/iamryan-create/mobidiag/releases/tag/android-v1.1.0), or from
  [Orion Store](https://rookieenough.github.io/Orion-Data/app/?id=mobidiag).
- **Steam Controller support on Android:** the app reads both models directly, by cable or Bluetooth, without Steam.
- **338 new sounds** for ringtones, messages and alarms, from free music libraries and sorted by style.
- **A new look:** plain black or white, a colour of your choice, and real photos of many more phones and controllers.

## Tested on

| Device | What was tried |
|---|---|
| Android 17 | reading the phone, and a test build of 2.0 |
| iPhone 12 Pro | reading the phone |
| iPhone 6s | a test build of 2.0 |
| iPhone 4 | a test build of 2.0 |

Backups, ringtones, wallpapers, apps, the live tests, controllers and consoles have been tried on real devices too. Only firmware is
so far tested with simulated devices alone. Read [Before you change anything](#before-you-change-anything), and please
[report](https://github.com/iamryan-create/mobidiag/issues) what works and what does not.

The application itself is opened with invented devices, after every change, on Ubuntu 22.04, 24.04 and 26.04, Debian 12
and 13, Fedora, AlmaLinux 9 and 10, Rocky Linux 10, Arch Linux, Manjaro, openSUSE Leap 16 and Tumbleweed, each in a
container, and on Windows, where the installer is tried too. No real device has been tried on Windows yet.

## What it does

| Page | Android | iPhone, iPad, iPod touch |
|---|---|---|
| **Overview** | photo of the Pixels, the Nexus and some Galaxy, Huawei, Redmi and Nothing models, for the others an outline from the display's own geometry; battery, storage by kind, memory | photo in the colour of yours, or an outline to scale; battery, storage by kind |
| **Diagnosis** | checks, touchscreen and button test, hardware details | checks, hardware details |
| **Apps** | list with sizes, install APK, uninstall | list with sizes, install IPA (signed for the device), uninstall |
| **Backup** | copy photos and videos | copy photos and videos, full backup in Apple's format |
| **Ringtones** | hundreds of free sounds, from chiptune to calm piano; install and set ringtones, message sounds and alarms | the same sounds, installed as ringtones |
| **Wallpapers** | 48 free photos and drawings, or a picture of yours: set on the home screen, the lock screen or both, and the earlier one put back | the same pictures, sent over the Wi-Fi with a QR code: the last taps are yours |
| **Firmware** | restart into the bootloader or recovery | versions Apple signs, update or erase with an IPSW file, leave recovery mode, list of compatible jailbreaks |
| **Logs** | live log, crash summary | live log, crash reports, reading of kernel panics |

Restart, shut down, screenshot (iOS up to 16) and export of the report are always at hand.

| | |
|---|---|
| ![Ringtones page](docs/ringtones.webp) | ![Diagnosis page](docs/diagnosis.webp) |
| ![Wallpapers page](docs/wallpapers.webp) | ![Firmware page](docs/firmware.webp) |
| ![Controllers page](docs/controllers.webp) | ![Consoles page](docs/consoles.webp) |

### Controllers

Drawn by model, with every button, trigger and stick moving as you press it. The page measures how far
the sticks drift and whether they reach the edge all the way round, checks buttons and triggers one by
one, makes the controller vibrate, and shows battery and motion sensors where the system gives them.

DualSense and DualSense Edge, DualShock 4 and 3, Xbox 360, One, Series and Elite, Switch Pro, Joy-Con, the
Switch 2 ones and both Steam Controllers are recognised; any other gamepad that the system knows gets a neutral
drawing. USB or Bluetooth.

**Hall effect and TMR sticks** read a magnet and have no contact that wears out, which is what makes ordinary sticks
drift. mobidiag says so for the models whose maker states it, and you can say it yourself for the others. It still
measures them: a magnetic stick can be badly calibrated or damaged.

**Steam Controller.** Close Steam first: while it runs, it keeps the controller for itself. The 2015 one works by cable
or with its receiver. On Linux the 2026 one needs version 7.3 or later, and starts as a mouse: hold the Menu button for
half a second to make it a controller. The trackpads are shown too.

The DualSense, the DualShock 3 and 4, the Xbox 360, One and Series controllers, the Switch Pro Controller and both Steam
Controllers are shown in a photo, the others in a drawing.
A photo of your own is shown instead when `~/.local/share/mobidiag/controllers` has both the picture, such
as `xbox-elite.png`, and a `xbox-elite.json` that tells where its buttons are, in pixels of the photo: `controls` and
`trackpads` as `[x, y, width, height, radius, angle]` from their centre, `sticks` as `[x, y, radius]`, `shoulders` like
the controls, `lift`, the room above the photo, and `flat`, how tall the sticks look for their width when the photo is
taken from an angle.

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

### Keyboards

Every key lights up on a drawing of your keyboard: full size, without number pad or compact, with the letters of
English, Italian, German, French or Spanish keyboards. mobidiag finds

- keys that never answer;
- keys that write twice for one press, the usual fault of worn switches: they come down again less than 30 thousandths of
  a second after they were let go;
- how many keys can be held together, which matters in games;
- how the keyboard is connected, its battery, and on Linux its maker and polling rate.

Fn, Print Screen, Scroll Lock, Pause and the right Windows key are not on the drawing, because the keyboard or the
desktop keeps them for itself. With two keyboards connected the keys of both count, because the system does not say which
one a key belongs to.

## Install on Linux

For every distribution of 2022 or later on a 64-bit Intel or AMD computer, which means glibc 2.34 or later: Ubuntu
22.04, Debian 12, Fedora, Mint 21, openSUSE Leap 16 and Tumbleweed, RHEL, AlmaLinux and Rocky 9, Arch, Manjaro and
others. Those with musl, such as Alpine, are not supported.

1. Download the `.AppImage` file from the [releases](https://github.com/iamryan-create/mobidiag/releases/latest).
2. In the folder where it is:

```bash
chmod +x mobidiag-*.AppImage
```

```bash
./mobidiag-*.AppImage setup
```

```bash
./mobidiag-*.AppImage
```

`setup` is needed once. It installs one file of [udev rules](src/mobidiag/data/70-mobidiag.rules), which let you use
phones and consoles without being root, and tells you which command installs what is missing: `usbmuxd` for
the iPhone, `ssh` for the Steam Deck. RHEL, AlmaLinux and Rocky 9 have no package of `usbmuxd`, so iPhones cannot be
read there; version 10 has it in EPEL. `setup --check` only looks. If the file does not start because FUSE is missing,
add `--appimage-extract-and-run`.

- **Graphics:** a driver with OpenGL for the glass. Without one the window uses plain panels.
- **Controllers** need nothing more on most desktops, except the 2026 Steam Controller: Linux 7.3 or later. If mobidiag
  says that it may not read one, install the udev rules for game devices (Arch: `game-devices-udev`, from the AUR).
- **Sound:** `pw-play`, `paplay`, `aplay`, `ffplay` or `mpv` to hear the ringtones. Most desktops have one.
- **Android:** `adb` is included. If an `adb` server is already running, mobidiag uses that one.
- iPods other than the iPod touch are not supported: they do not run iOS.

## Install on Windows

For Windows 10 version 1809 or later and Windows 11, 64-bit. Download the `-setup.exe` file from the
[releases](https://github.com/iamryan-create/mobidiag/releases/latest) and open it. It needs no administrator. There is
also a `.zip` to use without installing: open `mobidiag.exe` in it. The files are not signed, so Windows may say that it
does not know the publisher: *More info*, then *Run anyway*.

- **iPhone / iPad:** install *Apple Devices* from the Microsoft Store, or iTunes, and open it once.
- **Android:** if the phone does not appear, install the USB driver of its maker
  ([Google's](https://developer.android.com/studio/run/win-usb) for the Pixel).
- **Installing firmware** is left to Apple Devices or iTunes: mobidiag downloads and checks the file and says how. It
  cannot take a device out of recovery mode there.
- **Switch:** copy the album in File Explorer, or from the microSD card with mobidiag. Windows keeps the console for its
  own driver.
- **Controllers** are read with [SDL](https://libsdl.org), which also knows both Steam Controllers.

`mobidiag-cli.exe`, in the same folder, is the [command line](#command-line).

## Install from the source

Needs Python 3.10 or later, and on Linux the packages that `setup` names.

```bash
git clone https://github.com/iamryan-create/mobidiag.git
```

```bash
cd mobidiag
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -e .
```

```bash
.venv/bin/mobidiag setup
```

```bash
.venv/bin/mobidiag-gui
```

To update it later, run `git pull` and then the `pip` command again: a new version can need new packages.
`scripts/install-desktop-entry.sh` adds mobidiag to your application menu.

## Prepare the device

- **Android:** enable *Developer options* (tap *Build number* seven times in *About phone*),
  turn on *USB debugging*, connect the cable and accept the *Allow USB debugging* prompt.
  Xiaomi phones also need *Install via USB* to install apps.
- **iPhone / iPad:** unlock the device, connect the cable and tap *Trust* on the
  *Trust this computer?* prompt. mobidiag waits up to 30 seconds for it.
  If pairing fails with "does not recognize this computer's pairing record", reset the trust
  settings on the device (*Settings → General → Reset → Reset Location & Privacy*), reconnect it
  and try again.
- **Steam Deck:** in Desktop Mode open Konsole, choose a password with `passwd`, then start SSH with
  `sudo systemctl start sshd` (it stops at the next restart). Give its address on the Consoles page.

## Graphical interface

Devices appear by themselves when you connect them. `./mobidiag-*.AppImage gui --demo`, or `mobidiag.exe --demo` on
Windows, shows invented devices: nothing it does reaches a real phone.

Ctrl+1 to Ctrl+9, Ctrl+0 and Ctrl+K open the pages, F5 reads the devices again, Ctrl+, opens the settings: a plain
black or white background, the colour of the interface, and glass, movement and photos on or off.

The colour is black and white unless you choose one of the other eight, or that of the selected phone. iOS does not tell which colour a phone is, so pick it once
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
- **Wallpapers.** Before the first change mobidiag saves the picture that is on an Android phone, and can put it back. A live
  wallpaper cannot be saved. Android 10 and later take the new one directly; older ones, and makers that do not allow it,
  show their own page for it.
- **Keyboards.** The system gives mobidiag only the keys pressed while its window is in front, and they count only while the
  test runs. Which keys answered is remembered until mobidiag closes, never their order.
- **Consoles** are only read. Copies never replace a file you already have, and nothing is deleted from a
  console or a card. mobidiag keeps the address of a Steam Deck but not its password.
- **Backups** can be put back with Finder, iTunes or `pymobiledevice3 backup2 restore`.

What leaves your computer: with photos on, [AppleDB](https://appledb.dev) is asked for the picture of your
iPhone, so it sees the model, and the first time you open the Consoles page the photos of all consoles that are not
in the package come from [Wikimedia Commons](https://commons.wikimedia.org); the Firmware page asks [ipsw.me](https://ipsw.me) and AppleDB about the model
and its versions, and Apple's servers for the firmware; the Ringtones
page downloads the sound you choose from GitHub, and the Wallpapers page the picture; a picture for an iPhone is served
by this computer to your own network, under an address that cannot be guessed, until you close its window; “Check for updates” asks GitHub for the newest version, only when
you press it. The Consoles page asks the local network which consoles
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
mobidiag setup --check          # on Linux: what is missing to reach devices
```

`mobidiag` stands for `./mobidiag-*.AppImage`, `mobidiag-cli.exe` or `.venv/bin/mobidiag`, whichever you installed.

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
| `packaging/build_appimage.py` | the AppImage for Linux |
| `scripts/update_recipes.py` | the recipes for the AUR and winget, from the files of a release |
| `packaging/build_windows.py` | the installer and the ZIP for Windows, also on Linux |
| `scripts/build_shaders.sh` | the compiled shaders, after a change to a `.frag` file |
| `scripts/build_apple_devices.py` | names, chips and colours of Apple devices, from AppleDB |
| `scripts/build_phone_art.py` | the Nexus and Pixel frames, from the source code of Android Studio |
| `scripts/build_android_art.py` | the easter eggs and wallpapers of Android, from its source code |
| `scripts/cut_phone_photos.py`, `scripts/cut_pad_photos.py` | the photos of phones and controllers |
| `scripts/build_music_catalog.py` | the music and message sounds of free libraries, with authors and checksums |
| `scripts/build_ringtone_catalog.py` | the sounds of open source phone systems, with sizes and checksums |
| `scripts/build_wallpaper_catalog.py` | the wallpapers, with their checksums and small pictures |
| `scripts/build_wallpaper_helper.sh` | the few lines of Java that set the wallpaper of an Android phone, from `android/helper` |

## License and credits

Made by [TheOneThatExists](https://github.com/iamryan-create).

GPL-3.0-or-later, see [LICENSE](LICENSE). mobidiag uses
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (GPL-3.0-or-later),
[adbutils](https://github.com/openatx/adbutils) (MIT), [PySide6](https://doc.qt.io/qtforpython-6/)
(LGPL-3.0), [PyAV](https://github.com/PyAV-Org/PyAV) (BSD-3-Clause),
[PyUSB](https://github.com/pyusb/pyusb) (BSD-3-Clause), [ifaddr](https://github.com/ifaddr/ifaddr) (MIT) and
[segno](https://github.com/heuer/segno) (BSD-3-Clause).
The Windows version also contains [Python](https://www.python.org) (PSF), [SDL](https://libsdl.org) (Zlib) and
[libusb](https://libusb.info) (LGPL-2.1); the AppImage contains Python and a few X11 libraries from Ubuntu, with their
licences in `usr/licenses`.

- Jailbreak data and device colours: [AppleDB](https://github.com/littlebyteorg/appledb) (MIT).
- Photos of Apple devices and the pictures of iOS versions belong to Apple. They are not part of this project:
  mobidiag downloads the ones it shows from AppleDB and keeps them in its cache.
- Photos of consoles: Wikimedia Commons, many of them by [Evan Amos](https://commons.wikimedia.org/wiki/User:Evan-Amos)
  and in the public domain. Author and licence are below each photo and in
  [credits.json](src/mobidiag/art/consoles/credits.json). Those in the package were made smaller and trimmed, and the Kinect was
  taken out of the one of the Xbox One.
- Photos of other phones and of controllers: Wikimedia Commons, author and licence below each photo and in the
  credits.json of [phones](src/mobidiag/art/phones/credits.json) and
  [controllers](src/mobidiag/art/controllers/credits.json). They were cut out of their background, straightened and made
  smaller, and in some the screen was replaced; those under CC BY-SA stay under the same licence.
- Nexus and Pixel frames: [Android Studio](https://github.com/JetBrains/android); easter eggs and wallpapers of Android:
  [Android](https://github.com/aosp-mirror/platform_frameworks_base). Android Open Source Project (Apache-2.0).
- Icons: [Lucide](https://lucide.dev) (ISC). Typeface:
  [Instrument Sans](https://github.com/Instrument/instrument-sans) (SIL Open Font License 1.1).
- Sounds, downloaded only when you choose them: music from FreePD.com (CC0, some tracks CC BY 4.0)
  and [OpenGameArt](https://opengameart.org) (CC0), message sounds from
  [SFX Kit](https://github.com/wyzowl/sfx-kit) (CC0), and the tones of Android Open Source Project (Apache-2.0),
  Ubuntu Touch (CC BY-SA 3.0, CC BY 4.0, CC BY 3.0, CC0), KDE Plasma Mobile (CC BY 4.0, CC BY-SA 4.0,
  CC0) and [akx/Notifications](https://github.com/akx/Notifications) (CC0). The Ringtones page shows
  the author and licence of each.

- Wallpapers, downloaded only when you choose them: [KDE Plasma](https://github.com/KDE/plasma-workspace-wallpapers)
  (CC BY-SA 4.0, LGPL-3.0) and [elementary OS](https://github.com/elementary/wallpapers) (CC0, CC BY-SA 4.0). The
  Wallpapers page shows the author and licence of each. The small pictures of them in the package were cut to the shape of
  a phone.

The drawings of phones, consoles and controllers are the project's own and carry no logos. The screenshots here show
invented devices. Apple, iPhone,
Android, Pixel, PlayStation, Xbox, Nintendo Switch, Steam and the other names belong to their owners, who have no
part in this project.
