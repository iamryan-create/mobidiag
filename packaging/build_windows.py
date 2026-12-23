#!/usr/bin/env python3
"""Build mobidiag for Windows, on Linux or on Windows: a folder with its own Python, a ZIP and an installer.

Needs uv, a MinGW-w64 compiler (x86_64-w64-mingw32-gcc, or gcc on Windows) and NSIS (makensis). On
Debian and Ubuntu: sudo apt install gcc-mingw-w64-x86-64 nsis

    uv run --with pillow --with PySide6-Essentials packaging/build_windows.py
"""

from __future__ import annotations

import os
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, fetch, prune, run, version, wheel  # noqa: E402

PYTHON = "3.13.17"
#: The Python that the Python project itself packages, signed by it.
PYTHON_URL = f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/python.{PYTHON}.nupkg"
PYTHON_SHA256 = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"
SDL = "3.4.22"
SDL_URL = f"https://github.com/libsdl-org/SDL/releases/download/release-{SDL}/SDL3-{SDL}-win32-x64.zip"
SDL_SHA256 = "274a51d063f1e66dc4a529af80e52e5f9de382be3f045b84f0560d76b277f417"

UNUSED = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages")

HERE = Path(__file__).parent / "windows"
WORK = ROOT / "build" / "windows"
FOLDER = WORK / "mobidiag"
DIST = ROOT / "dist"


def icon(target: Path) -> None:
    """The application's drawing as a Windows icon, one picture for each size."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication([])
    drawing = QSvgRenderer(str(ROOT / "src/mobidiag/ui/mobidiag.svg"))
    pictures = []
    for side in (256, 128, 64, 48, 32, 24, 16):
        image = QImage(side, side, QImage.Format.Format_RGBA8888)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        drawing.render(painter)
        painter.end()
        pictures.append(Image.frombytes("RGBA", (side, side), bytes(image.constBits())))
    del app
    sizes = [picture.size for picture in pictures]
    pictures[0].save(target, format="ICO", sizes=sizes, append_images=pictures[1:])


def launchers() -> None:
    gcc = shutil.which("x86_64-w64-mingw32-gcc") or shutil.which("gcc")
    windres = shutil.which("x86_64-w64-mingw32-windres") or shutil.which("windres")
    if not gcc or not windres:
        sys.exit("A MinGW-w64 compiler is missing.")
    number = version().split(".dev")[0]
    resource = WORK / "mobidiag.rc"
    resource.write_text(
        '1 ICON "mobidiag.ico"\n'
        f"1 VERSIONINFO FILEVERSION {number.replace('.', ',')},0 PRODUCTVERSION {number.replace('.', ',')},0\n"
        'BEGIN BLOCK "StringFileInfo" BEGIN BLOCK "040904B0" BEGIN\n'
        f'VALUE "ProductName", "mobidiag"\nVALUE "FileDescription", "mobidiag"\nVALUE "FileVersion", "{number}"\n'
        'VALUE "LegalCopyright", "TheOneThatExists, GPL-3.0-or-later"\nEND END\n'
        'BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x409, 1200 END END\n'
    )
    shutil.copy(FOLDER / "mobidiag.ico", WORK)
    run(windres, "-O", "coff", "-i", resource.name, "-o", "mobidiag.res", cwd=WORK)
    common = [gcc, "-municode", "-Os", "-s", "-Wall", "-static", HERE / "launcher.c", WORK / "mobidiag.res"]
    run(*common, "-mwindows", '-DMODULE=L"mobidiag.gui"', '-DPYTHON=L"pythonw.exe"', "-o", FOLDER / "mobidiag.exe")
    run(*common, "-DWAIT", '-DMODULE=L"mobidiag"', '-DPYTHON=L"python.exe"', "-o", FOLDER / "mobidiag-cli.exe")
    run(*common, "-DANSWER", "-o", FOLDER / "python" / "mobidiag-answer.exe")


def main() -> None:
    shutil.rmtree(WORK, ignore_errors=True)
    python = FOLDER / "python"
    python.mkdir(parents=True)
    DIST.mkdir(exist_ok=True)

    with zipfile.ZipFile(fetch(PYTHON_URL, PYTHON_SHA256)) as archive:
        for entry in archive.infolist():
            parts = Path(entry.filename).parts
            if entry.is_dir() or parts[0] != "tools" or parts[1] in ("include", "libs"):
                continue
            if parts[1] == "Lib" and parts[2] in UNUSED:
                continue
            target = python.joinpath(*parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))
    with zipfile.ZipFile(fetch(SDL_URL, SDL_SHA256)) as archive:
        (python / "SDL3.dll").write_bytes(archive.read("SDL3.dll"))
        (python / "SDL3-LICENSE.txt").write_bytes(archive.read("LICENSE.txt"))

    packages = python / "Lib" / "site-packages"
    run(
        "uv", "pip", "install", "-q", "--target", packages, "--python-platform", "x86_64-pc-windows-msvc",
        "--python-version", PYTHON.rsplit(".", 1)[0], "--only-binary", ":all:", "--no-compile-bytecode",
        wheel(WORK / "wheel"),
    )  # fmt: skip
    prune(packages)
    shutil.copy(ROOT / "LICENSE", FOLDER / "LICENSE.txt")
    icon(FOLDER / "mobidiag.ico")
    launchers()

    name = f"mobidiag-{version()}-windows-x64"
    shutil.make_archive(str(DIST / name), "zip", WORK, "mobidiag")
    setup = DIST / f"{name}-setup.exe"
    slash = "/" if os.name == "nt" else "-"
    run(
        "makensis", f"{slash}V2", f"{slash}DVERSION={version().split('.dev')[0]}", f"{slash}DSOURCE={FOLDER}",
        f"{slash}DOUTPUT={setup}", HERE / "installer.nsi",
    )  # fmt: skip
    for path in (DIST / f"{name}.zip", setup):
        print(f"{path}  {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
