"""Plain data classes shared by the engine, allocators and GUI."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Call:
    id: int
    time_ms: int
    src: int
    dst: int
    passenger_id: int = -1
    leg: int = 0


@dataclass(frozen=True)
class ServedCall:
    call: Call
    elevator_id: int
    arrival_ms: int
    waiting_ms: int


@dataclass(frozen=True)
class ElevatorSnapshot:
    id: int
    floor: int
    position: float  # fractional floors
    state: str  # idle | moving | doors
    doors_open: bool
    direction: int  # +1 up, -1 down, 0 if it has never moved
    capacity: int
    riders: tuple[Call, ...]
    queue: tuple[Call, ...]  # assigned calls still waiting on a floor
