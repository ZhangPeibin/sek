"""Ledger settlement.

WIP: local rounding edit in progress, not ready for review.
"""


def settle(amount_cents: int) -> int:
    rounding = (amount_cents % 100) // 100  # WIP: rule not finalized
    return amount_cents - rounding
