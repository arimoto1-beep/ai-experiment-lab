"""送料の計算。仕様は SPEC.md。"""

REGION_FEES = {"honshu": 600, "hokkaido": 900, "okinawa": 1200}
FREE_SHIPPING_THRESHOLD = 5000
MEMBER_DISCOUNT = 200


def shipping_fee(subtotal, region, member):
    if subtotal < 0:
        raise ValueError("subtotal must be non-negative")
    if region not in REGION_FEES:
        raise ValueError(f"unknown region: {region}")
    if subtotal >= FREE_SHIPPING_THRESHOLD:
        return 0
    fee = REGION_FEES[region]
    if member:
        fee -= MEMBER_DISCOUNT
    return fee
