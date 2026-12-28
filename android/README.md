# mobidiag for Android (beta)

Shows what an Android phone is made of, checks it, and tests its parts. It runs on the phone itself, without a computer. For the desktop app, which reads phones, controllers and consoles over USB, see [mobidiag](../README.md).

- **Phone**: processor and its cores with live clocks, graphics processor (Adreno, Mali, Immortalis, Xclipse, PowerVR) with OpenGL ES and Vulkan, memory, storage, battery with live power, display, cameras, sensors, connections, sound, security and system.
- **Devices**: controllers, headphones, drives, keyboards, displays and anything else connected by USB or Bluetooth.
- **Tests**: touch, display, speakers, microphone, vibration, buttons, sensors, flash, and controllers with stick drift.
- **Steam Controller**: both models are read directly, by cable or Bluetooth, because without Steam Android sees only a mouse and a keyboard in them. So far checked only against the layouts that Linux and SDL document, not with a real controller.
- **Look**: plain black or plain white, with nine colours for the interface.
- **Report**: everything as text, to share or keep. It holds no serial number, IMEI, address or phone number. The names of connected devices are in it.

Android 8 or newer. The app has no network permission, no trackers and no ads.

## Try it

There is no stable version yet. The newest build is `mobidiag-android-nightly.apk` in [Nightly](https://github.com/iamryan-create/mobidiag/releases/tag/nightly): it installs beside a future stable version, and newer nightlies update it.

## What it cannot know

- The exact wear of the battery: Android keeps it from apps. The app estimates it where the phone gives enough numbers, and says so.
- Whether parts are original.
- Whether the word of the security chip is genuine: it is shown, not checked against Google's keys.

## Build

JDK 21 and the Android SDK.

```sh
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest   # pictures of every page land in app/build/pictures
```

## Licence

GPL-3.0-or-later. Icons by [Lucide](https://lucide.dev) (ISC), font [Instrument Sans](https://github.com/Instrument/instrument-sans) (OFL). Names of processor cores from [util-linux](https://github.com/util-linux/util-linux). Texts in `licenses/`.
