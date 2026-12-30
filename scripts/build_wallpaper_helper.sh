#!/bin/sh
# Builds src/mobidiag/data/wallpaper.jar from android/helper/Wallpaper.java. Needs a JDK and the Android SDK.
set -e
cd "$(dirname "$0")/.."
sdk="${ANDROID_HOME:?ANDROID_HOME has to name the folder of the Android SDK}"
platform="$(ls -d "$sdk"/platforms/android-* | sort -V | tail -1)/android.jar"
tools="$(ls -d "$sdk"/build-tools/* | sort -V | tail -1)"
work="$(mktemp -d)"
javac --release 11 -nowarn -classpath "$platform" -d "$work/classes" android/helper/Wallpaper.java
"$tools/d8" --release --min-api 29 --lib "$platform" --output "$work" "$work"/classes/io/github/iamryan_create/mobidiag/helper/*.class
# The same source always gives the same file.
python3 - "$work/classes.dex" src/mobidiag/data/wallpaper.jar <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as jar:
    entry = zipfile.ZipInfo("classes.dex", (2026, 1, 1, 0, 0, 0))
    entry.compress_type = zipfile.ZIP_DEFLATED
    jar.writestr(entry, open(sys.argv[1], "rb").read())
PY
ls -l src/mobidiag/data/wallpaper.jar
