"""The allocator interface. Phase 2 algorithms implement this."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Call, ElevatorSnapshot


class Allocator(ABC):
    @abstractmethod
    def allocate(
        self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int
    ) -> int:
        """Return the id of the elevator that will serve the call.

        Sees only the call, the snapshots and the time. The choice is final.
        """

    def reassign(self, elevators: list[ElevatorSnapshot], now_ms: int) -> list[tuple[int, int]]:
        """Optionally move waiting calls to other cars: a list of (call id, new elevator id)."""
        return []

    def reset(self) -> None:
        """Clear internal state before a new run."""
