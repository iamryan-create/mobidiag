"""Takes the screenshots of the site from the real app, with the invented devices of the demo.

xvfb-run -s "-screen 0 3200x2200x24" python site/shoot.py [NAME ...]     needs PySide6 with OpenGL, Pillow, and mobidiag installed

Each screen is saved in static/screens at twice its size. The Pixel comes from the Android Open Source Project; the iPhone is
shown as the outline that mobidiag draws, because Apple's pictures are not part of this project.
"""

import os
import sys
import tempfile
from pathlib import Path

HOME = Path(os.environ.get("SHOOT_HOME", "/home/sam"))  # shown in some screens as the folder of the copies
HOME.mkdir(parents=True, exist_ok=True)
os.environ |= {"HOME": str(HOME), "QT_SCALE_FACTOR": "2", "QSG_RHI_BACKEND": "opengl", "QSG_RENDER_LOOP": "basic"}

from PIL import Image
from PySide6.QtCore import QEventLoop, QSettings, QTimer
from PySide6.QtGui import QFont, QGuiApplication, QImage

from mobidiag import pictures
from mobidiag.ui import app as window_of
from mobidiag.ui import demo
from mobidiag.ui.backend import Backend
from mobidiag.ui.services import Found

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "static" / "screens"
SIZE = 1200, 800


class Services(demo.DemoServices):
    demo = False
    devices = "both"

    def collect(self) -> Found:
        both = {"both": [demo.pixel(), demo.iphone()], "iphone": [demo.iphone()], "none": []}
        return Found(both[self.devices])

    def picture(self, report, color):
        return None if report.platform == "ios" else super().picture(report, color)

    def system_pictures(self, product_type, versions):
        return pictures.system_pictures(product_type, versions)


