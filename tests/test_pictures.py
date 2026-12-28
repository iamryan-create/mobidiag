"""Photos of phones and pictures of systems, with a pretend AppleDB."""

import struct
import threading
from pathlib import Path

import pytest

from mobidiag import appledb, pictures
from mobidiag.models import DeviceReport
from mobidiag.net import ConnectionLost, NetworkError

DEVICES = {
    "device/iPhone13,3.json": {"imageKey": "iPhone13,3"},
    "device/iPhone10,6.json": {"imageKey": "iPhone10,3"},
    "device/iPhone3,1.json": {"imageKey": "iPhone3,1"},
}
INDEX = {
    "main": [
        {"key": "iPhone13,3", "index": [{"id": "Gold"}, {"id": "Pacific Blue"}]},
        {"key": "iPhone10,3", "index": [{"id": "Silver"}, {"id": "Space Gray"}]},
        {"key": "iPhone3,1", "index": [{"id": 0}]},
    ],
    "logos": [
        {"key": "ios18", "index": [{"id": 0}]},
        {"key": "ios15", "index": [{"id": 0}]},
        {"key": "ipados18", "index": [{"id": 0}]},
    ],
}


@pytest.fixture
def fetched(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    asked: list[str] = []

    def fetch(path, max_age):
        if path not in DEVICES:
            raise NetworkError("answered 404")
        return DEVICES[path]

    def download(url, target):
        asked.append(url)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"picture")
        return target

    monkeypatch.setattr(appledb, "_fetch", fetch)
    monkeypatch.setattr(pictures, "get_json", lambda url, age: INDEX[Path(url).stem])
    monkeypatch.setattr(pictures, "download", download)
    return asked


def iphone(product_type):
    return DeviceReport("ios", "x", product_type=product_type, model=product_type)


def test_an_iphone_is_shown_in_its_colour(fetched):
    picture = pictures.picture_of(iphone("iPhone13,3"), "#304b55")
    assert picture.path.read_bytes() == b"picture"
    assert "Apple" in picture.credit
    assert fetched == ["https://img.appledb.dev/device@main/iPhone13,3/Pacific%20Blue.webp"]
    assert pictures.picture_of(iphone("iPhone13,3"), "#304B55") == picture
    assert len(fetched) == 1, "it is downloaded once"


def test_models_for_other_countries_share_a_picture(fetched):
    pictures.picture_of(iphone("iPhone10,6"), "")
    assert fetched == ["https://img.appledb.dev/device@main/iPhone10,3/Silver.webp"]


def test_a_model_with_one_picture_shows_it_for_every_colour(fetched):
    pictures.picture_of(iphone("iPhone3,1"), "#ffffff")
    assert fetched == ["https://img.appledb.dev/device@main/iPhone3,1/0.webp"]


def test_an_unknown_model_has_no_picture(fetched):
    assert pictures.picture_of(iphone("iPhone99,1")) is None
    assert pictures.picture_of(DeviceReport("ios", "x")) is None
    assert pictures.picture_of(DeviceReport("android", "x", model="2510EPC8BG")) is None
    assert not fetched


def test_without_a_connection_the_failure_is_told_apart(monkeypatch):
    def lost(path, max_age):
        raise ConnectionLost("Could not reach it")

    monkeypatch.setattr(appledb, "_fetch", lost)
    with pytest.raises(NetworkError):
        pictures.picture_of(iphone("iPhone13,3"))


@pytest.mark.parametrize("model", ["Pixel 9 Pro XL", "Pixel 4a (5G)", "Pixel 8a", "Pixel"])
def test_pixels_have_a_frame_here(fetched, model):
    picture = pictures.picture_of(DeviceReport("android", "x", manufacturer="Google", model=model))
    x, y, width, height = picture.screen
    assert 0 < x < x + width < 1
    assert 0 < y < y + height < 1
    assert not fetched, "nothing is asked of anyone"


def test_every_frame_is_there():
    for name in pictures._frames():
        data = (Path(str(pictures.ART)) / f"{name}.webp").read_bytes()
        assert data[:4] == b"RIFF"
        assert struct.unpack("<I", data[4:8])[0] == len(data) - 8


@pytest.mark.parametrize(
    ("product_type", "version", "key"),
    [
        ("iPhone13,3", "iOS 26.1", "ios26"),
        ("iPhone3,1", "7.1.2", "ios7"),
        ("iPad13,4", "18.2", "ipados18"),
        ("iPad13,4", "iPadOS 15.1", "ios15"),
        ("iPhone13,3", "", ""),
    ],
)
def test_the_name_of_a_system_picture(product_type, version, key):
    assert pictures.system_key(product_type, version) == key


def test_each_major_version_is_downloaded_once(fetched):
    found = pictures.system_pictures("iPhone13,3", ["18.2", "18.1", "15.8", "99.0"])
    assert sorted(found) == ["15", "18"]
    assert len(fetched) == 2


