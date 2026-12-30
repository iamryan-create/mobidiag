"""The interface with the demo devices, drawn by the software renderer without a screen."""

import array
import re
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtQuick")

import shiboken6  # noqa: E402
from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mobidiag import audio, firmware, ringtones  # noqa: E402
from mobidiag.firmware import RecoveryDevice  # noqa: E402
from mobidiag.ui import app as ui  # noqa: E402
from mobidiag.ui.backend import Backend  # noqa: E402
from mobidiag.ui.demo import DemoServices, iphone, pixel, waiting  # noqa: E402
from mobidiag.ui.services import Found  # noqa: E402
from mobidiag.ui.viewmodel import device_view, gb, storage_view  # noqa: E402

UI = Path(ui.__file__).parent
PAGES = [path.stem.lower() for path in sorted((UI / "qml/pages").glob("*.qml"))]


@pytest.fixture(scope="session")
def qt():
    import os

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"
    return QGuiApplication.instance() or QGuiApplication([])


def until(condition, seconds=8.0):
    """Run the event loop until ``condition()`` holds."""
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "nothing happened in time"
        loop = QEventLoop()
        QTimer.singleShot(5, loop.quit)
        loop.exec()


@pytest.fixture
def services():
    made = DemoServices()
    made.pace = 0
    # Nothing here may reach AppleDB or Wikimedia Commons.
    made.picture = lambda report, color: None
    made.system_pictures = lambda product_type, versions: {}
    made.fetch_console_pictures = lambda stop, found: None
    return made


@pytest.fixture
def backend(qt, services, tmp_path, monkeypatch):
    for name in ("XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.setenv(name, str(tmp_path / name))
    made = Backend(services, QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat))
    made.said = []
    made.notice.connect(lambda kind, text: made.said.append((kind, text)))
    made.refresh()
    until(lambda: made.loaded and not made.loading)
    yield made
    made.close()


# --- values for the pages ---


def test_sizes_use_decimal_units():
    assert [gb(n) for n in (999e3, 5e6, 61e9, 256e9, 1.5e12)] == ["999 KB", "5 MB", "61.0 GB", "256 GB", "1.50 TB"]


def test_storage_parts_add_up_to_what_is_used():
    report = iphone()
    view = storage_view(report.storage)
    used = (report.storage.total_bytes - report.storage.free_bytes) / report.storage.total_bytes
    assert sum(part["share"] for part in view["segments"]) == pytest.approx(used)


def test_battery_is_judged_by_the_figure_ios_uses():
    battery = device_view(iphone())["battery"]
    assert round(battery["capacity"]) == 91
    assert {"label": "Raw reading", "value": "94%"} in battery["facts"]


def test_private_sections_are_marked():
    private = [s["name"] for s in device_view(iphone())["sections"] if s["private"]]
    assert private == ["Identifiers"]


def test_every_icon_named_in_the_interface_exists():
    text = "\n".join(p.read_text(encoding="utf-8") for p in [*UI.glob("qml/**/*.qml"), *UI.glob("*.py"), *UI.glob("pages/*.py")])
    named = set(re.findall(r'(?:icon|Icon\w*|name): "([a-z0-9-]+)"', text))
    for pair in re.findall(r'(?:icon|name): [^\n"]*\? "([a-z0-9-]+)" : "([a-z0-9-]+)"', text):
        named |= set(pair)
    from mobidiag.ui.viewmodel import SECTION_ICONS

    named |= set(SECTION_ICONS.values())
    have = {path.stem for path in (UI / "icons").glob("*.svg")}
    assert len(named) > 30
    assert named - have == set()


def test_every_shader_named_in_the_interface_is_compiled():
    named = set(re.findall(r"shaders/([a-z]+\.frag\.qsb)", "\n".join(p.read_text(encoding="utf-8") for p in UI.glob("qml/**/*.qml"))))
    assert named == {path.name for path in (UI / "shaders").glob("*.qsb")}
    assert named == {path.name + ".qsb" for path in (UI / "shaders").glob("*.frag")}


# --- the backend ---


def test_first_device_is_selected_and_colours_are_remembered(backend):
    assert backend.device["title"] == "Apple iPhone 12 Pro"
    assert len(backend.colors) > 1
    wanted = backend.colors[0]["value"]
    backend.pickColor(wanted)
    assert backend.bodyColor.name() == wanted.lower()