class Studio:
    def __init__(self, theme: str = "dark", devices: str = "both", height: int = SIZE[1], width: int = SIZE[0]) -> None:
        settings = QSettings(tempfile.mktemp(), QSettings.Format.IniFormat)
        settings.setValue("theme", theme)
        services = Services()
        services.devices = devices
        self.app = Backend(services, settings)
        self.engine = window_of.create(self.app)
        self.window = self.engine.rootObjects()[0]
        self.window.setWidth(width)
        self.window.setHeight(height)
        self.app.start()
        self.wait(1600)

    def wait(self, milliseconds: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(milliseconds, loop.quit)
        loop.exec()

    def items(self, item=None):
        for child in (item or self.window.contentItem()).childItems():
            yield child
            yield from self.items(child)

    def steam(self) -> None:
        """Another of the sample controllers instead of the first one."""
        self.app.controllers.choose(next(p.key for p in self.app.controllers._pads if p.model.figure == "steam-2026"))
        self.wait(2600)

    def scroll(self, y: float) -> None:
        for item in self.items():
            if item.metaObject().className().startswith("ScrollPage") and item.isVisible() and item.isEnabled():
                item.setProperty("contentY", y)
        self.wait(300)

    def open(self, tab: str, wait: int = 900) -> None:
        self.window.open(tab)
        self.wait(wait)

    def save(self, name: str, small: bool = True) -> None:
        shot = self.window.grabWindow().convertToFormat(QImage.Format.Format_RGB888)
        image = Image.frombuffer("RGB", (shot.width(), shot.height()), shot.constBits(), "raw", "RGB", shot.bytesPerLine(), 1)
        OUT.mkdir(parents=True, exist_ok=True)
        image.save(OUT / f"{name}.webp", quality=82, method=6)
        if small:
            image.resize((image.width // 2, image.height // 2), Image.LANCZOS).save(OUT / f"{name}-small.webp", quality=84, method=6)
        print(name, (OUT / f"{name}.webp").stat().st_size // 1000, "KB", flush=True)

    def close(self) -> None:
        self.app.close()
        self.window.close()


def phone(theme: str = "dark") -> None:
    s = Studio(theme)
    for tab in ("overview", "diagnosis", "apps", "backup"):
        s.open(tab)
        s.save(tab)
    s.open("ringtones")
    s.app.ringtones.choose(1)
    s.wait(6000)
    s.save("ringtones")
    s.open("wallpapers")
    s.app.wallpapers.choose("scarlet-tree")
    s.wait(5000)
    s.save("wallpapers")
    # These two have more to show for an iPhone.
    s.app.selected = next(view["key"] for view in s.app.devices if view["platform"] == "ios")
    s.open("firmware", 1800)
    s.save("firmware")
    s.open("logs")
    s.app.logs.start()
    s.wait(5000)
    s.save("logs")
    s.app.logs.stop()
    s.close()


def iphone() -> None:
    s = Studio(devices="iphone")
    s.wait(1500)
    s.save("iphone", small=False)
    for tab in ("backup", "firmware"):
        s.open(tab, 1800)
        s.save(f"iphone-{tab}", small=False)
    s.open("logs")
    s.app.logs.start()
    s.wait(5000)
    s.save("iphone-logs", small=False)
    s.app.logs.stop()
    s.close()


def narrow() -> None:
    """The smallest window the app allows, whose text can still be read on a phone."""
    s = Studio(height=1400, width=900)
    for tab in ("overview", "diagnosis", "apps"):
        s.open(tab)
        s.save(f"narrow-{tab}", small=False)
    s.open("ringtones")
    s.app.ringtones.choose(1)
    s.wait(6000)
    s.save("narrow-ringtones", small=False)
    s.open("wallpapers")
    s.app.wallpapers.choose("scarlet-tree")
    s.wait(5000)
    s.save("narrow-wallpapers", small=False)
    s.close()


def narrow_controllers() -> None:
    s = Studio(height=1400, width=900)
    s.open("controllers", 1500)
    s.steam()
    s.save("narrow-controllers", small=False)
    s.close()


def narrow_sticks() -> None:
    s = Studio(height=1400, width=900)
    s.open("controllers", 1500)
    s.app.controllers.startSticks()
    s.wait(9000)
    s.app.controllers.finishSticks()
    s.wait(600)
    s.save("narrow-sticks", small=False)
    s.close()


def narrow_iphone() -> None:
    s = Studio(devices="iphone", height=1400, width=900)
    for tab in ("backup", "firmware"):
        s.open(tab, 1800)
        s.save(f"narrow-iphone-{tab}", small=False)
    s.open("logs")
    s.app.logs.start()
    s.wait(5000)
    s.save("narrow-iphone-logs", small=False)
    s.app.logs.stop()
    s.close()


def narrow_consoles() -> None:
    s = Studio(height=3300, width=900)
    s.open("consoles", 12000)
    s.app.consoles.connectHandheld("192.0.2.30", "deck", "demo")
    s.wait(4000)
    s.save("narrow-consoles", small=False)
    s.close()


def empty() -> None:
    s = Studio(devices="none")
    s.save("empty")
    s.close()


def controllers() -> None:
    s = Studio()
    s.open("controllers", 1500)
    s.steam()
    s.save("controllers")
    s.close()


def sticks() -> None:
    s = Studio()
    s.open("controllers", 1500)
    s.app.controllers.startSticks()
    s.wait(9000)
    s.app.controllers.finishSticks()
    s.wait(600)
    s.scroll(430)
    s.save("sticks", small=False)
    s.close()


def consoles() -> None:
    s = Studio()
    s.open("consoles", 14000)
    s.save("consoles")
    s.close()


def every_console() -> None:
    """All the cards in one long window, for the parts shown one at a time."""
    s = Studio(height=3000)
    s.open("consoles", 12000)
    s.app.consoles.connectHandheld("192.0.2.30", "deck", "demo")
    s.wait(4000)
    s.save("consoles-all", small=False)
    s.close()


def android() -> None:
    names = "phone", "processor", "battery", "tests", "devices", "steam-controller", "look", "phone-light"
    for number, name in enumerate(names, 1):
        image = Image.open(ROOT / f"fastlane/metadata/android/en-US/images/phoneScreenshots/{number}.png").convert("RGB")
        image.save(OUT / f"android-{name}.webp", quality=84, method=6)
    # The stores take eight; this one comes from the tests of the application.
    image = Image.open(ROOT / "android/app/build/pictures/care.png").convert("RGB")
    image.save(OUT / "android-care.webp", quality=84, method=6)


def colours() -> None:
    from mobidiag.ui.backend import ACCENTS

    s = Studio()
    for accent in [name for name in ACCENTS if name != "phone"]:  # that one follows the phone
        s.app.prefs.setProperty("accent", accent)
        s.wait(500)
        s.save(f"colour-{accent}")
    s.close()


SETS = {
    "phone": phone,
    "iphone": iphone,
    "narrow": narrow,
    "narrow-controllers": narrow_controllers,
    "narrow-iphone": narrow_iphone,
    "narrow-consoles": narrow_consoles,
    "empty": empty,
    "controllers": controllers,
    "narrow-sticks": narrow_sticks,
    "sticks": sticks,
    "consoles": consoles,
    "every-console": every_console,
    "android": android,
    "colours": colours,
}

if __name__ == "__main__":
    application = QGuiApplication(sys.argv[:1])
    application.setFont(QFont("Instrument Sans"))
    for wanted in sys.argv[1:] or SETS:
        SETS[wanted]()
    os._exit(0)  # some threads of the demo outlive the window