def test_photos_of_consoles_come_from_wikimedia_one_at_a_time(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(pictures, "COMMONS_PAUSE", 0)
    asked: list[str] = []

    def download(url, target, stop=None):
        asked.append(url)
        if "Xbox" in url:
            raise NetworkError("commons.wikimedia.org answered 429.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"photo")

    monkeypatch.setattr(pictures, "download", download)
    seen = []
    assert pictures.console_picture("psp-1000") and not pictures.console_picture("deck-lcd")
    with pytest.raises(NetworkError):
        pictures.fetch_console_pictures(
            ["psp-1000", "deck-lcd", "xbox-one-s", "ps4-pro"], threading.Event(), lambda: seen.append(1)
        )
    # The one that is here is not asked for, and after a refusal nothing else is.
    address = "https://commons.wikimedia.org/wiki/Special:FilePath/"
    assert asked == [
        f"{address}Steam%20Deck%20%28front%29.png?width=500",
        f"{address}Microsoft-Xbox-One-S-Console-FL.png?width=500",
    ]
    assert seen == [1]
    picture = pictures.console_picture("deck-lcd")
    assert picture.path.read_bytes() == b"photo" and "CC BY-SA 4.0" in picture.credit


def test_a_photo_of_the_user_comes_first(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setattr(pictures, "download", lambda *args, **kwargs: pytest.fail("nothing to download"))
    folder = tmp_path / "data/mobidiag/consoles"
    folder.mkdir(parents=True)
    for name in ("ps5.jpg", "ps5-pro.png", "psp-street.webp"):
        (folder / name).write_bytes(b"mine")
    # Also in place of one in the package, and for a model that has none.
    for model in ("ps5", "ps5-pro", "psp-street"):
        picture = pictures.console_picture(model)
        assert picture.path.read_bytes() == b"mine" and picture.credit == ""
    pictures.fetch_console_pictures(["ps5-pro"], threading.Event(), lambda: None)


def test_only_wikimedia_is_given_the_address_of_the_project(monkeypatch):
    import requests

    from mobidiag import REPOSITORY_URL, net

    agents = {}

    def get(url, headers, **kwargs):
        agents[url.split("/")[2]] = headers["User-Agent"]
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "get", get)
    for host in ("commons.wikimedia.org", "api.ipsw.me"):
        with pytest.raises(NetworkError):
            net._get(f"https://{host}/x")
    assert REPOSITORY_URL in agents["commons.wikimedia.org"] and REPOSITORY_URL not in agents["api.ipsw.me"]


def android(model, **more):
    return DeviceReport("android", "x", model=model, **more)


@pytest.mark.parametrize(
    ("model", "name", "back"),
    [
        ("SM-S918B", "galaxy_s23_ultra", True),
        ("Galaxy S23+", "galaxy_s23_plus", True),
        ("Samsung Galaxy S22", "galaxy_s22", False),
        ("VOG-L29", "p30_pro", True),
        ("Nexus 5X", "nexus_5x", False),
        ("Pixel 9 Pro Fold", "pixel_9_pro_fold", False),
    ],
)
def test_phones_with_a_photo_here(fetched, model, name, back):
    picture = pictures.picture_of(android(model))
    assert picture.path.stem == name and picture.path.is_file() and picture.back is back
    assert not fetched


def test_a_name_and_a_model_number(fetched):
    assert pictures.picture_of(android("My phone", model_number="SM-A556B")).path.stem == "galaxy_a55_5g"
    assert pictures.picture_of(android("Galaxy S23 FE")) is None


def test_every_photo_names_its_author():
    phones = {path.stem for path in Path(str(pictures.ART)).glob("*.webp")}
    credits = pictures._credits("phones")
    assert set(credits) <= phones and set(pictures.MODEL_CODES.values()) <= set(credits)
    # The others are the frames of Android Studio.
    assert all(name.startswith(("pixel", "nexus", "galaxy_nexus")) for name in phones - set(credits))
    pads = {path.stem for path in Path(str(pictures.CONTROLLERS)).glob("*.webp")}
    assert pads == set(pictures._credits("controllers"))
    for photo in (*credits.values(), *pictures._credits("controllers").values()):
        assert photo["author"] and photo["licence"] and photo["source"]


@pytest.mark.parametrize(
    ("version", "logo", "wallpaper"),
    [
        ("Android 17 (SDK 37)", "17", "wallpaper-14"),
        ("Android 18 (SDK 38)", None, "wallpaper-14"),
        ("Android 13", "13", "wallpaper-13"),
        ("Android 8.1.0 (SDK 27)", "8", "wallpaper-7"),
        ("Android 4.4.2 (SDK 19)", "4.4", "wallpaper-4.1"),
        ("Android 4.3", "4.1", "wallpaper-4.1"),
        ("Android 4.0.4", "4.0", "wallpaper-4.1"),
        ("Android 2.2", None, "wallpaper-2.3"),
        ("", None, None),
    ],
)
def test_easter_eggs_and_wallpapers_of_android(version, logo, wallpaper):
    for find, name in ((pictures.android_logo, logo), (pictures.android_wallpaper, wallpaper)):
        path = find(version)
        assert (path.stem if path else None) == name
        assert path is None or path.is_file()


def test_controllers_have_a_photo_and_that_of_the_user_comes_first(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert pictures.controller_photo("ds4-slim").name == "ds4.webp"
    assert pictures.controller_credit("dualsense") == "Photo: Chris Woodrich, CC BY-SA 4.0"
    assert pictures.controller_photo("generic") is None and pictures.controller_credit("generic") == ""
    folder = tmp_path / "mobidiag/controllers"
    folder.mkdir(parents=True)
    (folder / "dualsense.png").write_bytes(b"mine")
    assert pictures.controller_photo("dualsense").name == "dualsense.webp", "its places are missing"
    (folder / "dualsense.json").write_text("{}")
    assert pictures.controller_photo("dualsense").parent == folder
    assert pictures.controller_credit("dualsense") == ""
