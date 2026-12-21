import unittest

from app.tax import tax_cents


class TaxTests(unittest.TestCase):
    def test_charges_ten_percent_tax(self) -> None:
        self.assertEqual(tax_cents(100), 10)


if __name__ == "__main__":
    unittest.main()
