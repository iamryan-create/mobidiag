"""The consoles mobidiag knows, with their sizes and colours, and how to tell the models apart."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    family: str
    #: Width, height and depth in millimetres, as it usually stands or is held.
    size_mm: tuple[float, float, float]
    #: Name and colour of the finishes it was sold in, the most common first.
    colors: tuple[tuple[str, str], ...] = (("Black", "#1d1e21"),)
    #: Diagonal of the screen in inches.
    screen_in: float | None = None
    released: int = 0


FAMILIES = {
    "ps5": "PlayStation 5",
    "ps4": "PlayStation 4",
    "xbox": "Xbox",
    "switch": "Nintendo Switch",
    "switch2": "Nintendo Switch 2",
    "3ds": "Nintendo 3DS",
    "psp": "PSP",
    "deck": "Steam Deck",
    "handheld": "Handheld PC",
}

_BLACK, _WHITE = ("Black", "#1d1e21"), ("White", "#eceef0")
_GLACIER = ("Glacier White", "#e6e8ea")
_MIDNIGHT = ("Midnight Black", "#26282c")
# The two halves of a Switch: left and right.
_NEON = ("Neon Blue and Red", "#00b7d8/#ff4b3e")
_GREY = ("Grey", "#7d8288/#7d8288")

# Sizes from the makers' specifications. Consoles that fold are measured closed.
MODELS: dict[str, Model] = {
    model.id: model
    for model in (
        Model("ps5", "PlayStation 5", "ps5", (104, 390, 260), (_WHITE, _MIDNIGHT,
              ("Cosmic Red", "#8e1f2f"), ("Galactic Purple", "#5b3f86"), ("Starlight Blue", "#6f9ed1")), None, 2020),
        Model("ps5-digital", "PlayStation 5 Digital Edition", "ps5", (92, 390, 260), (_WHITE, _MIDNIGHT), None, 2020),
        Model("ps5-slim", "PlayStation 5 Slim", "ps5", (96, 358, 216), (_WHITE, ("Volcanic Red", "#8d2a2f"),
              ("Cobalt Blue", "#2d4c8f"), ("Sterling Silver", "#b9bcc1")), None, 2023),
        Model("ps5-slim-digital", "PlayStation 5 Slim Digital Edition", "ps5", (80, 358, 216), (_WHITE,), None, 2023),
        Model("ps5-pro", "PlayStation 5 Pro", "ps5", (89, 388, 216), (_WHITE,), None, 2024),
        Model("ps4", "PlayStation 4", "ps4", (275, 53, 305), (_BLACK, _GLACIER), None, 2013),
        Model("ps4-slim", "PlayStation 4 Slim", "ps4", (265, 39, 288), (_BLACK, _GLACIER,
              ("Gold", "#c2a469")), None, 2016),
        Model("ps4-pro", "PlayStation 4 Pro", "ps4", (295, 55, 327), (_BLACK, _GLACIER), None, 2016),
        Model("xbox-one", "Xbox One", "xbox", (333, 79, 274), (_BLACK, _WHITE), None, 2013),
        Model("xbox-one-s", "Xbox One S", "xbox", (295, 64, 230), (_WHITE, ("Storm Grey", "#5d6167")), None, 2016),
        Model("xbox-one-x", "Xbox One X", "xbox", (300, 60, 240), (_BLACK, _WHITE), None, 2017),
        Model("xbox-series-s", "Xbox Series S", "xbox", (275, 65, 151), (_WHITE, ("Carbon Black", "#26282b")),
              None, 2020),
        Model("xbox-series-x", "Xbox Series X", "xbox", (151, 301, 151), (_BLACK, ("Robot White", "#e9ebed")),
              None, 2020),
        Model("switch", "Nintendo Switch", "switch", (239, 102, 13.9), (_NEON,
              _GREY, ("Neon Green and Pink", "#3ce04b/#ff4694"),
              ("Neon Purple and Orange", "#a13fd0/#ffa02c")), 6.2, 2017),
        Model("switch-2019", "Nintendo Switch (2019)", "switch", (239, 102, 13.9), (_NEON, _GREY), 6.2, 2019),
        Model("switch-lite", "Nintendo Switch Lite", "switch", (208, 91.1, 13.9), (("Turquoise", "#19bfc4"),
              ("Yellow", "#f5c928"), ("Grey", "#6d7177"), ("Coral", "#ee8d8c"), ("Blue", "#4a55b8")), 5.5, 2019),
        Model("switch-oled", "Nintendo Switch – OLED Model", "switch", (242, 102, 13.9), (("White", "#eceef0/#eceef0"),
              _NEON, ("Mario Red", "#d9252b/#d9252b")), 7.0, 2021),
        Model("switch-2", "Nintendo Switch 2", "switch2", (272, 116, 13.9), (("Light Blue and Light Red",
              "#46b7e6/#ff6a55"),), 7.9, 2025),
        Model("3ds", "Nintendo 3DS", "3ds", (134, 74, 21), (("Aqua Blue", "#1f8d9e"), ("Cosmo Black", "#26282c"),
              ("Flame Red", "#c3262d"), ("Ice White", "#e8eaec")), 3.53, 2011),
        Model("3ds-xl", "Nintendo 3DS XL", "3ds", (156, 93, 22), (("Blue and Black", "#2a55a5"),
              ("Red and Black", "#b8262e"), ("Silver and Black", "#a7abb1")), 4.88, 2012),
        Model("2ds", "Nintendo 2DS", "3ds", (144, 127, 20.3), (("Black and Blue", "#2f7fd0"),
              ("White and Red", "#d5353a"), ("Crimson Red", "#a8222b")), 3.53, 2013),
        Model("new-3ds", "New Nintendo 3DS", "3ds", (142, 80.6, 21.6), (_WHITE, _BLACK), 3.88, 2014),
        Model("new-3ds-xl", "New Nintendo 3DS XL", "3ds", (160, 93.5, 21.5), (("Metallic Blue", "#2f5fa8"),
              ("Metallic Black", "#3b3d42"), ("Red", "#b1222a")), 4.88, 2014),
        Model("new-2ds-xl", "New Nintendo 2DS XL", "3ds", (160, 86.4, 20.8), (("Black and Turquoise", "#23b6b9"),
              ("White and Orange", "#f07a35")), 4.88, 2017),
        Model("psp-1000", "PSP-1000", "psp", (170, 74, 23), (_BLACK, _WHITE), 4.3, 2004),
        Model("psp-2000", "PSP-2000", "psp", (169, 71, 19), (_BLACK, _WHITE, ("Ice Silver", "#b8bcc2"),
              ("Deep Red", "#8f1d2c")), 4.3, 2007),
        Model("psp-3000", "PSP-3000", "psp", (169, 71, 19), (_BLACK, _WHITE, ("Mystic Silver", "#aeb3ba"),
              ("Vibrant Blue", "#1f5fb4"), ("Radiant Red", "#b3202a")), 4.3, 2008),
        Model("psp-go", "PSP Go", "psp", (128, 69, 16.5), (_BLACK, _WHITE), 3.8, 2009),
        Model("psp-street", "PSP Street (E1000)", "psp", (172, 73, 21.5), (("Charcoal Black", "#2a2b2e"),
              ("Ice White", "#e6e8ea")), 4.3, 2011),
        Model("deck-lcd", "Steam Deck LCD", "deck", (298, 117, 49), (("Black", "#24272c"),), 7.0, 2022),
        Model("deck-oled", "Steam Deck OLED", "deck", (298, 117, 49), (("Black", "#1f2125"),
              ("Limited Edition White", "#e9e9e6")), 7.4, 2023),
        Model("handheld", "Handheld PC", "handheld", (280, 112, 32), (_BLACK, _WHITE), 7.0),
    )
}  # fmt: skip


def in_family(family: str) -> list[Model]:
    return [model for model in MODELS.values() if model.family == family]


#: The first letters of a Switch serial number, from Nintendo's support pages. The third one is the
#: region.
_SWITCH_SERIALS = {"XA": "switch", "XK": "switch-2019", "XJ": "switch-lite", "XT": "switch-oled", "HA": "switch-2",
                   "HL": "switch-2"}  # fmt: skip


def switch_from_serial(serial: str) -> str:
    """The model of a Switch, or "" when the text is not one of its serial numbers."""
    match = re.fullmatch(r"([A-Z]{2})[A-Z]\d{8,14}", serial.strip().upper())
    return _SWITCH_SERIALS.get(match[1], "") if match else ""


@dataclass
class Console:
    """A console that was found, by whichever way."""

    #: Stable between scans, so that a choice of model can be remembered.
    key: str
    family: str
    #: How it was reached: "network", "usb", "card" or "ssh".
    link: str
    name: str = ""
    #: The exact model when the console says it, otherwise "".
    model: str = ""
    status: str = ""
    active: bool = True
    facts: dict[str, str] = field(default_factory=dict)
    #: Facts that point to one device or person.
    private: dict[str, str] = field(default_factory=dict)
    #: What can be copied from it, for the page that offers it.
    contents: object | None = None
    hint: str = ""
