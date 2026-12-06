"""The set of elevators in the building."""
from __future__ import annotations

from .config import SimulationConfig
from .elevator import Elevator
from .models import Call, ElevatorSnapshot, ServedCall
from .motion import MotionModel


class Building:
    def __init__(self, cfg: SimulationConfig, motion: MotionModel) -> None:
        self.elevators = [Elevator(i, cfg, motion) for i in range(cfg.elevator_count)]

    def snapshots(self) -> list[ElevatorSnapshot]:
        return [e.snapshot() for e in self.elevators]

    def assign(self, elevator_id: int, call: Call, now_ms: int) -> None:
        for e in self.elevators:
            if e.id == elevator_id:
                e.assign(call, now_ms)
                return
        raise ValueError(f"no elevator with id {elevator_id}")

    def update(self, now_ms: int) -> list[ServedCall]:
        served: list[ServedCall] = []
        for e in self.elevators:
            served += e.update(now_ms)
        return served

    def all_idle(self) -> bool:
        return all(e.is_idle() for e in self.elevators)
