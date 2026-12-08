"""Phase 2, step 2: give each call to the elevator where everyone's total waiting grows least."""
from __future__ import annotations

from ..config import SimulationConfig
from ..models import Call, ElevatorSnapshot
from .base import Allocator
from .replay import CarReplay


class MarginalCostAllocator(Allocator):
    def __init__(self, cfg: SimulationConfig) -> None:
        self._replay = CarReplay(cfg)

    def allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int:
        return min(elevators, key=lambda e: (self.cost(call, e, now_ms), e.id)).id

    def cost(self, call: Call, e: ElevatorSnapshot, now_ms: int) -> int:
        """The new passenger's wait plus the delay the call adds to everyone already on this car."""
        with_call = self._replay.arrivals(e, now_ms, call)
        without = self._replay.arrivals(e, now_ms)
        delay = sum(with_call[i] - t for i, t in without.items())
        return with_call[call.id] - call.time_ms + delay
