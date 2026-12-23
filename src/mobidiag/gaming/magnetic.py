"""Which controllers have magnetic sticks.

The system does not tell how a stick measures its position. Most use potentiometers: a contact slides on a
track and wears, and a worn track is what makes a stick drift. Hall effect and TMR sensors read a
magnet instead, without touching it. These are the models whose maker says so (for the Razer and the
Nacon, the reviews), with their product IDs from the kernel's xpad driver and from SDL.
"""

from __future__ import annotations

HALL, TMR = "hall", "tmr"
#: One or the other: what the user says of a controller that is not in the list.
EITHER = "magnetic"
NAMES = {HALL: "Hall effect", TMR: "TMR", EITHER: "Magnetic"}

_8BITDO, _GAMESIR, _FLYDIGI, _RAZER, _NACON, _VALVE = 0x2DC8, 0x3537, 0x37D7, 0x1532, 0x3285, 0x28DE

MAGNETIC: dict[tuple[int, int], str] = {
    **{(_VALVE, product): TMR for product in (0x1302, 0x1303, 0x1304, 0x1305)},  # Steam Controller (2026)
    (_8BITDO, 0x310B): TMR,  # Ultimate 2 Wireless
    (_8BITDO, 0x6012): TMR,
    (_8BITDO, 0x6011): TMR,  # Ultimate 2 Bluetooth
    (_8BITDO, 0x6009): TMR,  # Pro 3
    (_8BITDO, 0x310A): HALL,  # Ultimate 2C Wireless
    (_8BITDO, 0x301B): HALL,
    (_8BITDO, 0x301C): HALL,
    (_8BITDO, 0x200F): HALL,  # Ultimate 3-mode for Xbox
    (_8BITDO, 0x201B): HALL,
    (_GAMESIR, 0x1010): HALL,  # G7 SE
    (_GAMESIR, 0x1004): HALL,  # T4 Kaleid
    (_GAMESIR, 0x1040): HALL,  # Nova Lite
    (_GAMESIR, 0x100F): HALL,  # Nova 2 Lite
    (_GAMESIR, 0x109C): TMR,  # G7 Pro
    (_GAMESIR, 0x1022): TMR,
    (_GAMESIR, 0x10B8): TMR,
    (_FLYDIGI, 0x2501): HALL,  # Apex 5
    (_RAZER, 0x0A57): HALL,  # Wolverine V3 Pro
    (_RAZER, 0x0A59): HALL,
    (_NACON, 0x0662): HALL,  # Revolution 5 Pro
}


def sensor(vendor: int, product: int) -> str:
    """HALL, TMR, or nothing when the sticks have contacts or nobody says."""
    return MAGNETIC.get((vendor, product), "")
