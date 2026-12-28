from __future__ import annotations

import subprocess
from pathlib import Path

from PySide6.QtCore import Property, QElapsedTimer, QTimer, QUrl, Signal, Slot

from ... import audio, ringtones
from ...paths import cache_dir
from ..viewmodel import duration
from . import Page

_KIND_LABELS = {"ringtone": "Ringtone", "notification": "Notification", "alarm": "Alarm"}
_BARS = 160


class RingtonesPage(Page):
    changed = Signal()  # the catalogue as filtered
    currentChanged = Signal()  # the chosen sound, its trim
    playingChanged = Signal()
    phoneChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._query, self._kind, self._style = "", "ringtone", ""
        self._current: dict = {}
        self._path: Path | None = None
        self._samples = None
        self._loader = None
        self._start = self._end = 0.0
        self._preparing = False
        self._player: subprocess.Popen | None = None
        self._playing_key = ""
        self._clock = QElapsedTimer()
        self._from = 0.0
        self._timer = QTimer(self, interval=40)
        self._timer.timeout.connect(self._tick)
        self._phone: list[ringtones.PhoneTone] = []
        self._phone_error = ""
        self._phone_loading = False
        self._phone_for = ""

    def device_changed(self) -> None:
        self.stop()
        self._phone, self._phone_error, self._phone_for, self._phone_loading = [], "", "", False
        self.phoneChanged.emit()
        self.currentChanged.emit()

    # --- catalogue ---

    def _shown(self) -> list[dict]:
        words = self._query.lower().split()
        found = []
        for index, sound in enumerate(ringtones.catalog()):
            text = f"{sound.title} {sound.source} {sound.author} {sound.style}".lower()
            if self._fits(sound) and all(word in text for word in words):
                found.append(
                    {
                        "id": index,
                        "title": sound.title,
                        "source": f"{sound.author} · {sound.style}" if sound.style else sound.source,
                        "duration": duration(sound.seconds) if sound.seconds >= 1 else "0:01",
                        "levels": sound.levels,
                    }
                )
        return found

    def _fits(self, sound: ringtones.Sound) -> bool:
        """Music serves as a ringtone and as an alarm alike."""
        if self._kind != "notification" and self._style and sound.style != self._style:
            return False
        music = self._kind == "alarm" and sound.kind == "ringtone" and sound.style != ringtones.CLASSIC
        return self._kind in ("all", sound.kind) or music

    def _set_query(self, value: str) -> None:
        self._query = value
        self.changed.emit()

    def _set_kind(self, value: str) -> None:
        self._kind = value
        self.changed.emit()

    def _set_style(self, value: str) -> None:
        self._style = value
        self.changed.emit()

    sounds = Property("QVariantList", _shown, notify=changed)
    query = Property(str, lambda self: self._query, _set_query, notify=changed)
    kind = Property(str, lambda self: self._kind, _set_kind, notify=changed)
    style = Property(str, lambda self: self._style, _set_style, notify=changed)
    styles = Property("QStringList", lambda self: ringtones.styles(), constant=True)

    # --- the chosen sound ---

    def _load(self, info: dict, get_path) -> None:
        self.stop()
        if self._loader is not None:
            self._loader.stop.set()  # another sound was picked before this one arrived
        self._current, self._path, self._samples, self._preparing = info, None, None, True
        self.currentChanged.emit()

        def work(job):
            path = get_path(job)
            samples = audio.load(path)
            return path, samples, audio.peaks(samples, _BARS)

        def done(result) -> None:
            if self._current is not info:
                return  # another one was chosen meanwhile
            self._path, self._samples, levels = result
            length = audio.seconds(self._samples)
            self._current = {**info, "levels": levels, "seconds": length, "duration": duration(length)}
            self._start, self._end = 0.0, min(length, self._limit())
            if "from" in info and length > ringtones.CLIP + 10:
                # Nobody lets a phone ring for minutes: begin with the best part, the rest is one drag away.
                self._start = max(0.0, min(info["from"], length - ringtones.CLIP))
                self._end = self._start + ringtones.CLIP
            self._preparing = False
            self.currentChanged.emit()

        def failed(text: str) -> None:
            if self._current is info:
                self._current, self._preparing = {}, False
                self.currentChanged.emit()
            self.notice("critical", text)

        self._loader = self.jobs.start(work, done, failed)

    def _limit(self) -> float:
        report = self.report
        return audio.IPHONE_LIMIT if report is not None and report.platform == "ios" else float("inf")

    @Slot(int)
    def choose(self, index: int) -> None:
        if self._current.get("id") == index:
            return
        sound = ringtones.catalog()[index]
        kind = "alarm" if self._kind == "alarm" and sound.style else sound.kind
        info = {
            "id": index,
            "title": sound.title,
            "kind": kind,
            "kindLabel": _KIND_LABELS[kind],
            "from": sound.start,
            "credit": f"{sound.author} · {sound.source}" if sound.author != sound.source else sound.source,
            "licence": sound.licence,
            "licenceUrl": ringtones.LICENCE_LINKS.get(sound.licence, ""),
            "levels": sound.levels,
            "seconds": sound.seconds,
            "duration": duration(sound.seconds),
        }
        self._load(info, lambda job: ringtones.fetch(sound, stop=job.stop))

    @Slot(QUrl)
    def chooseFile(self, url: QUrl) -> None:  # noqa: N802
        path = Path(url.toLocalFile())
        info = {
            "id": -1,
            "title": ringtones.clean_title(path.stem),
            "kind": "ringtone",
            "kindLabel": "Your file",
            "credit": path.name,
            "licence": "",
            "licenceUrl": "",
            "levels": [],
            "seconds": 0,
            "duration": "",
        }
        self._load(info, lambda job: path)

    @Slot(float, float)
    def trim(self, start: float, end: float) -> None:
        length = float(self._current.get("seconds", 0))
        self._start = max(0.0, min(start, length - 0.5))
        self._end = min(length, max(end, self._start + 0.5), self._start + self._limit())
        self.stop()
        self.currentChanged.emit()

    def _trimmed(self) -> bool:
        return self._start > 0.02 or self._end < float(self._current.get("seconds", 0)) - 0.02

    current = Property("QVariantMap", lambda self: self._current, notify=currentChanged)
    preparing = Property(bool, lambda self: self._preparing, notify=currentChanged)
    ready = Property(bool, lambda self: self._samples is not None, notify=currentChanged)
    trimStart = Property(float, lambda self: self._start, notify=currentChanged)
    trimEnd = Property(float, lambda self: self._end, notify=currentChanged)

    # --- playing ---

    @Slot()
    def togglePlay(self) -> None:  # noqa: N802
        if self._player is not None:
            self.stop()
            return
        if self._samples is None:
            return
        samples, start, end = self._samples, self._start, self._end
        target = cache_dir() / "preview.wav"

        def done(path: Path) -> None:
            if self._samples is not samples:
                return
            self.stop()
            try:
                self._player = audio.play(path)
            except audio.AudioError as exc:
                self.notice("warning", str(exc))
                return
            self._from = start
            self._clock.start()
            self._timer.start()
            self.playingChanged.emit()

        self.jobs.start(
            lambda job: audio.save(audio.cut(samples, start, end - start), target),
            done,
            lambda text: self.notice("critical", text),
        )

    @Slot()
    def stop(self) -> None:
        self._timer.stop()
        if self._player is not None:
            self._player.terminate()
            self._player.wait()
            self._player = None
            self.playingChanged.emit()

    def _tick(self) -> None:
        ended = self._player is None or self._player.poll() is not None
        if ended and self._clock.elapsed() < 1000 and self._end - self._from > 2:
            self.notice("warning", "The sound stopped at once: this computer may have no audio output.")
        if ended or self._position() > self._end + 0.5:
            self.stop()
        else:
            self.playingChanged.emit()

    def _position(self) -> float:
        return self._from + self._clock.elapsed() / 1000 if self._player is not None else -1.0

    playing = Property(bool, lambda self: self._player is not None, notify=playingChanged)
    position = Property(float, _position, notify=playingChanged)

    # --- on the phone ---

    @Slot(str, str, bool, bool)
    def install(self, title: str, kind: str, default: bool, restart: bool) -> None:
        report = self.report
        if report is None or self._path is None:
            return
        path, start, end, trimmed = self._path, self._start, self._end, self._trimmed()
        title = ringtones.clean_title(title)
        self.stop()

        def work(job) -> str:
            job.progressed.emit(-1, "Converting" if report.platform == "ios" or trimmed else "Copying")
            ready, seconds = ringtones.prepare(path, report.platform, title, start, end - start, trimmed)
            job.progressed.emit(-1, "Copying to the phone")
            return self.services.install_tone(report, ready, title, kind, seconds, default, restart)

        def done(text: str) -> str:
            self._phone_for = ""
            self.loadPhone()
            return text

        def failed(_: str) -> None:
            # The file may be there even when setting it as the default was refused.
            self._phone_for = ""
            self.loadPhone()

        self.activity.start(f"Installing “{title}”", "bell-ring", work, done, cancellable=False, failed=failed)

    @Slot()
    def loadPhone(self) -> None:  # noqa: N802
        report = self.report
        if report is None or self._phone_loading or self._phone_for == report.address:
            return
        self._phone_loading, self._phone_error, self._phone_for = True, "", report.address
        self.phoneChanged.emit()

        def finish(tones: list, error: str) -> None:
            if self.still(report):
                self._phone, self._phone_error, self._phone_loading = tones, error, False
                self.phoneChanged.emit()

        self.jobs.start(
            lambda job: self.services.phone_tones(report),
            lambda tones: finish(tones, ""),
            lambda text: finish([], text),
        )

    @Slot(str, str)
    def remove(self, key: str, title: str) -> None:
        report = self.report
        if report is None:
            return

        def done(_) -> str:
            self._phone = [tone for tone in self._phone if tone.key != key]
            self.phoneChanged.emit()
            return f"“{title}” was removed from the phone."

        self.activity.start(
            f"Removing “{title}”",
            "trash-2",
            lambda job: self.services.remove_tone(report, key),
            done,
            cancellable=False,
        )

    phoneTones = Property(
        "QVariantList",
        lambda self: [
            {
                "key": tone.key,
                "title": tone.title,
                "kindLabel": _KIND_LABELS[tone.kind],
                "duration": duration(tone.seconds) if tone.seconds else "",
            }
            for tone in self._phone
        ],
        notify=phoneChanged,
    )
    phoneLoading = Property(bool, lambda self: self._phone_loading, notify=phoneChanged)
    phoneError = Property(str, lambda self: self._phone_error, notify=phoneChanged)
