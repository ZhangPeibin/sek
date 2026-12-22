import unittest

from service.retry import TransientError, send


class FakeClient:
    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def post(self, payload):
        self.calls += 1
        if self.calls <= self.failures:
            raise TransientError("try again")
        return {"ok": True}


class RetryTest(unittest.TestCase):
    def test_retries_then_succeeds(self):
        client = FakeClient(failures=2)
        self.assertEqual(send(client, {"id": 1}), {"ok": True})
        self.assertEqual(client.calls, 3)
