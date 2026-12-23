"""Command-line interface: ``mobidiag [list|report] ...``."""

from __future__ import annotations

import argparse
import json
import sys
from typing import TextIO

from . import __version__, core, system
from .core import format_gb as _gb
from .models import DeviceReport, State, Status

EXIT_OK = 0
EXIT_PROBLEMS = 1  # at least one check is a warning or critical
EXIT_NO_DEVICES = 2

_MARK = {
    Status.OK: "[ OK ]",
    Status.WARNING: "[WARN]",
    Status.CRITICAL: "[CRIT]",
    Status.UNKNOWN: "[ ?? ]",
}


def gather(platform: str, serial: str | None, err: TextIO) -> list[DeviceReport]:
    reports, problems = core.collect(platform, serial)
    for problem in problems:
        print(problem, file=err)
    return reports


def format_report(report: DeviceReport, private: bool = False) -> str:
    lines = [f"● {report.platform.upper()} · {report.title} · serial {report.serial}"]
    if report.state is not State.READY:
        lines.append(f"  State       {report.state.value}")
    if report.name:
        lines.append(f"  Name        {report.name}")
    model_codes = [p for p in (report.model_number, report.codename and f"codename {report.codename}") if p]
    if model_codes:
        lines.append(f"  Model       {' · '.join(model_codes)}")
    if report.os_version:
        build = f" · build {report.build}" if report.build else ""
        lines.append(f"  System      {report.os_version}{build}")

    battery = report.battery
    if battery is not None:
        parts = []
        if battery.level_percent is not None:
            parts.append(f"{battery.level_percent}%")
        if battery.power is not None:
            parts.append(battery.power.value)
        if battery.temperature_c is not None:
            parts.append(f"{battery.temperature_c:.1f} °C")
        if battery.voltage_mv is not None:
            parts.append(f"{battery.voltage_mv} mV")
        if battery.cycle_count is not None:
            parts.append(f"{battery.cycle_count} cycles")
        if battery.capacity_percent is not None:
            kind = " (phone's own estimate)" if battery.capacity_estimated else ""
            parts.append(f"capacity {battery.capacity_percent:.0f}%{kind}")
        if battery.nominal_percent is not None:
            parts.append(f"nominal capacity {battery.nominal_percent:.0f}%")
        if battery.power_w is not None:
            parts.append(f"{battery.power_w:+.1f} W")
        if parts:
            lines.append("  Battery     " + " · ".join(parts))

    if report.storage is not None:
        s = report.storage
        lines.append(f"  Storage     {_gb(s.free_bytes)} free of {_gb(s.total_bytes)} ({s.used_percent:.0f}% used)")
        if s.purgeable_bytes:
            lines.append(f"  Purgeable   {_gb(s.purgeable_bytes)} more that the system can clear by itself")
        if s.usage:
            largest = sorted(s.usage.items(), key=lambda item: item[1], reverse=True)
            lines.append("  Used by     " + " · ".join(f"{label} {_gb(size)}" for label, size in largest))
    if report.memory is not None:
        m = report.memory
        lines.append(f"  Memory      {_gb(m.available_bytes)} available of {_gb(m.total_bytes)}")

    if report.components:
        lines.append("  Components")
        for component in report.components:
            if component.private and not private:
                continue
            details = " · ".join(f"{k}: {v}" for k, v in component.details.items())
            lines.append(f"    {component.name:20} {details}")
    if report.checks:
        lines.append("  Checks")
        for check in report.checks:
            lines.append(f"    {_MARK[check.status]} {check.name}: {check.message}")
    for note in report.notes:
        lines.append(f"  Note        {note}")
    return "\n".join(lines)


def _exit_code(reports: list[DeviceReport]) -> int:
    if not reports:
        return EXIT_NO_DEVICES
    if any(r.overall in (Status.WARNING, Status.CRITICAL) or r.state is not State.READY for r in reports):
        return EXIT_PROBLEMS
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mobidiag", description="Diagnose Android and iOS devices connected over USB."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--platform", choices=["all", "android", "ios"], default="all")

    setup = sub.add_parser("setup", help="let this user reach devices over USB (Linux)")
    setup.add_argument("--check", action="store_true", help="only say what is missing")
    sub.add_parser("list", parents=[common], help="list connected devices")
    report = sub.add_parser("report", parents=[common], help="full diagnosis (default)")
    report.add_argument("--serial", help="only the device with this serial number")
    report.add_argument(
        "--identifiers", action="store_true", help="include IMEI, phone number, ECID and addresses"
    )
    report.add_argument("--json", action="store_true", help="print JSON instead of text")
    report.add_argument("-o", "--output", help="also write the JSON report to this file")
    return parser


def main(argv: list[str] | None = None, out: TextIO | None = None, err: TextIO | None = None) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    args = build_parser().parse_args(argv)
    command = args.command or "report"
    if command == "setup":
        from .setup import main as setup

        return setup(args.check, out, err)
    system.find_libraries()
    platform = getattr(args, "platform", "all")
    serial = getattr(args, "serial", None)

    reports = gather(platform, serial, err)
    if not reports:
        print("No devices found. Check the cable, unlock the device and see README for setup.", file=err)
        return EXIT_NO_DEVICES

    if command == "list":
        for r in reports:
            print(f"{r.platform:8} {r.serial:28} {r.state.value:13} {r.title}", file=out)
        return EXIT_OK

    private = getattr(args, "identifiers", False)
    data = [r.to_dict(private) for r in reports]
    if getattr(args, "output", None):
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    if getattr(args, "json", False):
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    else:
        print("\n\n".join(format_report(r, private) for r in reports), file=out)
    return _exit_code(reports)


if __name__ == "__main__":
    sys.exit(main())
