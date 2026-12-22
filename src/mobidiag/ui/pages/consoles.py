from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtCore import Property, QTimer, QUrl, Signal, Slot

from ...gaming import cards
from ...gaming.deck import HandheldReport
from ...gaming.models import FAMILIES, MODELS, Console, in_family
from ...ringtones import clean_title
from ...tools.media import CopyResult
from ..consoles_art import canvas
from ..viewmodel import gb
from . import Page

#: What each family lets a computer do, and what to do first. Shown when nothing is connected.
GUIDE = [
    {
        "title": "PlayStation 5 and PlayStation 4",
        "models": ["ps5", "ps5-slim", "ps5-pro", "ps4", "ps4-slim", "ps4-pro"],
        "text": "Name, whether it is on or resting, the game that is running and the version of the system. They "
        "answer on the local network only, and only when Remote Play is enabled in their settings.",
    },
    {
        "title": "Xbox One and Xbox Series",
        "models": ["xbox-one", "xbox-one-s", "xbox-one-x", "xbox-series-s", "xbox-series-x"],
        "text": "Name and whether it is on, over the local network. Consoles tell nothing else, and some do not "
        "answer at all.",
    },
    {
        "title": "Nintendo Switch",
        "models": ["switch", "switch-lite", "switch-oled", "switch-2"],
        "text": "Copies screenshots and videos over USB. On the console: System Settings › Data Management › Manage "
        "Screenshots and Videos › Copy to PC via USB Connection. A microSD card in a reader works too.",
    },
    {
        "title": "Nintendo 3DS and 2DS",
        "models": ["3ds", "3ds-xl", "2ds", "new-3ds", "new-3ds-xl", "new-2ds-xl"],
        "text": "Copies saves and photos from the SD card. Turn the console off, put its card in a reader and wait a "
        "moment.",
    },
    {
        "title": "PSP",
        "models": ["psp-1000", "psp-3000", "psp-go", "psp-street"],
        "text": "Lists and copies saved games, photos and videos. On the console: Settings › USB Connection.",
    },
    {
        "title": "Steam Deck",
        "models": ["deck-lcd", "deck-oled"],
        "text": "Battery capacity and cycles, SSD health, temperatures and space, over SSH: add it above.",
    },
]

_LINKS = {"network": "Local network", "usb": "USB", "card": "Memory card", "ssh": "SSH", "local": "This device"}


def _guide() -> list[dict]:
    return [entry | {"models": [{"id": m, "name": MODELS[m].name} for m in entry["models"]]} for entry in GUIDE]


