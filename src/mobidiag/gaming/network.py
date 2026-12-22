"""PlayStation and Xbox consoles on the local network.

Both answer a question that their makers' phone apps ask: "who is there?". The answer has a name
and a state, never temperatures, disk or battery. The question goes only to the local network.

PlayStation: the Device Discovery Protocol of Remote Play, as documented by Chiaki.
Xbox: the discovery packet of SmartGlass, as documented by the OpenXbox project.
"""

from __future__ import annotations

import re
import select
import socket
import struct
import threading
import time
from collections.abc import Iterable

from .models import Console

PS4_PORT, PS5_PORT, XBOX_PORT = 987, 9302, 5050
_PS_PROTOCOL = {PS4_PORT: "00020020", PS5_PORT: "00030010"}
#: Consoles answer to the port the question came from; firewalls often let this range through.
_LOCAL_PORTS = range(9303, 9320)
_XBOX_MULTICAST = "239.255.255.250"
XBOX_QUESTION = struct.pack(">HHHIHHH", 0xDD00, 10, 0, 0, 8, 0, 2)


def playstation_question(port: int) -> bytes:
    return f"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:{_PS_PROTOCOL[port]}\n\0".encode()


def parse_playstation(data: bytes, address: str) -> Console | None:
    lines = data.decode("utf-8", errors="replace").replace("\0", "").splitlines()
    first = re.match(r"HTTP/1\.\d (\d{3})", lines[0]) if lines else None
    if first is None:
        return None
    fields = {}
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon:
            fields[name.strip().lower()] = value.strip()
    kind = fields.get("host-type", "").upper()
    if kind not in ("PS4", "PS5"):
        kind = "PS5" if fields.get("device-discovery-protocol-version") == _PS_PROTOCOL[PS5_PORT] else "PS4"
    status = {"200": "On", "620": "Rest mode"}.get(first[1], "Unknown state")
    console = Console(
        f"{kind.lower()}:{fields.get('host-id') or address}",
        kind.lower(),
        "network",
        name=fields.get("host-name", ""),
        status=status,
        active=first[1] == "200",
    )
    if version := system_version(fields.get("system-version", "")):
        console.facts["System software"] = version
    if app := fields.get("running-app-name"):
        console.facts["Running now"] = app
    console.facts["Address"] = address
    if host := fields.get("host-id"):
        console.private["Network ID"] = host
    return console


def system_version(text: str) -> str:
    """Version 9.40 is sent as 09400007: two digits, two digits and the revision."""
    match = re.fullmatch(r"(\d{2})(\d{2})\d{4}", text)
    return f"{int(match[1])}.{match[2]}" if match and text.strip("0") else text.strip("0") and text


def parse_xbox(data: bytes, address: str) -> Console | None:
    try:
        kind, length, _version = struct.unpack_from(">HHH", data)
        if kind != 0xDD01 or len(data) < 6 + length:
            return None
        _flags, device = struct.unpack_from(">IH", data, 6)
        name, position = _sg_string(data, 12)
        identifier, position = _sg_string(data, position)
    except (struct.error, IndexError):
        return None
    if device not in (1, 2):  # 1: Xbox One and later, 2: Xbox 360; the rest are phones and PCs
        return None
    console = Console(f"xbox:{identifier or address}", "xbox", "network", name=name, status="On")
    console.facts["Address"] = address
    if identifier:
        console.private["Device ID"] = identifier
    return console


def _sg_string(data: bytes, position: int) -> tuple[str, int]:
    """A length, the text and a zero."""
    size = struct.unpack_from(">H", data, position)[0]
    end = position + 2 + size
    if end >= len(data):
        raise IndexError
    return data[position + 2 : end].decode("utf-8", errors="replace"), end + 1


def broadcast_addresses() -> list[str]:
    """Where a question reaches everyone: the general address and the one of each network."""
    found = ["255.255.255.255"]
    try:
        import ifaddr
    except ImportError:
        return found
    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if ip.is_IPv4 and not ip.ip.startswith("127.") and 8 <= ip.network_prefix <= 30:
                number = struct.unpack(">I", socket.inet_aton(ip.ip))[0] | (1 << 32 - ip.network_prefix) - 1
                found.append(socket.inet_ntoa(struct.pack(">I", number)))
    return list(dict.fromkeys(found))


def _socket(ports: Iterable[int]) -> socket.socket:
    made = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    made.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    made.setblocking(False)
    for port in (*ports, 0):
        try:
            made.bind(("", port))
            return made
        except OSError:
            continue
    made.close()
    raise OSError("no free port")


def discover(
    stop: threading.Event | None = None, seconds: float = 2.4, targets: list[str] | None = None
) -> list[Console]:
    """Ask the local network and collect the answers. Being offline just finds nothing."""
    targets = targets or broadcast_addresses()
    questions = [
        (0, [(playstation_question(p), a, p) for p in (PS5_PORT, PS4_PORT) for a in targets]),
        (1, [(XBOX_QUESTION, address, XBOX_PORT) for address in (*targets, _XBOX_MULTICAST)]),
    ]
    found: dict[str, Console] = {}
    try:
        sockets = [_socket(_LOCAL_PORTS), _socket(())]
    except OSError:
        return []
    try:
        end, ask = time.monotonic() + seconds, 0.0
        while (now := time.monotonic()) < end and not (stop and stop.is_set()):
            if now >= ask:
                ask = now + 0.8  # datagrams get lost, and a resting console takes a moment
                for index, group in questions:
                    for data, address, port in group:
                        try:
                            sockets[index].sendto(data, (address, port))
                        except OSError:
                            continue  # no route, or the network does not allow it
            ready, _, _ = select.select(sockets, [], [], min(0.2, max(0, end - now)))
            for source in ready:
                try:
                    data, (address, _) = source.recvfrom(4096)
                except OSError:
                    continue
                parse = parse_playstation if source is sockets[0] else parse_xbox
                if console := parse(data, address):
                    found[console.key] = console
    finally:
        for source in sockets:
            source.close()
    return sorted(found.values(), key=lambda c: (c.family, c.name, c.key))
