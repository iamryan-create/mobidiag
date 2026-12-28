#!/usr/bin/env python3
"""Point the recipes for the AUR and winget to the files of a release.

Usage: update_recipes.py VERSION DIR

DIR has the published files. Only versions, addresses and checksums change in packaging/aur and packaging/winget.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

PACKAGING = Path(__file__).resolve().parent.parent / "packaging"


def updated(text: str, version: str, checksum: str) -> str:
    old = re.search(r"^(?:pkgver=|\tpkgver = |PackageVersion: )(\S+)$", text, re.MULTILINE)[1]
    text = text.replace(old, version)
    pattern = r"^(sha256sums=\('|\tsha256sums = |  InstallerSha256: )[0-9A-Fa-f]{64}"
    return re.sub(pattern, lambda match: match[1] + checksum, text, flags=re.MULTILINE)


def main() -> None:
    version, folder = sys.argv[1], Path(sys.argv[2])
    linux = hashlib.sha256((folder / f"mobidiag-{version}-x86_64.AppImage").read_bytes()).hexdigest()
    windows = hashlib.sha256((folder / f"mobidiag-{version}-windows-x64-setup.exe").read_bytes()).hexdigest()
    recipes = {PACKAGING / "aur" / name: linux for name in ("PKGBUILD", ".SRCINFO")}
    recipes |= dict.fromkeys((PACKAGING / "winget").glob("*.yaml"), windows.upper())
    for path, checksum in recipes.items():
        path.write_text(updated(path.read_text(encoding="utf-8"), version, checksum), encoding="utf-8")
        print(f"{path.relative_to(PACKAGING)}: {version}")


if __name__ == "__main__":
    main()
