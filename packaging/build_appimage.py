#!/usr/bin/env python3
"""Build one file that runs on every Linux distribution with glibc 2.34 or later (2021), on x86-64.

It holds its own Python, the packages, and the libraries that Qt needs and some distributions do not
install. OpenGL, fonts and the like must come from the system: they belong to its drivers.

Needs uv and mksquashfs (squashfs-tools), on Linux:

    python3 packaging/build_appimage.py
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, fetch, prune, run, version, wheel  # noqa: E402

sys.path.insert(0, str(ROOT / "src"))
from mobidiag.system import KEYBOARD, SPARE  # noqa: E402

WANTED = {*SPARE, *KEYBOARD}

PYTHON = "3.13"
RUNTIME_URL = "https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
RUNTIME_SHA256 = "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"
#: Used only where the system lacks them: see mobidiag.system.lend_libraries. From Ubuntu 22.04, so that
#: they ask for no newer glibc than the packages do.
UBUNTU = "http://archive.ubuntu.com/ubuntu/pool/"
MIRRORS = ("http://azure.archive.ubuntu.com/ubuntu/pool/", "http://security.ubuntu.com/ubuntu/pool/")
LIBRARIES = {
    "main/g/glib2.0/libglib2.0-0_2.72.1-1_amd64.deb":
        "e15c608b6a6547898ea83051f30226e7ceacb806da9c75f7d890511fa6e5e762",
    "main/x/xcb-util-wm/libxcb-icccm4_0.4.1-1.1build2_amd64.deb":
        "4dfe14a0ce681b823b740dabb3de84b3ce0958c9a404af61823b11f64047b0ef",
    "main/x/xcb-util-image/libxcb-image0_0.4.0-2_amd64.deb":
        "b52babc3b4f2aa5241cac3a7888ce3b37d25a7f18867cae180e8cd11ec945cb9",
    "main/x/xcb-util-keysyms/libxcb-keysyms1_0.4.0-1build3_amd64.deb":
        "1d62f96a793cc1aa0df860de3f7d83edea2fa461d97e2b3d4d7f7e7a10e55f42",
    "main/x/xcb-util-renderutil/libxcb-render-util0_0.3.9-1build3_amd64.deb":
        "f87659a2369430ed2acb1cdae54a06fa9d60727a6545594e213173ddb4377727",
    "main/libx/libxcb/libxcb-shape0_1.14-3ubuntu3_amd64.deb":
        "71666977d7aa11877d7af663231cabf4bde60b033947b83358522c6f43873b3d",
    "main/x/xcb-util/libxcb-util1_0.4.0-1build2_amd64.deb":
        "237d51a378b93c1669ff193084ebeb6422fe1e2ea96c2e9a0099eac40992a345",
    "main/libx/libxcb/libxcb-xkb1_1.14-3ubuntu3_amd64.deb":
        "4cf69af3ff6a60b63f9f6ea6e7d27471114c6bcbcf3f981f7b88f361029e5eb8",
    "main/libx/libxkbcommon/libxkbcommon0_1.4.0-1_amd64.deb":
        "a0470edb237d52b71ad41f755c043164abed01423585ed5ea19525b3baaf84f7",
    "main/libx/libxkbcommon/libxkbcommon-x11-0_1.4.0-1_amd64.deb":
        "e29c40fab6e0f055218aee4c7e60cd61ea82283229d7ac7ac02e226e92a5b0d5",
    "universe/x/xcb-util-cursor/libxcb-cursor0_0.1.1-4ubuntu1_amd64.deb":
        "c9b5d1ad4af57397b1bd77e0a92750e34419def134c0282a0836ae9efc07cf64",
}  # fmt: skip

HERE = Path(__file__).parent / "linux"
WORK = ROOT / "build" / "appimage"
APP = WORK / "mobidiag.AppDir"
DIST = ROOT / "dist"


def unpack_library(package: Path, folder: Path, licences: Path) -> None:
    """The library and its licence out of a Debian package."""
    data = subprocess.run(["dpkg-deb", "--fsys-tarfile", package], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        members = archive.getmembers()
        files = {str(Path(member.name)): member for member in members if member.isfile()}
        for member in members:
            name = Path(member.name).name
            if name in WANTED:
                # Under the name that is asked for, whatever file it points to.
                source = files.get(str(Path(member.name).parent / member.linkname)) if member.issym() else member
                if member.issym() or not any(m.issym() and m.linkname == name for m in members):
                    (folder / name).write_bytes(archive.extractfile(source).read())
            elif name == "copyright" and member.isfile():
                (licences / f"{package.name.split('_')[0]}.txt").write_bytes(archive.extractfile(member).read())


def main() -> None:
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    DIST.mkdir(exist_ok=True)

    environment = {**os.environ, "UV_PYTHON_INSTALL_DIR": str(WORK / "python")}
    run("uv", "python", "install", "-q", "--no-bin", PYTHON, env=environment)
    installed = next(path for path in (WORK / "python").glob("cpython-3*") if not path.is_symlink())
    shutil.copytree(installed, APP / "usr", symlinks=True)
    library = APP / "usr" / "lib"
    for name in ("include", "share", "lib/pkgconfig", "lib/tcl[89]*", "lib/tk[89]*", "lib/itcl*"):
        for path in (APP / "usr").glob(name):
            shutil.rmtree(path)
    for name in ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages"):
        shutil.rmtree(library / f"python{PYTHON}" / name, ignore_errors=True)

    packages = library / f"python{PYTHON}" / "site-packages"
    run(
        "uv", "pip", "install", "-q", "--target", packages, "--python-platform", "x86_64-manylinux_2_34",
        "--python-version", PYTHON, "--only-binary", ":all:", "--no-compile-bytecode", wheel(WORK / "wheel"),
    )  # fmt: skip
    prune(packages)

    spare = library / "spare"
    spare.mkdir()
    licences = APP / "usr" / "licenses"
    licences.mkdir()
    for path, checksum in LIBRARIES.items():
        unpack_library(fetch(UBUNTU + path, checksum, others=[mirror + path for mirror in MIRRORS]), spare, licences)
    if missing := WANTED - {path.name for path in spare.iterdir()}:
        sys.exit(f"Not in the packages: {missing}")
    shutil.copy(ROOT / "LICENSE", licences / "mobidiag.txt")
    run(APP / "usr/bin/python3", "-I", "-m", "compileall", "-q", "-j0", "--invalidation-mode", "unchecked-hash",
        "-s", APP, library / f"python{PYTHON}")  # fmt: skip

    shutil.copy(HERE / "AppRun", APP)
    shutil.copy(HERE / "mobidiag.desktop", APP)
    shutil.copy(ROOT / "src/mobidiag/ui/mobidiag.svg", APP)
    (APP / ".DirIcon").symlink_to("mobidiag.svg")

    image = WORK / "image.squashfs"
    run("mksquashfs", APP, image, "-quiet", "-no-progress", "-root-owned", "-noappend", "-comp", "zstd",
        "-Xcompression-level", "19", "-b", "256K")  # fmt: skip
    target = DIST / f"mobidiag-{version()}-x86_64.AppImage"
    target.write_bytes(fetch(RUNTIME_URL, RUNTIME_SHA256).read_bytes() + image.read_bytes())
    target.chmod(0o755)
    print(f"{target}  {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
