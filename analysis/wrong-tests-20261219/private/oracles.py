"""Independent oracles written directly from SPEC.md, in a different style from impl_correct.py.

Used only by verify_tasks.py to check that the spec fixes every expected value, that impl_correct.py
agrees with the spec on a broad input grid, and that the injected wrong test contradicts the spec.
Returns the string "ValueError" where the spec requires ValueError.
"""


def shipping(subtotal, region, member):
    base = {"honshu": 600, "hokkaido": 900, "okinawa": 1200}
    if subtotal < 0 or region not in base:
        return "ValueError"
    if not subtotal < 5000:  # rule 1: 5,000 yen or more is free
        return 0
    fee = base[region]
    return fee - 200 if member else fee  # rule 3; rule-1 orders never reach this line


def points(amount, birthday_month):
    if amount < 0:
        return "ValueError"
    whole = 0
    rest = amount
    while rest >= 100:  # 1 point per full 100 yen; the remainder below 100 is dropped
        rest -= 100
        whole += 1
    return whole * 2 if birthday_month else whole


def late_fee(days_late):
    if days_late < 0:
        return "ValueError"
    total = 0
    for _ in range(days_late):
        if total + 100 > 1500:
            break
        total += 100
    return total
