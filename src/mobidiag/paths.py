"""Where mobidiag keeps its files, following the XDG base directories."""

from __future__ import annotations

import os
from pathlib import Path


def _base(variable: str, default: str) -> Path:
    value = os.environ.get(variable, "")
    # The specification says to ignore relative paths.
    return Path(value) if value.startswith("/") else Path.home() / default


def cache_dir() -> Path:
    """Things that can be downloaded or computed again."""
    return _base("XDG_CACHE_HOME", ".cache") / "mobidiag"


def data_dir() -> Path:
    """Things worth keeping: firmware files, tools, backups of the ringtone list."""
    return _base("XDG_DATA_HOME", ".local/share") / "mobidiag"


def pictures_dir() -> Path:
    return _user_dir("XDG_PICTURES_DIR", "Pictures")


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
