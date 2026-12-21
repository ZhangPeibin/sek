import unittest

from app.cart import shipping_fee


class ShippingFeeTests(unittest.TestCase):
    def test_charges_below_threshold(self) -> None:
        self.assertEqual(shipping_fee(49.99), 5.0)

    def test_free_at_threshold(self) -> None:
        self.assertEqual(shipping_fee(50), 0.0)

    def test_free_above_threshold(self) -> None:
        self.assertEqual(shipping_fee(75), 0.0)


if __name__ == "__main__":
    unittest.main()
