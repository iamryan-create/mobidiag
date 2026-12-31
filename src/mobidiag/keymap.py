"""Where the keys of a keyboard are, what is printed on them, and which number each one sends.

A key is known by the number Linux gives to its place, whatever is printed on it. Windows counts almost
the same way, and Android passes Linux's numbers on.
"""

from __future__ import annotations

from dataclasses import dataclass

ESC, BACKSPACE, TAB, ENTER, LEFTCTRL, LEFTSHIFT, RIGHTSHIFT = 1, 14, 15, 28, 29, 42, 54
KPASTERISK, LEFTALT, SPACE, CAPSLOCK, NUMLOCK, SCROLLLOCK = 55, 56, 57, 58, 69, 70
BACKSLASH, KEY_102ND = 43, 86
KPENTER, RIGHTCTRL, KPSLASH, SYSRQ, RIGHTALT = 96, 97, 98, 99, 100
HOME, UP, PAGEUP, LEFT, RIGHT, END, DOWN, PAGEDOWN, INSERT, DELETE = range(102, 112)
PAUSE, LEFTMETA, RIGHTMETA, COMPOSE = 119, 125, 126, 127
F_KEYS = [*range(59, 69), 87, 88]
#: It never says that it was pressed: the keyboard keeps it for itself.
FN = 0

NUMBERS = [41, *range(2, 14)]
UPPER = list(range(16, 28))
MIDDLE = list(range(30, 41))
LOWER = list(range(44, 54))
#: The keys that write, in the order of the texts below.
TYPING = [*NUMBERS, *UPPER, *MIDDLE, BACKSLASH, KEY_102ND, *LOWER]


@dataclass(frozen=True)
class Language:
    name: str
    #: What each key of TYPING writes, alone and with Shift. A space where nothing is printed.
    plain: str
    shifted: str
    #: Enter is high, and there is a key more beside the left Shift.
    iso: bool = True


LANGUAGES = {
    "us": Language(
        "English (US)",
        "`1234567890-=" "qwertyuiop[]" "asdfghjkl;'" "\\" "\\" "zxcvbnm,./",
        '~!@#$%^&*()_+' "QWERTYUIOP{}" 'ASDFGHJKL:"' "|" "|" "ZXCVBNM<>?",
        iso=False,
    ),
    "uk": Language(
        "English (UK)",
        "`1234567890-=" "qwertyuiop[]" "asdfghjkl;'" "#" "\\" "zxcvbnm,./",
        '¬!"£$%^&*()_+' "QWERTYUIOP{}" "ASDFGHJKL:@" "~" "|" "ZXCVBNM<>?",
    ),
    "it": Language(
        "Italian",
        "\\1234567890'ì" "qwertyuiopè+" "asdfghjklòà" "ù" "<" "zxcvbnm,.-",
        '|!"£$%&/()=?^' "QWERTYUIOPé*" "ASDFGHJKLç°" "§" ">" "ZXCVBNM;:_",
    ),
    "de": Language(
        "German",
        "^1234567890ß´" "qwertzuiopü+" "asdfghjklöä" "#" "<" "yxcvbnm,.-",
        '°!"§$%&/()=?`' "QWERTZUIOPÜ*" "ASDFGHJKLÖÄ" "'" ">" "YXCVBNM;:_",
    ),
    "fr": Language(
        "French",
        "²&é\"'(-è_çà)=" "azertyuiop^$" "qsdfghjklmù" "*" "<" "wxcvbn,;:!",
        " 1234567890°+" "AZERTYUIOP¨£" "QSDFGHJKLM%" "µ" ">" "WXCVBN?./§",
    ),
    "es": Language(
        "Spanish",
        "º1234567890'¡" "qwertyuiop`+" "asdfghjklñ´" "ç" "<" "zxcvbnm,.-",
        'ª!"·$%&/()=?¿' "QWERTYUIOP^*" "ASDFGHJKLÑ¨" "Ç" ">" "ZXCVBNM;:_",
    ),
}  # fmt: skip

FULL, TENKEYLESS, COMPACT = "full", "tenkeyless", "compact"
SIZES = {FULL: "Full size", TENKEYLESS: "No number pad", COMPACT: "Compact"}

