import pytest

from points import earned_points


def test_40_yen():
    assert earned_points(40, False) == 0


def test_260_yen():
    assert earned_points(260, False) == 2


def test_1000_yen():
    assert earned_points(1000, False) == 10


def test_birthday_530_yen():
    assert earned_points(530, True) == 10


def test_zero_yen():
    assert earned_points(0, False) == 0


def test_negative_amount():
    with pytest.raises(ValueError):
        earned_points(-1, False)
