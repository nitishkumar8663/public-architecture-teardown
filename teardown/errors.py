"""Errors for the teardown toolkit."""


class TeardownError(Exception):
    """Base error for the teardown toolkit."""


class AdrValidationError(TeardownError):
    """An ADR failed validation. ``problems`` lists every problem found."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("ADR validation failed: " + "; ".join(self.problems))


class DiagramError(TeardownError):
    """A declared topology is invalid (unknown node, duplicate id, ...)."""


class CostError(TeardownError):
    """A cost analysis input is invalid (negative usage, no successes)."""
