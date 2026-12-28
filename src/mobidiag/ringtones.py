"""Free ringtones, and how to put a sound on a phone."""

from __future__ import annotations

import asyncio
import json
import plistlib
import random
import re
import secrets
import shlex
import string
import threading
import time
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any

from . import audio
from .net import Progress, download, file_digest
from .paths import cache_dir, data_dir

RINGTONE, NOTIFICATION, ALARM = "ringtone", "notification", "alarm"

#: Android folder and the setting that holds the default sound, by kind.
_ANDROID = {
    RINGTONE: ("Ringtones", "ringtone"),
    NOTIFICATION: ("Notifications", "notification_sound"),
    ALARM: ("Alarms", "alarm_alert"),
}
#: Where every Android version since 4.4 keeps the owner's shared files.
_SHARED = "/storage/emulated/0"
#: What every Android version plays; anything else is converted, WAV because it can hold 24 bits.
_ANDROID_READS = {".ogg", ".oga", ".mp3", ".m4a", ".flac"}

#: The style of the sounds that phone systems bring along.
CLASSIC = "Classic"
#: How much of a long track is chosen at first, in seconds.
CLIP = 30.0

_IOS_FOLDER = "/iTunes_Control/Ringtones"
_IOS_LIST = "/iTunes_Control/iTunes/Ringtones.plist"

LICENCE_LINKS = {
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0",
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-SA-3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}


class RingtoneError(RuntimeError):
    """The sound could not be installed; the message is for the user."""


@dataclass(frozen=True)
class Sound:
    title: str
    kind: str
    source: str
    author: str
    licence: str
    seconds: float
    bytes: int
    sha256: str
    url: str
    peaks: str
    style: str = ""  # of music only
    start: float = 0.0  # where the best part of a long track begins

    @property
    def levels(self) -> list[float]:
        return [int(digit, 16) / 15 for digit in self.peaks]


@dataclass
class PhoneTone:
    """A custom sound already on the phone."""

    key: str  # file name on iOS, full path on Android
    title: str
    kind: str = RINGTONE
    seconds: float | None = None


@lru_cache(maxsize=1)
def catalog() -> list[Sound]:
    """Music and message sounds from free libraries, then the sounds of open source phone systems."""
    data = files(__package__) / "data"
    music = [Sound(**entry) for entry in json.loads((data / "music.json").read_text(encoding="utf-8"))]
    phones = [
        Sound(**entry, style="" if entry["kind"] == NOTIFICATION else CLASSIC)
        for entry in json.loads((data / "ringtones.json").read_text(encoding="utf-8"))
    ]
    return music + phones


@lru_cache(maxsize=1)
def styles() -> list[str]:
    """The styles of the music, the most common first and the sounds of phones last."""
    count = Counter(sound.style for sound in catalog() if sound.style not in ("", CLASSIC))
    return [style for style, _ in count.most_common()] + [CLASSIC]


def fetch(sound: Sound, progress: Progress | None = None, stop: threading.Event | None = None) -> Path:
    """The sound file, downloaded once and checked against the catalogue."""
    suffix = Path(sound.url).suffix
    target = cache_dir() / "ringtones" / f"{sound.sha256[:24]}{suffix}"
    if target.exists() and file_digest(target, "sha256") == sound.sha256:
        return target
    return download(sound.url, target, ("sha256", sound.sha256), progress, stop)


def clean_title(name: str) -> str:
    """A title that is also a safe file name on every phone."""
    name = re.sub(r"[^\w \-().&+']", " ", name, flags=re.UNICODE).replace("'", "’")
    return re.sub(r"\s+", " ", name).strip(" .")[:60] or "Ringtone"


def prepare(
    source: Path, platform: str, title: str, start: float = 0, length: float | None = None, trimmed: bool = False
) -> tuple[Path, float]:
    """The file to send to a phone, converted only when it has to be, and its duration."""
    if platform == "android" and not trimmed and source.suffix.lower() in _ANDROID_READS:
        return source, 0.0
    samples = audio.load(source)
    if platform == "ios":
        length = min(length or audio.IPHONE_LIMIT, audio.IPHONE_LIMIT)
    part = audio.cut(samples, start, length or audio.seconds(samples))
    if audio.seconds(part) < 0.2:
        raise RingtoneError("The chosen part is too short.")
    suffix = ".m4r" if platform == "ios" else ".m4a"
    target = cache_dir() / "converted" / f"{secrets.token_hex(6)}{suffix}"
    return audio.save(part, target), audio.seconds(part)


# --- Android -------------------------------------------------------------------------------------


def _android_device(serial: str) -> Any:
    from adbutils import adb

    return adb.device(serial=serial)


