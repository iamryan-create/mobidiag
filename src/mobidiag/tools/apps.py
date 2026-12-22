"""List, install and uninstall apps."""

from __future__ import annotations

import json
import re
import secrets
import shlex
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import ToolError, android_device, run_ios

_IDENTIFIER = re.compile(r"[A-Za-z0-9._-]+")


@dataclass
class App:
    id: str
    name: str
    version: str = ""
    bytes: int | None = None
    system: bool = False


def parse_app_sizes(diskstats: str) -> dict[str, int]:
    """App plus data size by package, from the parallel lists in ``dumpsys diskstats``."""

    def read(label: str) -> list:
        match = re.search(rf"^{label}: (\[.*\])\s*$", diskstats, re.MULTILINE)
        try:
            return json.loads(match[1]) if match else []
        except ValueError:
            return []

    names, code, data = read("Package Names"), read("App Sizes"), read("App Data Sizes")
    if not names or len(names) != len(code):
        return {}
    if len(data) != len(names):
        data = [0] * len(names)
    return {name: int(a) + int(b) for name, a, b in zip(names, code, data)}


def parse_android_packages(user: str, system: str, sizes: dict[str, int]) -> list[App]:
    apps = []
    for output, is_system in ((user, False), (system, True)):
        for match in re.finditer(r"^package:(\S+?)(?: versionCode:(\d+))?\s*$", output, re.MULTILINE):
            package = match[1]
            apps.append(App(package, package, match[2] or "", sizes.get(package), is_system))
    return sorted(apps, key=lambda app: (app.system, -(app.bytes or 0), app.name.lower()))


def list_android(serial: str) -> list[App]:
    from adbutils.errors import AdbError

    device = android_device(serial)
    try:
        return parse_android_packages(
            device.shell("pm list packages -3 --show-versioncode", timeout=30),
            device.shell("pm list packages -s --show-versioncode", timeout=30),
            parse_app_sizes(device.shell("dumpsys diskstats", timeout=30)),
        )
    except AdbError as exc:
        raise ToolError(f"The phone stopped answering: {exc}") from exc


def parse_ios_apps(found: dict[str, dict]) -> list[App]:
    apps = []
    for bundle, info in found.items():
        size = (info.get("StaticDiskUsage") or 0) + (info.get("DynamicDiskUsage") or 0)
        apps.append(
            App(
                bundle,
                info.get("CFBundleDisplayName") or info.get("CFBundleName") or bundle,
                str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or ""),
                size or None,
                info.get("ApplicationType") != "User",
            )
        )
    return sorted(apps, key=lambda app: (app.system, -(app.bytes or 0), app.name.lower()))


def list_ios(udid: str) -> list[App]:
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    async def read(lockdown) -> list[App]:
        async with InstallationProxyService(lockdown) as proxy:
            return parse_ios_apps(await proxy.get_apps(calculate_sizes=True))

    return run_ios(udid, read)


def list_apps(platform: str, address: str) -> list[App]:
    return list_android(address) if platform == "android" else list_ios(address)


def uninstall(platform: str, address: str, identifier: str) -> None:
    if not _IDENTIFIER.fullmatch(identifier):
        raise ToolError("That is not a valid app identifier.")
    if platform == "android":
        output = android_device(address).shell(f"pm uninstall {shlex.quote(identifier)}", timeout=60)
        if "Success" not in output:
            raise ToolError(f"Android did not uninstall the app: {output.strip() or 'no reason given'}")
        return

    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    async def act(lockdown) -> None:
        async with InstallationProxyService(lockdown) as proxy:
            await proxy.uninstall(identifier)

    run_ios(address, act)


#: What the package manager's error codes mean, for the ones people meet.
_INSTALL_ERRORS = {
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": (
        "The app is already installed with a different signature. Android can only replace it if you "
        "uninstall it first, which deletes its data."
    ),
    "INSTALL_FAILED_VERSION_DOWNGRADE": "A newer version is installed. Uninstalling it first deletes its data.",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "There is not enough free space on the phone.",
    "INSTALL_FAILED_OLDER_SDK": "This app needs a newer version of Android.",
    "INSTALL_FAILED_NO_MATCHING_ABIS": "This app is built for another kind of processor.",
    "INSTALL_FAILED_USER_RESTRICTED": (
        "The phone refused. On Xiaomi phones, turn on “Install via USB” in Developer options."
    ),
    "INSTALL_FAILED_MISSING_SPLIT": "This is one part of a split app. Install the complete APK instead.",
}


def explain_install_error(output: str) -> str:
    for code, meaning in _INSTALL_ERRORS.items():
        if code in output:
            return meaning
    line = next((line for line in output.splitlines() if "Failure" in line or "Error" in line), output)
    return f"Android did not install the app: {line.strip() or 'no reason given'}"


def install(platform: str, address: str, path: Path, progress: Callable[[int, int], None] | None = None) -> None:
    """Install an APK or a signed IPA. An app already there is updated, never uninstalled.

    adbutils' own ``install`` is avoided on purpose: when an update does not fit, it uninstalls the
    app, and its data with it, without asking.
    """
    if platform == "android":
        if path.suffix.lower() != ".apk":
            raise ToolError("Choose an .apk file.")
        device = android_device(address)
        remote = f"/data/local/tmp/mobidiag-{secrets.token_hex(6)}.apk"
        try:
            device.sync.push(path, remote)
            output = device.shell(f"pm install -r {remote}", timeout=300)
        finally:
            device.shell(f"rm -f {remote}", timeout=15)
        if "Success" not in output:
            raise ToolError(explain_install_error(output))
        return

    if path.suffix.lower() != ".ipa":
        raise ToolError("Choose an .ipa file.")
    from pymobiledevice3.exceptions import AppInstallError
    from pymobiledevice3.services.installation_proxy import InstallationProxyService

    async def act(lockdown) -> None:
        async with InstallationProxyService(lockdown) as proxy:
            try:
                await proxy.install_from_local(
                    path, handler=lambda percent, *_: progress(int(percent or 0), 100) if progress else None
                )
            except AppInstallError as exc:
                text = str(exc)
                if "Verification" in text or "Signature" in text or "Provision" in text:
                    raise ToolError(
                        "iOS refused the app because it is not signed for this device. "
                        "Sign it with your own Apple Account first (AltStore, SideStore, Sideloadly)."
                    ) from exc
                raise ToolError(f"iOS did not install the app: {text}") from exc

    run_ios(address, act)
