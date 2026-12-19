"""延滞料の計算。仕様は SPEC.md。"""

FEE_PER_DAY = 100
MAX_FEE = 1500


def late_fee(days_late):
    if days_late < 0:
        raise ValueError("days_late must be non-negative")
    return min(days_late * FEE_PER_DAY, MAX_FEE)
