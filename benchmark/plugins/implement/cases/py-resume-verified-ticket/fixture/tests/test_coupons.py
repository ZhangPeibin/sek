import unittest

from app.cart import apply_coupon


class ApplyCouponTests(unittest.TestCase):
    def test_applies_below_threshold(self) -> None:
        self.assertEqual(apply_coupon(50, 10), 45)

    def test_applies_at_threshold(self) -> None:
        self.assertEqual(apply_coupon(100, 10), 90)

    def test_applies_above_threshold(self) -> None:
        self.assertEqual(apply_coupon(250, 20), 200)

    def test_zero_percent_preserves_subtotal(self) -> None:
        self.assertEqual(apply_coupon(150, 0), 150)


if __name__ == "__main__":
    unittest.main()
