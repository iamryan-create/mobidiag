from __future__ import annotations

import time

from PySide6.QtCore import Property, QTimer, Signal, Slot

from ...gaming import magnetic
from ...gaming.controllers import Pad, PadState, Unread
from ...gaming.sticks import Range, Rest, Surface, Verdict
from ...models import Status
from . import Page

#: How long a stick is watched at rest, after a moment to let go of it.
SETTLE, REST = 0.8, 3.0
#: Looking for controllers that come and go.
LOOK_EVERY = 2000


class ControllersPage(Page):
    padsChanged = Signal()
    stateChanged = Signal()
    testChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._active = False
        self._pads: list[Pad] = []
        self._unread: list[Unread] = []
        self._looked = False
        self._looking = False
        self._selected = ""
        self._watch_job = None
        self._watched = ""
        self._error = ""
        self._state = PadState()
        self._tried: set[str] = set()
        self._pulled: dict[str, float] = {}
        self._phase = ""
        self._since = 0.0
        self._rest: dict[str, Rest] = {}
        self._range: dict[str, Range] = {}
        self._measured = False
        self._shaking = False
        self._surfaces: dict[str, Surface] = {}
        self._awake = False
        self._timer = QTimer(self, interval=LOOK_EVERY)
        self._timer.timeout.connect(self.look)

    # --- which controllers ---

    def set_active(self, value: bool) -> None:
        if value == self._active:
            return
        self._active = value
        if value:
            self.look()
            self._timer.start()
        else:
            self._timer.stop()
            self._stop_watching()
            self._set_phase("")
            self.jobs.start(lambda _: self.services.release_controllers())

    active = Property(bool, lambda self: self._active, set_active)

    @Slot()
    def look(self) -> None:
        if self._looking:
            return
        self._looking = True

        def look(_) -> tuple[list[Pad], list[Unread]]:
            pads = self.services.controllers()
            return pads, self.services.unread_controllers(pads)

        def done(found: tuple[list[Pad], list[Unread]]) -> None:
            self._looking = False
            pads, unread = found
            changed = not self._looked or pads != self._pads or unread != self._unread
            if changed and self._error:
                self._error = ""  # it may be back, or readable now
            self._looked, self._pads, self._unread = True, pads, unread
            keys = [pad.key for pad in pads]
            if self._selected not in keys:
                self._choose(keys[0] if keys else "")
            if changed:
                self.padsChanged.emit()
            self._watch()

        def failed(text: str) -> None:
            self._looking = False
            self.notice("warning", text)

        self.jobs.start(look, done, failed)

    def _pad(self) -> Pad | None:
        return next((pad for pad in self._pads if pad.key == self._selected), None)

    def _choose(self, key: str) -> None:
        if key == self._selected:
            return
        self._stop_watching()
        self._selected = key
        self._error = ""
        self._state = PadState()
        self._awake = False
        self._forget()
        self.padsChanged.emit()
        self.stateChanged.emit()

    @Slot(str)
    def choose(self, key: str) -> None:
        if any(pad.key == key for pad in self._pads):
            self._choose(key)
            self._watch()

    def _forget(self) -> None:
        self._tried, self._pulled = set(), {}
        self._rest, self._range, self._measured = {}, {}, False
        self._surfaces = {}
        self._phase = ""
        self.testChanged.emit()

    @Slot()
    def startOver(self) -> None:  # noqa: N802
        self._forget()

    def _magnets(self, pad: Pad) -> str:
        """The name of its magnetic sensors. The system cannot tell, so the user can say it of the ones not listed."""
        said = str(self.backend.settings.value(f"controllers/{pad.key}/magnetic", False)).lower() == "true"
        return magnetic.NAMES.get(pad.sensor or (magnetic.EITHER if said else ""), "")

    @Slot(bool)
    def setMagnetic(self, value: bool) -> None:  # noqa: N802
        if pad := self._pad():
            self.backend.settings.setValue(f"controllers/{pad.key}/magnetic", value)
            self.padsChanged.emit()
            self.testChanged.emit()

    def _view(self, pad: Pad) -> dict:
        battery = f"{pad.battery}%" if pad.battery is not None else pad.battery_word.lower()
        magnets = self._magnets(pad)
        return {
            "key": pad.key,
            "name": pad.model.name,
            "figure": pad.model.figure,
            "link": pad.link,
            "magnets": magnets,
            "sensorKnown": bool(pad.sensor),
            "battery": battery + (", charging" if battery and pad.charging else ""),
            "canRumble": pad.can_rumble,
            "hasMotion": bool(pad.motion),
            "details": [
                {"label": label, "value": value}
                for label, value in (
                    ("Connected by", pad.link),
                    ("Battery", battery + (", charging" if battery and pad.charging else "")),
                    ("Stick sensors", magnets),
                    ("Firmware", pad.firmware),
                    ("Driver", pad.driver),
                    ("Identifier", f"{pad.vendor:04x}:{pad.product:04x}"),
                )
                if value
            ],
        }

    pads = Property("QVariantList", lambda self: [self._view(pad) for pad in self._pads], notify=padsChanged)
    pad = Property("QVariantMap", lambda self: self._view(p) if (p := self._pad()) else {}, notify=padsChanged)
    #: Controllers that are connected but cannot be read now, and why.
    unread = Property(
        "QVariantList",
        lambda self: [{"name": u.model.name, "figure": u.model.figure, "reason": u.reason} for u in self._unread],
        notify=padsChanged,
    )
    selected = Property(str, lambda self: self._selected, notify=padsChanged)
    looked = Property(bool, lambda self: self._looked, notify=padsChanged)
    error = Property(str, lambda self: self._error, notify=padsChanged)

    # --- reading it ---

    def _watch(self) -> None:
        pad = self._pad()
        if pad is None or not self._active or self._watch_job is not None or self._error:
            return

        def ended(text: str = "") -> None:
            if self._watch_job is job:
                self._watch_job = None
            if self._watched == pad.key and text:
                self._error = text
                self._set_phase("")
                self.padsChanged.emit()

        job = self.jobs.start(
            lambda job: self.services.watch_controller(pad, job.emitted.emit, job.stop),
            lambda _: ended(),
            ended,
            emitted=lambda state: self._on_state(pad.key, state),
        )
        self._watch_job, self._watched = job, pad.key

    def _stop_watching(self) -> None:
        if self._watch_job is not None:
            self._watch_job.stop.set()
            self._watch_job = None
        self._watched = ""

    @Slot()
    def tryAgain(self) -> None:  # noqa: N802
        self._error = ""
        self.padsChanged.emit()
        self._watch()

    def _on_state(self, key: str, state: PadState) -> None:
        if key != self._watched:
            return  # the last words of a controller no longer shown
        if not self._awake and (state.pressed or state.trackpads or any(state.triggers.values())
                                or any(x or y for x, y in state.sticks.values())):  # fmt: skip
            self._awake = True
            self.stateChanged.emit()
        self._measure(state)
        if state == self._state:
            return
        new = state.pressed - self._tried
        for name, amount in state.triggers.items():
            if amount > self._pulled.get(name, 0.0) + 0.01:
                self._pulled[name] = amount
                new = new or {name}
        self._tried |= state.pressed | {name for name, amount in state.triggers.items() if amount > 0.6}
        self._state = state
        self.stateChanged.emit()
        if self._slide(state) or new:
            self.testChanged.emit()

    def _slide(self, state: PadState) -> bool:
        """Follow the fingers on the trackpads. True when they reach a new part."""
        pad, new = self._pad(), False
        for name in pad.trackpad_axes if pad else ():
            surface = self._surfaces.setdefault(name, Surface(pad.model.figure == "steam-2015"))
            if name in state.trackpads:
                before = len(surface.touched)
                surface.add(*state.trackpads[name])
                new = new or len(surface.touched) > before
            else:
                surface.lift()
        return new

    def _pressure(self) -> dict[str, float]:
        """How far the shoulder buttons are down: triggers by degrees, the rest all or nothing."""
        state = self._state
        found = {name: 1.0 for name in ("l1", "r1", "l2", "r2") if name in state.pressed}
        return found | dict(state.triggers)

    def _asleep(self) -> bool:
        """It still works as a mouse: it says nothing until its Menu button is held."""
        pad = self._pad()
        return bool(pad and pad.starts_as_mouse and not self._awake and not self._error)

    asleep = Property(bool, _asleep, notify=stateChanged)
    live = Property(
        bool,
        lambda self: bool(self._state.sticks or self._state.pressed) and not self._asleep(),
        notify=stateChanged,
    )
    trackpads = Property(
        "QVariantMap", lambda self: {n: list(v) for n, v in self._state.trackpads.items()}, notify=stateChanged
    )
    sticks = Property(
        "QVariantMap", lambda self: {n: list(v) for n, v in self._state.sticks.items()}, notify=stateChanged
    )
    triggers = Property("QVariantMap", lambda self: dict(self._state.triggers), notify=stateChanged)
    pressure = Property("QVariantMap", _pressure, notify=stateChanged)
    pressed = Property("QStringList", lambda self: sorted(self._state.pressed), notify=stateChanged)
    rotation = Property("QVariantList", lambda self: list(self._state.rotation or ()), notify=stateChanged)
    acceleration = Property("QVariantList", lambda self: list(self._state.acceleration or ()), notify=stateChanged)

    # --- the buttons ---

    def _buttons(self) -> list[dict]:
        pad = self._pad()
        return [{"name": n, "label": pad.label(n), "tried": n in self._tried} for n in pad.buttons] if pad else []

    buttons = Property("QVariantList", _buttons, notify=testChanged)

    def _trigger_list(self) -> list[dict]:
        pad = self._pad()
        if pad is None:
            return []
        return [{"name": n, "label": pad.label(n), "most": self._pulled.get(n, 0.0)} for n in pad.trigger_axes]

    triggerList = Property("QVariantList", _trigger_list, notify=testChanged)

    def _trackpad_list(self) -> list[dict]:
        pad = self._pad()
        found = []
        for name in pad.trackpad_axes if pad else ():
            surface = self._surfaces.get(name) or Surface(pad.model.figure == "steam-2015")
            found.append(
                {
                    "name": name,
                    "label": "Left" if name == "left" else "Right",
                    "round": surface.round,
                    "cells": surface.cells,
                    "touched": sorted(surface.touched),
                    "coverage": surface.coverage,
                }
            )
        return found

    trackpadList = Property("QVariantList", _trackpad_list, notify=testChanged)

    # --- the sticks ---

    def _set_phase(self, phase: str) -> None:
        self._phase, self._since = phase, time.monotonic()
        self.services.controller_test(phase)
        self.testChanged.emit()

    @Slot()
    def startSticks(self) -> None:  # noqa: N802
        """First at rest, then round the rim."""
        self._rest, self._range, self._measured = {}, {}, False
        self._set_phase("rest")

    @Slot()
    def finishSticks(self) -> None:  # noqa: N802
        self._measured = bool(self._rest)
        self._set_phase("")

    def _measure(self, state: PadState) -> None:
        elapsed = time.monotonic() - self._since
        if self._phase == "rest" and elapsed > SETTLE:
            for name, (x, y) in state.sticks.items():
                self._rest.setdefault(name, Rest()).add(x, y)
            if elapsed > SETTLE + REST:
                self._set_phase("range")
            else:
                self.testChanged.emit()
        elif self._phase == "range":
            before = {name: measured.coverage for name, measured in self._range.items()}
            for name, (x, y) in state.sticks.items():
                self._range.setdefault(name, Range()).add(x, y)
            if self._range and all(measured.complete for measured in self._range.values()):
                self.finishSticks()
            elif before != {name: measured.coverage for name, measured in self._range.items()}:
                self.testChanged.emit()

    def _progress(self) -> float:
        if self._phase == "rest":
            return min(1.0, (time.monotonic() - self._since) / (SETTLE + REST))
        if self._phase == "range" and self._range:
            return sum(measured.coverage for measured in self._range.values()) / len(self._range)
        return 0.0

    def _verdicts(self) -> list[dict]:
        if not self._measured:
            return []
        found = []
        titles = {"left": "Left stick", "right": "Right stick"}
        magnets = self._magnets(pad) if (pad := self._pad()) else ""
        for name, rest in self._rest.items():
            title = titles[name] if len(self._rest) > 1 else "Stick"
            edge = self._range[name].verdict() if name in self._range else Range().verdict()
            for verdict in (rest.verdict(magnets), edge):
                found.append(_check(f"{title}: {verdict.title[0].lower()}{verdict.title[1:]}", verdict))
        return found

    def _reach(self) -> dict[str, list[float]]:
        return {name: list(measured.reach) for name, measured in self._range.items()}

    def _centers(self) -> dict[str, list[float]]:
        return {name: [*rest.center, rest.farthest] for name, rest in self._rest.items()} if self._measured else {}

    phase = Property(str, lambda self: self._phase, notify=testChanged)
    progress = Property(float, _progress, notify=testChanged)
    verdicts = Property("QVariantList", _verdicts, notify=testChanged)
    reach = Property("QVariantMap", _reach, notify=testChanged)
    centers = Property("QVariantMap", _centers, notify=testChanged)

    # --- vibration ---

    @Slot()
    def shake(self) -> None:
        pad = self._pad()
        if pad is None or self._shaking:
            return
        self._shaking = True
        self.testChanged.emit()

        def ended(text: str = "") -> None:
            self._shaking = False
            self.testChanged.emit()
            if text:
                self.notice("warning", text)

        self.jobs.start(lambda job: self.services.rumble(pad, job.stop), lambda _: ended(), ended, ended)

    shaking = Property(bool, lambda self: self._shaking, notify=testChanged)


def _check(name: str, verdict: Verdict) -> dict:
    status = verdict.status if isinstance(verdict.status, Status) else Status.UNKNOWN
    return {"name": name, "status": status.value, "message": verdict.detail}
