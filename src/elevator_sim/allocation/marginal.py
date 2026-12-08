"""Phase 2, step 2: give each call to the elevator where everyone's total waiting grows least."""
from __future__ import annotations

from dataclasses import replace

from ..config import SimulationConfig
from ..models import Call, ElevatorSnapshot
from .base import Allocator
from .replay import CarReplay


CANDIDATES = 12  # waiting calls reconsidered per round
MARGIN_MS = 5000  # a move must save at least this much


class MarginalCostAllocator(Allocator):
    def __init__(self, cfg: SimulationConfig) -> None:
        self._replay = CarReplay(cfg)

    def allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int:
        return min(elevators, key=lambda e: (self.cost(call, e, now_ms), e.id)).id

    def reassign(self, elevators: list[ElevatorSnapshot], now_ms: int) -> list[tuple[int, int]]:
        """Give the longest-waiting assigned calls to a clearly better car (at most CANDIDATES)."""
        cars = {e.id: e for e in elevators}
        waiting = sorted(((c, e.id) for e in elevators for c in e.queue), key=lambda x: (x[0].time_ms, x[0].id))
        moves: list[tuple[int, int]] = []
        for call, owner in waiting[:CANDIDATES]:
            held = cars[owner]
            without = replace(held, queue=tuple(c for c in held.queue if c.id != call.id))
            current = self.cost(call, without, now_ms)
            best_id, best = min(
                ((i, self.cost(call, e, now_ms)) for i, e in cars.items() if i != owner),
                key=lambda x: (x[1], x[0]), default=(owner, current),
            )
            if best_id != owner and best + MARGIN_MS < current:
                moves.append((call.id, best_id))
                cars[owner] = without
                target = cars[best_id]
                cars[best_id] = replace(target, queue=target.queue + (call,))
        return moves

    def cost(self, call: Call, e: ElevatorSnapshot, now_ms: int) -> int:
        """The new passenger's wait plus the delay the call adds to everyone already on this car."""
        with_call = self._replay.arrivals(e, now_ms, call)
        without = self._replay.arrivals(e, now_ms)
        delay = sum(with_call[i] - t for i, t in without.items())
        return with_call[call.id] - call.time_ms + delay