def _free_name(names: set[str], stem: str, suffix: str) -> str:
    name, number = f"{stem}{suffix}", 2
    while name in names:
        name, number = f"{stem} ({number}){suffix}", number + 1
    return name


def _row_id(device: Any, path: str) -> int | None:
    where = f"_data='{path}'"
    output = device.shell(
        "content query --uri content://media/external/audio/media --projection _id --where " + shlex.quote(where),
        timeout=20,
    )
    match = re.search(r"\b_id=(\d+)", output)
    return int(match[1]) if match else None


def install_android(serial: str, path: Path, title: str, kind: str = RINGTONE, make_default: bool = False) -> str:
    """Copy a sound to the phone, have Android index it and, on request, make it the default.

    :returns: what happened, for the user.
    """
    from adbutils.errors import AdbError

    folder, setting = _ANDROID[kind]
    device = _android_device(serial)
    try:
        directory = f"{_SHARED}/{folder}"
        device.shell(f"mkdir -p {shlex.quote(directory)}", timeout=10)
        names = set(device.shell(f"ls -1 {shlex.quote(directory)}", timeout=10).splitlines())
        suffix = ".ogg" if path.suffix == ".oga" else path.suffix.lower()
        remote = f"{directory}/{_free_name(names, clean_title(title), suffix)}"
        device.sync.push(path, remote)
        size = device.sync.stat(remote).size
        if size != path.stat().st_size:
            raise RingtoneError(f"The copy on the phone is incomplete ({size} bytes). Try again.")

        # Android 11 and later scan on request; older versions listen for a broadcast.
        device.shell(f"content call --uri content://media --method scan_file --arg {shlex.quote(remote)}", timeout=30)
        row = _row_id(device, remote)
        if row is None:
            device.shell(
                "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d "
                + shlex.quote("file://" + remote.replace(" ", "%20")),
                timeout=30,
            )
            for _ in range(10):
                row = _row_id(device, remote)
                if row is not None:
                    break
                time.sleep(0.5)
        if not make_default:
            return f"“{clean_title(title)}” is on the phone, in the {folder} folder."
        if row is None:
            raise RingtoneError(
                "The sound is on the phone, but Android has not indexed it yet. "
                "Choose it from the phone's sound settings."
            )
        uri = f"content://media/external/audio/media/{row}"
        _remember_default(serial, setting, device.shell(f"settings get system {setting}", timeout=10).strip())
        answer = device.shell(f"settings put system {setting} {shlex.quote(uri)}", timeout=10)
        if device.shell(f"settings get system {setting}", timeout=10).strip() != uri:
            hint = (
                " On Xiaomi phones, turn on “USB debugging (Security settings)” in Developer options first."
                if "SecurityException" in answer or "ermission" in answer
                else ""
            )
            raise RingtoneError(
                f"The sound is on the phone, but Android refused to make it the default {kind}.{hint} "
                "You can choose it from the phone's sound settings."
            )
    except AdbError as exc:
        raise RingtoneError(f"The phone stopped answering: {exc}") from exc
    return f"“{clean_title(title)}” is now the phone's {kind}."


def _remember_default(serial: str, setting: str, value: str) -> None:
    """Keep the sound that was set before the first change, so it can be put back."""
    path = data_dir() / "default-sounds.json"
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if value and value != "null" and setting not in saved.setdefault(serial, {}):
        saved[serial][setting] = value
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(saved, indent=2), encoding="utf-8")


def list_android(serial: str) -> list[PhoneTone]:
    device = _android_device(serial)
    tones = []
    for kind, (folder, _) in _ANDROID.items():
        directory = f"{_SHARED}/{folder}"
        for name in device.shell(f"ls -1 {shlex.quote(directory)} 2>/dev/null", timeout=10).splitlines():
            if Path(name).suffix.lower() in {*_ANDROID_READS, ".m4r", ".opus", ".aac"}:
                tones.append(PhoneTone(f"{directory}/{name}", Path(name).stem, kind))
    return tones


def remove_android(serial: str, path: str) -> None:
    if not any(path.startswith(f"{_SHARED}/{folder}/") for folder, _ in _ANDROID.values()) or ".." in path:
        raise RingtoneError("That file is not one of the phone's custom sounds.")
    device = _android_device(serial)
    output = device.shell(f"rm -f {shlex.quote(path)}", timeout=10).strip()
    if output:
        raise RingtoneError(output)
    # Scanning a file that is gone removes it from the index.
    device.shell(f"content call --uri content://media --method scan_file --arg {shlex.quote(path)}", timeout=30)


# --- iOS -----------------------------------------------------------------------------------------
#
# iOS lists custom tones in Ringtones.plist and reads that list when it starts. iTunes wrote the
# same files over the same service. Reported to work up to iOS 18.7; not documented by Apple.


