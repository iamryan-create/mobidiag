from mobidiag import shapes
from mobidiag.models import DeviceReport


def ios(product_type):
    return DeviceReport(platform="ios", serial="x", product_type=product_type)


def test_known_iphones():
    four = shapes.shape_for(ios("iPhone3,1"))
    assert (four.height_mm, four.width_mm, four.style) == (115.2, 58.6, shapes.HOME_BUTTON)
    assert four.power_on_top and not four.approximate
    twelve_pro = shapes.shape_for(ios("iPhone13,3"))
    assert (twelve_pro.height_mm, twelve_pro.width_mm, twelve_pro.style) == (146.7, 71.5, shapes.NOTCH)
    assert shapes.shape_for(ios("iPhone15,2")).style == shapes.ISLAND


def test_every_known_iphone_is_portrait():
    for product, shape in shapes.IPHONES.items():
        assert shape.height_mm > shape.width_mm, product
        assert (shape.style == shapes.HOME_BUTTON) == (shape.screen_aspect is not None), product


def test_unknown_models_are_approximate():
    assert shapes.shape_for(ios("iPhone18,1")).approximate
    assert shapes.shape_for(ios("iPad13,4")).style == shapes.FULL_SCREEN
    assert shapes.shape_for(ios(None)).approximate


def test_android_from_screen_proportions():
    shape = shapes.shape_for(DeviceReport(platform="android", serial="x", screen_px=(1080, 2400)))
    assert shape.approximate
    assert 2.1 < shape.height_mm / shape.width_mm < 2.25  # 20:9 screen plus bezels
    assert shapes.shape_for(DeviceReport(platform="android", serial="x")) is None
