"""Feature report for the service."""

VERSION = "0.1.0"
FEATURES = {"export": True, "search": False}


def report() -> dict:
    return {"version": VERSION, "flags": dict(FEATURES)}