def new_entry(title: str, duration: float) -> dict[str, Any]:
    return {
        "Name": title,
        "GUID": secrets.token_hex(8).upper(),
        "PID": random.randint(-(2**63), 2**63 - 1),
        "Total Time": int(duration * 1000),
        "Protected Content": False,
        "Artist": "",
        "Album": "",
        "Genre": "",
    }


async def _read_list(afc: Any) -> tuple[bytes | None, dict[str, Any], Any]:
    if not await afc.exists(_IOS_LIST):
        return None, {"Ringtones": {}}, plistlib.FMT_BINARY
    raw = await afc.get_file_contents(_IOS_LIST)
    try:
        tones = plistlib.loads(raw)
    except (plistlib.InvalidFileException, ValueError) as exc:
        # Writing over a list that cannot be read would lose the tones in it.
        raise RingtoneError("The phone's ringtone list could not be read, so nothing was changed.") from exc
    tones.setdefault("Ringtones", {})
    return raw, tones, plistlib.FMT_BINARY if raw.startswith(b"bplist") else plistlib.FMT_XML


def _backup_list(udid: str, raw: bytes | None) -> None:
    if raw is not None:
        path = data_dir() / "ringtone-lists" / f"{udid}-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}.plist"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


async def add_to_iphone(afc: Any, udid: str, data: bytes, title: str, duration: float) -> str:
    """Upload a tone and list it. The upload comes first: the list never names a missing file."""
    raw, tones, form = await _read_list(afc)
    entries = tones["Ringtones"]
    if any(entry.get("Name") == title for entry in entries.values()):
        title = f"{title} {len(entries) + 1}"
    name = None
    while name is None or name in entries or await afc.exists(f"{_IOS_FOLDER}/{name}"):
        name = "".join(random.choices(string.ascii_uppercase, k=4)) + ".m4r"
    _backup_list(udid, raw)
    for folder in (_IOS_FOLDER, _IOS_LIST.rsplit("/", 1)[0]):
        if not await afc.exists(folder):
            await afc.makedirs(folder)
    await afc.set_file_contents(f"{_IOS_FOLDER}/{name}", data)
    entries[name] = new_entry(title, duration)
    await afc.set_file_contents(_IOS_LIST, plistlib.dumps(tones, fmt=form))
    _, written, _ = await _read_list(afc)
    if name not in written["Ringtones"]:
        raise RingtoneError("The phone did not keep the new entry in its ringtone list.")
    return name


async def remove_from_iphone(afc: Any, udid: str, name: str) -> None:
    raw, tones, form = await _read_list(afc)
    if name not in tones["Ringtones"]:
        raise RingtoneError("That ringtone is no longer on the phone.")
    _backup_list(udid, raw)
    del tones["Ringtones"][name]
    await afc.set_file_contents(_IOS_LIST, plistlib.dumps(tones, fmt=form))
    await afc.rm_single(f"{_IOS_FOLDER}/{name}", force=True)


async def list_on_iphone(afc: Any) -> list[PhoneTone]:
    _, tones, _ = await _read_list(afc)
    return [
        PhoneTone(name, entry.get("Name") or name, RINGTONE, (entry.get("Total Time") or 0) / 1000 or None)
        for name, entry in tones["Ringtones"].items()
    ]


def _with_afc(udid: str, action: Any, restart: bool = False) -> Any:
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.afc import AfcService
    from pymobiledevice3.services.diagnostics import DiagnosticsService

    async def run() -> Any:
        async with await create_using_usbmux(serial=udid) as lockdown:
            async with AfcService(lockdown) as afc:
                result = await action(afc)
            if restart:
                async with DiagnosticsService(lockdown) as diagnostics:
                    await diagnostics.restart()
            return result

    try:
        return asyncio.run(run())
    except (PyMobileDevice3Exception, OSError) as exc:
        raise RingtoneError(f"The iPhone did not accept the request ({type(exc).__name__}). Unlock it and retry.") from exc


def install_ios(udid: str, path: Path, title: str, duration: float, restart: bool = False) -> str:
    title = clean_title(title)
    data = path.read_bytes()
    _with_afc(udid, lambda afc: add_to_iphone(afc, udid, data, title, duration), restart)
    where = "Settings › Sounds & Haptics › Ringtone"
    if restart:
        return f"“{title}” is on the iPhone, which is restarting. Then choose it in {where}."
    return f"“{title}” is on the iPhone. Restart it, then choose the tone in {where}."


def list_ios(udid: str) -> list[PhoneTone]:
    return _with_afc(udid, list_on_iphone)


def remove_ios(udid: str, name: str) -> None:
    _with_afc(udid, lambda afc: remove_from_iphone(afc, udid, name))
