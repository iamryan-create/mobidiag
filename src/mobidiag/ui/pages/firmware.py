from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from ... import firmware
from ...appledb import Firmware
from ...models import DeviceReport
from ...pictures import android_logo
from ..viewmodel import gb
from . import Page


class FirmwarePage(Page):
    changed = Signal()
    fileChanged = Signal()
    restoreChanged = Signal()
    logAdded = Signal(str)

    def __init__(self, backend) -> None:
        super().__init__(backend)
        self._firmwares: list[Firmware] = []
        self._complete = True
        self._error = ""
        self._loading = False
        self._jailbreaks: list = []
        self._jailbreak_state = "loading"
        self._loaded_for = ""
        self._pictures: dict[str, Path] = {}
        self._file: firmware.IpswInfo | None = None
        self._restoring = False
        self._step = ""

    @property
    def target(self) -> DeviceReport | None:
        """The iPhone to work on: the selected one, or one in recovery mode."""
        report = self.report
        if report is not None and report.platform == "ios":
            return report
        device = self.backend.recovery_device()
        if report is None and device is not None and device.product_type:
            return DeviceReport("ios", f"{device.ecid}", product_type=device.product_type, model=device.name)
        return None

    def _ecid(self) -> int | None:
        report = self.report
        if report is None:
            device = self.backend.recovery_device()
            return device.ecid if device else None
        for component in report.components:
            if component.name == "Identifiers" and "ECID" in component.details:
                return int(component.details["ECID"], 16)
        return None

    def device_changed(self) -> None:
        self._firmwares, self._jailbreaks, self._error, self._pictures = [], [], "", {}
        self._loading, self._jailbreak_state, self._loaded_for = False, "loading", ""
        if not self._restoring:
            self._file = None
        self.changed.emit()
        self.fileChanged.emit()

    @Slot()
    def open(self) -> None:
        report = self.target
        if report is None or self._loaded_for == report.address or not report.product_type:
            return
        self._loaded_for = report.address
        self._loading, self._error, self._jailbreak_state = True, "", "loading"
        self.changed.emit()
        product, build = report.product_type, report.build

        def current() -> bool:
            return self._loaded_for == report.address

        def got_pictures(found: dict[str, Path]) -> None:
            if current():
                self._pictures = {**self._pictures, **found}
                self.changed.emit()

        def get_pictures(versions: list[str]) -> None:
            if versions and self.backend.prefs.photos:
                ask = lambda job: self.services.system_pictures(product, versions)  # noqa: E731
                self.jobs.start(ask, got_pictures, lambda text: None)

        if report.os_version:
            get_pictures([report.os_version])

        def got_firmwares(result) -> None:
            if current():
                (self._firmwares, self._complete), self._loading = result, False
                self.changed.emit()
                get_pictures([entry["version"] for entry in self._versions()])

        def no_firmwares(text: str) -> None:
            if current():
                self._error, self._loading = text, False
                self.changed.emit()

        self.jobs.start(lambda job: self.services.firmwares(product), got_firmwares, no_firmwares)
        if not build:
            self._jailbreak_state = "unknown"
            return

        def got_jailbreaks(found: list) -> None:
            if current():
                self._jailbreaks, self._jailbreak_state = found, "list" if found else "none"
                self.changed.emit()

        def no_jailbreaks(_: str) -> None:
            if current():
                self._jailbreak_state = "error"
                self.changed.emit()

        self.jobs.start(lambda job: self.services.jailbreaks(product, build), got_jailbreaks, no_jailbreaks)

    @Slot()
    def reload(self) -> None:
        self._loaded_for = ""
        self.open()

    # --- versions ---

    def _versions(self) -> list[dict]:
        saved = {path.name for path, _ in firmware.saved_firmwares()}
        report = self.target
        installed = report.build if report else None
        # Signed ones can be installed; a few older ones are listed for reference.
        shown = [f for f in self._firmwares if f.signed] + [f for f in self._firmwares if not f.signed][:4]
        return [
            {
                "version": entry.version,
                "build": entry.build,
                "released": entry.released,
                "size": gb(entry.size) if entry.size else "",
                "signed": entry.signed,
                "installed": entry.build == installed,
                "saved": entry.url.rsplit("/", 1)[-1] in saved,
            }
            for entry in shown
        ]

    def _update_state(self) -> str:
        """ "" while unknown, "latest" or the newest version that can be installed."""
        report = self.target
        signed = [f for f in self._firmwares if f.signed]
        if not signed or report is None or not report.build:
            return ""
        newest = max(signed, key=lambda f: firmware.build_key(f.build))
        if firmware.build_key(newest.build) <= firmware.build_key(report.build):
            return "latest"
        return newest.version

    def _android_logo(self) -> QUrl:
        report = self.report
        path = android_logo(report.os_version or "") if report and report.platform == "android" else None
        return QUrl.fromLocalFile(str(path)) if path else QUrl()

    versions = Property("QVariantList", _versions, notify=changed)
    #: The picture Apple gives to each major version, for those there is one of.
    pictures = Property(
        "QVariantMap",
        lambda self: {major: QUrl.fromLocalFile(str(path)) for major, path in self._pictures.items()},
        notify=changed,
    )
    #: The easter egg of the Android on the phone.
    androidLogo = Property(QUrl, _android_logo, notify=changed)
    updateState = Property(str, _update_state, notify=changed)
    complete = Property(bool, lambda self: self._complete, notify=changed)
    loading = Property(bool, lambda self: self._loading, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    old = Property(
        bool, lambda self: bool(self.target and firmware.is_32_bit(self.target.product_type or "")), notify=changed
    )
    #: Where Apple's own app does the installing, how to do it there.
    elsewhere = Property(str, lambda self: firmware.WINDOWS_HINT if firmware.WINDOWS else "", constant=True)
    targetName = Property(str, lambda self: self.target.title if self.target else "", notify=changed)
    jailbreakState = Property(str, lambda self: self._jailbreak_state, notify=changed)
    jailbreaks = Property(
        "QVariantList",
        lambda self: [
            {
                "name": j.name,
                "kind": j.kind,
                "versions": j.versions,
                "notes": j.notes or "",
                "latest": j.latest or "",
                "guide": j.guide or "",
                "website": j.website or "",
            }
            for j in self._jailbreaks
        ],
        notify=changed,
    )

    @Slot(str)
    def download(self, build: str) -> None:
        entry = next((f for f in self._firmwares if f.build == build), None)
        if entry is None:
            return

        def work(job) -> firmware.IpswInfo:
            def progress(done: int, total: int) -> None:
                total = total or entry.size
                job.progressed.emit(done / total if total else -1, f"{gb(done)} of {gb(total)}")

            return firmware.read_ipsw(self.services.download_firmware(entry, progress, job.stop))

        def done(info: firmware.IpswInfo) -> str:
            self._set_file(info)
            self.changed.emit()
            return f"Version {info.version} is ready to install."

        self.activity.start(f"Downloading {entry.version}", "download", work, done)

    # --- the chosen file ---

    def _set_file(self, info: firmware.IpswInfo | None) -> None:
        self._file = info
        self.fileChanged.emit()

    @Slot(QUrl)
    def chooseFile(self, url: QUrl) -> None:  # noqa: N802
        path = Path(url.toLocalFile())
        self.jobs.start(
            lambda job: firmware.read_ipsw(path), self._set_file, lambda text: self.notice("critical", text)
        )

    @Slot()
    def forgetFile(self) -> None:  # noqa: N802
        self._set_file(None)

    file = Property(
        "QVariantMap",
        lambda self: (
            {
                "name": self._file.path.name,
                "version": self._file.version,
                "build": self._file.build,
            }
            if self._file
            else {}
        ),
        notify=fileChanged,
    )

    def _signed(self) -> bool | None:
        assert self._file is not None
        entry = next((f for f in self._firmwares if f.build == self._file.build), None)
        if entry is not None:
            return entry.signed
        # A complete list that lacks the build means a beta or another product: not known.
        return None

    @Slot()
    def showFile(self) -> None:  # noqa: N802
        if self._file is not None:
            self.backend.openUrl(QUrl.fromLocalFile(str(self._file.path.parent)).toString())

    @Slot(bool, result="QVariantMap")
    def plan(self, erase: bool) -> dict:
        report = self.target
        if self._file is None or report is None:
            return {"problems": ["Connect the device first."], "warnings": []}
        plan = firmware.plan_restore(report, self._file, self._signed(), erase)
        if self._ecid() is None:
            plan.problems.append("The device did not tell its ECID, which is needed to address it safely.")
        return {"problems": plan.problems, "warnings": plan.warnings}

    @Slot(bool)
    def start(self, erase: bool) -> None:
        ecid = self._ecid()
        if self._restoring or self._file is None or ecid is None or self.plan(erase)["problems"]:
            return
        path, version = self._file.path, self._file.version

        def work(job) -> None:
            def step(text: str, percent: int) -> None:
                job.progressed.emit(percent / 100, text)

            job.progressed.emit(0, "Preparing")
            self.services.restore(path, ecid, erase, step, lambda line: job.emitted.emit(line), job.stop)

        def done(_) -> str:
            self._finish()
            return f"Version {version} is installed. The device is starting up."

        started = self.activity.start(
            f"{'Restoring' if erase else 'Updating to'} {version}",
            "cpu",
            work,
            done,
            failed=lambda _: self._finish(),
            stopped=self._finish,
            progressed=self._on_step,
            emitted=self.logAdded.emit,
        )
        if started:
            self._restoring = True
            self.restoreChanged.emit()

    def _on_step(self, progress: float, text: str) -> None:
        self.activity.set_cancellable(progress * 100 <= firmware.SAFE_TO_STOP)
        self._step = text
        self.restoreChanged.emit()

    def _finish(self) -> None:
        self._restoring, self._step = False, ""
        self.restoreChanged.emit()
        self.backend.refresh()

    restoring = Property(bool, lambda self: self._restoring, notify=restoreChanged)
    step = Property(str, lambda self: self._step, notify=restoreChanged)

    @Slot()
    def exitRecovery(self) -> None:  # noqa: N802
        device = self.backend.recovery_device()
        if device is None:
            return

        def done(_) -> str:
            self.backend.refresh_later()
            return "The device is restarting normally."

        self.activity.start(
            "Leaving recovery mode", "log-out", lambda job: self.services.exit_recovery(device.ecid), done, False
        )
