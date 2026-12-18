"""The outline of a device, for drawing it to scale.

iPhone sizes are the height and width Apple publishes for each model, in millimetres.
Models missing from the table, iPads, iPods and Android phones get an approximate outline.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import DeviceReport

HOME_BUTTON = "home_button"
NOTCH = "notch"
ISLAND = "island"
FULL_SCREEN = "full_screen"


@dataclass(frozen=True)
class DeviceShape:
    height_mm: float
    width_mm: float
    style: str
    #: Screen height / width, for models with a home button (the screen does not fill the front).
    screen_aspect: float | None = None
    #: The power button sits on the top edge (iPhone 5s and older) rather than on the right.
    power_on_top: bool = False
    #: True when the proportions are estimated rather than the model's published size.
    approximate: bool = False


_R_3_2 = 960 / 640  # iPhone 4 / 4s screen
_R_16_9 = 1136 / 640  # iPhone 5 to 8 and SE screens


def _home(h: float, w: float, aspect: float, top: bool) -> DeviceShape:
    return DeviceShape(h, w, HOME_BUTTON, screen_aspect=aspect, power_on_top=top)


#: Product type -> outline.
IPHONES: dict[str, DeviceShape] = {
    "iPhone1,1": _home(115.0, 61.0, _R_3_2, True),
    "iPhone1,2": _home(115.5, 62.1, _R_3_2, True),
    "iPhone2,1": _home(115.5, 62.1, _R_3_2, True),
    "iPhone3,1": _home(115.2, 58.6, _R_3_2, True),
    "iPhone3,2": _home(115.2, 58.6, _R_3_2, True),
    "iPhone3,3": _home(115.2, 58.6, _R_3_2, True),
    "iPhone4,1": _home(115.2, 58.6, _R_3_2, True),
    "iPhone5,1": _home(123.8, 58.6, _R_16_9, True),
    "iPhone5,2": _home(123.8, 58.6, _R_16_9, True),
    "iPhone5,3": _home(124.4, 59.2, _R_16_9, True),
    "iPhone5,4": _home(124.4, 59.2, _R_16_9, True),
    "iPhone6,1": _home(123.8, 58.6, _R_16_9, True),
    "iPhone6,2": _home(123.8, 58.6, _R_16_9, True),
    "iPhone7,1": _home(158.1, 77.8, _R_16_9, False),
    "iPhone7,2": _home(138.1, 67.0, _R_16_9, False),
    "iPhone8,1": _home(138.3, 67.1, _R_16_9, False),
    "iPhone8,2": _home(158.2, 77.9, _R_16_9, False),
    "iPhone8,4": _home(123.8, 58.6, _R_16_9, True),
    "iPhone9,1": _home(138.3, 67.1, _R_16_9, False),
    "iPhone9,2": _home(158.2, 77.9, _R_16_9, False),
    "iPhone9,3": _home(138.3, 67.1, _R_16_9, False),
    "iPhone9,4": _home(158.2, 77.9, _R_16_9, False),
    "iPhone10,1": _home(138.4, 67.3, _R_16_9, False),
    "iPhone10,2": _home(158.4, 78.1, _R_16_9, False),
    "iPhone10,3": DeviceShape(143.6, 70.9, NOTCH),
    "iPhone10,4": _home(138.4, 67.3, _R_16_9, False),
    "iPhone10,5": _home(158.4, 78.1, _R_16_9, False),
    "iPhone10,6": DeviceShape(143.6, 70.9, NOTCH),
    "iPhone11,2": DeviceShape(143.6, 70.9, NOTCH),
    "iPhone11,4": DeviceShape(157.5, 77.4, NOTCH),
    "iPhone11,6": DeviceShape(157.5, 77.4, NOTCH),
    "iPhone11,8": DeviceShape(150.9, 75.7, NOTCH),
    "iPhone12,1": DeviceShape(150.9, 75.7, NOTCH),
    "iPhone12,3": DeviceShape(144.0, 71.4, NOTCH),
    "iPhone12,5": DeviceShape(158.0, 77.8, NOTCH),
    "iPhone12,8": _home(138.4, 67.3, _R_16_9, False),
    "iPhone13,1": DeviceShape(131.5, 64.2, NOTCH),
    "iPhone13,2": DeviceShape(146.7, 71.5, NOTCH),
    "iPhone13,3": DeviceShape(146.7, 71.5, NOTCH),
    "iPhone13,4": DeviceShape(160.8, 78.1, NOTCH),
    "iPhone14,2": DeviceShape(146.7, 71.5, NOTCH),
    "iPhone14,3": DeviceShape(160.8, 78.1, NOTCH),
    "iPhone14,4": DeviceShape(131.5, 64.2, NOTCH),
    "iPhone14,5": DeviceShape(146.7, 71.5, NOTCH),
    "iPhone14,6": _home(138.4, 67.3, _R_16_9, False),
    "iPhone14,7": DeviceShape(146.7, 71.5, NOTCH),
    "iPhone14,8": DeviceShape(160.8, 78.1, NOTCH),
    "iPhone15,2": DeviceShape(147.5, 71.5, ISLAND),
    "iPhone15,3": DeviceShape(160.7, 77.6, ISLAND),
    "iPhone15,4": DeviceShape(147.6, 71.6, ISLAND),
    "iPhone15,5": DeviceShape(160.9, 77.8, ISLAND),
    "iPhone16,1": DeviceShape(146.6, 70.6, ISLAND),
    "iPhone16,2": DeviceShape(159.9, 76.7, ISLAND),
    "iPhone17,1": DeviceShape(149.6, 71.5, ISLAND),
    "iPhone17,2": DeviceShape(163.0, 77.6, ISLAND),
    "iPhone17,3": DeviceShape(147.6, 71.6, ISLAND),
    "iPhone17,4": DeviceShape(160.9, 77.8, ISLAND),
    "iPhone17,5": DeviceShape(146.7, 71.5, NOTCH),
}

_GENERIC_IPHONE = DeviceShape(147.6, 71.6, ISLAND, approximate=True)
_GENERIC_IPAD = DeviceShape(247.6, 178.5, FULL_SCREEN, approximate=True)
_GENERIC_IPOD = DeviceShape(123.4, 58.6, HOME_BUTTON, screen_aspect=_R_16_9, power_on_top=True, approximate=True)
_ANDROID_WIDTH_MM = 72.0
_ANDROID_BEZEL = 0.03  # share of the width around the screen


def shape_for(report: DeviceReport) -> DeviceShape | None:
    if report.platform == "ios":
        product = report.product_type or ""
        if product in IPHONES:
            return IPHONES[product]
        if product.startswith("iPad"):
            return _GENERIC_IPAD
        if product.startswith("iPod"):
            return _GENERIC_IPOD
        return _GENERIC_IPHONE
    if report.platform == "android" and report.screen_px:
        w_px, h_px = sorted(report.screen_px)  # portrait
        screen_w = _ANDROID_WIDTH_MM * (1 - 2 * _ANDROID_BEZEL)
        height = screen_w * h_px / w_px + 2 * _ANDROID_WIDTH_MM * _ANDROID_BEZEL
        return DeviceShape(round(height, 1), _ANDROID_WIDTH_MM, FULL_SCREEN, approximate=True)
    return None
