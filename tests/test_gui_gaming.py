"""The Controllers and Consoles pages with invented devices, and the drawings of every model."""

import re

import pytest

pytest.importorskip("PySide6.QtQuick")

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QImage, QKeyEvent, QPainter  # noqa: E402
from test_gui import backend, items, qt, services, shown_text, until, window  # noqa: E402, F401

from mobidiag.gaming import cards  # noqa: E402
from mobidiag.gaming.controllers import MODELS as PADS  # noqa: E402
from mobidiag.gaming.controllers import PadState, Unread  # noqa: E402
from mobidiag.gaming.models import FAMILIES, MODELS, Console  # noqa: E402
from mobidiag.system import WINDOWS  # noqa: E402
from mobidiag.tools import ToolError  # noqa: E402
from mobidiag.ui import consoles_art, pads_art  # noqa: E402
from mobidiag.ui.pages.consoles import GUIDE  # noqa: E402

# --- the drawings ---


def picture(item, width=240, height=180):
    """What an item paints, on nothing."""
    item.setWidth(width)
    item.setHeight(height)
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    item.paint(painter)
    painter.end()
    return image


def covered(image):
    """Share of the pixels that something was drawn on."""
    points = [(x, y) for x in range(0, image.width(), 3) for y in range(0, image.height(), 3)]
    return sum(image.pixelColor(x, y).alpha() > 40 for x, y in points) / len(points)


def test_every_console_has_its_own_drawing(qt):  # noqa: F811
    seen = {}
    for name, model in MODELS.items():
        for _, finish in model.colors:
            item = consoles_art.ConsoleFigure()
            item.model, item.finish, item.photos = name, finish, False
            image = picture(item)
            assert covered(image) > 0.05, name
            seen.setdefault(name, []).append(bytes(image.constBits()))
        assert len(set(seen[name])) == len(model.colors), f"two finishes of {name} look the same"
    first = {name: images[0] for name, images in seen.items()}
    same = {(a, b) for a in first for b in first if a < b and first[a] == first[b]}
    # Nintendo changed only the inside in 2019.
    assert same <= {("switch", "switch-2019")}


def test_models_are_compared_at_the_same_scale(qt):  # noqa: F811
    def width_of(name):
        item = consoles_art.ConsoleFigure()
        item.model, item.span = name, 400
        image = picture(item, 300, 300)
        columns = [x for x in range(300) if any(image.pixelColor(x, y).alpha() > 40 for y in range(0, 300, 2))]
        return columns[-1] - columns[0]

    ratio = width_of("switch") / width_of("switch-lite")
    assert ratio == pytest.approx(MODELS["switch"].size_mm[0] / MODELS["switch-lite"].size_mm[0], rel=0.04)


