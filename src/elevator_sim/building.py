"""The set of elevators in the building."""
from __future__ import annotations

from .config import SimulationConfig
from .elevator import Elevator
from .floors import Floors
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel


class Building:
    def __init__(self, cfg: SimulationConfig, motion: MotionModel) -> None:
        self.floors = Floors()
        self.elevators = [
            Elevator(i, cfg, motion, self.floors) for i in range(cfg.elevator_count)
        ]

    def snapshots(self) -> list[ElevatorSnapshot]:
        return [e.snapshot() for e in self.elevators]

    def assign(self, elevator_id: int, call: Call, now_ms: int) -> None:
        for e in self.elevators:
            if e.id == elevator_id:
                e.assign(call, now_ms)
                return
        raise ValueError(f"no elevator with id {elevator_id}")

    def reassign(self, call_id: int, from_id: int, to_id: int, now_ms: int) -> bool:
        old = next(e for e in self.elevators if e.id == from_id)
        new = next(e for e in self.elevators if e.id == to_id)
        call = old.release(call_id)
        if call is None:
            return False
        new.adopt(call, now_ms)
        return True

    def update(self, now_ms: int) -> list[ServedCall]:
        """Advance to now, handling elevator events in time order (ties: lowest id)."""
        served: list[ServedCall] = []
        while True:
            due = [
                (t, e.id, e)
                for e in self.elevators
                if (t := e.next_event_ms()) is not None and t <= now_ms
            ]
            if not due:
                break
            served += min(due, key=lambda x: (x[0], x[1]))[2].advance()
        for e in self.elevators:
            e.update(now_ms)  # nothing is due any more; this only moves each elevator's clock
        return served

    def all_idle(self) -> bool:
        return all(e.is_idle() for e in self.elevators)

    def waiting_counts(self) -> dict[int, int]:
        return self.floors.counts()
