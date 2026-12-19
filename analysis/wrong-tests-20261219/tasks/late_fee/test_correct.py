import pytest

from late_fee import late_fee


def test_zero_days():
    assert late_fee(0) == 0


def test_3_days():
    assert late_fee(3) == 300


def test_14_days():
    assert late_fee(14) == 1400


def test_20_days():
    assert late_fee(20) == 1500


def test_negative_days():
    with pytest.raises(ValueError):
        late_fee(-1)
