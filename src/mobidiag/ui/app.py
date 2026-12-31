"""Starts the window."""

from __future__ import annotations

import argparse
import os
import signal
import sys
from pathlib import Path

import shiboken6
from PySide6.QtCore import QByteArray, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QIcon, QImage, QPainter, QPixmap
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

from .. import __version__, system
from .backend import Backend
from .consoles_art import ConsoleFigure
from .figure import PhoneFigure, RoundImage
from .keys_art import KeyboardFigure
from .pads_art import PadFigure
from .plots import StickPlot

HERE = Path(__file__).parent


class IconProvider(QQuickImageProvider):
    """``image://icons/<name>/<rrggbb>``: a line icon in any colour, sharp at any size."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, identifier: str, size: QSize, requested: QSize) -> QImage:  # noqa: N802
        name, _, color = identifier.partition("/")
        side = requested.width() if requested.width() > 0 else 24
        image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        path = HERE / "icons" / f"{name}.svg"
        if path.is_file():
            svg = path.read_text(encoding="utf-8").replace("currentColor", f"#{color or '000000'}")
            painter = QPainter(image)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, side, side))
            painter.end()
        else:
            print(f"mobidiag: no icon named {name!r}", file=sys.stderr)
        return image


def app_icon() -> QIcon:
    icon = QIcon()
    renderer = QSvgRenderer(str(HERE / "mobidiag.svg"))
    for side in (32, 64, 128, 256):
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def create(backend: Backend) -> QQmlApplicationEngine:
    """Load the window. The caller keeps the returned engine alive."""
    for font in sorted((HERE / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(font))
    for figure in (PhoneFigure, RoundImage, PadFigure, ConsoleFigure, StickPlot, KeyboardFigure):
        qmlRegisterType(figure, "Mobidiag", 1, 0, figure.__name__)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icons", IconProvider())
    engine.rootContext().setContextProperty("app", backend)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    if not engine.rootObjects():
        raise RuntimeError("the window could not be created")
    return engine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="mobidiag-gui", description="Check, manage and repair phones, game controllers and consoles."
    )
    parser.add_argument("--demo", action="store_true", help="show invented devices, to try the interface")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    options, rest = parser.parse_known_args(sys.argv[1:] if argv is None else argv)

    system.find_libraries()
    if system.WINDOWS:
        import ctypes

        # The taskbar then shows this icon, not the one of Python.
        ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID("mobidiag")
    # Let Ctrl+C in the terminal close the window.
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QGuiApplication([sys.argv[0], *rest])
    app.setApplicationName("mobidiag")
    app.setApplicationDisplayName("mobidiag")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("mobidiag")
    app.setFont(QFont("Instrument Sans"))
    app.setWindowIcon(app_icon())

    services = None
    if options.demo:
        from .demo import DemoServices

        services = DemoServices()
    backend = Backend(services)
    engine = create(backend)
    backend.start()
    code = app.exec()
    # In this order: threads must end before Python does, and the pages read the backend.
    stopped = backend.close()
    shiboken6.delete(engine)
    if not stopped:
        # A thread that still runs would make Python crash on its way out.
        os._exit(code)
    return code
