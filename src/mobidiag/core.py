"""Collect reports from every available backend."""

from __future__ import annotations

from collections.abc import Callable

from .models import BackendUnavailable, DeviceReport


def _backends(platform: str) -> list[tuple[str, Callable[[], list[DeviceReport]]]]:
    from . import android, ios

    backends = []
    if platform in ("all", "android"):
        backends.append(("Android", android.collect))
    if platform in ("all", "ios"):
        backends.append(("iOS", ios.collect))
    return backends


def collect(platform: str = "all", serial: str | None = None) -> tuple[list[DeviceReport], list[str]]:
    """Read every connected device.

    :returns: the device reports, and one message per backend that could not be used.
    """
    reports: list[DeviceReport] = []
    problems: list[str] = []
    for label, collect_backend in _backends(platform):
        try:
            reports.extend(collect_backend())
        except BackendUnavailable as exc:
            problems.append(f"{label}: {exc}")
    if serial:
        reports = [r for r in reports if r.serial == serial]
    return reports, problems


def format_gb(n: int) -> str:
    """Decimal gigabytes, as phone makers count them."""
    return f"{n / 1e9:.1f} GB"
