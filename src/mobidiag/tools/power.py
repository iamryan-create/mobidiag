"""Restart, shut down, recovery and bootloader modes."""

from __future__ import annotations

from . import ToolError, android_device, run_ios

RESTART, SHUTDOWN, RECOVERY, BOOTLOADER = "restart", "shutdown", "recovery", "bootloader"

_ANDROID_COMMANDS = {
    RESTART: "reboot",
    SHUTDOWN: "reboot -p",
    RECOVERY: "reboot recovery",
    BOOTLOADER: "reboot bootloader",
}


def power(platform: str, address: str, action: str) -> None:
    if platform == "android":
        from adbutils.errors import AdbError

        try:
            output = android_device(address).shell(_ANDROID_COMMANDS[action], timeout=15)
        except (AdbError, ConnectionError, TimeoutError):
            return  # the phone went down before it answered
        if "ermission" in output or "not allowed" in output:
            raise ToolError(output.strip().splitlines()[0])
        return

    from pymobiledevice3.services.diagnostics import DiagnosticsService

    if action == BOOTLOADER:
        raise ToolError("iPhones have no bootloader mode to restart into.")

    async def act(lockdown) -> None:
        if action == RECOVERY:
            await lockdown.enter_recovery()
            return
        async with DiagnosticsService(lockdown) as diagnostics:
            await (diagnostics.restart() if action == RESTART else diagnostics.shutdown())

    run_ios(address, act)