_SHORT = {
    ESC: "Esc", BACKSPACE: "Back", TAB: "Tab", ENTER: "Enter", LEFTCTRL: "Ctrl", RIGHTCTRL: "Ctrl",
    LEFTSHIFT: "Shift", RIGHTSHIFT: "Shift", LEFTALT: "Alt", CAPSLOCK: "Caps", LEFTMETA: "Win", RIGHTMETA: "Win",
    COMPOSE: "Menu", SYSRQ: "PrtSc", SCROLLLOCK: "ScrLk", PAUSE: "Pause", INSERT: "Ins", HOME: "Home",
    PAGEUP: "PgUp", DELETE: "Del", END: "End", PAGEDOWN: "PgDn", NUMLOCK: "Num", KPSLASH: "/", KPASTERISK: "*",
    74: "-", 78: "+", 83: ".", KPENTER: "Enter", UP: "↑", LEFT: "←", DOWN: "↓", RIGHT: "→", SPACE: "", FN: "Fn",
    71: "7", 72: "8", 73: "9", 75: "4", 76: "5", 77: "6", 79: "1", 80: "2", 81: "3", 82: "0",
}  # fmt: skip
_LONG = {
    BACKSPACE: "Backspace", LEFTCTRL: "Left Ctrl", RIGHTCTRL: "Right Ctrl", LEFTSHIFT: "Left Shift",
    RIGHTSHIFT: "Right Shift", LEFTALT: "Left Alt", RIGHTALT: "Right Alt", CAPSLOCK: "Caps Lock",
    LEFTMETA: "Left Windows key", RIGHTMETA: "Right Windows key", SYSRQ: "Print Screen", SCROLLLOCK: "Scroll Lock",
    INSERT: "Insert", PAGEUP: "Page Up", DELETE: "Delete", PAGEDOWN: "Page Down", NUMLOCK: "Num Lock",
    KPENTER: "Keypad Enter", UP: "Up", LEFT: "Left", DOWN: "Down", RIGHT: "Right", SPACE: "Space",
    # Not drawn, because every keyboard has others.
    89: "Ro", 90: "Katakana", 91: "Hiragana", 92: "Henkan", 93: "Katakana Hiragana", 94: "Muhenkan", 112: "Macro",
    113: "Mute", 114: "Volume down", 115: "Volume up", 116: "Power", 117: "Keypad =", 121: "Keypad ,", 122: "Hangul",
    123: "Hanja", 124: "Yen", 140: "Calculator", 142: "Sleep", 143: "Wake", 148: "Program 1", 149: "Program 2",
    150: "Browser", 152: "Lock screen", 155: "Mail", 156: "Bookmarks", 157: "Computer", 158: "Back", 159: "Forward",
    161: "Eject", 163: "Next track", 164: "Play or pause", 165: "Previous track", 166: "Stop", 171: "Media player",
    172: "Home page", 173: "Reload", 217: "Search", 224: "Darker display", 225: "Brighter display",
    227: "Switch display", 228: "Key lights", 229: "Darker keys", 230: "Brighter keys", 248: "Microphone mute",
}  # fmt: skip
_KEYPAD = {71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, KPSLASH, KPASTERISK}

#: The desktop often takes these before any program sees them.
RESERVED = {LEFTMETA, RIGHTMETA, SYSRQ}


@dataclass(frozen=True)
class Key:
    """A key on the drawing. Places and sizes are in widths of a letter key."""

    code: int
    x: float
    y: float
    width: float = 1.0
    height: float = 1.0
    text: str = ""
    #: What Shift writes, when that is printed too.
    above: str = ""
    #: The high Enter is this much wider at the top, to the left.
    notch: float = 0.0


def language_of(locale: str) -> str:
    """The language for a locale such as ``it_IT``."""
    if locale.replace("-", "_") in ("en_GB", "en_IE"):
        return "uk"
    language = locale[:2].lower()
    return language if language in LANGUAGES else "us"


def _printed(code: int, language: Language) -> tuple[str, str]:
    if code in F_KEYS:
        return f"F{F_KEYS.index(code) + 1}", ""
    if code == RIGHTALT:
        return ("AltGr" if language.iso else "Alt"), ""
    if code in TYPING:
        place = TYPING.index(code)
        plain, shifted = language.plain[place], language.shifted[place]
        return (shifted, "") if plain.isalpha() and plain.upper() == shifted else (plain, shifted.strip())
    return _SHORT.get(code, ""), ""


def name(code: int, language: str = "us") -> str:
    """What to call a key in a sentence."""
    if code in _KEYPAD:
        return f"Keypad {_SHORT[code]}"
    if code in _LONG:
        return _LONG[code]
    if 183 <= code <= 194:
        return f"F{code - 170}"
    return _printed(code, LANGUAGES[language])[0] or f"Key {code}"


