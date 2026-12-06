"""Phase 1 baseline: calls go to the elevators in turn."""
from __future__ import annotations

from ..models import Call, ElevatorSnapshot
from .base import Allocator


class RoundRobinAllocator(Allocator):
    def __init__(self) -> None:
        self._next = 0

    def allocate(
        self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int
    ) -> int:
        chosen = elevators[self._next % len(elevators)]
        self._next = (self._next + 1) % len(elevators)
        return chosen.id

    def reset(self) -> None:
        self._next = 0
