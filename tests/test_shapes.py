import pytest

from mobidiag import shapes
from mobidiag.models import DeviceReport, ScreenGeometry

APPLE = {**shapes.IPHONES, **shapes.IPADS, **shapes.IPODS}


def ios(product_type):
    return DeviceReport(platform="ios", serial="x", product_type=product_type)


def test_known_iphones():
    four = shapes.shape_for(ios("iPhone3,1"))
    assert (four.height_mm, four.width_mm, four.style) == (115.2, 58.6, shapes.HOME_BUTTON)
    assert four.power_on_top and not four.approximate
    twelve_pro = shapes.shape_for(ios("iPhone13,3"))
    assert (twelve_pro.height_mm, twelve_pro.width_mm, twelve_pro.style) == (146.7, 71.5, shapes.NOTCH)
    assert twelve_pro.cameras == "triple"
    assert shapes.shape_for(ios("iPhone15,2")).style == shapes.ISLAND


@pytest.mark.parametrize("product", APPLE)
def test_the_display_fits_the_body(product):
    shape = APPLE[product]
    width, height = shape.screen_mm
    assert 0 < width < shape.width_mm < shape.height_mm
    assert height < shape.height_mm
    if shape.style != shapes.HOME_BUTTON:
        # The published body and the panel's own pixels must leave the same thin border all around.
        side, top = shape.bezel_mm, (shape.height_mm - height) / 2
        assert abs(side - top) < (1.2 if shape.approximate else 0.7), (side, top)
        assert 1 < side < (6 if product.startswith("iPhone") else 12)


def test_every_apple_device_with_ios_is_known():
    names = shapes.apple_devices()
    assert set(APPLE) <= set(names)
    assert [product for product in names if product not in APPLE] == []


def test_colors():
    assert ("Pacific Blue", "#304B55") in shapes.colors_for(ios("iPhone13,3"))
    assert shapes.colors_for(DeviceReport("android", "x")) == []


def test_unknown_models_are_approximate():
    assert shapes.shape_for(ios("iPhone99,1")).approximate
    assert shapes.shape_for(ios("iPad99,1")).style == shapes.FULL_SCREEN
    assert shapes.shape_for(ios(None)).approximate


def test_android_from_screen_proportions():
    shape = shapes.shape_for(DeviceReport(platform="android", serial="x", screen_px=(1080, 2400)))
    assert shape.approximate
    assert 2.05 < shape.height_mm / shape.width_mm < 2.25  # 20:9 screen plus the frame
    assert shapes.shape_for(DeviceReport(platform="android", serial="x")) is None


def test_android_from_the_described_panel():
    geometry = ScreenGeometry(1220, 2712, 446.4, 446.9, 140, [(572, 40, 648, 110)])
    shape = shapes.shape_for(DeviceReport(platform="android", serial="x", screen=geometry))
    assert shape.screen_mm[0] == pytest.approx(69.4, abs=0.1)
    assert shape.screen_radius_mm == pytest.approx(7.97, abs=0.05)
    (hole,) = shape.holes_mm
    assert (hole[0] + hole[2]) / 2 == pytest.approx(shape.screen_mm[0] / 2, abs=0.1)


def test_a_made_up_density_is_not_used():
    geometry = ScreenGeometry(1080, 2400, 1000.0, 1000.0, 0, [])
    shape = shapes.shape_for(DeviceReport(platform="android", serial="x", screen=geometry))
    assert shape.screen_mm[0] == 68.0
