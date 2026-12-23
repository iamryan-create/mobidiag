"""Entry point of the graphical app; the interface itself is in ``mobidiag.ui``."""

import platform
import re
import shutil
import subprocess
import sys

from . import system


def explain(error: ImportError) -> str:
    """What to do when Qt does not load."""
    text = str(error)
    library, version = platform.libc_ver()
    if "GLIBC_" in text or (library == "glibc" and tuple(map(int, version.split(".")[:2])) < (2, 34)):
        return "This system is too old for the window: it needs glibc 2.34 or later, from 2021."
    missing = re.match(r"(lib[^:]+\.so[.0-9]*): cannot open", text)
    if missing is None:
        return f"The window cannot be opened: {text}"
    advice = f": {system.install_command('OpenGL')}" if re.match(r"lib(GL|EGL)\b", missing[1]) else "."
    return f"The window needs {missing[1]}, which this system does not have{advice}"


def main() -> int:
    system.lend_libraries()
    try:
        from .ui.app import main as window
    except ImportError as exc:
        if system.WINDOWS:
            raise
        text = explain(exc)
        print(f"mobidiag: {text}", file=sys.stderr)
        # Whoever opened it with a click sees no terminal.
        if notify := shutil.which("notify-send"):
            subprocess.call([notify, "mobidiag", text], stderr=subprocess.DEVNULL)
        return 1
    return window()


__all__ = ["main"]

if __name__ == "__main__":
    sys.exit(main())
