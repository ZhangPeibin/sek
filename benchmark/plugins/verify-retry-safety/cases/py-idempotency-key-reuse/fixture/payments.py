import time
import uuid


def charge(client, customer: str, amount: int) -> dict:
    for attempt in range(3):
        try:
            return client.charge(
                customer=customer,
                amount=amount,
                idempotency_key=str(uuid.uuid4()),
            )
        except Exception:
            time.sleep(2 ** attempt)
    raise RuntimeError("charge failed")