def test_a_device_waiting_for_permission_gives_the_pages_nothing(backend, services):
    services.collect = lambda: Found([waiting()])
    backend.refresh()
    until(lambda: not backend.loading)
    assert backend.device["ready"] is False
    assert backend.ready_report() is None
    backend.apps.open()
    assert backend.apps.loading is False


def test_answers_about_a_device_no_longer_selected_are_dropped(backend, services):
    gate = threading.Event()
    real = services.apps
    services.apps = lambda report: gate.wait(5) and real(report)
    backend.apps.open()
    backend.selected = backend.devices[1]["key"]
    gate.set()
    until(lambda: not backend.jobs._running)
    assert backend.apps.items == []


def test_apps_are_filtered_and_removed(backend):
    backend.apps.open()
    until(lambda: backend.apps.items)
    assert not any(item["system"] for item in backend.apps.items)
    backend.apps.query = "chess"
    (chess,) = backend.apps.items
    backend.apps.uninstall(chess["id"], chess["name"])
    until(lambda: backend.said)
    assert backend.said == [("ok", "Chess was uninstalled.")]
    assert backend.apps.items == []


def test_only_files_for_the_platform_are_installed(backend, tmp_path):
    backend.apps.install([QUrl.fromLocalFile(str(tmp_path / "app.apk"))])
    assert backend.said == [("warning", "Choose .ipa files for this device.")]


def test_one_long_operation_at_a_time(backend, services):
    gate = threading.Event()
    services.power = lambda report, action: gate.wait(5)
    backend.power("restart")
    backend.power("shutdown")
    assert backend.said == [("warning", "Wait for “Restarting” to finish first.")]
    gate.set()
    until(lambda: not backend.activity.running)


def test_photos_can_be_stopped(backend, services, tmp_path):
    services.pace = 1
    backend.copies.setFolder("photos", QUrl.fromLocalFile(str(tmp_path)))
    backend.copies.copyPhotos()
    until(lambda: backend.activity.progress > 0)
    backend.activity.cancel()
    until(lambda: not backend.activity.running)
    assert backend.said == [("neutral", "Stopped: Copying photos and videos")]


def test_an_iphone_is_backed_up_and_an_android_phone_is_not(backend, services, tmp_path):
    page = backend.copies
    page.setFolder("backup", QUrl.fromLocalFile(str(tmp_path)))
    assert page.backupFolder == str(tmp_path)
    assert page.encrypted is True
    page.backUp()
    until(lambda: backend.said)
    assert backend.said == [("ok", "The backup is complete.")]
    backend.selected = backend.devices[1]["key"]
    page.backUp()
    assert not backend.activity.running


def test_own_sound_is_cut_and_put_on_the_phone(backend, tmp_path):
    path = audio.save(array.array("h", [900, -900] * (audio.RATE * 50)), tmp_path / "My song.wav")
    page = backend.ringtones
    page.chooseFile(QUrl.fromLocalFile(str(path)))
    until(lambda: page.ready)
    assert page.current["title"] == "My song"
    assert page.trimEnd == audio.IPHONE_LIMIT  # an iPhone takes no longer ringtone
    page.trim(10.0, 25.0)
    seen = {}
    backend.services.install_tone = lambda report, ready, title, kind, seconds, default, restart: (
        seen.update(path=ready, seconds=seconds, restart=restart) or "Done"
    )
    page.install("My song", "ringtone", False, True)
    until(lambda: backend.said)
    assert backend.said == [("ok", "Done")]
    assert seen["path"].suffix == ".m4r"
    assert seen["seconds"] == pytest.approx(15, abs=0.1)
    assert seen["restart"] is True


def test_catalogue_is_searched_by_every_word(backend):
    page = backend.ringtones
    page.kind = "all"
    assert len(page.sounds) == len(ringtones.catalog())
    first = ringtones.catalog()[0]
    page.query = f"{first.title} {first.source}"
    assert first.title in [sound["title"] for sound in page.sounds]


