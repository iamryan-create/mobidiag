# mobidiag for Android

Shows what an Android phone is made of, checks it, and tests its parts. It runs on the phone itself, without a computer. For the desktop app, which reads phones, controllers and consoles over USB, see [mobidiag](../README.md).

- **Phone**: processor and its cores with live clocks, graphics processor (Adreno, Mali, Immortalis, Xclipse, PowerVR) with OpenGL ES and Vulkan, memory, storage, battery with live power, display, cameras, sensors, connections, sound, security and system.
- **Devices**: controllers, headphones, drives, keyboards, displays and anything else connected by USB or Bluetooth.
- **Tests**: touch, display, speakers, microphone, vibration, buttons, sensors, flash, controllers with stick drift, and keyboards.
- **Steam Controller**: both models are read directly, by cable or Bluetooth, because without Steam Android sees only a mouse and a keyboard in them.
- **Keyboards**: each key lights up on a drawing of the keyboard, keys that write twice are found, and you see how many can be held together. What you type is not kept.
- **Clear the speaker**: a low sound that shakes water and dust out of the loudspeaker. Use it rarely: loud low notes wear a speaker, so the app allows it three times in an hour at most, and never with headphones connected.
- **Look**: plain black or plain white, with nine colours for the interface.
- **Report**: everything as text, to share or keep. It holds no serial number, IMEI, address or phone number. The names of connected devices are in it.

Android 8 or newer. The app has no network permission, no trackers and no ads.

## Get it

- **Stable versions** are the [releases](https://github.com/iamryan-create/mobidiag/releases?q=android) named *mobidiag for Android*: open `mobidiag-android-v….apk` on the phone.
- **Orion Store** has the stable versions too: [mobidiag on Orion Store](https://rookieenough.github.io/Orion-Data/app/?id=mobidiag).
- **Nightly**, the newest build, for testing: `mobidiag-android-nightly.apk` in [Nightly](https://github.com/iamryan-create/mobidiag/releases/tag/nightly). It installs beside the stable version, and newer nightlies update it.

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

Everyone who builds a stable version from its tag gets the published file, apart from the signature:

```sh
./gradlew :app:assembleRelease
apksigcopier compare --unsigned mobidiag-android-v1.0.0.apk app/build/outputs/apk/release/app-release-unsigned.apk
```

## Release

1. Raise `versionCode` and `versionName` in `app/build.gradle.kts`, and say what is new in `../fastlane/metadata/android/en-US/changelogs/<versionCode>.txt` (at most 500 characters).
2. `gh workflow run release-android.yml -R iamryan-create/mobidiag` builds, signs and publishes it.

Texts and pictures for the stores are in `../fastlane`, the F-Droid recipe in `../packaging/fdroid`, the entry for Orion Store in `../packaging/orion.json`.

## Licence

GPL-3.0-or-later. Icons by [Lucide](https://lucide.dev) (ISC), font [Instrument Sans](https://github.com/Instrument/instrument-sans) (OFL). Names of processor cores from [util-linux](https://github.com/util-linux/util-linux). Texts in `licenses/`.
