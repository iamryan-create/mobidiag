from __future__ import annotations

from PySide6.QtCore import Property, QEvent, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from ... import keymap
from ...keyboards import BOUNCE, Keyboard, KeyTest
from ...models import Status
from ...system import WINDOWS
from . import Page

#: Looking for keyboards that come and go.
LOOK_EVERY = 2000
#: How long Escape has to be held to end the test, so that it can be tested like the others.
LEAVE_AFTER = 1500
#: So many names are read out, the others are counted.
NAMED = 14


class KeyboardsPage(Page):
    keyboardsChanged = Signal()
    planChanged = Signal()
    #: The keys that are down now.
    stateChanged = Signal()
    #: What has been found so far.
    testChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._active = False
        self._looking = False
        self._keyboards: list[Keyboard] = []
        self._window: QObject | None = None
        self._test = KeyTest()
        self._absent: set[int] = set()
        self._timer = QTimer(self, interval=LOOK_EVERY)
        self._timer.timeout.connect(self.look)
        self._leaving = QTimer(self, singleShot=True, interval=LEAVE_AFTER)
        self._leaving.timeout.connect(self.stop)

    # --- which keyboards ---

    def set_active(self, value: bool) -> None:
        if value == self._active:
            return
        self._active = value
        if value:
            self.planChanged.emit()  # the layout of the system may have changed
            self.look()
            self._timer.start()
        else:
            self._timer.stop()
            self.stop()

    active = Property(bool, lambda self: self._active, set_active)

    @Slot()
    def look(self) -> None:
        if self._looking:
            return
        self._looking = True

        def done(found: list[Keyboard]) -> None:
            self._looking = False
            if found != self._keyboards:
                self._keyboards = found
                self.keyboardsChanged.emit()
                self.planChanged.emit()

        def failed(text: str) -> None:
            self._looking = False
            self._timer.stop()  # it would say the same every two seconds
            self.notice("warning", text)

        self.jobs.start(lambda _: self.services.keyboards(), done, failed)

    def _view(self, keyboard: Keyboard) -> dict:
        battery = keyboard.battery + (", charging" if keyboard.battery and keyboard.charging else "")
        rows = (
            ("Connected by", keyboard.link),
            ("Maker", keyboard.maker),
            ("Battery", battery),
            ("Polling rate", f"{keyboard.rate} Hz" if keyboard.rate else ""),
            ("Identifier", f"{keyboard.vendor:04x}:{keyboard.product:04x}" if keyboard.vendor else ""),
        )
        return {
            "name": keyboard.name,
            "rows": [{"label": label, "value": value} for label, value in rows if value],
        }

    keyboards = Property("QVariantList", lambda self: [self._view(k) for k in self._keyboards], notify=keyboardsChanged)

    # --- how it looks ---

    def _get_language(self) -> str:
        value = str(self.backend.settings.value("keyboards/language", ""))
        if value in keymap.LANGUAGES:
            return value
        return keymap.language_of(QGuiApplication.inputMethod().locale().name())

    def _set_language(self, value: str) -> None:
        self.backend.settings.setValue("keyboards/language", value)
        self.planChanged.emit()
        self.testChanged.emit()

    def _get_size(self) -> str:
        value = str(self.backend.settings.value("keyboards/size", ""))
        if value in keymap.SIZES:
            return value
        # A laptop with nothing else connected.
        alone = bool(self._keyboards) and all(k.link == "Built in" for k in self._keyboards)
        return keymap.COMPACT if alone else keymap.FULL

    def _set_size(self, value: str) -> None:
        self.backend.settings.setValue("keyboards/size", value)
        self.planChanged.emit()
        self.testChanged.emit()

    language = Property(str, _get_language, _set_language, notify=planChanged)
    size = Property(str, _get_size, _set_size, notify=planChanged)
    languages = Property(
        "QVariantList", lambda self: [{"value": k, "text": v.name} for k, v in keymap.LANGUAGES.items()], constant=True
    )
    sizes = Property(
        "QVariantList", lambda self: [{"value": k, "text": v} for k, v in keymap.SIZES.items()], constant=True
    )

    # --- the test ---

    @Slot(QObject)
    def start(self, window: QObject) -> None:
        """From now on the window's keys do nothing but answer."""
        if self._window is None and window is not None:
            self._window = window
            window.installEventFilter(self)
            self.stateChanged.emit()
            self.testChanged.emit()

    @Slot()
    def stop(self) -> None:
        self._leaving.stop()
        if self._window is not None:
            self._window.removeEventFilter(self)
            self._window = None
            self._test.let_go()
            self.stateChanged.emit()
            self.testChanged.emit()

    @Slot()
    def startOver(self) -> None:  # noqa: N802
        self._test = KeyTest()
        self._absent = set()
        self.stateChanged.emit()
        self.testChanged.emit()

    @Slot(int)
    def toggle(self, code: int) -> None:
        """A key that this keyboard does not have, or has after all."""
        if code > 0 and code not in self._test.tried:
            self._absent ^= {code}
            self.testChanged.emit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        kind = event.type()
        if kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if not event.isAutoRepeat():
                self.key(event.nativeScanCode(), kind == QEvent.Type.KeyPress, event.timestamp())
            event.accept()
            return True
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()  # no shortcut takes the key
            return True
        if kind == QEvent.Type.FocusOut:
            self._leaving.stop()
            self._test.let_go()
            self.stateChanged.emit()
        return False

    def key(self, scan_code: int, down: bool, time: int) -> None:
        code = keymap.from_windows(scan_code) if WINDOWS else keymap.from_linux(scan_code)
        if code <= 0:
            return
        test = self._test
        before = len(test.tried), test.most, sum(test.bounced.values())
        if down:
            test.press(code, time)
        else:
            test.release(code, time)
        self._absent.discard(code)
        if code == keymap.ESC:
            self._leaving.start() if down else self._leaving.stop()
        self.stateChanged.emit()
        if before != (len(test.tried), test.most, sum(test.bounced.values())):
            self.testChanged.emit()

    running = Property(bool, lambda self: self._window is not None, notify=testChanged)
    pressed = Property("QVariantList", lambda self: sorted(self._test.pressed), notify=stateChanged)
    tried = Property("QVariantList", lambda self: sorted(self._test.tried), notify=testChanged)
    bounced = Property("QVariantList", lambda self: sorted(self._test.bounced), notify=testChanged)
    absent = Property("QVariantList", lambda self: sorted(self._absent), notify=testChanged)

    # --- what it means ---

    def _drawn(self) -> list[int]:
        return [k.code for k in keymap.plan(self._get_language(), self._get_size()) if k.code != keymap.FN]

    def _missing(self) -> list[int]:
        return [code for code in self._drawn() if code not in self._test.tried and code not in self._absent]

    def _names(self, codes: list[int]) -> str:
        names = [keymap.name(code, self._get_language()) for code in codes]
        more = len(names) - NAMED
        # No commas: the comma is a key too.
        return " · ".join(names[:NAMED]) + (f" and {more} more" if more > 0 else "")

    def _left(self) -> int:
        """How many keys have still to answer, without those the desktop may keep."""
        return len([code for code in self._missing() if code not in keymap.RESERVED])

    def _findings(self) -> list[dict]:
        test = self._test
        if not test.tried:
            return []
        found = []
        missing = self._missing()
        kept = [code for code in missing if code in keymap.RESERVED]
        waiting = [code for code in missing if code not in keymap.RESERVED]
        if waiting:
            count = "1 key has" if len(waiting) == 1 else f"{len(waiting)} keys have"
            found.append(_line(Status.UNKNOWN, f"{count} not answered yet", self._names(waiting)))
        else:
            text = (
                f"{self._names(kept)}: the desktop often keeps {'these' if len(kept) > 1 else 'this one'} "
                "for itself, so no answer here is no fault."
                if kept
                else "Each one was pressed at least once."
            )
            found.append(_line(Status.OK, "Every key answers", text))
        if test.bounced:
            times = " · ".join(
                f"{keymap.name(code, self._get_language())} ({count}×)" for code, count in sorted(test.bounced.items())
            )
            text = (
                f"{times}. It came down again less than {BOUNCE} thousandths of a second after it was let go, which no "
                "finger does. Dust or a worn switch causes this. Press it slowly a few times to be sure."
            )
            found.append(_line(Status.WARNING, "Some keys write twice", text))
        else:
            found.append(_line(Status.OK, "No key writes twice", "Every press so far was counted once."))
        text = (
            "Hold together the keys you need in a game: all of them have to light up. "
            "Simple keyboards lose the third or fourth."
        )
        found.append(_line(Status.UNKNOWN, f"{test.most} at once" if test.most > 1 else "Keys held together", text))
        others = sorted(test.tried - set(self._drawn()))
        if others:
            found.append(_line(Status.OK, "Keys beyond the drawing", self._names(others)))
        return found

    left = Property(int, _left, notify=testChanged)
    findings = Property("QVariantList", _findings, notify=testChanged)


def _line(status: Status, name: str, message: str) -> dict:
    return {"status": status.value, "name": name, "message": message}
