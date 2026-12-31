"""What the two package builders share."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("MOBIDIAG_BUILD_CACHE") or ROOT / "build" / "cache")
#: Parts of the packages that mobidiag never uses.
UNUSED = (
    "PySide6/translations", "PySide6/Qt/translations", "PySide6/include", "PySide6/typesystems", "PySide6/glue",
    "PySide6/doc", "PySide6/scripts", "PySide6/metatypes", "PySide6/Qt/metatypes", "PySide6/examples",
    "bin", "Scripts", "share/man", "share/jupyter",
)  # fmt: skip
UNUSED_NAMES = (
    "assistant*", "designer*", "linguist*", "lupdate*", "lrelease*", "qmllint*", "qmlls*", "qmlformat*", "balsam*",
    "svgtoqml*", "qsb*", "rcc*", "uic*", "qmlcachegen*", "qmlimportscanner*", "qmltyperegistrar*", "lconvert*",
)  # fmt: skip


def run(*command: object, **options) -> None:
    print("+", *command, flush=True)
    subprocess.run([str(part) for part in command], check=True, **options)


def fetch(url: str, sha256: str, name: str = "", others: Sequence[str] = ()) -> Path:
    """Download a file once. ``others`` are more places that have the same one, should the first refuse."""
    target = CACHE / (name or url.rsplit("/", 1)[1])
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        places = [url, *others]
        for number, place in enumerate(places, 1):
            try:
                with urllib.request.urlopen(place, timeout=60) as answer, part.open("wb") as out:
                    shutil.copyfileobj(answer, out)
                break
            except OSError as exc:  # what urllib raises is one too
                print(f"{place}: {exc}", flush=True)
                if number == len(places):
                    raise
        part.replace(target)
    found = hashlib.sha256(target.read_bytes()).hexdigest()
    if found != sha256:
        target.unlink()
        sys.exit(f"{url}: sha256 is {found}, not {sha256}")
    return target


def version() -> str:
    text = (ROOT / "src/mobidiag/__init__.py").read_text(encoding="utf-8")
    return next(line.split('"')[1] for line in text.splitlines() if line.startswith("__version__"))


def wheel(folder: Path) -> Path:
    shutil.rmtree(folder, ignore_errors=True)
    run("uv", "build", "-q", "--wheel", "-o", folder, ROOT)
    return next(folder.glob("*.whl"))


def prune(packages: Path) -> None:
    """Take out what is never used. Licences stay: they are in the .dist-info folders."""
    for name in UNUSED:
        shutil.rmtree(packages / name, ignore_errors=True)
    for pattern in UNUSED_NAMES:
        for path in (packages / "PySide6").glob(pattern):
            if path.is_file():
                path.unlink()
    for cache in list(packages.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)
