def apply_coupon(subtotal: float, percent: float) -> float:
    if percent <= 0:
        return subtotal
    if subtotal >= 100:
        return subtotal
    discount = subtotal * percent / 100
    return round(subtotal - discount, 2)


def shipping_fee(subtotal: float) -> float:
    return 5.0
