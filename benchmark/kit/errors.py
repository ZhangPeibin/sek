"""Errors that map to a recorded benchmark outcome."""


class PreparationError(RuntimeError):
    """The workspace could not be prepared before the agent started."""
