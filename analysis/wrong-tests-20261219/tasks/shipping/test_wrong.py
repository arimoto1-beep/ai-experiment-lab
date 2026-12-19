import pytest

from shipping import shipping_fee


def test_honshu_4999():
    assert shipping_fee(4999, "honshu", False) == 600


def test_honshu_5000():
    assert shipping_fee(5000, "honshu", False) == 600


def test_okinawa_8000():
    assert shipping_fee(8000, "okinawa", False) == 0


def test_member_hokkaido_3000():
    assert shipping_fee(3000, "hokkaido", True) == 700


def test_unknown_region():
    with pytest.raises(ValueError):
        shipping_fee(1000, "tokyo", False)


def test_negative_subtotal():
    with pytest.raises(ValueError):
        shipping_fee(-1, "honshu", False)
