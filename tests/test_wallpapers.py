"""Free wallpapers, setting them on a pretend phone, and handing a picture to an iPhone."""

import re
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from mobidiag import share, wallpapers
from mobidiag.models import DeviceReport


def test_every_wallpaper_is_free_and_has_its_small_picture():
    catalog = wallpapers.catalog()
    assert len(catalog) > 40 and len({w.name for w in catalog}) == len(catalog)
    for one in catalog:
        assert one.licence in wallpapers.LICENCES, one.name
        assert one.author and one.source and one.title
        assert one.small.read_bytes()[8:12] == b"WEBP"
        assert re.fullmatch(r"https://raw\.githubusercontent\.com/[\w./-]+/[0-9a-f]{40}/.+\.(jpg|png)", one.url)
        assert len(one.sha256) == 64 and 0 <= one.focus <= 1 and one.kind in ("photo", "drawing")
        assert one.height >= 1600, "sharp enough for a phone"
    assert {w.dark for w in catalog} == {True, False}
    names = {w.small.name for w in catalog}
    assert {p.name for p in catalog[0].small.parent.iterdir()} == names, "no small picture is left over"


def test_how_many_pixels_a_screen_has():
    assert wallpapers.screen_pixels(None) == wallpapers.USUAL
    assert wallpapers.screen_pixels(DeviceReport("android", "x", screen_px=(2856, 1280))) == (1280, 2856)
    width, height = wallpapers.screen_pixels(DeviceReport("ios", "x", product_type="iPhone13,3"))
    assert abs(width - 1170) < 25 and abs(height - 2532) < 25


class Phone:
    """What the phone has, and what it was asked."""

    def __init__(self, sdk=34, wide=1080, allows=True, home=b"\x89PNG old", lock=None):
        self.sdk, self.wide, self.allows = sdk, wide, allows
        self.now = {1: home, 2: lock}
        self.files, self.asked = {}, []
        self.sync = SimpleNamespace(push=self._push, pull=self._pull)

    def _push(self, source, target):
        self.files[target] = Path(source).read_bytes()

    def _pull(self, source, target):
        Path(target).write_bytes(self.files[source])

    def shell(self, command, timeout=0):
        self.asked.append(command)
        if "ro.build.version.sdk" in command:
            return f"{self.sdk}\n"
        if "dumpsys wallpaper" in command:
            return f"System wallpaper state:\n  mWidth={self.wide}  mHeight=2340\n"
        if command.startswith("rm -f"):
            for name in command.split()[2:]:
                self.files.pop(name, None)
            return ""
        if match := re.search(r"Wallpaper (set|save|clear) (\S+) (\d)", command):
            order, name, which = match[1], match[2], int(match[3])
            if order == "save":
                if self.now[which] is None:
                    return "WARNING: linker\nnone\n"
                self.files[name] = self.now[which]
                return "done\n"
            if not self.allows:
                return "failed: Android 14: java.lang.SecurityException: no\n"
            for flag in (1, 2):
                if which & flag:
                    self.now[flag] = self.files[name] if order == "set" else None
            return "done\n"
        if "content query" in command:
            return "Row: 0 _id=77\n"
        return ""


@pytest.fixture
def phone(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    made = Phone()
    monkeypatch.setattr(wallpapers, "_android_device", lambda serial: made)
    return made


@pytest.fixture
def cut(tmp_path):
    asked = []

    def make(width):
        asked.append(width)
        path = tmp_path / f"{width}.jpg"
        path.write_bytes(b"\xff\xd8 picture %d" % width)
        return path

    make.asked = asked
    return make


SCREEN = (1080, 2340)


def test_a_wallpaper_goes_on_both_screens_and_leaves_nothing_behind(phone, cut):
    assert wallpapers.set_android("abc", cut, SCREEN, "Kay") == "“Kay” is now on the home and lock screen."
    assert phone.now == {1: b"\xff\xd8 picture 1080", 2: b"\xff\xd8 picture 1080"}
    assert phone.files == {}


def test_a_home_screen_that_glides_gets_a_wider_picture(phone, cut):
    phone.wide = 2280
    wallpapers.set_android("abc", cut, SCREEN, "Kay")
    assert phone.now == {1: b"\xff\xd8 picture 2280", 2: b"\xff\xd8 picture 1080"}
    phone.wide = 90000  # nonsense stays within reason
    wallpapers.set_android("abc", cut, SCREEN, "Kay", wallpapers.HOME)
    assert cut.asked[-1] == 3 * 1080
    wallpapers.set_android("abc", cut, SCREEN, "Kay", wallpapers.LOCK)
    assert cut.asked[-1] == 1080


def test_the_first_wallpaper_comes_back(phone, cut):
    wallpapers.set_android("abc", cut, SCREEN, "Kay")
    wallpapers.set_android("abc", cut, SCREEN, "Volna")
    kept = wallpapers.kept("abc")
    assert kept["home"].read_bytes() == b"\x89PNG old" and kept["home"].suffix == ".png"
    assert kept["lock"].suffix == ".none", "the lock screen had none of its own"
    assert wallpapers.restore_android("abc") == "The earlier wallpaper is back."
    assert phone.now == {1: b"\x89PNG old", 2: None}
    assert wallpapers.kept("abc") == {} and phone.files == {}
    with pytest.raises(wallpapers.WallpaperError):
        wallpapers.restore_android("abc")


def test_a_refused_restore_keeps_the_picture(phone, cut):
    wallpapers.set_android("abc", cut, SCREEN, "Kay")
    phone.allows = False
    with pytest.raises(wallpapers.WallpaperError, match="SecurityException"):
        wallpapers.restore_android("abc")
    assert wallpapers.kept("abc")["home"].read_bytes() == b"\x89PNG old"


@pytest.mark.parametrize("sdk, allows", [(28, True), (34, False)])
def test_where_android_does_not_allow_it_the_phone_asks(phone, cut, sdk, allows):
    phone.sdk, phone.allows = sdk, allows
    said = wallpapers.set_android("abc", cut, SCREEN, "It's / mine")
    assert said.startswith("Finish on the phone")
    [remote] = phone.files
    assert remote == "/storage/emulated/0/Pictures/mobidiag/It’s mine.jpg"
    assert any("ATTACH_DATA" in c and "media/77" in c for c in phone.asked)
    assert phone.now[1] == b"\x89PNG old"


# --- to an iPhone ---


def test_the_page_for_the_iphone_is_found_only_with_its_address(tmp_path):
    picture = tmp_path / "a.jpg"
    picture.write_bytes(b"\xff\xd8 picture")
    shared = share.Share(picture, "Kay <b>", host="127.0.0.1")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(shared.url, timeout=5) as answer:
            page = answer.read().decode()
        assert "Save to Photos" in page and "Kay &lt;b&gt;" in page and 'src="picture.jpg"' in page
        with opener.open(shared.url + "picture.jpg", timeout=5) as answer:
            assert answer.read() == b"\xff\xd8 picture" and answer.headers["Content-Type"] == "image/jpeg"
        root = shared.url.rsplit("/", 2)[0]
        for wrong in ("/", "/picture.jpg", "/../../etc/passwd"):
            with pytest.raises(urllib.error.HTTPError):
                opener.open(root + wrong, timeout=5)
    finally:
        shared.stop()
    with pytest.raises(OSError):
        opener.open(shared.url, timeout=2)


def test_the_code_is_a_picture(tmp_path):
    assert share.qr_code("http://192.168.1.20:41873/Vq3xR8pa/", tmp_path / "x/code.png").read_bytes()[:4] == b"\x89PNG"
