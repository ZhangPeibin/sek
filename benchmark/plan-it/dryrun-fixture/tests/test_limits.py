import unittest

from service.limits import allow


class LimitsTest(unittest.TestCase):
    def test_a_key_is_allowed(self):
        self.assertTrue(allow("key-1", 0.0))
