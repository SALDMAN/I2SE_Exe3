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
    # Where and when the car next settles with its doors closed (None/0 on hand-built snapshots).
    # While the doors are still opening, settle_in_ms is only the time until they finish opening
    # (dwell and close are not known yet); use opening_in_ms there.
    settle_floor: int | None = None
    settle_in_ms: int = 0
    opening_in_ms: int | None = None  # set only while the doors are still opening
    trip_from_floor: int | None = None  # moving cars only: where the current trip began
    trip_elapsed_ms: int = 0  # moving cars only: time since it began
    parking: bool = False  # the current trip is an idle car driving to the lobby
