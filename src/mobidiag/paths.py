"""Where mobidiag keeps its files: the XDG base directories, or the local application data of Windows."""

from __future__ import annotations

import os
from pathlib import Path

from .system import WINDOWS


def _base(variable: str, default: str) -> Path:
    value = os.environ.get(variable, "")
    # The specification says to ignore relative paths.
    return Path(value) if os.path.isabs(value) else Path.home() / default


def _windows(name: str) -> Path:
    local = os.environ.get("LOCALAPPDATA", "")
    return (Path(local) if local else Path.home() / "AppData" / "Local") / "mobidiag" / name


def cache_dir() -> Path:
    """Things that can be downloaded or computed again."""
    if WINDOWS and "XDG_CACHE_HOME" not in os.environ:
        return _windows("cache")
    return _base("XDG_CACHE_HOME", ".cache") / "mobidiag"


def data_dir() -> Path:
    """Things worth keeping: firmware files, tools, backups of the ringtone list."""
    if WINDOWS and "XDG_DATA_HOME" not in os.environ:
        return _windows("data")
    return _base("XDG_DATA_HOME", ".local/share") / "mobidiag"


def pictures_dir() -> Path:
    if WINDOWS:
        return _known_folder("{33E28130-4E1E-4676-835A-98395C3BC3BB}", "Pictures")
    return _user_dir("XDG_PICTURES_DIR", "Pictures")


def _known_folder(identifier: str, default: str) -> Path:
    """A folder of the user's, which OneDrive or the user may have moved."""
    import ctypes

    number = (ctypes.c_byte * 16)()
    found = ctypes.c_wchar_p()
    ole, shell = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32")
    ole.CLSIDFromString(identifier, ctypes.byref(number))
    try:
        if shell.SHGetKnownFolderPath(ctypes.byref(number), 0, None, ctypes.byref(found)) == 0 and found.value:
            return Path(found.value)
        return Path.home() / default
    finally:
        ole.CoTaskMemFree(found)


def _user_dir(key: str, default: str) -> Path:
    """A folder from ``user-dirs.dirs``, whose names depend on the desktop's language."""
    config = _base("XDG_CONFIG_HOME", ".config") / "user-dirs.dirs"
    try:
        lines = config.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        lines = []
    for line in lines:
        name, _, value = line.partition("=")
        if name.strip() == key:
            return Path(value.strip().strip('"').replace("$HOME", str(Path.home())))
    return Path.home() / default
