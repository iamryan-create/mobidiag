"""The part of the Media Transfer Protocol needed to list files and copy them out.

The Nintendo Switch speaks it when "Copy to PC via USB Connection" is open on the console. When
the desktop has already opened the console, its files are read from there instead (see ``switch``).
"""

from __future__ import annotations

import struct
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any, Protocol

from ..tools import ToolError

COMMAND, DATA, RESPONSE = 1, 2, 3
GET_DEVICE_INFO, OPEN_SESSION, CLOSE_SESSION, GET_STORAGE_IDS, GET_STORAGE_INFO = range(0x1001, 0x1006)
GET_OBJECT_HANDLES, GET_OBJECT_INFO, GET_OBJECT = range(0x1007, 0x100A)
OK, SESSION_ALREADY_OPEN = 0x2001, 0x201E
FOLDER = 0x3001
ROOT = 0xFFFFFFFF
_HEADER = struct.Struct("<IHHI")
_CHUNK = 1 << 18


class Pipe(Protocol):
    """Two bulk endpoints. ``read`` returns at most ``size`` bytes and stops at a short packet."""

    packet: int

    def write(self, data: bytes) -> None: ...

    def read(self, size: int) -> bytes: ...


class MtpError(ToolError):
    pass


@dataclass
class DeviceInfo:
    manufacturer: str
    model: str
    version: str
    serial: str


@dataclass
class StorageInfo:
    capacity: int
    free: int
    name: str


@dataclass
class Object:
    handle: int
    name: str
    size: int
    folder: bool
    modified: float | None = None


class _Reader:
    def __init__(self, data: bytes) -> None:
        self.data, self.position = data, 0

    def number(self, kind: str) -> int:
        value = struct.unpack_from("<" + kind, self.data, self.position)[0]
        self.position += struct.calcsize("<" + kind)
        return value

    def skip(self, layout: str) -> None:
        self.position += struct.calcsize("<" + layout)

    def array(self, kind: str) -> list[int]:
        return [self.number(kind) for _ in range(self.number("I"))]

    def text(self) -> str:
        """The number of characters, zero included, then UTF-16."""
        size = self.number("B") * 2
        raw = self.data[self.position : self.position + size]
        self.position += size
        return raw.decode("utf-16-le", errors="replace").split("\0")[0]


def _date(text: str) -> float | None:
    try:
        return time.mktime(time.strptime(text[:15], "%Y%m%dT%H%M%S"))
    except (ValueError, OverflowError):
        return None


