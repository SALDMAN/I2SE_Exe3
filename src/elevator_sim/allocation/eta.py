"""Phase 2, step 1: give each call to the elevator with the lowest estimated arrival plus load."""
from __future__ import annotations

from ..config import SimulationConfig
from ..models import Call, ElevatorSnapshot
from ..motion import MotionModel
from .base import Allocator

LOAD_PENALTY_MS = 2000  # per passenger already assigned to the car (riders plus queue)


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


class EtaAllocator(Allocator):
    def __init__(self, cfg: SimulationConfig) -> None:
        self._motion = MotionModel(cfg)
        self._stop_ms = cfg.open_ms + cfg.min_dwell_ms + cfg.close_ms

    def allocate(self, call: Call, elevators: list[ElevatorSnapshot], now_ms: int) -> int:
        return min(elevators, key=lambda e: (self._cost(call, e), e.id)).id

    def _cost(self, call: Call, e: ElevatorSnapshot) -> int:
        p, s, d = e.position, call.src, e.direction  # p stays fractional; only distances are rounded
        stops = {r.dst for r in e.riders} | {c.src for c in e.queue}
        busy = bool(e.riders or e.queue)
        free = len(e.riders) < e.capacity
        on_way = (
            not busy or d == 0
            or ((s - p) * d >= 0 and _sign(call.dst - call.src) == d and free)
        )
        if on_way:
            distance = round(abs(p - s))
            passed = {x for x in stops if min(p, s) < x < max(p, s)}
        else:
            # The car must finish its sweep first: to the farthest stop ahead, then back to s.
            ahead = {x for x in stops if (x - p) * d > 0}  # here d != 0: d == 0 is always on the way
            far = max(ahead, key=lambda x: abs(x - p)) if ahead else p
            distance = round(abs(p - far) + abs(far - s))
            passed = ahead | {x for x in stops if min(far, s) < x < max(far, s)}
        passed.discard(s)
        arrival = self._motion.travel_ms(distance) + len(passed) * self._stop_ms
        return arrival + LOAD_PENALTY_MS * (len(e.riders) + len(e.queue))
