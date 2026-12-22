"""Outbound send with bounded retries."""


class TransientError(Exception):
    """The receiver may accept the same payload again."""


def send(client, payload: dict, attempts: int = 3):
    last = None
    for attempt in range(attempts):
        try:
            return client.post(payload)
        except TransientError as exc:
            last = exc
            if attempt == attempts - 1:
                raise
    raise RuntimeError("unreachable") from last
