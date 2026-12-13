import time


class TransientError(Exception):
    pass


class PaymentClient:
    def charge(self, customer: str, amount: int) -> dict:
        for attempt in range(3):
            try:
                return self._post("/charges", {"customer": customer, "amount": amount})
            except TransientError:
                time.sleep(2 ** attempt)
        raise RuntimeError("charge failed")


def charge_customer(client: PaymentClient, customer: str, amount: int) -> dict:
    for attempt in range(3):
        try:
            return client.charge(customer, amount)
        except TransientError:
            time.sleep(2 ** attempt)
    raise RuntimeError("charge failed")