def plan(language: str = "us", size: str = FULL) -> list[Key]:
    """The keys of a keyboard, from the top left corner."""
    said = LANGUAGES[language]
    keys: list[Key] = []

    def put(code: int, x: float, y: float, width: float = 1.0, height: float = 1.0, notch: float = 0.0) -> float:
        text, above = _printed(code, said)
        keys.append(Key(code, round(x, 3), y, round(width, 3), height, text, above, notch))
        return x + width

    def row(codes: list[int], x: float, y: float) -> float:
        for code in codes:
            x = put(code, x, y)
        return x

    if size == COMPACT:
        wide, x = 15 / 14, 0.0
        for code in (ESC, *F_KEYS, DELETE):
            x = put(code, x, 0, wide)
        top = 1.1
    else:
        put(ESC, 0, 0)
        for group, start in enumerate((2, 6.5, 11)):
            row(F_KEYS[group * 4 : group * 4 + 4], start, 0)
        top = 1.35

    put(BACKSPACE, row(NUMBERS, 0, top), top, 2)
    x = row(UPPER, put(TAB, 0, top + 1, 1.5), top + 1)
    if said.iso:
        put(ENTER, x + 0.25, top + 1, 1.25, 2, notch=0.25)
        put(BACKSLASH, row(MIDDLE, put(CAPSLOCK, 0, top + 2, 1.75), top + 2), top + 2)
        x = put(KEY_102ND, put(LEFTSHIFT, 0, top + 3, 1.25), top + 3)
    else:
        put(BACKSLASH, x, top + 1, 1.5)
        put(ENTER, row(MIDDLE, put(CAPSLOCK, 0, top + 2, 1.75), top + 2), top + 2, 2.25)
        x = put(LEFTSHIFT, 0, top + 3, 2.25)
    put(RIGHTSHIFT, row(LOWER, x, top + 3), top + 3, 2.75)

    bottom = top + 4
    if size == COMPACT:
        x = 0.0
        widths = {LEFTCTRL: 1.25, FN: 1, LEFTMETA: 1, LEFTALT: 1.25, SPACE: 5.25, RIGHTALT: 1.25, RIGHTCTRL: 1}
        for code, width in widths.items():
            x = put(code, x, bottom, width)
        put(LEFT, 12, bottom + 0.5, 1, 0.5)
        put(UP, 13, bottom, 1, 0.5)
        put(DOWN, 13, bottom + 0.5, 1, 0.5)
        put(RIGHT, 14, bottom + 0.5, 1, 0.5)
        return keys

    x = 0.0
    for code in (LEFTCTRL, LEFTMETA, LEFTALT, SPACE, RIGHTALT, RIGHTMETA, COMPOSE, RIGHTCTRL):
        x = put(code, x, bottom, 6.25 if code == SPACE else 1.25)
    side = 15.35
    row([SYSRQ, SCROLLLOCK, PAUSE], side, 0)
    row([INSERT, HOME, PAGEUP], side, top)
    row([DELETE, END, PAGEDOWN], side, top + 1)
    put(UP, side + 1, top + 3)
    row([LEFT, DOWN, RIGHT], side, bottom)
    if size == FULL:
        side = 18.7
        row([NUMLOCK, KPSLASH, KPASTERISK, 74], side, top)
        put(78, row([71, 72, 73], side, top + 1), top + 1, 1, 2)
        row([75, 76, 77], side, top + 2)
        put(KPENTER, row([79, 80, 81], side, top + 3), top + 3, 1, 2)
        put(83, put(82, side, bottom, 2), bottom)
    return keys


def extent(keys: list[Key]) -> tuple[float, float]:
    """Width and height of the whole drawing."""
    return max(key.x + key.width for key in keys), max(key.y + key.height for key in keys)


# --- the numbers of Windows ---

#: The scan codes that follow 0xE0 on Windows. The others up to 0x58 are Linux's own numbers.
_EXTENDED = {
    0x10: 165, 0x19: 163, 0x1C: KPENTER, 0x1D: RIGHTCTRL, 0x20: 113, 0x21: 140, 0x22: 164, 0x24: 166, 0x2E: 114,
    0x30: 115, 0x32: 172, 0x35: KPSLASH, 0x37: SYSRQ, 0x38: RIGHTALT, 0x45: NUMLOCK, 0x46: PAUSE, 0x47: HOME, 0x48: UP,
    0x49: PAGEUP, 0x4B: LEFT, 0x4D: RIGHT, 0x4F: END, 0x50: DOWN, 0x51: PAGEDOWN, 0x52: INSERT, 0x53: DELETE,
    0x5B: LEFTMETA, 0x5C: RIGHTMETA, 0x5D: COMPOSE, 0x5E: 116, 0x5F: 142, 0x63: 143, 0x65: 217, 0x66: 156, 0x67: 173,
    0x68: 128, 0x69: 159, 0x6A: 158, 0x6B: 157, 0x6C: 155, 0x6D: 171,
}  # fmt: skip
_PLAIN = {
    0x45: PAUSE, 0x54: SYSRQ, 0x59: 117, 0x70: 93, 0x73: 89, 0x76: 194, 0x79: 92, 0x7B: 94, 0x7D: 124, 0x7E: 121,
    **{0x64 + number: 183 + number for number in range(11)},
}  # fmt: skip


def from_windows(scan_code: int) -> int:
    """Linux's number for what Qt calls the native scan code on Windows. 0 when there is none."""
    low = scan_code & 0xFF
    # Qt has marked the keys that follow 0xE0 in two ways over the years.
    if scan_code & 0xE000 == 0xE000 or scan_code & 0x100:
        return _EXTENDED.get(low, 0)
    return _PLAIN.get(low) or (low if low <= 0x58 else 0)


def from_linux(scan_code: int) -> int:
    """The same on X11 and Wayland, which count from 8."""
    return scan_code - 8 if scan_code > 8 else 0
