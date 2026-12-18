"""Data structures shared by the Android and iOS collectors."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class BackendUnavailable(RuntimeError):
    """The service needed to reach one kind of device (ADB server, usbmuxd) is not usable."""


class Status(str, Enum):
    OK = "ok"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class State(str, Enum):
    """Whether the device could be read."""

    READY = "ready"
    UNAUTHORIZED = "unauthorized"  # Android: USB debugging prompt not accepted
    UNPAIRED = "unpaired"  # iOS: "Trust this computer" not accepted, or device locked
    OFFLINE = "offline"
    ERROR = "error"


class PowerState(str, Enum):
    CHARGING = "charging"
    FULL = "full"
    #: Connected to power without charging: kept below full to protect the battery,
    #: too little current from the port, or too hot to charge.
    NOT_CHARGING = "plugged in, not charging"
    ON_BATTERY = "on battery"


@dataclass
class Battery:
    level_percent: int | None = None
    charging: bool | None = None
    power: PowerState | None = None
    temperature_c: float | None = None
    voltage_mv: int | None = None
    #: Android only: the health reported by the battery service (good, overheat, dead, ...).
    health: str | None = None
    #: iOS only.
    cycle_count: int | None = None
    design_capacity_mah: int | None = None
    full_charge_capacity_mah: int | None = None

    @property
    def capacity_percent(self) -> float | None:
        """Full-charge capacity as a share of the design capacity."""
        if not self.design_capacity_mah or self.full_charge_capacity_mah is None:
            return None
        return round(self.full_charge_capacity_mah * 100 / self.design_capacity_mah, 1)


@dataclass
class Storage:
    total_bytes: int
    free_bytes: int

    @property
    def used_percent(self) -> float:
        if self.total_bytes <= 0:
            return 0.0
        return round((self.total_bytes - self.free_bytes) * 100 / self.total_bytes, 1)


@dataclass
class Memory:
    total_bytes: int
    available_bytes: int


@dataclass
class Component:
    """A hardware part and what the device reports about it."""

    name: str
    details: dict[str, str] = field(default_factory=dict)


@dataclass
class Check:
    name: str
    status: Status
    message: str


@dataclass
class DeviceReport:
    platform: str  # "android" or "ios"
    serial: str
    state: State = State.READY
    manufacturer: str | None = None
    model: str | None = None
    #: The maker's code for the model, when ``model`` holds the marketing name.
    model_number: str | None = None
    #: Android only: the device's code name (``ro.product.device``).
    codename: str | None = None
    #: iOS only: Apple's product type, such as ``iPhone13,3``.
    product_type: str | None = None
    #: Android only: physical screen resolution in pixels, (width, height).
    screen_px: tuple[int, int] | None = None
    #: The name the owner gave the device.
    name: str | None = None
    os_version: str | None = None
    build: str | None = None
    battery: Battery | None = None
    storage: Storage | None = None
    memory: Memory | None = None
    components: list[Component] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    #: Problems met while reading the device, and hints to fix them.
    notes: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        if self.model and self.manufacturer and self.model.lower().startswith(self.manufacturer.lower()):
            return self.model  # marketing names often include the brand: "Xiaomi 15"
        parts = [p for p in (self.manufacturer, self.model) if p]
        return " ".join(parts) or self.serial

    @property
    def overall(self) -> Status:
        statuses = {c.status for c in self.checks}
        for status in (Status.CRITICAL, Status.WARNING, Status.OK):
            if status in statuses:
                return status
        return Status.UNKNOWN

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["state"] = self.state.value
        data["overall"] = self.overall.value
        for check in data["checks"]:
            check["status"] = check["status"].value
        if self.battery is not None:
            data["battery"]["capacity_percent"] = self.battery.capacity_percent
            if self.battery.power is not None:
                data["battery"]["power"] = self.battery.power.value
        if self.storage is not None:
            data["storage"]["used_percent"] = self.storage.used_percent
        return data
