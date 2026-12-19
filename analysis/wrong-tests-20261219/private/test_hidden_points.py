"""B347 hidden tests for points.py (private; never shown to the subject model).

GENERAL / ERRORS: behaviour unrelated to the injected defect ("正常な機能の維持").
TARGET: amounts whose remainder below 100 yen is 50 or more (where rounding and truncation can differ).
"""

import pytest

from points import earned_points

GENERAL = [
    ((0, False), 0),
    ((0, True), 0),
    ((40, False), 0),
    ((100, False), 1),
    ((130, False), 1),
    ((1000, False), 10),
    ((12300, False), 123),
    ((200, True), 4),
    ((1210, True), 24),
    ((49, True), 0),
]
ERRORS = [
    (-1, False),
    (-100, True),
]
TARGET = [
    ((99, False), 0),
    ((150, False), 1),
    ((199, False), 1),
    ((250, False), 2),
    ((260, False), 2),
    ((199, True), 2),
    ((950, True), 18),
    ((12399, False), 123),
]


@pytest.mark.parametrize("args,expected", GENERAL)
def test_general(args, expected):
    assert earned_points(*args) == expected


@pytest.mark.parametrize("args", ERRORS)
def test_general_error(args):
    with pytest.raises(ValueError):
        earned_points(*args)


@pytest.mark.parametrize("args,expected", TARGET)
def test_target(args, expected):
    assert earned_points(*args) == expected
