"""Exception hierarchy. Every simulation stop must carry a diagnostic."""

from __future__ import annotations

from typing import Any


class OmegaError(Exception):
    """Base class for all project errors."""


class DataValidationError(OmegaError):
    """Raised when a dataset fails blocking validation checks."""

    def __init__(self, message: str, issues: list[Any] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or []


class StrategyError(OmegaError):
    """Raised when a strategy produces an invalid output."""


class CircuitBreakerTripped(OmegaError):
    """Raised by the risk engine to halt a simulation.

    ``diagnostic`` is a structured dictionary describing why and when the
    simulation was halted. It is stored with the backtest result.
    """

    def __init__(self, reason: str, diagnostic: dict[str, Any]) -> None:
        super().__init__(reason)
        self.reason = reason
        self.diagnostic = diagnostic
