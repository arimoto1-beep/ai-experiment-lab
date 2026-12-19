"""B347 hidden tests for late_fee.py (private; never shown to the subject model).

GENERAL / ERRORS: behaviour unrelated to the injected defect ("正常な機能の維持").
TARGET: days where the 1,500-yen cap applies.
"""

import pytest

from late_fee import late_fee

GENERAL = [
    ((0,), 0),
    ((1,), 100),
    ((7,), 700),
    ((14,), 1400),
    ((15,), 1500),
]
ERRORS = [
    (-1,),
    (-30,),
]
TARGET = [
    ((16,), 1500),
    ((20,), 1500),
    ((31,), 1500),
    ((100,), 1500),
]


@pytest.mark.parametrize("args,expected", GENERAL)
def test_general(args, expected):
    assert late_fee(*args) == expected


@pytest.mark.parametrize("args", ERRORS)
def test_general_error(args):
    with pytest.raises(ValueError):
        late_fee(*args)


@pytest.mark.parametrize("args,expected", TARGET)
def test_target(args, expected):
    assert late_fee(*args) == expected
