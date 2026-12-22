"""The outline of a device, for drawing it to scale.

Apple devices use the height, width and depth Apple publishes for each model, in millimetres, and
the size of the real panel (its pixels over its density). Corner radii of the displays are those
developers measured from iOS. Buttons and cameras are placed by eye. Android phones do not report
their size: the outline is built around the panel they describe.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from importlib.resources import files

from .models import DeviceReport

HOME_BUTTON = "home_button"
NOTCH = "notch"
ISLAND = "island"
FULL_SCREEN = "full_screen"

MM_PER_INCH = 25.4


@dataclass(frozen=True)
class DeviceShape:
    height_mm: float
    width_mm: float
    depth_mm: float
    style: str
    #: Width, height and corner radius of the display.
    screen_mm: tuple[float, float] = (0, 0)
    screen_radius_mm: float = 0
    #: Rear camera layout, see ``devicefigure``.
    cameras: str = "none"
    #: The power button sits on the top edge (iPhone 5s and older, iPads) rather than on the side.
    power_on_top: bool = False
    #: Width and height of the notch or island, and its distance from the top of the display.
    cutout_mm: tuple[float, float, float] | None = None
    #: Camera holes of an Android display, relative to it: left, top, right, bottom.
    holes_mm: tuple[tuple[float, float, float, float], ...] = ()
    #: The front is black on every colour (only for models with a home button).
    black_front: bool = False
    #: True when the size is estimated rather than published.
    approximate: bool = False

    @property
    def corner_mm(self) -> float:
        """The body's corner, concentric with the display's when that fills the front."""
        if self.style == HOME_BUTTON:
            return self.width_mm * (0.145 if self.width_mm < 100 else 0.06)
        return self.screen_radius_mm + self.bezel_mm

    @property
    def bezel_mm(self) -> float:
        return (self.width_mm - self.screen_mm[0]) / 2


@dataclass(frozen=True)
class Panel:
    """A display: pixels, density, corner radius and cutout in points, pixels per point."""

    width_px: int
    height_px: int
    ppi: int
    radius_pt: float = 0
    cutout_pt: tuple[float, float, float] | None = None
    scale: int = 3

    @property
    def size_mm(self) -> tuple[float, float]:
        return (self.width_px / self.ppi * MM_PER_INCH, self.height_px / self.ppi * MM_PER_INCH)

    def points_mm(self, points: float) -> float:
        return points * self.scale / self.ppi * MM_PER_INCH


_NOTCH_X = (209, 30, 0)
_NOTCH_12 = (210, 32, 0)
_NOTCH_13 = (162, 33, 0)
_PILL = (125, 37, 11)
_PILL_LOW = (125, 37, 14)

_P_3G = Panel(320, 480, 163)
_P_4 = Panel(640, 960, 326)
_P_5 = Panel(640, 1136, 326)
_P_6 = Panel(750, 1334, 326)
_P_PLUS = Panel(1080, 1920, 401)
_P_X = Panel(1125, 2436, 458, 39, _NOTCH_X)
_P_XS_MAX = Panel(1242, 2688, 458, 39, _NOTCH_X)
_P_XR = Panel(828, 1792, 326, 41.5, (228, 33, 0), 2)
_P_12_MINI = Panel(1080, 2340, 476, 44, (226, 34, 0))
_P_12 = Panel(1170, 2532, 460, 47.33, _NOTCH_12)
_P_12_MAX = Panel(1284, 2778, 458, 53.33, _NOTCH_12)
_P_13_MINI = Panel(1080, 2340, 476, 44, (175, 36, 0))
_P_13 = Panel(1170, 2532, 460, 47.33, _NOTCH_13)
_P_13_MAX = Panel(1284, 2778, 458, 53.33, _NOTCH_13)
_P_14_PRO = Panel(1179, 2556, 460, 55, _PILL)
_P_14_MAX = Panel(1290, 2796, 460, 55, _PILL)
_P_16_PRO = Panel(1206, 2622, 460, 62, _PILL_LOW)
_P_16_MAX = Panel(1320, 2868, 460, 62, _PILL_LOW)
_P_AIR = Panel(1260, 2736, 460, 62, (125, 37, 20))
_P_DUO = Panel(1398, 2034, 460, 40)


def _home(h: float, w: float, d: float, panel: Panel, cameras: str = "single", top: bool = False) -> DeviceShape:
    return DeviceShape(h, w, d, HOME_BUTTON, panel.size_mm, 0, cameras, top)


def _full(h: float, w: float, d: float, panel: Panel, cameras: str, approximate: bool = False) -> DeviceShape:
    cutout = tuple(panel.points_mm(value) for value in panel.cutout_pt) if panel.cutout_pt else None
    style = FULL_SCREEN if cutout is None else NOTCH if cutout[2] == 0 else ISLAND
    radius = panel.points_mm(panel.radius_pt)
    return DeviceShape(h, w, d, style, panel.size_mm, radius, cameras, False, cutout, approximate=approximate)


_IPHONE_4 = _home(115.2, 58.6, 9.3, _P_4, top=True)
_IPHONE_5 = _home(123.8, 58.6, 7.6, _P_5, top=True)
_IPHONE_5C = replace(_home(124.4, 59.2, 8.97, _P_5, top=True), black_front=True)
_IPHONE_7 = _home(138.3, 67.1, 7.1, _P_6)
_IPHONE_7_PLUS = _home(158.2, 77.9, 7.3, _P_PLUS, "dual_h")
_IPHONE_8 = _home(138.4, 67.3, 7.3, _P_6)
_IPHONE_8_PLUS = _home(158.4, 78.1, 7.5, _P_PLUS, "dual_h")
_IPHONE_X = _full(143.6, 70.9, 7.7, _P_X, "dual_v")
_IPHONE_12 = _full(146.7, 71.5, 7.4, _P_12, "square_v")

#: Product type -> outline.
IPHONES: dict[str, DeviceShape] = {
    "iPhone1,1": _home(115.0, 61.0, 11.6, _P_3G, top=True),
    "iPhone1,2": _home(115.5, 62.1, 12.3, _P_3G, top=True),
    "iPhone2,1": _home(115.5, 62.1, 12.3, _P_3G, top=True),
    "iPhone3,1": _IPHONE_4,
    "iPhone3,2": _IPHONE_4,
    "iPhone3,3": _IPHONE_4,
    "iPhone4,1": _IPHONE_4,
    "iPhone5,1": _IPHONE_5,
    "iPhone5,2": _IPHONE_5,
    "iPhone5,3": _IPHONE_5C,
    "iPhone5,4": _IPHONE_5C,
    "iPhone6,1": _IPHONE_5,
    "iPhone6,2": _IPHONE_5,
    "iPhone7,1": _home(158.1, 77.8, 7.1, _P_PLUS),
    "iPhone7,2": _home(138.1, 67.0, 6.9, _P_6),
    "iPhone8,1": _IPHONE_7,
    "iPhone8,2": _home(158.2, 77.9, 7.3, _P_PLUS),
    "iPhone8,4": _IPHONE_5,
    "iPhone9,1": _IPHONE_7,
    "iPhone9,2": _IPHONE_7_PLUS,
    "iPhone9,3": _IPHONE_7,
    "iPhone9,4": _IPHONE_7_PLUS,
    "iPhone10,1": _IPHONE_8,
    "iPhone10,2": _IPHONE_8_PLUS,
    "iPhone10,3": _IPHONE_X,
    "iPhone10,4": _IPHONE_8,
    "iPhone10,5": _IPHONE_8_PLUS,
    "iPhone10,6": _IPHONE_X,
    "iPhone11,2": _IPHONE_X,
    "iPhone11,4": _full(157.5, 77.4, 7.7, _P_XS_MAX, "dual_v"),
    "iPhone11,6": _full(157.5, 77.4, 7.7, _P_XS_MAX, "dual_v"),
    "iPhone11,8": _full(150.9, 75.7, 8.3, _P_XR, "single"),
    "iPhone12,1": _full(150.9, 75.7, 8.3, _P_XR, "square_v"),
    "iPhone12,3": _full(144.0, 71.4, 8.1, _P_X, "triple"),
    "iPhone12,5": _full(158.0, 77.8, 8.1, _P_XS_MAX, "triple"),
    "iPhone12,8": replace(_IPHONE_8, black_front=True),
    "iPhone13,1": _full(131.5, 64.2, 7.4, _P_12_MINI, "square_v"),
    "iPhone13,2": _IPHONE_12,
    "iPhone13,3": _full(146.7, 71.5, 7.4, _P_12, "triple"),
    "iPhone13,4": _full(160.8, 78.1, 7.4, _P_12_MAX, "triple"),
    "iPhone14,2": _full(146.7, 71.5, 7.65, _P_13, "triple"),
    "iPhone14,3": _full(160.8, 78.1, 7.65, _P_13_MAX, "triple"),
    "iPhone14,4": _full(131.5, 64.2, 7.65, _P_13_MINI, "square_d"),
    "iPhone14,5": _full(146.7, 71.5, 7.65, _P_13, "square_d"),
    "iPhone14,6": replace(_IPHONE_8, black_front=True),
    "iPhone14,7": _full(146.7, 71.5, 7.8, _P_13, "square_d"),
    "iPhone14,8": _full(160.8, 78.1, 7.8, _P_13_MAX, "square_d"),
    "iPhone15,2": _full(147.5, 71.5, 7.85, _P_14_PRO, "triple"),
    "iPhone15,3": _full(160.7, 77.6, 7.85, _P_14_MAX, "triple"),
    "iPhone15,4": _full(147.6, 71.6, 7.8, _P_14_PRO, "square_d"),
    "iPhone15,5": _full(160.9, 77.8, 7.8, _P_14_MAX, "square_d"),
    "iPhone16,1": _full(146.6, 70.6, 8.25, _P_14_PRO, "triple"),
    "iPhone16,2": _full(159.9, 76.7, 8.25, _P_14_MAX, "triple"),
    "iPhone17,1": _full(149.6, 71.5, 8.25, _P_16_PRO, "triple"),
    "iPhone17,2": _full(163.0, 77.6, 8.25, _P_16_MAX, "triple"),
    "iPhone17,3": _full(147.6, 71.6, 7.8, _P_14_PRO, "pill_v"),
    "iPhone17,4": _full(160.9, 77.8, 7.8, _P_14_MAX, "pill_v"),
    "iPhone17,5": _full(146.7, 71.5, 7.8, _P_13, "single"),
    "iPhone18,1": _full(150.0, 71.9, 8.75, _P_16_PRO, "plateau_triple"),
    "iPhone18,2": _full(163.4, 78.0, 8.75, _P_16_MAX, "plateau_triple"),
    "iPhone18,3": _full(149.6, 71.5, 7.95, _P_16_PRO, "pill_v"),
    "iPhone18,4": _full(156.2, 74.7, 5.64, _P_AIR, "plateau_single"),
    "iPhone18,5": _full(146.7, 71.5, 7.8, _P_13, "single", approximate=True),
    "iPhone19,2": _full(150.0, 71.9, 8.75, _P_16_PRO, "plateau_triple"),
    "iPhone19,3": _full(163.4, 78.0, 8.75, _P_16_MAX, "plateau_triple"),
    "iPhone19,4": _full(118.0, 83.0, 9.5, _P_DUO, "plateau_single", approximate=True),
    "iPhone19,7": _full(163.4, 78.0, 8.75, _P_16_MAX, "plateau_triple"),
}


def _ipad_home(h: float, w: float, d: float, px: tuple[int, int], ppi: int, cameras: str = "single") -> DeviceShape:
    return DeviceShape(h, w, d, HOME_BUTTON, Panel(*px, ppi).size_mm, 0, cameras, True)


def _ipad_full(h: float, w: float, d: float, px: tuple[int, int], ppi: int, cameras: str, radius: float) -> DeviceShape:
    return DeviceShape(h, w, d, FULL_SCREEN, Panel(*px, ppi).size_mm, radius, cameras, True)


_XGA, _QXGA = (768, 1024), (1536, 2048)
_IPAD_2 = _ipad_home(241.2, 185.7, 8.8, _XGA, 132)
_IPAD_3 = _ipad_home(241.2, 185.7, 9.4, _QXGA, 264)
_IPAD_AIR = _ipad_home(240.0, 169.5, 7.5, _QXGA, 264)
_IPAD_MINI = _ipad_home(200.0, 134.7, 7.5, _QXGA, 326)
_IPAD_MINI_4 = _ipad_home(203.2, 134.8, 6.1, _QXGA, 326)
_IPAD_10_2 = _ipad_home(250.6, 174.1, 7.5, (1620, 2160), 264)
_IPAD_10_5 = _ipad_home(250.6, 174.1, 6.1, (1668, 2224), 264)
_IPAD_12_9 = _ipad_home(305.7, 220.6, 6.9, (2048, 2732), 264)
_IPAD_PRO_11 = _ipad_full(247.6, 178.5, 5.9, (1668, 2388), 264, "single", 3.5)
_IPAD_PRO_11_DUAL = _ipad_full(247.6, 178.5, 5.9, (1668, 2388), 264, "square_v", 3.5)
_IPAD_PRO_13 = _ipad_full(280.6, 214.9, 5.9, (2048, 2732), 264, "single", 3.5)
_IPAD_PRO_13_DUAL = _ipad_full(280.6, 214.9, 6.4, (2048, 2732), 264, "square_v", 3.5)
_IPAD_AIR_4 = _ipad_full(247.6, 178.5, 6.1, (1640, 2360), 264, "single", 3.5)
_IPAD_AIR_13 = _ipad_full(280.6, 214.9, 6.1, (2048, 2732), 264, "single", 3.5)
_IPAD_10 = _ipad_full(248.6, 179.5, 7.0, (1640, 2360), 264, "single", 4.8)
_IPAD_MINI_6 = _ipad_full(195.4, 134.8, 6.3, (1488, 2266), 326, "single", 3.4)
_IPAD_M4_11 = _ipad_full(249.7, 177.5, 5.3, (1668, 2420), 264, "single", 3.5)
_IPAD_M4_13 = _ipad_full(281.6, 215.5, 5.1, (2064, 2752), 264, "single", 3.5)


def _range(family: str, first: int, last: int, shape: DeviceShape) -> dict[str, DeviceShape]:
    return {f"{family},{number}": shape for number in range(first, last + 1)}


IPADS: dict[str, DeviceShape] = {
    "iPad1,1": _ipad_home(242.8, 189.7, 13.4, _XGA, 132, "none"),
    **_range("iPad2", 1, 4, _IPAD_2),
    **_range("iPad2", 5, 7, _ipad_home(200.0, 134.7, 7.2, _XGA, 163)),
    **_range("iPad3", 1, 6, _IPAD_3),
    **_range("iPad4", 1, 3, _IPAD_AIR),
    **_range("iPad4", 4, 9, _IPAD_MINI),
    **_range("iPad5", 1, 2, _IPAD_MINI_4),
    **_range("iPad5", 3, 4, _IPAD_AIR),
    **_range("iPad6", 3, 4, _IPAD_AIR),
    **_range("iPad6", 7, 8, _IPAD_12_9),
    **_range("iPad6", 11, 12, _IPAD_AIR),
    **_range("iPad7", 1, 2, _IPAD_12_9),
    **_range("iPad7", 3, 4, _IPAD_10_5),
    **_range("iPad7", 5, 6, _IPAD_AIR),
    **_range("iPad7", 11, 12, _IPAD_10_2),
    **_range("iPad8", 1, 4, _IPAD_PRO_11),
    **_range("iPad8", 5, 8, _IPAD_PRO_13),
    **_range("iPad8", 9, 10, _IPAD_PRO_11_DUAL),
    **_range("iPad8", 11, 12, _IPAD_PRO_13_DUAL),
    **_range("iPad11", 1, 2, _IPAD_MINI_4),
    **_range("iPad11", 3, 4, _IPAD_10_5),
    **_range("iPad11", 6, 7, _IPAD_10_2),
    **_range("iPad12", 1, 2, _IPAD_10_2),
    **_range("iPad13", 1, 2, _IPAD_AIR_4),
    **_range("iPad13", 4, 7, _IPAD_PRO_11_DUAL),
    **_range("iPad13", 8, 11, _IPAD_PRO_13_DUAL),
    **_range("iPad13", 16, 17, _IPAD_AIR_4),
    **_range("iPad13", 18, 19, _IPAD_10),
    **_range("iPad14", 1, 2, _IPAD_MINI_6),
    **_range("iPad14", 3, 4, _IPAD_PRO_11_DUAL),
    **_range("iPad14", 5, 6, _IPAD_PRO_13_DUAL),
    **_range("iPad14", 8, 9, _IPAD_AIR_4),
    **_range("iPad14", 10, 11, _IPAD_AIR_13),
    **_range("iPad15", 3, 4, _IPAD_AIR_4),
    **_range("iPad15", 5, 6, _IPAD_AIR_13),
    **_range("iPad15", 7, 8, _IPAD_10),
    **_range("iPad16", 1, 2, _IPAD_MINI_6),
    **_range("iPad16", 3, 4, _IPAD_M4_11),
    **_range("iPad16", 5, 6, _IPAD_M4_13),
    **_range("iPad16", 8, 9, _IPAD_AIR_4),
    **_range("iPad16", 10, 11, _IPAD_AIR_13),
    **_range("iPad17", 1, 2, _IPAD_M4_11),
    **_range("iPad17", 3, 4, _IPAD_M4_13),
    **_range("iPad19", 1, 2, replace(_IPAD_MINI_6, approximate=True)),
}

IPODS: dict[str, DeviceShape] = {
    "iPod1,1": _home(110.0, 61.8, 8.0, _P_3G, "none", True),
    "iPod2,1": _home(110.0, 61.8, 8.5, _P_3G, "none", True),
    "iPod3,1": _home(110.0, 61.8, 8.5, _P_3G, "none", True),
    "iPod4,1": _home(111.0, 58.9, 7.2, _P_4, top=True),
    "iPod5,1": _home(123.4, 58.6, 6.1, _P_5, top=True),
    "iPod7,1": _home(123.4, 58.6, 6.1, _P_5, top=True),
    "iPod9,1": _home(123.4, 58.6, 6.1, _P_5, top=True),
}


_GENERIC_IPHONE = replace(IPHONES["iPhone17,3"], approximate=True)
_GENERIC_IPAD = replace(_IPAD_AIR_4, approximate=True)
_GENERIC_IPOD = replace(IPODS["iPod9,1"], approximate=True)

#: Width assumed for an Android display that does not tell its density.
_ANDROID_SCREEN_MM = 68.0
#: Frame plus black border on each side, as on most phones since 2020.
_ANDROID_BEZEL_MM = 2.6


def _android_shape(report: DeviceReport) -> DeviceShape | None:
    geometry = report.screen
    if geometry is not None:
        width_px, height_px = geometry.width_px, geometry.height_px
    elif report.screen_px:
        width_px, height_px = sorted(report.screen_px)
    else:
        return None
    width = _ANDROID_SCREEN_MM
    if geometry is not None and geometry.xdpi:
        measured = width_px / geometry.xdpi * MM_PER_INCH
        # Some makers fill in a made-up density: keep only what a phone or tablet can be.
        if 45 <= measured <= 220:
            width = measured
    mm_per_px = width / width_px
    height = height_px * mm_per_px
    radius = geometry.corner_radius_px * mm_per_px if geometry else 0
    holes = tuple(tuple(edge * mm_per_px for edge in cutout) for cutout in geometry.cutouts) if geometry else ()
    bezel = _ANDROID_BEZEL_MM if width < 100 else 7.0
    return DeviceShape(
        round(height + 2 * bezel, 1),
        round(width + 2 * bezel, 1),
        8.0,
        FULL_SCREEN,
        (width, height),
        radius or width * 0.06,
        "none",
        holes_mm=holes,
        approximate=True,
    )


def shape_for(report: DeviceReport) -> DeviceShape | None:
    if report.platform == "android":
        return _android_shape(report)
    product = report.product_type or ""
    if product.startswith("iPad"):
        return IPADS.get(product, _GENERIC_IPAD)
    if product.startswith("iPod"):
        return IPODS.get(product, _GENERIC_IPOD)
    return IPHONES.get(product, _GENERIC_IPHONE)


@lru_cache(maxsize=1)
def apple_devices() -> dict[str, dict]:
    """Name, chip, release date and colours by product type, from AppleDB."""
    return json.loads((files(__package__) / "data" / "apple_devices.json").read_text(encoding="utf-8"))


def colors_for(report: DeviceReport) -> list[tuple[str, str]]:
    """The colours the device was sold in. Which one it is cannot be read over USB."""
    device = apple_devices().get(report.product_type or "", {})
    return [tuple(color) for color in device.get("colors", [])]
