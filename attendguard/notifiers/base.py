"""Base notifier class for attendguard.

Defines the Notifier interface used by all concrete notifier implementations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Notifier(ABC):
    """Base class for all notifiers.

    Subclasses must implement the `send` method.
    """

    @abstractmethod
    def send(self, alert: object) -> None:
        """Send an alert through this notifier.

        Args:
            alert: An Alert object (or other alert representation).
        """
        raise NotImplementedError("Subclasses must implement send()")
