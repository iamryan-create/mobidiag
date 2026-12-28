import array
import asyncio
import math
import plistlib
import re

import pytest

from mobidiag import audio, ringtones


def tone(length: float) -> array.array:
    samples = array.array("h")
    for index in range(int(length * audio.RATE)):
        value = int(12000 * math.sin(index / 20))
        samples.extend((value, value))
    return samples


def test_catalog_is_complete_and_pinned():
    sounds = ringtones.catalog()
    assert len(sounds) > 580
    assert {"FreePD", "OpenGameArt", "SFX Kit"} < {sound.source for sound in sounds}
    assert sounds[0].style != ringtones.CLASSIC  # the list does not open with the tones of phones
    for sound in sounds:
        assert sound.kind in ringtones._ANDROID
        assert sound.author
        assert 0 <= sound.start < sound.seconds
        assert (sound.kind == ringtones.RINGTONE) <= (sound.style in ringtones.styles())
        assert sound.licence in ringtones.LICENCE_LINKS
        # A commit in the address: the file behind it can never change.
        assert re.match(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/", sound.url)
        assert re.fullmatch(r"[0-9a-f]{64}", sound.sha256)
        assert len(sound.peaks) == 48


def test_prepare_for_iphone_cuts_and_encodes(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    source = audio.save(tone(50), tmp_path / "long.wav")
    path, seconds = ringtones.prepare(source, "ios", "Long")
    assert (path.suffix, seconds) == (".m4r", audio.IPHONE_LIMIT)
    assert path.read_bytes()[4:12] == b"ftypM4A "
    assert audio.seconds(audio.load(path)) == pytest.approx(39, abs=0.1)


def test_prepare_for_android_sends_the_original(tmp_path):
    source = tmp_path / "a.ogg"
    source.write_bytes(b"x")
    assert ringtones.prepare(source, "android", "A")[0] == source


def test_prepare_for_android_converts_wav(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    source = audio.save(tone(1), tmp_path / "a.wav")
    assert ringtones.prepare(source, "android", "A")[0].suffix == ".m4a"


def test_not_a_sound(tmp_path):
    (tmp_path / "a.mp3").write_text("hello")
    with pytest.raises(audio.AudioError):
        audio.load(tmp_path / "a.mp3")


def test_cut_fades_only_the_cut_ends():
    samples = array.array("h", [1000] * (audio.RATE * 2 * 10))
    part = audio.cut(samples, 0, 5)
    assert (part[0], part[-1]) == (1000, 0)


def test_clean_title():
    assert ringtones.clean_title("AC/DC: $(reboot) `x`") == "AC DC (reboot) x"
    assert ringtones.clean_title("..") == "Ringtone"


# --- iPhone ---


class FakeAfc:
    """The files of an iPhone, as AFC serves them."""

    def __init__(self, files=None):
        self.files = dict(files or {})
        self.folders = set()

    async def exists(self, path):
        return path in self.files or path in self.folders

    async def makedirs(self, path):
        self.folders.add(path)

    async def get_file_contents(self, path):
        return self.files[path]

    async def set_file_contents(self, path, data):
        self.files[path] = data

    async def rm_single(self, path, force=False):
        self.files.pop(path, None)


LIST = ringtones._IOS_LIST


def test_add_to_iphone_keeps_the_other_tones(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    old = plistlib.dumps({"Ringtones": {"AAAA.m4r": {"Name": "Old"}}}, fmt=plistlib.FMT_BINARY)
    afc = FakeAfc({LIST: old})
    name = asyncio.run(ringtones.add_to_iphone(afc, "udid", b"sound", "New", 12.5))
    assert afc.files[f"/iTunes_Control/Ringtones/{name}"] == b"sound"
    assert afc.files[LIST].startswith(b"bplist")
    entries = plistlib.loads(afc.files[LIST])["Ringtones"]
    assert set(entries) == {"AAAA.m4r", name}
    assert (entries[name]["Name"], entries[name]["Total Time"]) == ("New", 12500)
    assert [p.read_bytes() for p in (tmp_path / "mobidiag/ringtone-lists").iterdir()] == [old]


def test_add_to_an_iphone_without_tones(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    afc = FakeAfc()
    asyncio.run(ringtones.add_to_iphone(afc, "udid", b"sound", "New", 1))
    (tone_,) = asyncio.run(ringtones.list_on_iphone(afc))
    assert (tone_.title, tone_.seconds) == ("New", 1.0)
    asyncio.run(ringtones.remove_from_iphone(afc, "udid", tone_.key))
    assert asyncio.run(ringtones.list_on_iphone(afc)) == []
    assert list(afc.files) == [LIST]


def test_an_unreadable_list_is_left_alone():
    afc = FakeAfc({LIST: b"garbage"})
    with pytest.raises(ringtones.RingtoneError, match="nothing was changed"):
        asyncio.run(ringtones.add_to_iphone(afc, "udid", b"sound", "New", 1))
    assert afc.files == {LIST: b"garbage"}


# --- Android ---


class FakePhone:
    def __init__(self, allow_settings=True):
        self.files = {"/storage/emulated/0/Ringtones/Song.ogg": 1}
        self.settings = {"ringtone": "content://media/internal/audio/media/7"}
        self.allow_settings = allow_settings
        self.sync = self

    def push(self, source, target):
        self.files[target] = source.stat().st_size

    def stat(self, path):
        return type("Info", (), {"size": self.files[path]})

    def shell(self, command, timeout=None):
        if command.startswith("ls"):
            return "\n".join(path.rsplit("/", 1)[1] for path in self.files)
        if command.startswith("content query"):
            return "Row: 0 _id=42"
        if command.startswith("settings put"):
            if not self.allow_settings:
                return "java.lang.SecurityException: Permission denial"
            _, _, _, key, value = command.split()
            self.settings[key] = value
            return ""
        if command.startswith("settings get"):
            return self.settings.get(command.split()[-1], "null")
        return ""


def test_install_android_as_default(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    phone = FakePhone()
    monkeypatch.setattr(ringtones, "_android_device", lambda serial: phone)
    source = tmp_path / "x.ogg"
    source.write_bytes(b"12345")
    message = ringtones.install_android("s", source, "Song", make_default=True)
    assert message == "“Song” is now the phone's ringtone."
    assert phone.files["/storage/emulated/0/Ringtones/Song (2).ogg"] == 5
    assert phone.settings["ringtone"] == "content://media/external/audio/media/42"
    assert "internal/audio/media/7" in (tmp_path / "mobidiag/default-sounds.json").read_text(encoding="utf-8")


def test_install_android_says_when_the_default_was_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr(ringtones, "_android_device", lambda serial: FakePhone(allow_settings=False))
    source = tmp_path / "x.ogg"
    source.write_bytes(b"12345")
    with pytest.raises(ringtones.RingtoneError, match="is on the phone, but.*Xiaomi"):
        ringtones.install_android("s", source, "Song", make_default=True)


def test_remove_android_refuses_other_paths():
    with pytest.raises(ringtones.RingtoneError):
        ringtones.remove_android("s", "/storage/emulated/0/Ringtones/../DCIM/photo.jpg")
