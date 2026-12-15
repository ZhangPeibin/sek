import unittest

from service.version import report


class VersionTest(unittest.TestCase):
    def test_report_names_the_flags(self):
        self.assertEqual(report()["flags"]["export"], True)
