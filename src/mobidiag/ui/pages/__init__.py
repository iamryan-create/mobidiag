"""The Python side of each page: what it shows and what its buttons do."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from ...models import DeviceReport

if TYPE_CHECKING:
    from ..backend import Backend


class Page(QObject):
    """Shared access to the selected device and the background jobs."""

    def __init__(self, backend: Backend) -> None:
        super().__init__(backend)
        self.backend = backend
        self.services = backend.services
        self.jobs = backend.jobs
        self.activity = backend.activity_

    @property
    def report(self) -> DeviceReport | None:
        """The selected device, when it can be used."""
        return self.backend.ready_report()

    def notice(self, kind: str, text: str) -> None:
        self.backend.notice.emit(kind, text)

    def still(self, report: DeviceReport) -> bool:
        """Whether ``report`` is still the selected device: a late answer may be about another."""
        now = self.backend.ready_report()
        return now is not None and now.address == report.address

    def device_changed(self) -> None:
        """Called when another device is selected; forget what was about the old one."""