class Session:
    def __init__(self, pipe: Pipe) -> None:
        self.pipe = pipe
        self._transaction = 0
        self._request(OPEN_SESSION, 1, accept=(OK, SESSION_ALREADY_OPEN))

    def close(self) -> None:
        try:
            self._request(CLOSE_SESSION)
        except (MtpError, OSError):
            pass  # it is going away anyway

    def _request(
        self,
        code: int,
        *parameters: int,
        accept: tuple[int, ...] = (OK,),
        sink: Callable[[bytes], object] | None = None,
    ) -> bytes:
        """Send a command and return its data, or hand the data to ``sink`` as it comes."""
        # The session is opened outside of any transaction.
        number = self._transaction
        self._transaction += 1
        body = struct.pack(f"<{len(parameters)}I", *parameters)
        self.pipe.write(_HEADER.pack(_HEADER.size + len(body), COMMAND, code, number) + body)
        received = bytearray()
        kind, answer, block = self._container(sink or received.extend)
        if kind == DATA:
            kind, answer, block = self._container(received.extend)
        if kind != RESPONSE:
            raise MtpError("The console sent an answer that makes no sense.")
        if answer not in accept:
            raise MtpError(f"The console refused the request (0x{answer:04X}).")
        return bytes(received)

    def _container(self, sink: Callable[[bytes], object]) -> tuple[int, int, bytes]:
        first = b""
        for _ in range(3):  # an empty packet may close the block before
            first = self.pipe.read(self.pipe.packet)
            if first:
                break
        if len(first) < _HEADER.size:
            raise MtpError("The console stopped answering.")
        length, kind, code, _ = _HEADER.unpack_from(first)
        if kind != DATA:
            return kind, code, first
        sink(first[_HEADER.size :])
        # Some devices send the header in a packet of its own, so the length decides, not the packet.
        left = length - len(first)
        while left > 0:
            # Whole packets only: the device sends no less, and more would swallow the answer.
            size = min(_CHUNK, -(-left // self.pipe.packet) * self.pipe.packet)
            chunk = self.pipe.read(size)
            if not chunk:
                raise MtpError("The console stopped sending.")
            sink(chunk)
            left -= len(chunk)
        return kind, code, b""

    def device_info(self) -> DeviceInfo:
        reader = _Reader(self._request(GET_DEVICE_INFO))
        try:
            reader.skip("HIH")
            reader.text()
            reader.skip("H")
            for _ in range(5):  # what it supports
                reader.array("H")
            return DeviceInfo(reader.text(), reader.text(), reader.text(), reader.text())
        except struct.error as exc:
            raise MtpError("The console described itself in a way that makes no sense.") from exc

    def storages(self) -> list[tuple[int, StorageInfo]]:
        found = []
        for storage in _Reader(self._request(GET_STORAGE_IDS)).array("I"):
            if not storage & 0xFFFF:
                continue  # no card inserted
            reader = _Reader(self._request(GET_STORAGE_INFO, storage))
            reader.skip("HHH")
            capacity, free = reader.number("Q"), reader.number("Q")
            reader.skip("I")
            description, volume = reader.text(), reader.text()
            found.append((storage, StorageInfo(capacity, free, description or volume)))
        return found

    def children(self, storage: int, parent: int = ROOT) -> Iterator[Object]:
        for handle in _Reader(self._request(GET_OBJECT_HANDLES, storage, 0, parent)).array("I"):
            yield self.info(handle)

    def info(self, handle: int) -> Object:
        reader = _Reader(self._request(GET_OBJECT_INFO, handle))
        reader.skip("I")
        kind = reader.number("H")
        reader.skip("H")
        size = reader.number("I")
        reader.skip("HIIIIII")  # the thumbnail and the picture's size
        reader.skip("IHII")  # where it belongs
        name, created, modified = reader.text(), reader.text(), reader.text()
        return Object(handle, name, size, kind == FOLDER, _date(modified or created))

    def read(self, handle: int, sink: Callable[[bytes], object]) -> None:
        self._request(GET_OBJECT, handle, sink=sink)


class UsbPipe:
    """The console's MTP interface, through libusb."""

    def __init__(self, device: Any) -> None:
        import usb.core
        import usb.util

        self._usb = usb
        self.device = device
        try:
            interface = self._interface()
        except usb.core.USBError as exc:
            raise _explain(exc) from exc
        points = {}
        for point in interface:
            if usb.util.endpoint_type(point.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK:
                points[usb.util.endpoint_direction(point.bEndpointAddress)] = point
        try:
            self.input, self.output = points[usb.util.ENDPOINT_IN], points[usb.util.ENDPOINT_OUT]
        except KeyError:
            raise MtpError("The console is connected, but its album is not open for copying.") from None
        self.packet = self.input.wMaxPacketSize
        self.number = interface.bInterfaceNumber
        try:
            usb.util.claim_interface(device, self.number)
        except usb.core.USBError as exc:
            raise _explain(exc) from exc

    def _interface(self) -> Any:
        interfaces = [i for configuration in self.device for i in configuration]
        # Class 6 is "still image", which MTP borrows; some devices say "vendor" instead.
        chosen = next((i for i in interfaces if i.bInterfaceClass == 6), None)
        chosen = chosen or next((i for i in interfaces if i.bInterfaceClass == 255 and i.bNumEndpoints >= 3), None)
        if chosen is None:
            raise MtpError("The console is connected, but its album is not open for copying.")
        return chosen

    def write(self, data: bytes) -> None:
        try:
            self.output.write(data, timeout=5000)
        except self._usb.core.USBError as exc:
            raise _explain(exc) from exc

    def read(self, size: int) -> bytes:
        try:
            return self.input.read(size, timeout=20000).tobytes()
        except self._usb.core.USBError as exc:
            raise _explain(exc) from exc

    def close(self) -> None:
        try:
            self._usb.util.release_interface(self.device, self.number)
        except self._usb.core.USBError:
            pass
        self._usb.util.dispose_resources(self.device)


def _explain(error: Any) -> MtpError:
    if error.errno == 16:
        return MtpError(
            "Another program is using the console. Close the file manager, or eject the console in it, and try again."
        )
    if error.errno == 13:
        return MtpError(
            "This user may not open the console. Install libmtp, which brings the permissions for it, and reconnect."
        )
    if error.errno == 19:
        return MtpError("The console was disconnected.")
    return MtpError(f"The console does not answer over USB: {error.strerror or error}.")
