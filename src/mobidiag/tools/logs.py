"""Live system log and crash reports."""

from __future__ import annotations

import re
import threading
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import ToolError, android_device, run_ios


@dataclass
class CrashSummary:
    """What the crash reports kept on the device add up to."""

    total: int = 0
    #: (process or kind, how many), most frequent first.
    by_name: list[tuple[str, int]] = field(default_factory=list)
    #: iOS only: dates of kernel panics, newest first.
    panics: list[str] = field(default_factory=list)
    #: iOS only: first line of the newest panic, and the sensors it names as missing.
    panic_text: str = ""
    missing_sensors: list[str] = field(default_factory=list)


_IOS_REPORT = re.compile(r"/([^/]+?)-(\d{4}-\d{2}-\d{2})-\d{6}[^/]*\.ips(?:\.\w+)?$")


def parse_ios_reports(paths: list[str]) -> CrashSummary:
    names: Counter[str] = Counter()
    panics = []
    for path in paths:
        match = _IOS_REPORT.search(path)
        if not match:
            continue
        names[match[1]] += 1
        if match[1].startswith("panic-"):
            panics.append(match[2])
    return CrashSummary(sum(names.values()), names.most_common(), sorted(panics, reverse=True))


def read_panic(text: str) -> tuple[str, list[str]]:
    """The panic's first line and any sensors it says did not answer."""
    match = re.search(r'"panicString"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    if not match:
        return "", []
    message = match[1].replace("\\n", "\n").replace('\\"', '"').replace("\\/", "/")
    missing = re.search(r"[Mm]issing sensor\(s\):\s*([^\n]+)", message)
    sensors = re.findall(r"[\w-]+", missing[1]) if missing else []
    return message.strip().splitlines()[0][:300], sensors


_DROPBOX = re.compile(r"^(\d{4}-\d{2}-\d{2}) \d{2}:\d{2}:\d{2} (\S+) \(", re.MULTILINE)
_DROPBOX_KINDS = {
    "crash": "App crash",
    "anr": "App not responding",
    "wtf": "Internal error",
    "native_crash": "Native crash",
    "tombstone": "Native crash",
    "kernel_panic": "Kernel panic",
    "last_kmsg": "Kernel panic",
    "watchdog": "System watchdog",
    "lowmem": "Low memory",
    "restart": "System restart",
}


def parse_dropbox(output: str) -> CrashSummary:
    """Count the entries ``dumpsys dropbox`` lists that tell of a failure."""
    names: Counter[str] = Counter()
    for _, tag in _DROPBOX.findall(output):
        for ending, label in _DROPBOX_KINDS.items():
            if tag.lower().endswith(ending):
                names[label] += 1
                break
    return CrashSummary(sum(names.values()), names.most_common())


def crash_summary(platform: str, address: str) -> CrashSummary:
    if platform == "android":
        return parse_dropbox(android_device(address).shell("dumpsys dropbox", timeout=60))

    from pymobiledevice3.services.crash_reports import CrashReportsManager

    async def read(lockdown) -> CrashSummary:
        async with CrashReportsManager(lockdown) as manager:
            paths = await manager.ls("/", depth=-1)
            summary = parse_ios_reports(paths)
            newest = sorted((p for p in paths if "/panic-" in p and p.endswith(".ips")), key=lambda p: p[-30:])
            if newest:
                text = (await manager.afc.get_file_contents(newest[-1])).decode("utf-8", "replace")
                summary.panic_text, summary.missing_sensors = read_panic(text)
            return summary

    return run_ios(address, read)


def save_crash_reports(platform: str, address: str, folder: Path) -> int:
    """Copy the crash reports to ``folder`` (they stay on the device) and return how many there are."""
    folder.mkdir(parents=True, exist_ok=True)
    if platform == "android":
        text = android_device(address).shell("dumpsys dropbox --print", timeout=120)
        (folder / "dropbox.txt").write_text(text, encoding="utf-8")
        return parse_dropbox(text).total

    from pymobiledevice3.services.crash_reports import CrashReportsManager

    async def act(lockdown) -> int:
        async with CrashReportsManager(lockdown) as manager:
            await manager.pull(str(folder), progress_bar=False)
        return sum(1 for path in folder.rglob("*") if path.is_file())

    return run_ios(address, act)


def stream_android_lines(serial: str, command: str, emit: Callable[[str], None], stop: threading.Event) -> None:
    """Pass each line a running command prints to ``emit`` until ``stop`` is set."""
    from adbutils.errors import AdbError

    try:
        connection = android_device(serial).shell(command, stream=True)
    except AdbError as exc:
        raise ToolError(f"The phone refused the command: {exc}") from exc
    try:
        connection.conn.settimeout(0.3)
        pending = b""
        while not stop.is_set():
            try:
                chunk = connection.conn.recv(65536)
            except TimeoutError:
                continue
            except OSError:
                break
            if not chunk:
                break
            *lines, pending = (pending + chunk).split(b"\n")
            for line in lines:
                emit(line.decode("utf-8", "replace").rstrip("\r"))
    finally:
        connection.close()
    if not stop.is_set():
        raise ToolError("The phone closed the connection. Check the cable and start again.")


def stream_log(platform: str, address: str, emit: Callable[[str], None], stop: threading.Event) -> None:
    if platform == "android":
        stream_android_lines(address, "logcat -v time -T 200", emit, stop)
        return

    import asyncio

    from pymobiledevice3.services.syslog import SyslogService

    async def act(lockdown) -> None:
        async with SyslogService(lockdown) as service:
            stream = service.watch()
            waiting = asyncio.ensure_future(anext(stream))
            try:
                while not stop.is_set():
                    done, _ = await asyncio.wait({waiting}, timeout=0.3)
                    if done:
                        line = waiting.result()
                        emit(line if isinstance(line, str) else line.decode("utf-8", "replace"))
                        waiting = asyncio.ensure_future(anext(stream))
            finally:
                waiting.cancel()

    run_ios(address, act)