class ConsolesPage(Page):
    changed = Signal()
    scanChanged = Signal()

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._active = False
        self._nearby: list[Console] = []
        self._network: list[Console] = []
        self._handheld: Console | None = None
        self._password = ""
        self._jobs_running: set[str] = set()
        self._looked = False
        self._connect_error = ""
        self._results: dict[str, str] = {}
        self._seen: object = None
        self._photos = 0
        self._photos_asked = False
        backend.prefs.changed.connect(self._fetch_photos)
        self._timer = QTimer(self, interval=2000)
        self._timer.timeout.connect(self._check)

    # --- looking ---

    def set_active(self, value: bool) -> None:
        if value == self._active:
            return
        self._active = value
        if value:
            if not self._looked:
                self.look()
            self._fetch_photos()
            self._timer.start()
        else:
            self._timer.stop()

    active = Property(bool, lambda self: self._active, set_active)

    def _fetch_photos(self) -> None:
        """Once, and only for who opens this page: the drawings are shown until a photo is there."""
        if not self._active or self._photos_asked or not self.backend.prefs.photos:
            return
        self._photos_asked = True

        def one_more(_) -> None:
            self._photos += 1
            self.changed.emit()

        self.jobs.start(
            lambda job: self.services.fetch_console_pictures(job.stop, lambda: job.emitted.emit(None)),
            failed=lambda text: None,
            emitted=one_more,
        )

    #: How many photos have been downloaded since the app was opened.
    photos = Property(int, lambda self: self._photos, notify=changed)

    def _run(self, name: str, work, done, failed=None) -> None:
        if name in self._jobs_running:
            return
        self._jobs_running.add(name)
        self.scanChanged.emit()

        def ended() -> None:
            self._jobs_running.discard(name)
            self._looked = self._looked or not self._jobs_running
            self.scanChanged.emit()

        def on_done(result) -> None:
            done(result)
            self.changed.emit()
            ended()

        def on_failed(text: str) -> None:
            (failed or (lambda t: self.notice("warning", t)))(text)
            self.changed.emit()
            ended()

        self.jobs.start(work, on_done, on_failed, ended)

    @Slot()
    def look(self) -> None:
        self._look_nearby()
        self._run("network", lambda job: self.services.consoles_on_network(job.stop), self._set_network)
        if self._handheld is not None and self._handheld.link == "ssh":
            self._read_handheld()

    def _look_nearby(self) -> None:
        self._seen = self.services.consoles_mark()
        self._run("nearby", lambda job: self.services.consoles_nearby(job.stop), self._set_nearby)

    def _check(self) -> None:
        """Cables and cards that come and go. The network is asked only when the user wants."""
        if "nearby" not in self._jobs_running and self.services.consoles_mark() != self._seen:
            self._look_nearby()

    def _set_nearby(self, found: list[Console]) -> None:
        self._nearby = found

    def _set_network(self, found: list[Console]) -> None:
        self._network = found

    scanning = Property(bool, lambda self: bool(self._jobs_running - {"handheld"}), notify=scanChanged)
    looked = Property(bool, lambda self: self._looked, notify=scanChanged)

    # --- a handheld over SSH ---

    def _address(self) -> str:
        return str(self.backend.settings.value("handheld/address", ""))

    def _user(self) -> str:
        return str(self.backend.settings.value("handheld/user", "deck"))

    @Slot(str, str, str)
    def connectHandheld(self, address: str, user: str, password: str) -> None:  # noqa: N802
        self.backend.settings.setValue("handheld/address", address.strip())
        self.backend.settings.setValue("handheld/user", user.strip() or "deck")
        self._password = password  # in memory only, to read it again
        self._read_handheld()

    def _read_handheld(self) -> None:
        address, user, password = self._address(), self._user(), self._password
        self._connect_error = ""

        def done(console: Console) -> None:
            self._handheld = console

        def failed(text: str) -> None:
            self._handheld, self._connect_error = None, text

        self._run("handheld", lambda job: self.services.read_handheld(address, user, password, job.stop), done, failed)

    @Slot()
    def forgetHandheld(self) -> None:  # noqa: N802
        self._handheld, self._password, self._connect_error = None, "", ""
        self.backend.settings.remove("handheld/address")
        self.changed.emit()

    address = Property(str, _address, notify=changed)
    user = Property(str, _user, notify=changed)
    connecting = Property(bool, lambda self: "handheld" in self._jobs_running, notify=scanChanged)
    connectError = Property(str, lambda self: self._connect_error, notify=changed)
    connected = Property(bool, lambda self: self._handheld is not None, notify=changed)

    # --- what is shown ---

    def _setting(self, console: Console, name: str) -> str:
        return f"consoles/{hashlib.sha256(console.key.encode()).hexdigest()[:16]}/{name}"

    def _model_of(self, console: Console) -> tuple[str, bool]:
        """Its model, and whether that is known: by the console itself or by the user."""
        if console.model:
            return console.model, True
        chosen = str(self.backend.settings.value(self._setting(console, "model"), ""))
        if chosen in MODELS and MODELS[chosen].family == console.family:
            return chosen, True
        return in_family(console.family)[0].id, False

    def _all(self) -> list[Console]:
        return [*self._nearby, *([self._handheld] if self._handheld else []), *self._network]

    def _find(self, key: str) -> Console | None:
        return next((console for console in self._all() if console.key == key), None)

    def _view(self, console: Console) -> dict:
        model_id, known = self._model_of(console)
        model = MODELS[model_id]
        finish = str(self.backend.settings.value(self._setting(console, "finish"), ""))
        if finish not in [value for _, value in model.colors]:
            finish = model.colors[0][1]
        family = FAMILIES[console.family]
        title = model.name if known and console.family != "handheld" else console.hint or family
        # Models that only the console could name, or that look the same, are the user's to choose.
        options = [] if console.model else in_family(console.family)
        view = {
            "key": console.key,
            "name": console.name or title,
            "title": "" if console.name == title else title if console.name else _LINKS[console.link],
            "family": family,
            "model": model_id,
            "known": known,
            "finish": finish,
            "finishes": [{"name": name, "value": value} for name, value in model.colors],
            "options": [{"id": m.id, "name": m.name, "size": list(canvas(m))} for m in options],
            "status": console.status,
            "active": console.active,
            "link": console.link,
            "facts": ([{"label": "Connected by", "value": _LINKS[console.link]}] if console.name else [])
            + [{"label": label, "value": value} for label, value in console.facts.items()],
            "private": [{"label": label, "value": value} for label, value in console.private.items()],
            "hint": console.hint if console.family != "handheld" else "",
            "album": console.contents == "album",
            "result": self._results.get(console.key, ""),
            "parts": [],
            "saves": [],
            "tables": [],
            "checks": [],
        }
        if isinstance(console.contents, cards.Card):
            card = console.contents
            view["used"] = 1 - card.free / card.total if card.total else 0
            view["space"] = f"{gb(card.free)} free of {gb(card.total)}"
            view["parts"] = [
                {
                    "id": part.id,
                    "title": part.title,
                    "icon": part.icon,
                    "detail": f"{part.files} {'file' if part.files == 1 else 'files'}, {gb(part.bytes)}",
                    "note": part.note,
                }
                for part in card.parts
            ]
            view["saves"] = [
                {
                    "title": save.title,
                    "detail": save.detail,
                    "size": gb(save.bytes),
                    "icon": QUrl.fromLocalFile(str(save.icon)).toString() if save.icon else "",
                }
                for save in card.saves
            ]
        elif isinstance(console.contents, HandheldReport):
            report = console.contents
            view["checks"] = [
                {"name": check.name, "status": check.status.value, "message": check.message} for check in report.checks
            ]
            view["tables"] = [
                {"title": title, "rows": [{"label": label, "value": value} for label, value in rows.items()]}
                for title, rows in report.tables
                if rows
            ]
        return view

    consoles = Property("QVariantList", lambda self: [self._view(console) for console in self._all()], notify=changed)
    guide = Property("QVariantList", lambda self: _guide(), constant=True)

    @Slot(str, str)
    def setModel(self, key: str, model: str) -> None:  # noqa: N802
        console = self._find(key)
        if console is not None and model in MODELS:
            self.backend.settings.setValue(self._setting(console, "model"), model)
            self.changed.emit()

    @Slot(str, str)
    def setFinish(self, key: str, finish: str) -> None:  # noqa: N802
        console = self._find(key)
        if console is not None:
            self.backend.settings.setValue(self._setting(console, "finish"), finish)
            self.changed.emit()

    # --- copying ---

    def _folder(self) -> Path:
        return Path(str(self.backend.settings.value("consoleFolder", "")) or Path.home() / "Console backups")

    folder = Property(str, lambda self: str(self._folder()), notify=changed)

    @Slot(QUrl)
    def setFolder(self, url: QUrl) -> None:  # noqa: N802
        self.backend.settings.setValue("consoleFolder", url.toLocalFile())
        self.changed.emit()

    @Slot()
    def openFolder(self) -> None:  # noqa: N802
        folder = self._folder()
        while not folder.is_dir() and folder != folder.parent:
            folder = folder.parent
        self.backend.openUrl(QUrl.fromLocalFile(str(folder)).toString())

    @Slot(str, str)
    def copy(self, key: str, part_id: str) -> None:
        """Copy a part of a card, or the album of a console ("album")."""
        console = self._find(key)
        if console is None:
            return
        model, known = self._model_of(console)
        name = MODELS[model].name if known else FAMILIES[console.family]
        folder = self._folder() / clean_title(name)
        card = console.contents if isinstance(console.contents, cards.Card) else None
        part = next((p for p in card.parts if p.id == part_id), None) if card else None
        if part is None and part_id != "album":
            return
        title = part.title if part else "Screenshots and videos"

        def work(job) -> tuple[Path, CopyResult]:
            job.progressed.emit(-1, "Looking at the files")

            def progress(done: int, total: int, current: str) -> None:
                if total:
                    job.progressed.emit(done / total, f"{done} of {total}  {current}")
                else:
                    job.progressed.emit(-1, current)

            if part is None:
                return folder, self.services.copy_album(folder, progress, job.stop)
            return self.services.copy_card(card, part, folder, progress, job.stop)

        def done(answer: tuple[Path, CopyResult]) -> str:
            _, result = answer
            parts = [f"{result.copied} copied ({gb(result.bytes)})" if result.copied else "Nothing new to copy"]
            if result.skipped:
                parts.append(f"{result.skipped} already there")
            if result.failed:
                parts.append(f"{result.failed} could not be read")
            text = f"{title}: {', '.join(parts)}."
            self._results[key] = text
            self.changed.emit()
            return text

        self.activity.start(f"Copying {title[0].lower()}{title[1:]}", part.icon if part else "images", work, done)
