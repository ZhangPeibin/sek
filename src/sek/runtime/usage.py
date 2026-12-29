"""Codex cumulative token snapshots, split at a verified process start."""
import json
from datetime import datetime
from functools import cache
from importlib.resources import files


@cache
def rates():
    catalog = json.loads(files(__package__).joinpath("catalog.json").read_text(encoding="utf-8"))
    result = {}
    for provider in catalog["providers"].values():
        for model, prices in provider.items():
            result[model] = prices if model not in result else None
    return result


class Totals:
    def __init__(self, since=None):
        self.since = since
        self.previous = (0, 0, 0)
        self.tokens = (0, 0, 0, 0)
        self.usd = 0.0
        self.valid = True

    def add(self, values, timestamp, model):
        previous = self.previous
        self.previous = values
        if self.since is not None:
            try:
                moment = datetime.fromisoformat(timestamp)
                if moment.tzinfo is None:
                    raise ValueError
                if moment.timestamp() < self.since:
                    return
            except (ValueError, TypeError, OverflowError, OSError):
                self.valid = False
                return
        inp, out, cached = (max(0, a-b) for a, b in zip(values, previous))
        delta = (max(0, inp-cached), out, cached, 0)
        self.tokens = tuple(a+b for a, b in zip(self.tokens, delta))
        prices = rates().get(model) if isinstance(model, str) else None
        if not any(delta) or self.usd is None:
            return
        if not prices or any(prices.get(k) is None and n for k, n in zip(
                ("input", "output", "cached"), delta)):
            self.usd = None
            return
        self.usd += sum((prices.get(k) or 0) * n for k, n in zip(
            ("input", "output", "cached"), delta)) / 1_000_000
