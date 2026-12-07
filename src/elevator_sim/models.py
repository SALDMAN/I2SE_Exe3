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
    state: str  # idle | to_pickup | boarding | to_destination | arriving
    doors_open: bool
    carrying: bool
    current: Call | None
    queue: tuple[Call, ...]