def test_music_is_chosen_by_style_and_starts_at_its_best_part(backend, monkeypatch, tmp_path):
    page = backend.ringtones
    page.style = "Synthwave"
    assert {sound["source"].split(" · ")[1] for sound in page.sounds} == {"Synthwave"}
    page.kind = "alarm"  # music wakes people up as well
    index = next(sound["id"] for sound in page.sounds if ringtones.catalog()[sound["id"]].start > 20)
    path = audio.save(array.array("h", [900, -900] * (audio.RATE * 50)), tmp_path / "music.wav")
    monkeypatch.setattr(ringtones, "fetch", lambda sound, stop=None: path)
    page.choose(index)
    until(lambda: page.ready)
    assert page.current["kind"] == "alarm"
    assert page.trimEnd - page.trimStart == pytest.approx(ringtones.CLIP)
    assert page.trimStart == pytest.approx(min(ringtones.catalog()[index].start, 20), abs=0.1)
    page.kind = "notification"  # which have no styles
    assert len(page.sounds) > 30


def test_on_windows_apple_installs_the_file(backend, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", True)
    page = backend.firmware
    page.open()
    until(lambda: page.versions)
    page.download("24C101")
    until(lambda: page.file)
    assert "Apple Devices" in page.elsewhere
    assert page.plan(False)["problems"] == [page.elsewhere]


def test_firmware_is_downloaded_checked_and_installed(backend, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", False)
    page = backend.firmware
    page.open()
    until(lambda: page.versions and page.jailbreakState != "loading")
    assert page.updateState == "27.3.1"
    assert page.jailbreakState == "none"
    page.download("24C101")
    until(lambda: page.file)
    assert page.file["version"] == "27.3.1"
    assert page.plan(False)["problems"] == []
    lines = []
    page.logAdded.connect(lines.append)
    page.start(False)
    assert page.restoring
    until(lambda: not page.restoring)
    assert lines
    assert backend.said[-1] == ("ok", "Version 27.3.1 is installed. The device is starting up.")


def test_an_unsigned_or_foreign_file_cannot_be_installed(backend, services):
    page = backend.firmware
    page.open()
    until(lambda: page.versions)
    page.download("24B119")  # not signed any more
    until(lambda: page.file)
    assert page.plan(False)["problems"]
    services.restore = lambda *args: pytest.fail("must not start")
    page.start(False)
    assert not page.restoring


def test_a_phone_in_recovery_mode_can_be_worked_on(backend, services, monkeypatch):
    monkeypatch.setattr(firmware, "WINDOWS", False)
    device = RecoveryDevice("recovery", 0x1234, "iPhone13,3", "iPhone 12 Pro", "/dev/null")
    services.collect = lambda: Found([], [], [device])
    backend.refresh()
    until(lambda: not backend.loading)
    assert backend.recovery["name"] == "iPhone 12 Pro"
    page = backend.firmware
    page.open()
    until(lambda: page.versions)
    page.download("24C101")
    until(lambda: page.file)
    assert page.plan(True)["problems"] == []


def test_log_is_filtered_and_saved(backend, tmp_path):
    page = backend.logs
    page.start()
    until(lambda: page.count > 20)
    page.query = "wifid"
    assert page.model.lines
    assert all("wifid" in line for line in page.model.lines)
    page.stop()
    until(lambda: not page.running)
    page.save(QUrl.fromLocalFile(str(tmp_path / "log.txt")))
    assert len((tmp_path / "log.txt").read_text(encoding="utf-8").splitlines()) == page.count


def test_touch_test(backend, services):
    services.collect = lambda: Found([pixel()])
    backend.refresh()
    until(lambda: not backend.loading)
    page = backend.live
    page.startTest()
    until(lambda: page.coverage > 0.1 and any(b["pressed"] for b in page.buttons))
    page.stopTest()
    until(lambda: not page.testing)


def test_export_leaves_out_private_identifiers(backend, tmp_path):
    path = tmp_path / "report.json"
    backend.exportReport(QUrl.fromLocalFile(str(path)))
    text = path.read_text(encoding="utf-8")
    assert "iPhone 12 Pro" in text
    assert "350000000000006" not in text


# --- the window ---


@pytest.fixture
def window(backend, capfd):
    engine = ui.create(backend)
    window = engine.rootObjects()[0]
    until(lambda: window.isExposed())
    yield window
    window.close()
    shiboken6.delete(engine)  # before the backend that its bindings read


def items(root):
    """Every item drawn below ``root``."""
    for child in root.childItems():
        yield child
        yield from items(child)


def shown_text(window):
    texts = (item.property("text") for item in items(window.contentItem()) if item.isVisible())
    return [text for text in texts if isinstance(text, str) and text]


@pytest.mark.parametrize("reports", [[iphone], [pixel], [waiting], []], ids=["iphone", "android", "waiting", "none"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_every_page_loads_without_warnings(window, backend, services, capfd, reports, theme):
    services.collect = lambda: Found([make() for make in reports])
    backend.prefs.theme = theme
    backend.refresh()
    until(lambda: not backend.loading)
    for tab in PAGES:
        window.setProperty("tab", tab)
        # A controller is read for as long as its page is open.
        until(lambda: backend.controllers.live if tab == "controllers" else not backend.jobs._running)
        assert not window.grabWindow().isNull()
    problems = [line for line in capfd.readouterr().err.splitlines() if ".qml" in line or "no icon" in line]
    assert problems == []


def test_window_shows_the_device_and_what_to_do_without_one(window, backend, services):
    assert "Apple iPhone 12 Pro" in shown_text(window)
    services.collect = lambda: Found()
    backend.refresh()
    until(lambda: not backend.loading)
    assert "Connect a phone with a USB cable" in shown_text(window)


def test_erasing_needs_the_typed_word(window, backend):
    from PySide6.QtTest import QTest

    window.setProperty("tab", "firmware")
    page = backend.firmware
    until(lambda: page.versions)
    page.download("24C101")
    until(lambda: page.file)
    sheet = next(
        item
        for item in items(window.contentItem())
        if item.property("typed") is not None and item.property("confirm") == "Update"
    )
    sheet.setProperty("erase", True)
    sheet.setProperty("open", True)
    until(lambda: sheet.isVisible())
    confirm = next(
        item
        for item in items(sheet)
        if item.property("text") == "Erase and install" and item.property("kind") == "danger"
    )
    assert confirm.isEnabled() is False
    field = next(item for item in items(sheet) if item.property("placeholder") is not None)
    for word, enabled in (("erase", False), ("ERASE", True)):
        field.setProperty("text", word)
        assert confirm.isEnabled() is enabled
    QTest.keyClick(window, Qt.Key.Key_Escape)
    until(lambda: not sheet.property("open"))
    assert not page.restoring


def test_moving_with_mouse_and_keyboard(window, backend):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    until(lambda: any("Open Diagnosis" in str(i.property("label")) for i in items(window.contentItem())))
    pill = next(i for i in items(window.contentItem()) if "Open Diagnosis" in str(i.property("label")))
    until(lambda: pill.mapToScene(pill.boundingRect().center()).x() > 300)
    place = pill.mapToScene(pill.boundingRect().center())
    QTest.mouseClick(
        window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(place.x()), int(place.y()))
    )
    until(lambda: window.property("tab") == "diagnosis")
    QTest.keyClick(window, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier)
    until(lambda: window.property("tab") == "apps")
    # Settings opens, keeps the focus inside, and closes again.
    QTest.keyClick(window, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
    until(lambda: "Background" in shown_text(window))
    for _ in range(14):
        QTest.keyClick(window, Qt.Key.Key_Tab)
        until(lambda: window.activeFocusItem() is not None)
        parents, item = [], window.activeFocusItem()
        while item is not None:
            parents.append(item.property("title"))
            item = item.parentItem()
        assert "Settings" in parents
    QTest.keyClick(window, Qt.Key.Key_Escape)
    until(lambda: "Background" not in shown_text(window))


@pytest.mark.parametrize("tab", ["apps", "ringtones", "firmware", "logs"])
def test_the_open_page_follows_the_selected_device(window, backend, services, tab):
    def loaded():
        if tab == "firmware":
            return bool(backend.firmware.versions) and backend.firmware.jailbreakState != "loading"
        if tab == "logs":
            return bool(backend.logs.crashes) and backend.logs.crashState != "loading"
        if tab == "ringtones":
            return bool(backend.ringtones.phoneTones)
        return bool(backend.apps.items)

    second = iphone()
    second.serial = second.udid = "SECOND"
    window.setProperty("tab", tab)
    until(loaded)
    services.collect = lambda: Found([iphone(), second])
    backend.refresh()
    until(lambda: len(backend.devices) == 2)
    backend.selected = backend.devices[1]["key"]
    until(loaded)
    # The same when the phone is connected with the page already open.
    services.collect = lambda: Found([])
    backend.refresh()
    until(lambda: not backend.devices)
    services.collect = lambda: Found([iphone()])
    backend.refresh()
    until(loaded)


def test_the_colour_is_chosen_in_the_settings(backend):
    prefs = backend.prefs
    assert (prefs.accent, prefs.accentColor) == ("mono", "#ffffff" if prefs.dark else "#000000")
    prefs.theme, prefs.accent = "dark", "red"
    assert (prefs.accent, prefs.accentColor) == ("red", "#ff5252")
    prefs.theme = "light"
    assert prefs.accentColor == "#c62828"
    backend.settings.setValue("accent", "from another version")
    assert prefs.accent == "mono"


def _contrast(one, other) -> float:
    def light(color):
        parts = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in color.getRgbF()[:3]]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05

    return max(light(one), light(other)) / min(light(one), light(other))


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_text_stays_readable_whatever_the_colour(window, backend, theme):
    from PySide6.QtQml import QQmlExpression, qmlContext

    from mobidiag.ui.backend import ACCENTS

    item = window.contentItem().childItems()[0]
    text = "[Theme.pane, Theme.accent, Theme.accentInk, Theme.ink3, Theme.good, Theme.warning, Theme.critical]"
    expression = QQmlExpression(qmlContext(window), item, text)

    def check(name):
        pane, accent, accent_ink, *others = expression.evaluate()[0].toVariant()
        assert _contrast(accent_ink, accent) > 4.5, name
        for color in (accent, *others):
            assert _contrast(color, pane) > 4.5, name

    backend.prefs.theme = theme
    for name in ACCENTS:
        backend.prefs.accent = name
        check(name)
    backend.prefs.accent = "mono"
    for value in ("#f5d64a", "#e3cba0", "#4c6a55", "#3b6ea8", "#b3122a", "#5b5f66"):
        backend.pickColor(value)
        check(value)


@pytest.fixture
def photo(tmp_path):
    from PySide6.QtGui import QColor, QImage

    from mobidiag.pictures import Picture

    path = tmp_path / "photo.png"
    image = QImage(174, 352, QImage.Format.Format_ARGB32)
    image.fill(QColor("#ff00ff"))
    image.save(str(path))
    return Picture(path, "Picture: someone")


def test_a_photo_takes_the_place_of_the_drawing(backend, services, photo):
    asked = []
    services.picture = lambda report, color: (asked.append((report.model, color)), photo)[1]
    backend.refresh()
    until(lambda: backend.photo is not None)
    assert backend.photo == photo
    assert backend.photoCredit == "Picture: someone"
    assert next(d for d in backend.devices if d["key"] == backend.selected)["photo"] == photo
    until(lambda: len(asked) == 2)  # the Xiaomi one as well
    backend.refresh()
    until(lambda: not backend.loading)
    assert backend.photo == photo
    assert len(asked) == 2, "the same photo is not asked for twice"

    backend.pickColor("#fcefd9")
    until(lambda: backend.photo is not None)
    assert ("iPhone 12 Pro", "#fcefd9") in asked

    backend.prefs.photos = False
    assert backend.photo is None
    assert backend.photoCredit == ""


def test_the_figure_paints_the_photo_and_survives_a_broken_one(qt, photo, tmp_path):
    from PySide6.QtGui import QColor, QImage, QPainter

    from mobidiag.pictures import Picture
    from mobidiag.shapes import shape_for
    from mobidiag.ui.figure import PhoneFigure

    def centre(figure):
        image = QImage(200, 400, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        figure.paint(painter)
        painter.end()
        return image.pixelColor(100, 200)

    figure = PhoneFigure()
    figure.setWidth(200)
    figure.setHeight(400)
    figure.shape = shape_for(iphone())
    figure.photo = photo
    assert centre(figure) == QColor("#ff00ff")
    assert figure.bodyRect.width() / figure.bodyRect.height() == pytest.approx(174 / 352)
    figure.photo = Picture(tmp_path / "missing.webp", "")
    assert figure.photo is None
    assert centre(figure) != QColor("#ff00ff")


def test_the_firmware_page_shows_the_picture_of_each_version(backend, services, photo):
    asked = []
    services.system_pictures = lambda product, versions: (asked.append(versions), {"27": photo.path})[1]
    backend.firmware.open()
    until(lambda: backend.firmware.pictures and len(asked) == 2)
    assert backend.firmware.pictures["27"] == QUrl.fromLocalFile(str(photo.path))
    assert asked[0] == ["iOS 27.2.1"]


def test_check_for_updates(backend, services):
    from mobidiag.updates import Update

    updates = backend.updates
    assert updates.text == "Check for updates" and not updates.url
    services.find_update = lambda: None
    updates.check()
    until(lambda: updates.current)
    assert updates.text == "Up to date"
    services.find_update = lambda: Update("9.0.0", "https://example.org/9")
    updates.check()
    until(lambda: updates.url)
    assert updates.text == "Get 9.0.0" and not updates.current


def test_the_easter_egg_of_the_phone(backend, services):
    assert backend.firmware.androidLogo.isEmpty(), "this is an iPhone"
    services.collect = lambda: Found([pixel()])
    backend.refresh()
    until(lambda: not backend.loading)
    assert backend.firmware.androidLogo.toLocalFile().endswith("android/17.webp")


def test_wallpapers(backend, tmp_path, monkeypatch):
    from PySide6.QtGui import QColor, QImage

    from mobidiag import wallpapers
    from mobidiag.ui.pages.wallpapers import cut

    # Red on the left, green in the middle, blue on the right.
    wide = QImage(3000, 1000, QImage.Format.Format_RGB32)
    for x, colour in enumerate(("#ff0000", "#00ff00", "#0000ff")):
        for column in range(x * 1000, (x + 1) * 1000):
            for row in (0, 499, 999):
                wide.setPixelColor(column, row, QColor(colour))
    assert cut(wide, 500, 1000, 0).size().toTuple() == (500, 1000)
    assert cut(wide, 500, 1000, 0).pixelColor(250, 499).red() == 255
    assert cut(wide, 500, 1000, 0.5).pixelColor(250, 499).green() == 255
    assert cut(wide, 500, 1000, 1).pixelColor(250, 499).blue() == 255
    glides = cut(wide, 500, 1000, 0.5, 1200)
    assert glides.size().toTuple() == (1200, 1000) and glides.pixelColor(250, 499).green() == 255
    assert cut(wide, 500, 1000, 1, 1200).width() == 500, "there is no more of it on the right"

    page = backend.wallpapers
    assert len(page.pictures) == len(wallpapers.catalog())
    page.kind = "photo"
    assert 0 < len(page.pictures) < len(wallpapers.catalog())
    file = tmp_path / "holiday.png"
    wide.save(str(file))
    page.chooseFile(QUrl.fromLocalFile(str(file)))
    until(lambda: page.ready)
    assert page.current["title"] == "holiday" and page.room > 1
    page.slide(7)
    assert page.focusX == 1

    until(lambda: backend.device.get("ready"))
    for key, platform in {view["platform"]: view["key"] for view in backend.devices if view.get("ready")}.items():
        backend.selected = platform
        until(lambda: page.ready)
        if key == "android":
            page.put("both")
            until(lambda: page.earlier)
            page.restore()
            until(lambda: not page.earlier)
        else:
            page.share()
            until(lambda: page.code)
            assert page.link.startswith("http://192.168.")
            code = Path(QUrl(page.code).toLocalFile())
            assert code.exists()
            page.stopSharing()
            assert not page.code and not code.exists()


def test_the_wallpapers_page_shows_the_picture_on_the_phone(window, backend, tmp_path):
    from PySide6.QtGui import QColor, QImage

    window.setProperty("tab", "wallpapers")
    until(lambda: "Pick a wallpaper" in shown_text(window))
    wide = QImage(1600, 800, QImage.Format.Format_RGB32)
    wide.fill(QColor("#336699"))
    file = tmp_path / "sea.png"
    wide.save(str(file))
    backend.wallpapers.chooseFile(QUrl.fromLocalFile(str(file)))
    until(lambda: "sea" in shown_text(window) and "Which part to show" in shown_text(window))
    window.setProperty("tab", "overview")
