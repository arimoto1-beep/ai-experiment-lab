"""購入ポイントの計算。仕様は SPEC.md。"""

YEN_PER_POINT = 100
BIRTHDAY_MULTIPLIER = 2


def earned_points(amount, birthday_month):
    if amount < 0:
        raise ValueError("amount must be non-negative")
    points = round(amount / YEN_PER_POINT)
    if birthday_month:
        points *= BIRTHDAY_MULTIPLIER
    return points
