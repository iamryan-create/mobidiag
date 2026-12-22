"""Actions on a connected device: apps, power, photos, logs, live readings.

Every function takes the platform ("android" or "ios") and the address from
``DeviceReport.address``, blocks until it is done and raises ``ToolError`` with a message for the
user. Callers run them on a worker thread.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any


class ToolError(RuntimeError):
    """The device refused or the connection failed; the message is for the user."""


def android_device(serial: str) -> Any:
    from adbutils import adb

    return adb.device(serial=serial)


def run_ios(udid: str, action: Callable[[Any], Awaitable[Any]]) -> Any:
    """Run ``action(lockdown)`` on its own event loop."""
    from pymobiledevice3.exceptions import PasswordRequiredError, PyMobileDevice3Exception
    from pymobiledevice3.lockdown import create_using_usbmux

    async def run() -> Any:
        async with await create_using_usbmux(serial=udid) as lockdown:
            return await action(lockdown)

    try:
        return asyncio.run(run())
    except PasswordRequiredError as exc:
        raise ToolError("Unlock the device with its passcode and try again.") from exc
    except (PyMobileDevice3Exception, OSError) as exc:
        detail = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        raise ToolError(f"The device did not accept the request: {detail}") from exc