def test_a_console_is_shown_in_a_photo_or_drawn(qt, tmp_path, monkeypatch):  # noqa: F811
    for name in ("XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    figure = consoles_art.ConsoleFigure()
    figure.model = "ps5"
    photo = picture(figure)
    assert figure.pictured and "Howardcorn33" in figure.credit and covered(photo) > 0.1
    figure.photos = False
    assert not figure.pictured and figure.credit == "" and picture(figure) != photo
    # One that is not on this computer is drawn until it is there.
    figure.photos, figure.model = True, "ps4-pro"
    drawing = picture(figure)
    assert not figure.pictured and covered(drawing) > 0.1
    image = QImage(500, 250, QImage.Format.Format_ARGB32)
    image.fill(0)
    with_margins = QPainter(image)
    with_margins.fillRect(200, 100, 100, 50, Qt.GlobalColor.red)
    with_margins.end()
    (tmp_path / "mobidiag/pictures").mkdir(parents=True)
    image.save(str(tmp_path / "mobidiag/pictures/commons-Sony-PlayStation4-Pro-Console-FL.png"))
    figure.revision = 1
    assert figure.pictured and "Evan Amos" in figure.credit
    assert covered(picture(figure, 200, 100)) > 0.95  # the margins are not shown


def test_every_photo_names_its_author_and_licence(qt):  # noqa: F811
    from mobidiag import pictures

    for model, photo in pictures.console_credits().items():
        assert model in MODELS and photo["author"] and photo["source"]
        assert re.match(r"public domain|CC0|CC BY(-SA)? \d\.\d$", photo["licence"])
        if photo["file"]:
            assert not QImage(str(pictures.CONSOLES / photo["file"])).isNull()


def test_the_guide_shows_every_family_but_the_handheld_pcs():
    shown = [name for entry in GUIDE for name in entry["models"]]
    assert set(shown) <= set(MODELS)
    assert {MODELS[name].family for name in shown} == set(FAMILIES) - {"handheld"}


@pytest.mark.parametrize("figure", sorted({model.figure for model in PADS.values()}))
def test_every_controller_is_drawn_with_its_controls(qt, figure):  # noqa: F811
    assert figure in pads_art.LAYOUTS
    body = pads_art.PadFigure()
    body.figure, body.part = figure, "body"
    assert covered(picture(body)) > 0.08
    assert body.controls and body.sticks
    for control in body.controls:
        assert -2 <= control["x"] and control["x"] + control["w"] <= 242, control
        assert -2 <= control["y"] and control["y"] + control["h"] <= 182, control
    shoulders = pads_art.PadFigure()
    shoulders.figure, shoulders.part = figure, "shoulders"
    before = bytes(picture(shoulders).constBits())
    shoulders.pressure = {"l1": 1.0, "r1": 1.0, "l2": 0.8, "r2": 0.8}
    assert bytes(picture(shoulders).constBits()) != before


def test_every_photo_of_a_controller_tells_where_its_controls_are(qt):  # noqa: F811
    from mobidiag import pictures

    for figure, photo in pictures._credits("controllers").items():
        assert photo["author"] and photo["source"]
        assert re.match(r"public domain|CC0|CC BY(-SA)? \d\.\d$", photo["licence"])
        shown, drawn = pads_art.layout_of(figure, photos=True), pads_art.LAYOUTS[figure]
        assert shown.photo is not None, figure
        assert set(shown.sticks) == set(drawn.sticks) and set(shown.trackpads) == set(drawn.trackpads), figure
        assert set(shown.controls) >= set(drawn.controls) - {"mic", "touchpad", "share"}, figure
        for name, place in shown.controls.items():
            assert 0 < place.x < shown.width and 0 < place.y < shown.height, (figure, name)


def test_a_controller_is_shown_in_a_photo_of_the_user(qt, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    folder = tmp_path / "mobidiag/controllers"
    folder.mkdir(parents=True)

    def part(name):
        figure = pads_art.PadFigure()
        figure.figure, figure.part, figure.photos = "xbox-elite", name, True
        return figure

    red = QImage(200, 100, QImage.Format.Format_ARGB32)
    red.fill(0xFFFF0000)
    red.save(str(folder / "xbox-elite.png"))
    assert not part("body").pictured  # nothing tells where its buttons are
    places = folder / "xbox-elite.json"
    places.write_text('{"controls": {"south": [1, 2]}}')
    pads_art._photo_layout.cache_clear()
    assert not part("body").pictured
    places.write_text(
        '{"lift": 20, "controls": {"south": [150, 50, 20, 20, 10]}, "sticks": {"left": [50, 50, 20]},'
        ' "shoulders": {"l2": [50, -10, 40, 10, 5]}}'
    )
    pads_art._photo_layout.cache_clear()
    body = part("body")
    image = picture(body)
    assert body.pictured and body.ratio == pytest.approx(200 / 120)
    [button] = body.controls
    middle = image.pixelColor(round(button["x"] + button["w"] / 2), round(button["y"] + button["h"] / 2))
    assert middle.red() == 255 and middle.green() == 0
    # The cap of the stick is cut out of the photo, and leaves a dark hole.
    left = body.sticks["left"]
    assert image.pixelColor(round(left["x"]), round(left["y"])).red() < 40
    assert picture(part("stick"), 60, 60).pixelColor(30, 30).red() == 255
    shoulders = part("shoulders")
    assert covered(picture(shoulders)) == 0
    shoulders.pressure = {"l2": 1.0}
    assert covered(picture(shoulders)) > 0
    # With the photos turned off it is drawn.
    body.photos = False
    assert not body.pictured and len(body.controls) > 10


# --- controllers ---


@pytest.fixture
def pads(backend):  # noqa: F811
    page = backend.controllers
    page.active = True
    until(lambda: page.live)
    yield page
    page.active = False


def test_controllers_are_read_while_the_page_is_open(pads, backend):  # noqa: F811
    assert [pad["name"] for pad in pads.pads] == ["DualSense", "Xbox Series X|S Controller", "Joy-Con (L)",
                                               "Steam Controller (2026)"]  # fmt: skip
    assert pads.pad["name"] == "DualSense"
    pads.choose("nothing like this")
    assert pads.pad["name"] == "DualSense"
    until(lambda: all(button["tried"] for button in pads.buttons))
    assert all(trigger["most"] > 0.9 for trigger in pads.triggerList)
    pads.startOver()
    assert not all(button["tried"] for button in pads.buttons)
    pads.choose(pads.pads[2]["key"])
    until(lambda: list(pads.sticks) == ["left"])
    assert pads.triggerList == []
    pads.active = False
    until(lambda: not backend.jobs._running)


def test_a_drifting_stick_is_found(pads, monkeypatch):
    from mobidiag.ui.pages import controllers

    monkeypatch.setattr(controllers, "SETTLE", 0.02)
    monkeypatch.setattr(controllers, "REST", 0.2)
    assert pads.verdicts == []
    pads.startSticks()
    assert pads.phase == "rest"
    until(lambda: pads.phase == "range")
    until(lambda: pads.phase == "")
    found = {check["name"]: check["status"] for check in pads.verdicts}
    assert found == {
        "Left stick: it drifts slightly": "warning",
        "Left stick: full travel all round": "ok",
        "Right stick: no drift": "ok",
        "Right stick: it stops a little short": "warning",
    }
    assert set(pads.centers) == {"left", "right"}


def test_the_trackpads_of_a_steam_controller(pads):
    pads.choose(pads.pads[3]["key"])
    assert pads.pad["magnets"] == "TMR" and pads.pad["sensorKnown"]
    until(lambda: pads.trackpads and all(surface["coverage"] > 0.9 for surface in pads.trackpadList))
    assert [surface["label"] for surface in pads.trackpadList] == ["Left", "Right"]
    pads.startOver()
    assert all(surface["coverage"] < 0.5 for surface in pads.trackpadList)


def test_a_controller_that_still_works_as_a_mouse(pads, services):  # noqa: F811
    def silent(pad, emit, stop):
        while not stop.wait(0.01):
            emit(PadState(dict.fromkeys(pad.stick_axes, (0.0, 0.0)), {"l2": 0.0, "r2": 0.0}))

    services.watch_controller = silent
    pads.choose(pads.pads[3]["key"])
    until(lambda: pads.sticks)
    assert pads.asleep and not pads.live  # a test of the sticks would find them perfect
    pads._on_state(pads.selected, PadState({"left": (0.0, 0.0)}, {}, frozenset({"south"})))
    assert not pads.asleep and pads.live


def test_the_user_says_that_the_sticks_are_magnetic(pads, backend):  # noqa: F811
    assert pads.pad["magnets"] == "" and not pads.pad["sensorKnown"]
    pads.setMagnetic(True)
    assert pads.pad["magnets"] == "Magnetic" and not pads.pad["sensorKnown"]
    assert {"label": "Stick sensors", "value": "Magnetic"} in pads.pad["details"]
    pads.choose(pads.pads[1]["key"])
    assert pads.pad["magnets"] == ""
    pads.choose(pads.pads[0]["key"])
    pads.setMagnetic(False)
    assert pads.pad["magnets"] == ""


def test_a_controller_held_by_steam_is_shown_with_the_reason(backend, services):  # noqa: F811
    model = PADS[0x28DE, 0x1102]
    services.controllers = lambda: []
    services.unread_controllers = lambda pads: [Unread(model, "Close Steam.")]
    page = backend.controllers
    page.active = True
    until(lambda: page.looked)
    assert page.unread == [{"name": model.name, "figure": "steam-2015", "reason": "Close Steam."}]
    page.active = False


def test_a_controller_that_cannot_be_read_says_why(backend, services):  # noqa: F811
    def refused(pad, emit, stop):
        raise ToolError("no permission")

    page = backend.controllers
    services.watch_controller = refused
    page.active = True
    until(lambda: page.error)
    assert page.error == "no permission"
    del services.watch_controller
    page.tryAgain()
    until(lambda: page.live)
    assert page.error == ""
    page.active = False


def test_a_controller_that_goes_away_leaves_nothing_behind(pads, services):  # noqa: F811
    services.controllers = lambda: []
    pads.look()
    until(lambda: pads.pads == [])
    assert pads.pad == {} and pads.buttons == [] and not pads.live


def test_a_late_reading_of_another_controller_is_ignored(pads):
    before = pads._watched
    pads.choose(pads.pads[1]["key"])
    pads._on_state(before, PadState({"left": (1.0, 0.0)}, {}, frozenset({"south"})))
    assert pads.sticks.get("left") != [1.0, 0.0]


# --- consoles ---


@pytest.fixture
def consoles(backend, tmp_path):  # noqa: F811
    page = backend.consoles
    page.setFolder(QUrl.fromLocalFile(str(tmp_path / "copies")))
    page.active = True
    until(lambda: page.looked and not page.scanning)
    yield page
    page.active = False


def by_family(page, family):
    return next(console for console in page.consoles if console["family"] == FAMILIES[family])


def test_consoles_are_found_and_the_model_is_chosen_once(consoles, backend):  # noqa: F811
    assert len(consoles.consoles) == 5
    switch, ps5 = by_family(consoles, "switch"), by_family(consoles, "ps5")
    assert switch["model"] == "switch-oled" and switch["known"] and switch["options"] == []
    assert not ps5["known"] and [o["id"] for o in ps5["options"]][:2] == ["ps5", "ps5-digital"]
    consoles.setModel(ps5["key"], "ps5-pro")
    consoles.setModel(ps5["key"], "no such model")
    consoles.look()
    until(lambda: not consoles.scanning)
    ps5 = by_family(consoles, "ps5")
    assert ps5["known"] and ps5["title"] == "PlayStation 5 Pro"
    # What is kept does not tell which console it is.
    kept = "\n".join(backend.settings.allKeys())
    assert "consoles/" in kept and "demo" not in kept


def test_a_model_of_another_family_is_not_taken(consoles, backend):  # noqa: F811
    ps5 = by_family(consoles, "ps5")
    consoles.setModel(ps5["key"], "psp-go")
    assert by_family(consoles, "ps5")["model"] == "ps5"


def test_an_album_and_a_card_are_copied(consoles, backend):  # noqa: F811
    switch, psp = by_family(consoles, "switch"), by_family(consoles, "psp")
    consoles.copy(switch["key"], "album")
    until(lambda: not backend.activity.running)
    assert "89 copied" in by_family(consoles, "switch")["result"]
    assert [part["id"] for part in psp["parts"]] == ["saves", "photos", "videos"]
    consoles.copy(psp["key"], "saves")
    until(lambda: not backend.activity.running)
    assert by_family(consoles, "psp")["result"].startswith("Saved games: 54 copied")
    consoles.copy(psp["key"], "nothing")
    assert not backend.activity.running


def test_a_steam_deck_is_read_and_removed(consoles, backend, services):  # noqa: F811
    consoles.connectHandheld("refuse", "deck", "wrong")
    until(lambda: not consoles.connecting)
    assert "refused" in consoles.connectError and not consoles.connected
    consoles.connectHandheld(" 192.0.2.30 ", "deck", "s3cret-word")
    until(lambda: consoles.connected)
    found = by_family(consoles, "deck")
    assert found["model"] == "deck-oled" and consoles.connectError == ""
    assert "Battery capacity" in [check["name"] for check in found["checks"]]
    assert consoles.address == "192.0.2.30"
    backend.settings.sync()
    assert "s3cret-word" not in open(backend.settings.fileName()).read()
    consoles.forgetHandheld()
    assert not consoles.connected and len(consoles.consoles) == 5


def test_photos_are_fetched_once_for_who_opens_the_page(backend, services):  # noqa: F811
    asked = []

    def fetch(stop, found):
        asked.append(1)
        found()
        found()

    services.fetch_console_pictures = fetch
    page = backend.consoles
    backend.prefs.photos = False
    page.active = True
    assert asked == [] and page.photos == 0
    backend.prefs.photos = True
    until(lambda: page.photos == 2)
    page.active = False
    page.active = True
    assert asked == [1]


def test_the_network_is_asked_only_once_by_itself(consoles, services):  # noqa: F811
    asked = []
    services.consoles_on_network = lambda stop: asked.append(1) or []
    consoles.active = False
    consoles.active = True
    services.consoles_mark = lambda: "a cable was connected"
    services.consoles_nearby = lambda stop: [Console("x", "ps4", "usb")]
    consoles._check()
    until(lambda: not consoles.scanning and any(c["key"] == "x" for c in consoles.consoles))
    assert asked == []


# --- the window ---


def click(window, item):  # noqa: F811
    from PySide6.QtTest import QTest

    place = item.mapToScene(item.boundingRect().center())
    QTest.mouseClick(
        window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(int(place.x()), int(place.y()))
    )


def test_the_model_is_chosen_in_the_window(window, backend):  # noqa: F811
    window.setProperty("tab", "consoles")
    page = backend.consoles
    until(lambda: page.looked and not page.scanning)
    until(lambda: "5 consoles found" in shown_text(window))
    button = next(i for i in items(window.contentItem()) if i.property("text") == "Choose the model" and i.isVisible())
    click(window, button)
    until(lambda: "Which one is it?" in shown_text(window))
    until(lambda: "PSP-3000" in shown_text(window))
    option = next(i for i in items(window.contentItem()) if i.property("label") == "PSP-3000" and i.isVisible())
    until(lambda: option.width() > 60 and option.isEnabled())
    click(window, option)
    until(lambda: by_family(page, "psp")["model"] == "psp-3000")
    until(lambda: "Which one is it?" not in shown_text(window) and "PSP-3000" in shown_text(window))


@pytest.mark.parametrize("tab", ["controllers", "consoles"])
def test_the_chosen_page_is_in_view_in_the_smallest_window(window, backend, tab):  # noqa: F811
    window.setWidth(window.minimumWidth())
    window.setHeight(window.minimumHeight())
    window.setProperty("tab", tab)
    name = tab.capitalize()

    def in_view():
        entry = next(
            i for i in items(window.contentItem()) if i.property("label") == name and i.property("chosen") is True
        )
        top, bottom = entry.mapToScene(QPoint(0, 0)).y(), entry.mapToScene(QPoint(0, int(entry.height()))).y()
        return top >= 60 and bottom <= window.height() - 60

    until(in_view)


def test_pages_that_need_no_phone_work_without_one(window, backend, services):  # noqa: F811
    from mobidiag.ui.services import Found

    services.collect = lambda: Found()
    backend.refresh()
    until(lambda: not backend.loading)
    window.setProperty("tab", "controllers")
    until(lambda: "Test the sticks" in shown_text(window))
    until(lambda: "Connect a phone with a USB cable" not in shown_text(window))
    services.controllers = lambda: []
    backend.controllers.look()
    until(lambda: "Connect a controller" in shown_text(window))


def test_icons_of_the_parts_of_a_card_exist():
    from pathlib import Path

    named = set(re.findall(r'Part\("[a-z]+", "[^"]+", "([a-z0-9-]+)"', Path(cards.__file__).read_text(encoding="utf-8")))
    have = {path.stem for path in (Path(consoles_art.__file__).parent / "icons").glob("*.svg")}
    assert named and named <= have


# --- keyboards ---


def send(window, scan_code, down=True, key=Qt.Key.Key_A, repeat=False, modifiers=Qt.KeyboardModifier.NoModifier):
    """As the system would, first as a possible shortcut."""
    kinds = (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) if down else (QEvent.Type.KeyRelease,)
    for kind in kinds:
        event = QKeyEvent(kind, key, modifiers, scan_code, 0, 0, "", repeat)
        QCoreApplication.sendEvent(window, event)
    return event


@pytest.mark.skipif(WINDOWS, reason="counts as Linux does")
def test_the_keys_light_up_while_the_test_runs(window, backend):  # noqa: F811
    from mobidiag import keymap

    page = backend.keyboards
    window.setProperty("tab", "keyboards")
    until(lambda: len(page.keyboards) == 2 and "Test every key" in shown_text(window))
    page.language, page.size = "it", "tenkeyless"
    send(window, 30 + 8)
    assert page.tried == [], "nothing is read before the start"
    page.start(window)
    assert page.running
    send(window, 30 + 8)
    send(window, 30 + 8, repeat=True)
    send(window, 57 + 8)
    assert page.pressed == [30, 57] and page.tried == [30, 57] and not page.bounced
    send(window, 30 + 8, down=False)
    assert page.pressed == [57]
    # The keys of a shortcut only light up.
    send(window, 2 + 8, key=Qt.Key.Key_1, modifiers=Qt.KeyboardModifier.ControlModifier)
    assert window.property("tab") == "keyboards" and 2 in page.tried
    until(lambda: any("still to press" in text for text in shown_text(window)))
    QCoreApplication.sendEvent(window, QEvent(QEvent.Type.FocusOut))
    assert page.pressed == [], "what is let go elsewhere is not told"

    page.toggle(keymap.COMPOSE)
    page.toggle(30)
    assert page.absent == [keymap.COMPOSE], "a key that has answered is there"
    for key in keymap.plan("it", "tenkeyless"):
        if key.code not in keymap.RESERVED:
            page.key(key.code + 8, True, 50_000 + 100 * key.code)
            page.key(key.code + 8, False, 50_040 + 100 * key.code)
    assert page.left == 0
    names = [found["name"] for found in page.findings]
    assert names[:2] == ["Every key answers", "No key writes twice"]
    assert "Left Windows key" in page.findings[0]["message"]
    page.key(115 + 8, True, 90_000)
    page.key(115 + 8, False, 90_050)
    page.key(115 + 8, True, 90_060)
    assert page.findings[1]["name"] == "Some keys write twice" and "Volume up (1×)" in page.findings[1]["message"]
    assert page.findings[-1]["message"] == "Volume up"

    page.startOver()
    assert page.tried == page.absent == page.findings == []
    window.setProperty("tab", "overview")
    until(lambda: not page.running)
    send(window, 31 + 8)
    assert page.tried == []


@pytest.mark.skipif(WINDOWS, reason="counts as Linux does")
def test_holding_escape_ends_the_test(window, backend):  # noqa: F811
    page = backend.keyboards
    page._leaving.setInterval(60)
    window.setProperty("tab", "keyboards")
    until(lambda: page.active)
    page.start(window)
    send(window, 1 + 8, key=Qt.Key.Key_Escape)
    send(window, 1 + 8, down=False, key=Qt.Key.Key_Escape)
    assert page.running and page.tried == [1]
    send(window, 1 + 8, key=Qt.Key.Key_Escape)
    until(lambda: not page.running)
    assert page.pressed == []


def test_the_keyboard_that_is_drawn(qt, backend):  # noqa: F811
    from mobidiag import keymap
    from mobidiag.keyboards import Keyboard
    from mobidiag.ui.keys_art import KeyboardFigure

    page = backend.keyboards
    assert page.size == "full"
    page._keyboards = [Keyboard("a", "Built-in keyboard", "Built in")]
    assert page.size == "compact"
    page.size = "full"
    assert page.size == "full" and str(backend.settings.value("keyboards/size")) == "full"

    figure = KeyboardFigure()
    figure.setProperty("language", "it")
    figure.setWidth(2270)
    figure.setHeight(2270 / figure.property("ratio"))
    assert figure.keyAt(50, 50) == keymap.ESC
    assert figure.keyAt(120, 50) == -1
    assert figure.keyAt(1450, 335) == keymap.ENTER and figure.keyAt(300, 480) == 44  # Z
    image = QImage(2270, 640, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    figure.setProperty("pressed", [keymap.ENTER])
    figure.paint(painter)
    painter.end()
    # The high Enter is one shape: lit in the wide part at the top and below.
    assert image.pixelColor(1365, 290).alpha() > 200 and image.pixelColor(1480, 420).alpha() > 200
    assert image.pixelColor(1365, 336).alpha() < 60


def test_closing_while_the_keys_are_read(qt, backend, capfd):  # noqa: F811
    import shiboken6

    from mobidiag.ui import app as ui

    engine = ui.create(backend)
    window = engine.rootObjects()[0]  # noqa: F811
    until(lambda: window.isExposed())
    window.setProperty("tab", "keyboards")
    until(lambda: backend.keyboards.active)
    backend.keyboards.start(window)
    window.close()
    shiboken6.delete(engine)
    assert not backend.keyboards.running
    assert "Error" not in capfd.readouterr().err
